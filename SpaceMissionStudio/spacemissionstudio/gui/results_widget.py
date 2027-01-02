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

"""ResultsWidget: plots a :class:`engine.results.ResultSet` with Plotly,
embedded in a ``QWebEngineView`` -- replaces an earlier matplotlib
version, per explicit user request ("please rather use plotly, and not
matplotlib... make the plots visually more clear, professional and
appealing and informative") plus a real, separate complaint (matplotlib's
default axis formatting fell back to scientific/offset notation on
several series -- Plotly is configured below to never do that, on every
axis, regardless of data range). Takes a plain ``ResultSet`` -- no
Basilisk import in this module, so it's testable here with synthetic
data exactly like ``engine/results.py`` itself is.

``QWebEngineView``, not a static image: an embedded Plotly chart is a
real, interactive HTML/JS page (pan/zoom/box-select, a unified hover
tooltip showing every series' value at the cursor's x-position, a
built-in PNG-export button) -- a screenshot-style static render would
throw away exactly the interactivity that makes Plotly worth using over
matplotlib in the first place. ``plotly.js`` itself (~4.7 MB) is
referenced via a local ``file://`` src pointing directly at the copy
already installed as part of the ``plotly`` PyPI package's own
``package_data`` (:func:`_plotlyjs_path`) -- never a CDN reference (this
project avoids unnecessary network dependencies throughout, and a
SpaceMissionStudio desktop install has no reason to need one just to redraw a
plot), and never a second bundled copy of a multi-megabyte file this
project doesn't need to ship or keep in sync itself.

Running as root (this project's own CI/dev sandbox is; most real desktop
installs are not): Chromium refuses to start its renderer process as
root unless ``--no-sandbox`` is passed (a Chromium policy, not a Qt one
-- process sandboxing normally works by dropping privileges via setuid,
which is meaningless starting from an already-root process) -- confirmed
directly against a real ``QWebEngineView`` in this development sandbox,
which failed exactly that way without it. Handled below by setting
``QTWEBENGINE_CHROMIUM_FLAGS`` BEFORE ``PySide6.QtWebEngineWidgets`` is
imported (the only point at which QtWebEngine reads it) -- and ONLY when
actually running as root (``os.geteuid() == 0``), left off for a normal
non-root install, where Chromium's own process sandbox is real
defense-in-depth worth keeping even though this widget only ever loads
its own locally-generated HTML/JS, never remote or otherwise untrusted
content.

Verification status: the full local-``plotly.min.js``-via-``file://``
plus ``QWebEngineView.setHtml()`` pipeline was confirmed end-to-end in
this development sandbox (``QT_QPA_PLATFORM=offscreen`` -- no real
display here either) -- ``loadFinished`` fires ``True`` and a real
in-page JS check (``document.getElementsByClassName("plotly").length``)
confirms the chart div actually renders, not just that ``setHtml()``
didn't raise. The chosen design (re-send the FULL html, plotly.js
``<script src>`` reference included, on every redraw, rather than
loading the page shell once and pushing incremental updates via
``Plotly.react()`` through ``page().runJavaScript()``) was picked for
simplicity and testability (the built ``go.Figure`` object is directly
inspectable in a test, same role matplotlib's ``Axes`` used to play) --
NOT benchmarked against the incremental-update alternative for redraw
latency during a live (``set_live_result``) run; if that turns out to
feel sluggish on a real machine for a long/fast-updating run, the
incremental-update approach is the documented next step, not something
ruled out here.

Display choices below are all PLOT-only (``export_csv()``/``_on_export()``
keep writing exactly what ``TimeSeries`` holds -- raw SI units, elapsed
seconds -- since a CSV a user hands to another tool should stay
unambiguous, not follow a plot-only display preference):

* Per-category unit display (``_categorize()``, replacing an earlier
  blanket "every m/m-s series -> km/km-s" rule this project's own
  earlier version used): real user feedback was that the blanket rule
  went too far -- it converted the state vector (position/velocity) AND
  delta-V to km/km-s along with genuinely orbit-scale quantities like
  altitude and semi-major axis, but the explicit ask was the opposite
  for the first two ("delta-V shall always be displayed in m/s",
  "state vector elements shall be displayed in meters for position and
  m/s for velocity") while keeping it for the second two ("altitudes,
  semi-major axes shall be displayed in km"). Both can't be satisfied by
  one rule keyed on the literal unit string alone (position and
  semi-major axis are both recorded in plain "m"; velocity and delta-V
  are both plain "m/s") -- ``_categorize()`` keys off what each named
  series actually *is* instead (see its own docstring), with each
  category's own explicit unit choice, and only an uncategorized/future
  series (``_legacy_display()``) falls back to the old blanket rule.
  Since Settings > Appearance > Plot units the display units are
  one of two choices: "Display units (altitudes in km, °, h)" keeps the
  rules above (position in m, velocity and delta-V in m/s, altitudes and
  semi-major axes in km) and shows angles and rates in degrees and a
  wheel speed in RPM (UI audit B10); "As recorded" shows every series in
  the SI unit it records, as the CSV export does.
  Orbital angle elements (inclination/RAAN/argument of periapsis/true
  anomaly, osculating and mean alike) additionally display in degrees,
  not Basilisk's native radians -- matching every angle INPUT field this
  app's own Scenario Editor already uses (e.g. ``inclination_deg``), and
  part of the same "convey more information" feedback that asked for
  titles/axis names/legends on every plot (see ``_categorize()``).
* The x-axis defaults to elapsed time (hours since the scenario epoch,
  as before) but can be switched to absolute epoch (UTC datetimes,
  ``series.time_s`` added to the epoch :meth:`set_result`/
  :meth:`set_live_result` were given) via ``x_axis_combo``. ``epoch_utc``
  is optional and defaults to ``None`` (falls back to elapsed time even
  if "Epoch (UTC)" is selected) so every existing caller/test that only
  ever passed a bare ``ResultSet`` keeps working unchanged. A third
  choice, "Orbit number" (``engine.orbit_number``), counts revolutions of
  one spacecraft from the ascending node (docs/ux-audit.md U-26).

The plot workspace (UX iteration 5a, docs/ux-audit.md U-24 to U-30):

* A plot **catalog** (``gui.plot_catalog``) on the left lists every plot
  of the run by group, with a search box; a tick shows a plot in the
  grid, a click on its name shows it in the selected cell.
* A **grid** of up to six plots (1 x 1 to 2 x 3), drawn as several
  Plotly figures in one web page (``gui.plot_page``; decision 4): linked
  x axes, the shared time cursor on every plot, a click selects a plot
  (Save PNG/SVG act on the selected one). The layout and the plots shown
  are kept per scenario (``set_layout_key``) in
  ``~/.spacemissionstudio/layout.ini``.
* A **readout** (``gui.readout_panel``) on the right: every shown
  series' value at the time under the pointer, or at the cursor.
* **Event bands**: eclipses, passes, burns, thruster firings, mode
  changes and downlinks from ``engine.events``, drawn behind the lines in
  the Events tab's colours, each kind switched on and off above the grid.
* The epoch under the title ("t0 = 2030-01-01 08:30:00 UTC") when the
  axis is elapsed time or orbit number, and **Export all** (every shown
  plot as PNG or SVG, with its data as CSV and the run's provenance).
"""

from __future__ import annotations

import base64
import urllib.parse

# See module docstring's "Running as root" section, and gui.webengine_setup
# (which now sets the flags for every web view) -- MUST happen before
# PySide6.QtWebEngineWidgets is imported below (env var read at that
# module's own native init time; setting it any later has no effect).
from . import export_log, export_settings
from . import webengine_setup  # importing it sets the flags

import json
import logging
import math
import time
import weakref
from datetime import datetime, UTC
from pathlib import Path

import numpy as np

import plotly.graph_objects as go
import shiboken6
from PySide6.QtCore import QElapsedTimer, QSettings, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QStackedLayout,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .. import native, output_provenance, temp_folders
from ..engine import events as event_model
from ..engine import orbit_number, plot_frames, time_system
from ..engine.findings import explanation_lines
from ..engine.scenario_explainer import value_mark_lines
from ..engine.results import ResultSet, TimeSeries, output_path
from ..plot_categories import column_order as _column_order
from ..plot_categories import categorize as _categorize  # noqa: F401 -- tests and older callers import it from here
from ..plot_categories import shown as _shown_in
from ..plot_categories import parse_access_pair as _parse_access_pair
from ..plot_categories import plot_group
from ..plot_categories import range_note as _range_note
from ..plot_categories import unwrapped as _unwrapped
from ..schema.epochs import parse_epoch_utc
from . import native_plots, plot_page, preferences, units
from .background_threads import wait_for_pandas
from .flow_layout import FlowLayout
from .plot_catalog import ACCESS_TIMELINE, PlotCatalog
from . import trace_affordance
from .calculation_panel import Explanation
from .readout_panel import ReadoutPanel, _is_stepped, value_at
from .feedback import report
from .theme import CONTROL_HEIGHT, SERIES_COLORS, SIZE, SPACE, TOKENS, WEB_FONT_STACK, on_change, set_role
from .theme.state import colours_of
from .theme import plotly_template as pt
from .value_sheet import NoteList
from .widgets import ComboBox, EmptyState, make_window, set_table_look, show_window

# Categorical series colours: the theme's categorical palette (theme/
# palettes.py has its validation), the same list object, so a figure built
# after a theme change takes the new theme's steps. The first three are the
# common case: every (x, y, z) series. A legend is shown for more than one
# line, so colour is never the only way to tell lines apart.
_SERIES_COLORS = SERIES_COLORS

# Chart chrome from the theme's Plotly template (theme/plotly_template.py),
# read where a figure is built, so a chart takes the theme in use. The
# bundled Inter is loaded into the chart page as an @font-face (the page
# cannot see fonts loaded into Qt).
_NOTE_MIN_WIDTH_PX = 360  # [px] the narrowest the wrapped notes under the toolbar get
_CATALOG_WIDTH_PX = (250, 400)  # [px] the plot list's narrowest and widest width before a drag
_CATALOG_WIDTH_SHARE = 0.16  # [-] its share of the pane until the user drags it (~350 px at 2560 px)
_FONT_FAMILY = WEB_FONT_STACK

# Fixed ids (rather than Plotly's own randomly-generated default) so
# _on_save_plot_png's injected JS can reliably find the chart div to
# rasterize -- see that method's own docstring for why a client-side
# Plotly.toImage() call is used instead of a server-side renderer
# (kaleido) this project doesn't otherwise depend on. The first plot of
# the grid has this id, the others plot_page.div_id(i).
_PLOT_DIV_ID = plot_page.PLOT_DIV_ID

# _on_save_plot_png/_poll_plot_png's poll-for-an-async-JS-result protocol
# -- see _on_save_plot_png's own docstring for why polling a page-global
# variable is used instead of relying on QWebEnginePage.runJavaScript()
# awaiting a top-level Promise itself (confirmed directly: it doesn't, on
# this PySide6 version). The sentinel distinguishes "still rendering"
# from a real result because a bare JS null/undefined also bridges back
# as an empty string here, not None.
_logger = logging.getLogger(__name__)
_PNG_RESULT_JS_VAR = "__spacemissionstudioPngResult"
# A plot page that still shows one flat colour this long after Plotly drew did not draw (audit 2026-12 UX-06).
_DRAW_CHECK_DELAYS_MS = (1000, 2000, 4000)  # [ms] after the draw, then between the checks
_DRAW_CHECK_STEP_PX = 8  # [px] the grid of pixels compared
_PLOTS_NOT_DRAWN_NOTE = ("The plots may not have drawn with this computer's graphics: the plot area shows one "
                         "colour. Turn on Settings › Appearance › Draw plots without GPU compositing, then "
                         "start the app again. Save PNG, Save SVG and the exports still work.")


def _looks_blank(image) -> bool:
    """Every pixel of ``image`` on a grid of :data:`_DRAW_CHECK_STEP_PX` has
    one colour (a drawn plot has axes, text and lines)."""
    if image.isNull() or image.width() < 2 or image.height() < 2:
        return False
    first = image.pixel(0, 0)
    return all(image.pixel(x, y) == first for y in range(0, image.height(), _DRAW_CHECK_STEP_PX)
               for x in range(0, image.width(), _DRAW_CHECK_STEP_PX))


# The provenance footer under an exported plot image (audit 2026-12 HF-11): layout constants of the image.
_FOOTER_LINE_PX = 14  # [px] per line
_FOOTER_PAD_PX = 12  # [px] left and below the lines
_FOOTER_FONT_PX = 10  # [px] the text, the size of Plotly's own small print
_SAVE_PNG_PENDING_SENTINEL = "__spacemissionstudio_png_pending__"
_SAVE_PNG_ERROR_PREFIX = "__spacemissionstudio_png_error__:"
_SAVE_PNG_POLL_INTERVAL_MS = 100
_SAVE_PNG_MAX_POLL_ATTEMPTS = 100  # 100 * 100ms = 10s -- Plotly.toImage took ~200ms in practice
_SAVE_PNG_MAX_WAIT_TICKS = 10  # poll ticks without an answer before asking again (1 s at 100 ms)

# [ms] Real user report: during a live-updating run, clicking the Series
# dropdown to switch plots appeared to do nothing. Root cause:
# set_live_result() used to call _redraw() -- a FULL QWebEngineView.setHtml()
# page reload (re-parsing the whole HTML document, reloading plotly.js,
# re-running Plotly.newPlot()) -- on every single progress chunk, with no
# throttling. A scenario that simulates faster than it can be watched (the
# common case for anything but a very long run) fires chunks faster than a
# full page reload can settle, so each setHtml() call interrupts the
# previous one's still-in-flight page load before it ever finishes
# rendering -- the view never visibly updates to anything, including a
# series the user just picked, because no reload during the storm ever
# completes. Throttling live redraws to this interval guarantees the
# QWebEngineView gets a real chance to finish each page load it starts.
# 300ms still reads as "live" to someone watching a plot update, while
# being generous enough for a full page reload to settle on a typical
# machine -- not tuned to any specific scenario.
_LIVE_REDRAW_MIN_INTERVAL_MS = 300


# Real user report: during a long run, switching to chief-1.position_N or
# .velocity_N "just doesn't change" -- the plot stayed on the previous
# series. Each was a 5.8 MB page (86,400 samples x 3 lines) and
# QWebEngineView.setHtml() silently shows nothing above 2 MB. Pages are
# now loaded from a file (no size limit), and each line is thinned to at
# most this many points for display (min and max of every stretch kept, so
# burns and peaks still show). Exports keep every sample.
_MAX_PLOT_POINTS_PER_LINE = 10000


# The shared time cursor (gui.time_cursor) on a plot: a click puts this
# prefix, the plot's index, the clicked x value and a counter in the page
# title, which the view reports through titleChanged (there is no
# QWebChannel in this app). See gui.plot_page for the page script. The
# cursor is drawn as a layout shape of this name, with Plotly.relayout
# (no reload).
_CURSOR_MESSAGE = plot_page.CLICK_MESSAGE
_CURSOR_SHAPE = plot_page.CURSOR_SHAPE


def _display_indices(values: np.ndarray, max_points: int = _MAX_PLOT_POINTS_PER_LINE) -> np.ndarray:
    """Indices of ``values`` to draw: all of them when there are few
    enough, otherwise the first, last, and the minimum and maximum of each
    of ``max_points // 2`` equal stretches (min-max decimation)."""
    n = len(values)
    if n <= max_points:
        return np.arange(n)
    if native.core():
        return native.display_indices(values, max_points)
    buckets = max(1, (max_points - 2) // 2)
    edges = np.linspace(0, n, buckets + 1).astype(int)
    starts, lengths = edges[:-1], np.diff(edges)
    # All stretches at once, one per row (decision RESP-3: a loop over them took 70 ms for each line, on
    # every update of a live plot). A shorter stretch repeats its first sample at the end of its row; of
    # equal samples the first counts, so the repeats change nothing.
    offsets = np.arange(int(lengths.max()))
    rows = np.asarray(values)[starts[:, None] + np.where(offsets < lengths[:, None], offsets, 0)]
    finite = np.isfinite(rows)
    lowest = starts + np.where(finite, rows, np.inf).argmin(axis=1)
    highest = starts + np.where(finite, rows, -np.inf).argmax(axis=1)
    return np.unique(np.concatenate(([0, n - 1], lowest, highest)))


def _wrapping_display_indices(n: int, max_points: int = _MAX_PLOT_POINTS_PER_LINE) -> np.ndarray:
    """Evenly spaced indices for a wrapping angle: min-max decimation would
    pair ~0 and ~360 deg in every stretch and draw a solid band."""
    if n <= max_points:
        return np.arange(n)
    return np.unique(np.linspace(0, n - 1, max_points).astype(int))


def _break_at_wraps(x: np.ndarray, y: np.ndarray, period: float):
    """Inserts a gap wherever ``y`` wraps (jumps by more than half a
    ``period``), so 359 -> 1 deg isn't drawn as a vertical line."""
    jumps = np.flatnonzero(np.abs(np.diff(y)) > period / 2.0) + 1
    if not len(jumps):
        return x, y
    return np.insert(x, jumps, x[jumps - 1]), np.insert(y.astype(float), jumps, np.nan)


def _angle_columns(data: np.ndarray, period: float, unwrap: bool | None = None):
    """``(lines, any_unwrapped)`` for the columns of a wrapping angle
    (``data``, samples x columns, in display units): each column's
    unwrapped line, or None where it stays wrapped (drawn broken at the
    wraps, as is a column that never wraps). With ``unwrap`` None every
    column is unwrapped when all of them change slowly enough
    (``plot_categories.unwrapped``), else none; True unwraps each column
    that can be; False none (HF-09)."""
    if unwrap is False:
        return [None] * data.shape[1], False
    lines = [_unwrapped(data[:, i], period) for i in range(data.shape[1])]
    if unwrap is None and any(line is None for line in lines):
        return [None] * data.shape[1], False
    # a line that never leaves [0, period) is the same unwrapped: drawn and titled as wrapped
    lines = [None if line is None or np.allclose(line, data[:, i], equal_nan=True) else line
             for i, line in enumerate(lines)]
    return lines, any(line is not None for line in lines)


def _angle_trace_points(x: np.ndarray, wrapped: np.ndarray, line: np.ndarray | None, period: float):
    """``(x, y, hover)`` of one wrapping-angle line, decimated: an
    unwrapped ``line`` as it is, with its [0, period) values for the
    hover; without one, ``wrapped`` broken at each wrap and no hover."""
    keep = _wrapping_display_indices(len(wrapped))
    if line is None:
        x_shown, y_shown = _break_at_wraps(x[keep], wrapped[keep], period)
        return x_shown, y_shown, None
    return x[keep], line[keep], np.mod(wrapped[keep], period)


def _least_y_span(traces: list) -> list[float] | None:
    """``[low, high]`` for a y axis to include besides the data when the
    traces' values span less than ``_MIN_Y_SPAN_SHARE`` of the largest of
    them (centred on the data), else None: Plotly's own range. The values
    are not changed (SRelD K-46)."""
    values = [np.asarray(trace.y, dtype=float).ravel() for trace in traces if trace.y is not None]
    values = np.concatenate(values) if values else np.empty(0)
    values = values[np.isfinite(values)]
    if not values.size:
        return None
    low, high = float(values.min()), float(values.max())
    least = _MIN_Y_SPAN_SHARE * max(abs(low), abs(high))
    if least == 0.0 or high - low >= least:
        return None
    centre = 0.5 * (low + high)
    return [centre - 0.5 * least, centre + 0.5 * least]


def _shown(name: str, series: TimeSeries):
    """How ``series`` is plotted, in the units Settings > Appearance > Plot
    units chooses (``plot_categories.shown``)."""
    return _shown_in(name, series, recorded=units.plot_units() == "recorded")


def _series_label(name: str, series: TimeSeries) -> str:
    """The name shown for a series in the Series list -- the same title
    its plot gets (e.g. "chief-1: Mean Semi-Major Axis"), not the dotted
    code name. Uncategorized series keep their code name."""
    display = _shown(name, series)
    subject = name.split(".", 1)[0]
    return display.title if display.standalone_title else f"{subject}: {display.title}"


def _has_access_series(result: ResultSet | None) -> bool:
    return result is not None and any(
        (parsed := _parse_access_pair(name)) is not None and parsed[2] == "has_access" for name in result.series
    )


_DRIFT_WARNING_TOOLTIP = (
    "These spacecraft use two-body gravity only, so orbital energy and angular momentum should stay "
    "constant. A drift this large usually means a numerical-integration problem, not real physics: try a "
    "smaller dynamics step (Propagation Setup) or a higher-order integrator."
)
# The words engine.results.conservation_drift_warnings puts in a drift warning.
_DRIFT_WARNING_MARKERS = ("orbital energy drifted", "angular momentum drifted")


def warnings_tooltip(warnings: list[str]) -> str:
    """The run warnings' tooltip: each warning's rule (engine.findings: what
    it is, what it found against its limit, why, the fix), one paragraph
    each. A warning without one (a run saved before rules) gets none, but a
    conservation drift warning still gets the drift explanation.
    Transparency audit 3.12: the drift explanation was shown for every
    warning, a space-weather or re-entry one too."""
    rules = ["\n".join(lines) for lines in map(explanation_lines, warnings) if lines]
    if any(marker in warning for warning in warnings for marker in _DRIFT_WARNING_MARKERS
           if not explanation_lines(warning)):
        rules.insert(0, "About the drift warnings: " + _DRIFT_WARNING_TOOLTIP)
    return "\n\n".join(rules)


def warning_tip(warning: str) -> str:
    """One run warning's tooltip: its rule (``warnings_tooltip``), or for a
    conservation drift warning without one, the drift explanation."""
    lines = explanation_lines(warning)
    if lines:
        return "\n".join(lines)
    return _DRIFT_WARNING_TOOLTIP if any(marker in warning for marker in _DRIFT_WARNING_MARKERS) else ""


def _short_utc(timestamp: str) -> str:
    """"2026-10-07T14:33:38.434854+00:00" -> "2026-10-07 14:33 UTC" (the
    text unchanged if it doesn't parse)."""
    try:
        parsed = datetime.fromisoformat(timestamp)
    except ValueError:
        return timestamp
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(UTC)
    return parsed.strftime("%Y-%m-%d %H:%M UTC")


# Plotly's full page keeps the browser's default 8 px body margin under a
# 100%-height plot, which put a scroll bar beside every plot.
def _page_style() -> str:
    """The chart page's style: no margin, the theme's surface behind the
    figure, and the bundled fonts."""
    return f"<style>{pt.page_css(TOKENS)} html, body {{ overflow: hidden; }}</style>"


def _template_layout() -> dict:
    """The theme's Plotly template: fonts, transparent backgrounds over the
    page's surface, hover labels and the colourway (no axes: each figure
    sets its own)."""
    layout = pt.layout(TOKENS, SERIES_COLORS)
    layout.pop("xaxis")
    layout.pop("yaxis")
    layout.pop("legend")
    return layout


def warm_up_figures() -> None:
    """Load what a session's first plot needs: plotly builds its figure
    classes and their validators on first use, and the first run's end
    paid 0.35 s for it on the GUI thread. A small figure laid out as
    :meth:`ResultsWidget._build_figure` lays one out, built and
    serialised. Plain Python, nothing of Qt: the start-up warm-ups run it
    in a worker (``data_panel_widget``)."""
    axis = pt.axis(TOKENS)
    values = np.array([0.0, 1.0])  # arrays, as a run's series: plotly hands them to narwhals, which loads its plugins
    go.Figure(data=[go.Scatter(x=values, y=values, mode="lines", name="x", line=dict(width=2),
                               hovertemplate="%{y:.4g}<extra></extra>")],
              layout=dict(title=pt.title(TOKENS, "x", "y"), xaxis=dict(axis, title_text="t [s]", exponentformat="none"),
                          yaxis=dict(axis, title_text="[m]", separatethousands=True), **_template_layout(),
                          hovermode="x unified", showlegend=True,
                          legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1,
                                      font=dict(color=TOKENS["text.secondary"])),
                          margin=dict(l=70, r=30, t=60, b=50),
                          shapes=[dict(type="rect", xref="x", yref="paper", x0=0.0, x1=1.0, y0=0, y1=1, line_width=0,
                                       layer="below", opacity=0.2),
                                  dict(type="line", xref="x", yref="paper", x0=0.5, x1=0.5, y0=0, y1=1,
                                       line=dict(dash="dash", width=1))])).to_json()


def _plotlyjs_path() -> Path:
    """Absolute filesystem path to the ``plotly.min.js`` bundle already
    installed as part of the ``plotly`` PyPI package -- see module
    docstring's "QWebEngineView, not a static image" section for why
    this is referenced directly rather than re-bundled or CDN-loaded.
    """
    import plotly

    return Path(plotly.__file__).parent / "package_data" / "plotly.min.js"


def _empty_state_html() -> str:
    """Shown before any run has produced a result -- previously a blank
    white canvas with no explanation (part of the "looks unfinished"
    feedback the matplotlib version's own docstring already addressed);
    kept as plain HTML/CSS here, no Plotly involved, so it costs nothing
    to render.
    """
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><style>{pt.page_css(TOKENS)}</style></head>
<body><div class="empty">Run a simulation to see results here</div></body></html>"""


# The simulation's clock: TDB seconds since the epoch t0 (engine.time_system), shown in hours. Its
# elapsed time differs from UTC's by the change of TDB - TT (+-1.7 ms over a year) and any leap second
# in the run (none since 2017); the Epoch (UTC) axis takes both into account.
ELAPSED_AXIS_TITLE = "Elapsed time since t0, TDB [h]"
ELAPSED_AXIS_TITLE_RECORDED = "Elapsed time since t0, TDB [s]"  # Plot units: as recorded (gui.units.plot_units)
_X_AXES = (("elapsed", "Elapsed time"), ("epoch", "Epoch (UTC)"), ("orbit", "Orbit number"))
# The frame a plot shows a state vector in (engine.plot_frames.in_plot_frame, slice TR-R4-19); display only.
_PLOT_FRAMES = (("recorded", "As recorded"), ("ecef", "Earth-fixed (ECEF)"), ("rtn", "Orbit frame (RTN)"))
_FRAME_CACHE_SIZE = 64  # framed series kept, so a redraw does not compute them again
_EVENT_LABELS = {event_model.ECLIPSE: "Eclipses", event_model.ACCESS: "Passes", event_model.BURN: "Burns",
                 event_model.THRUSTER: "Thruster firings", event_model.MODE: "Modes",
                 event_model.DOWNLINK: "Downlinks", event_model.PROXIMITY: "Close approaches",
                 event_model.LINK_CONTACT: "Link contacts"}
# [-] band opacity behind the lines: light enough that every line stays readable
_BAND_OPACITY = 0.16
# [-] the least span of a y axis, as a share of the largest value it shows: a
# series that hardly moves (template 01's osculating inclination moves by
# 1e-11 deg) gets ticks such as "97.03001", not "97.03000000000399", as the
# axis shows no offset or exponent notation (SRelD K-46). Only the axis
# range: the plotted values stay the series' own.
_MIN_Y_SPAN_SHARE = 1e-6
# Bands of one kind drawn on one plot at most: Plotly redraws every shape on
# each zoom, and a year of LEO eclipses (~5,500) made zooming crawl.
_MAX_BANDS_PER_KIND = 400
_LAYOUT_SETTINGS_PREFIX = "results_layout"
_LAYOUT_SAVE_DELAY_MS = 500  # [ms] after the last change to the layout or plots
_EVENTS_REFRESH_S = 2.0  # [s] a live run's events are read again at most this often


# Views with a layout save pending (M6a: saved after the click): every
# read of a saved layout, and the application's quit, writes them first.
_PENDING_SAVES: weakref.WeakSet = weakref.WeakSet()
_SAVES_ON_QUIT = None  # the application whose quit writes them


def _write_pending_saves() -> None:
    for view in list(_PENDING_SAVES):
        if shiboken6.isValid(view):
            view._save_layout_now()
        else:  # Qt deleted the view: it has nothing left to save
            _PENDING_SAVES.discard(view)


def _settings() -> QSettings:
    return QSettings(str(Path.home() / ".spacemissionstudio" / "layout.ini"), QSettings.Format.IniFormat)


def _utc_text(epoch_utc: str) -> str:
    """ "2030-01-01T08:30:00" -> "2030-01-01 08:30:00 UTC" (unchanged if it doesn't parse). An offset
    is converted: "2030-01-01T08:30:00+02:00" is 06:30 UTC (audit 2026-12 HF-08: it said 08:30 UTC)."""
    try:
        parsed = parse_epoch_utc(epoch_utc)
    except (ValueError, TypeError, AttributeError):
        return epoch_utc
    return parsed.strftime("%Y-%m-%d %H:%M:%S UTC")


class _ExportCancelled(Exception):
    """Cancel pressed: the export stops before its next file."""


_exports: set = set()  # the export threads running, kept until each ends (not a widget's child)


class _ExportWorker(QThread):
    """Writes an export's files off the GUI thread (audit G2: about 1 s per
    long series, with no progress or cancel). ``job(step)`` writes them,
    calling ``step(written, total)`` before each file; Cancel stops it
    before the next one."""

    progress = Signal(int, int)  # files written, files in all
    finished_ok = Signal(object)  # what ``job`` returned
    failed = Signal(str)
    cancelled = Signal(int)  # files written before it stopped

    def __init__(self, job) -> None:
        super().__init__()
        self._job = job
        self._cancel = False
        self._written = 0

    def request_cancel(self) -> None:
        self._cancel = True

    def _step(self, written: int, total: int) -> None:
        self._written = written
        if self._cancel and written < total:
            raise _ExportCancelled
        self.progress.emit(written, total)

    def run(self) -> None:
        try:
            outcome = self._job(self._step)
        except _ExportCancelled:
            self.cancelled.emit(self._written)
        except (OSError, ValueError) as exc:
            self.failed.emit(str(exc))
        else:
            self.finished_ok.emit(outcome)


class ResultsWidget(QWidget):
    plot_drawn = Signal(bool)  # the page drew the latest figures (M6a); False: Plotly reported an error
    # The shown run's warnings changed: the Problems panel lists them (run_warning_rows, UI audit UI-37).
    run_warnings_changed = Signal()
    # Whether the run exports (reproduction bundle, OEM) can start: a run is shown and no export goes. The
    # window's File › Export reproduction bundle... and Export ephemeris as CCSDS OEM... follow it (FA-4).
    run_exports_changed = Signal(bool)
    run_requested = Signal()  # the empty state's Run, before the first run (FA-6)
    # "Why this value?" on a readout row (gui.trace_affordance, slice TR-R1a-16): a
    # gui.calculation_panel.Explanation with the point's trace (engine.point_trace).
    calculation_requested = Signal(object)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._result: ResultSet | None = None
        self._epoch_utc: str | None = None
        self.figures: list = []  # the plotted go.Figure of each grid cell, in order
        self._time_cursor = None  # gui.time_cursor.TimeCursor, set by set_time_cursor()
        self.cursor_actions = self._build_cursor_actions()
        self._x_is_epoch = False  # the shown figures' x axis is UTC (else elapsed hours or orbit number)
        self._png_poll_state: dict | None = None  # set by _on_save_plot_png, read by _poll_plot_png
        self._live_redraw_elapsed = QElapsedTimer()  # throttles set_live_result()'s own redraws -- see
        # _LIVE_REDRAW_MIN_INTERVAL_MS's own comment
        self._shown: list = []  # the plots in the grid, in order (series names or ACCESS_TIMELINE)
        self._focused = 0  # the selected grid cell
        self._layout = "1x1"
        self._layout_key: str | None = None  # the scenario, for the saved layout
        self._hidden_kinds: set = set()  # event kinds switched off
        self._events_cache: tuple = (None, [], None, 0.0)  # (result, its events, its series names, when [s])
        self._allow_stale_events = False  # set while a live chunk that is not drawn rebuilds the figures
        self._orbit_cache: tuple = (None, None, None)  # (result, spacecraft, (time_s, numbers) or None)
        self._hover_time_s: float | None = None
        self._band_notes: list = []  # kinds left out of a plot for having too many bands
        # M6a: each plot's figure, kept until what it shows changes (_cached_plot):
        # name -> (key, go.Figure, its band notes)
        self._figure_cache: dict = {}
        self._cache_result = None  # the result the cached figures are of
        self._theme_generation = 0  # counts theme switches: a figure's colours come from the theme
        # The persistent page (plot_page.shell_page): loaded once, then sent each change.
        self._page_ready = False
        self._render_generation = 0  # the latest render sent; the page answers with it when drawn
        self._page_cells: list = []  # the figure each cell of the page shows
        self._page_json: dict = {}  # id(figure) -> (figure, its JSON), for the figures shown
        self._save_timer = QTimer(self)  # the layout is saved after the click, not in it
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(_LAYOUT_SAVE_DELAY_MS)
        self._save_timer.timeout.connect(self._save_layout_now)

        layout = QVBoxLayout(self)

        # One toolbar of groups that flow: on one line when the pane is wide
        # enough, wrapping a whole group onto the next line when it is not.
        # Three fixed rows left most of a wide window's width empty (the
        # owner, 2026-11-12); one fixed row made the window too wide at
        # 1280 px (docs/ux-audit.md U-03).
        self.toolbar = QWidget()
        toolbar_flow = FlowLayout(self.toolbar, spacing=SPACE["md"])

        def group() -> QHBoxLayout:
            holder = QWidget()
            row = QHBoxLayout(holder)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(SPACE["xs"])
            toolbar_flow.addWidget(holder)
            return row

        top_row = group()
        top_row.addWidget(QLabel("Layout:"))
        self.layout_combo = ComboBox()
        for name in plot_page.LAYOUTS:
            self.layout_combo.addItem(plot_page.layout_label(name), name)
        self.layout_combo.setToolTip("How many plots the grid shows. Tick plots in the catalog to fill it.")
        self.layout_combo.setAccessibleName("Plot layout")
        self.layout_combo.currentIndexChanged.connect(self._on_layout_chosen)
        top_row.addWidget(self.layout_combo)
        top_row = group()  # a choice and its label: nearer to each other than to the next choice
        top_row.addWidget(QLabel("X-axis:"))
        self.x_axis_combo = ComboBox()
        for data, text in _X_AXES:
            self.x_axis_combo.addItem(text, data)
        self.x_axis_combo.setToolTip(
            "Applies to every plot. \"Epoch (UTC)\" needs the scenario's epoch, known once a run has produced "
            "this result. \"Orbit number\" counts one spacecraft's revolutions from the ascending node and needs "
            "its recorded position and velocity. Either falls back to elapsed time when it can't be shown."
        )
        self.x_axis_combo.setAccessibleName("X-axis")
        self.use_time_axis(preferences.value(preferences.TIME_AXIS))  # before the signal: nothing is drawn yet
        self.x_axis_combo.currentIndexChanged.connect(self._redraw)
        top_row.addWidget(self.x_axis_combo)
        top_row = group()
        top_row.addWidget(QLabel("Frame:"))
        self.frame_combo = ComboBox()
        for data, text in _PLOT_FRAMES:
            self.frame_combo.addItem(text, data)
        self.frame_combo.setToolTip(
            "Applies to every plot of a position, velocity or burn delta-V. \"Earth-fixed (ECEF)\" turns it into "
            "the frame the run uses for the Earth (ITRF93, or IAU_EARTH without the IERS files); a velocity is "
            "then relative to the turning Earth. \"Orbit frame (RTN)\" gives its radial, along-track and normal "
            "components on the spacecraft's own orbit. For the plots only: exports stay as recorded (EME2000). "
            "A plot the frame does not apply to stays as recorded.")
        self.frame_combo.setAccessibleName("Plot frame")
        self.frame_combo.currentIndexChanged.connect(self._redraw)
        top_row.addWidget(self.frame_combo)
        self._frame_cache: dict = {}  # (name, frame, epoch, id(result)) -> (result, framed TimeSeries or None)
        top_row = group()
        self.events_label = QLabel("Events:")
        top_row.addWidget(self.events_label)
        self._event_buttons: dict = {}
        for kind in event_model.KINDS:
            button = QToolButton()
            button.setText(_EVENT_LABELS[kind])
            button.setCheckable(True)
            button.setChecked(True)
            button.setToolTip(f"Draw {_EVENT_LABELS[kind].lower()} on the plots")
            button.toggled.connect(lambda on, k=kind: self._on_event_kind_toggled(k, on))
            top_row.addWidget(button)
            self._event_buttons[kind] = button
        self.compare_group = QWidget()  # placed in the toolbar below, with the comparison
        layout.addWidget(self.toolbar)

        # One-click shortcuts to the series the scenario's own description
        # points at ("What to look at"), so nobody has to find
        # berlin-gs.access_to_leo-comms-1.link_margin_db among 40 entries.
        # Filled from set_featured_series(); hidden when there are none. A
        # chip shows its plot in the selected cell.
        self._featured: list = []
        # The names of the devices a series' columns stand for, from the
        # scenario being run (set_device_labels): {series: {column: name}}.
        self._device_labels: dict = {}
        self._suggestion_chips: list = []
        self.suggestion_row = QWidget()
        suggestion_layout = QHBoxLayout(self.suggestion_row)
        suggestion_layout.setContentsMargins(0, 0, 0, 0)
        suggestion_label = QLabel("Suggested:")
        set_role(suggestion_label, tone="secondary")
        suggestion_label.setFixedHeight(CONTROL_HEIGHT["compact"] - SPACE["xs"])  # level with the first line of chips
        suggestion_layout.addWidget(suggestion_label, 0, Qt.AlignmentFlag.AlignTop)
        self._suggestion_box = QWidget()
        self._suggestion_flow = FlowLayout(self._suggestion_box)
        suggestion_layout.addWidget(self._suggestion_box, 1)
        self.suggestion_row.setVisible(False)
        layout.addWidget(self.suggestion_row)

        # "What am I looking at" (above) and "do something with it" (below)
        # are separate rows: one shared row squeezed the series box to a few
        # characters in the Results pane (a real regression, from a
        # screenshot).
        button_row = group()
        # One Export... button with a menu for every file the tab writes (UX/UI review 2026-12, decision UXP-5;
        # as Run › Thermal's Save..., UI-44): four buttons took a toolbar row. The entries keep their names.
        self.export_menu_button = QPushButton("Export...")
        self.export_menu_button.setToolTip("Save the series as CSV, the selected plot as an image, or every shown "
                                           "plot and the run's files")
        self.export_menu = QMenu(self.export_menu_button)
        self.export_menu.setToolTipsVisible(True)
        self.export_button = QAction("Export CSV...", self.export_menu)
        self.export_button.setToolTip("Export every series in this result as CSV files (SI units)")
        self.export_button.triggered.connect(self._on_export)
        self.export_button.setEnabled(False)
        self.export_menu.addAction(self.export_button)
        self.export_menu.addSeparator()
        self.save_png_button = QAction("Save PNG...", self.export_menu)
        self.save_png_button.setToolTip("Save the selected plot (click a plot to select it) as a PNG image")
        # Not _on_save_plot_png itself: Qt gives a slot with a parameter the button's
        # ``checked`` (False), which arrived as the format (audit 2026-12 UX-03).
        self.save_png_button.triggered.connect(self._on_save_png_clicked)
        self.save_png_button.setEnabled(False)
        self.export_menu.addAction(self.save_png_button)
        # A vector export alongside the raster one, for a plot dropped into
        # a paper or report at any scale. Shares _on_save_plot_png's
        # dialog/kickoff/poll machinery via its ``fmt`` parameter.
        self.save_svg_button = QAction("Save SVG...", self.export_menu)
        self.save_svg_button.setToolTip("Save the selected plot as a scalable vector (SVG) image")
        self.save_svg_button.triggered.connect(lambda _checked=False: self._on_save_plot_svg())
        self.save_svg_button.setEnabled(False)
        self.export_menu.addAction(self.save_svg_button)
        # Every shown plot at once (U-29), with its data and the provenance: the menu's Export all
        # submenu, on and off as a whole (``export_all_button`` is its menu action).
        export_all_menu = self.export_menu.addMenu("Export all")
        export_all_menu.setToolTipsVisible(True)
        self.export_all_button = export_all_menu.menuAction()
        self.export_all_button.setToolTip("Every shown plot as an image, with its data as CSV and the run's "
                                          "provenance, into one folder")
        export_menu = export_all_menu
        for fmt, text in (("png", "PNG images and CSV..."), ("svg", "SVG images and CSV...")):
            action = QAction(text, export_menu)
            action.triggered.connect(lambda _checked=False, f=fmt: self._on_export_all(f))
            export_menu.addAction(action)
        export_menu.addSeparator()
        # The run's folder that runs itself again (transparency audit, Phase 2h).
        self.export_bundle_action = QAction("Reproduction bundle...", export_menu)
        self.export_bundle_action.setToolTip("Every series as CSV, the provenance, the scenario as run and copies of "
                                             "the files it refers to: 'spacemissionstudio reproduce' runs it again "
                                             "and compares")
        self.export_bundle_action.triggered.connect(self._on_export_bundle)
        export_menu.addAction(self.export_bundle_action)
        # The run's ephemeris for another flight-dynamics tool (CCSDS 502.0-B-3; run --oem).
        self.export_oem_action = QAction("CCSDS ephemeris (OEM)...", export_menu)
        self.export_oem_action.setToolTip("Each spacecraft's recorded states as a CCSDS OEM, in EME2000 with UTC "
                                          "epochs, for GMAT, STK or another tool")
        self.export_oem_action.triggered.connect(self._on_export_oem)
        export_menu.addAction(self.export_oem_action)
        # The scenario file's folder at the last run start (gui.main_window):
        # a model's relative mesh paths are read from it.
        self.scenario_folder: Path | None = None
        self.export_all_button.setEnabled(False)
        self.export_menu_button.setMenu(self.export_menu)
        button_row.addWidget(self.export_menu_button)
        # An export in progress: how far, and Cancel (audit G2).
        self.export_progress_label = set_role(QLabel(""), tone="secondary")
        self.export_progress_label.hide()
        button_row.addWidget(self.export_progress_label)
        self.export_cancel_button = QPushButton("Cancel")
        self.export_cancel_button.setToolTip("Stops the export before its next file; the files written stay.")
        self.export_cancel_button.clicked.connect(self._cancel_export)
        self.export_cancel_button.hide()
        button_row.addWidget(self.export_cancel_button)
        self._export_worker: _ExportWorker | None = None
        self._export_ends: tuple = ()  # (on_done, on_failed, folder) of the export running
        # Run comparison (UX/UI guidelines): the same series from an earlier
        # run of this session, dashed, and the inputs that differ.
        self._runs: list = []  # gui.run_history.RunRecord, oldest first
        self._current_run = None  # the RunRecord shown, when it is one
        # The Mission Sequence summary of a run, when the app still holds it (MainWindow sets it to
        # MissionOutputWidget.summary_of): a reproduction bundle writes it as command_summary.csv (CQ-05).
        self.command_summary_of = lambda _result: None
        self.compare_label = QLabel("Compare with:")
        self.compare_combo = ComboBox()
        self.compare_combo.setToolTip("Draws the same series from an earlier run of this session, dashed.")
        # Sized by a fixed number of characters, not by the longest run
        # label: a long scenario name widened the whole window past 1516 px
        # (docs/ux-audit.md U-03). Each item's tooltip has its full label.
        self.compare_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.compare_combo.setMinimumContentsLength(18)
        self.compare_combo.currentIndexChanged.connect(self._redraw)
        self.diff_button = QPushButton("Input differences...")
        self.diff_button.setToolTip("Lists every scenario input that differs between the two runs.")
        self.diff_button.clicked.connect(self.show_input_differences)
        # A group of its own, shown only once there is an earlier run; it
        # wraps when the pane is narrow (docs/ux-audit.md U-03).
        compare_row = QHBoxLayout(self.compare_group)
        compare_row.setContentsMargins(0, 0, 0, 0)
        compare_row.setSpacing(SPACE["xs"])
        for widget in (self.compare_label, self.compare_combo, self.diff_button):
            compare_row.addWidget(widget)
        self.compare_group.setVisible(False)
        toolbar_flow.addWidget(self.compare_group)

        # One line, always visible once a result exists, naming exactly what
        # produced it; blank for a hand-built result without provenance.
        self.provenance_label = QLabel("")
        set_role(self.provenance_label, role="small", tone="secondary")
        self.provenance_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.provenance_label.setWordWrap(True)  # never forces the pane wider
        # Fixed vertically: with Preferred, Qt gave this one-line label most
        # of the spare height and pushed the plots off the window (a real
        # bug, from a screenshot); the splitter below takes it instead.
        self.provenance_label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        layout.addWidget(self.provenance_label)

        # The run's warnings (engine.results.conservation_drift_warnings and
        # the others) are rows of the Problems panel, not lines here: one
        # place for a warning (UI audit UI-37; run_warning_rows).
        self._run_warnings: list = []
        # Event kinds left off a plot because there were too many bands.
        self.events_note = NoteList("note")
        self.events_note.setVisible(False)
        self.events_note.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        layout.addWidget(self.events_note)
        # Qt counts a wrapped label's minimum height at its narrowest width:
        # at 90-130 px a one-line provenance line or warning took 4-5 lines
        # of the window's minimum height, and a second run left the window
        # at 1280 x 744. At 360 px each is at most two lines.
        # The plots did not draw on this machine's graphics (audit 2026-12 UX-06): the page loaded and
        # Plotly drew, but the web view showed one flat colour. Checked a few times after each draw.
        self.draw_note = NoteList("warning")
        self.draw_note.setVisible(False)
        self.draw_note.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        layout.addWidget(self.draw_note)
        self._draw_checks_left: list = []  # [ms] the delays of the checks still to make after the last draw
        self._draw_check_timer = QTimer(self)
        self._draw_check_timer.setSingleShot(True)
        self._draw_check_timer.timeout.connect(self._check_plots_drawn)
        self.plot_drawn.connect(self._start_draw_checks)
        for note in (self.provenance_label, self.events_note, self.draw_note):
            note.setMinimumWidth(_NOTE_MIN_WIDTH_PX)

        self.catalog = PlotCatalog()
        self.catalog.activated.connect(self.show_series)
        self.catalog.toggled.connect(self._on_catalog_toggled)
        self._make_plot_view()
        self.plot_view.setMinimumWidth(320)  # [px]
        on_change(self._on_theme_changed)
        self.readout = ReadoutPanel()
        self._readout_points: list = []  # per readout row: (series name, column, stepped) or None for a title
        trace_affordance.install(self.readout.table, self.readout_explanation, self.calculation_requested.emit,
                                 text="Why this value?", icon_shown=False)
        # And on the plots: the selected plot's series at the time cursor, which a click on a point sets.
        trace_affordance.install(self.plot_view, self.plot_explanation, self.calculation_requested.emit,
                                 text="Why this value?", tip=False, icon_shown=False)
        # The catalog over the readout, beside the grid: the plots keep the
        # width (at 1280 px with the side panel open the pane is ~880 px).
        self.side_splitter = QSplitter(Qt.Orientation.Vertical)
        self.side_splitter.addWidget(self.catalog)
        self.side_splitter.addWidget(self.readout)
        self.side_splitter.setSizes([300, 200])  # [px]
        # Both may shrink: their own minimum heights (176 px together) made
        # the window taller than 720 px (docs/ux-audit.md U-03).
        self.catalog.setMinimumHeight(40)  # [px]
        self.readout.setMinimumHeight(30)  # [px]
        # The grid, or over it the empty state while no plot is shown (UI audit UI-15): the one
        # EmptyState of the GUI, not a line of text drawn in the page. The page stays under it,
        # loaded and drawing, so its size and its "drawn" signal do not change.
        self.plot_area = QWidget()
        plot_layers = QStackedLayout(self.plot_area)
        plot_layers.setStackingMode(QStackedLayout.StackingMode.StackAll)
        plot_layers.addWidget(self.plot_view)
        self.plot_empty = EmptyState(*self._empty_texts(), "Run")
        # Secondary: the top bar's Run is the one accent (UI-03); the window enables it with Run (UI-55).
        self.empty_run_button = self.plot_empty.button
        self.empty_run_button.clicked.connect(self.run_requested)
        self.plot_empty.setObjectName("plotEmptyState")  # opaque, the plots' surface (theme.qss)
        self.plot_empty.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        plot_layers.addWidget(self.plot_empty)
        plot_layers.setCurrentWidget(self.plot_empty)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.addWidget(self.side_splitter)
        self.splitter.addWidget(self.plot_area)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setCollapsible(1, False)
        self.splitter.setSizes([_CATALOG_WIDTH_PX[0], 650])  # [px]
        # The list follows the pane's width (resizeEvent) until the user
        # drags the divider; splitterMoved comes from drags only.
        self._catalog_dragged = False
        self.splitter.splitterMoved.connect(self._on_catalog_dragged)
        # stretch=1: the one widget in this column that should claim all
        # leftover vertical space -- see provenance_label's own comment.
        layout.addWidget(self.splitter, stretch=1)
        self._update_event_buttons()
        self._redraw()  # shows the empty-state message immediately, not just after the first set_result() call

    def resizeEvent(self, event):  # noqa: N802 -- Qt API name
        super().resizeEvent(event)
        total = sum(self.splitter.sizes())  # [px]
        if not self._catalog_dragged and total > 0:
            # At 2560 px a 250 px list cut most plot names short.
            wanted = min(max(int(total * _CATALOG_WIDTH_SHARE), _CATALOG_WIDTH_PX[0]), _CATALOG_WIDTH_PX[1])  # [px]
            self.splitter.setSizes([wanted, total - wanted])

    def hideEvent(self, event):  # noqa: N802 -- Qt API name
        if self in _PENDING_SAVES:
            self._save_layout_now()  # another area shown, or the window closed: no save left behind
        super().hideEvent(event)

    def _on_catalog_dragged(self, _pos: int, _index: int) -> None:
        self._catalog_dragged = True

    # -- the result ---------------------------------------------------------

    def set_result(self, result: ResultSet | None, epoch_utc: str | None = None) -> None:
        self._result = result
        self._epoch_utc = epoch_utc
        self._fill_catalog(result)
        self.export_button.setEnabled(result is not None and bool(result.series) and self._export_worker is None)
        self._refresh_run_exports()
        self._update_provenance_label()
        self._update_warnings_label()
        self._update_event_buttons()
        self._redraw()

    @property
    def figure(self) -> go.Figure | None:
        """The selected plot's go.Figure, or None (empty state)."""
        return self.figures[self._focused] if 0 <= self._focused < len(self.figures) else None

    def set_plot_groups(self, groups=None) -> None:
        """The catalog lists the plots of ``groups`` (of ``PLOT_GROUPS``)
        only, while a workspace's Results page holds this view
        (gui.workspace_kit.share_plots); None, every plot."""
        self.catalog.set_groups(groups)

    def _catalog_entries(self, result: ResultSet) -> list:
        """``(name, label, group)`` of every plot: the label is the plot
        title, or the code name when two plots would have the same title."""
        labels = {name: _series_label(name, series) for name, series in result.series.items()}
        counts: dict = {}
        for label in labels.values():
            counts[label] = counts.get(label, 0) + 1
        entries = [(name, self._chip_label(name) if counts[label] == 1 else name,
                    plot_group(name, result.series[name])) for name, label in labels.items()]
        if _has_access_series(result):
            entries.append((ACCESS_TIMELINE, "Ground Station Access Timeline", "Link"))
        return entries

    def _fill_catalog(self, result: ResultSet | None) -> None:
        """New result: the catalog lists its plots, and the grid opens on the
        layout saved for this scenario, else the first suggested series,
        else the first series."""
        if result is None:
            self._shown, self._focused = [], 0
            self.catalog.set_entries([], [])
            self._set_layout_combo("1x1")
            self._refresh_suggestions()
            return
        entries = self._catalog_entries(result)
        names = [entry[0] for entry in entries]
        layout, shown = self._saved_layout()
        shown = [name for name in shown if name in names]
        if not shown:
            featured = [name for name in self._featured if name in result.series]
            shown = [featured[0]] if featured else names[:1]
            layout = "1x1"
        self._layout = layout if layout in plot_page.LAYOUTS else plot_page.smallest_layout(len(shown))
        if plot_page.capacity(self._layout) < len(shown):
            self._layout = plot_page.smallest_layout(len(shown))
        self._shown = shown[:plot_page.capacity(self._layout)]
        self._focused = 0
        self.catalog.set_entries(entries, self._shown)
        self._set_layout_combo(self._layout)
        if self._shown:
            self.catalog.select(self._shown[0])
        self._refresh_suggestions()

    def set_featured_series(self, names) -> None:
        """The series to offer as one-click suggestions (normally
        ``engine.series_names.featured_series(scenario)`` for the scenario
        being run). Only those present in the result are shown, and a new
        result opens on the first of them (unless a layout was saved)."""
        self._featured = list(names)
        self._refresh_suggestions()

    def set_device_labels(self, labels: dict) -> None:
        """The device names the plots, their legends and the readout show for
        a series' columns, normally
        ``engine.series_names.device_column_labels(scenario)`` for the
        scenario being run: ``{"sat-1.rw_speeds": {"wheel_0": "rw-1"}}``
        (SRelD K-46). The series and the exported files keep their columns."""
        self._device_labels = {name: dict(columns) for name, columns in labels.items()}
        self._figure_cache = {}

    def _column_labels(self, name: str, display, scenario: dict | None = None) -> dict:
        """The labels of ``name``'s columns: the category's
        (``plot_categories``), then the device names of the run shown, or
        of ``scenario`` (a kept run's ``Scenario.to_dict()``) when given."""
        from ..engine.series_names import device_column_labels

        devices = (device_column_labels(scenario) if scenario is not None else self._device_labels).get(name, {})
        return {**(display.columns or {}), **devices}

    def set_layout_key(self, key: str | None) -> None:
        """The scenario whose layout and plots the grid keeps (its name);
        None keeps nothing."""
        if self in _PENDING_SAVES:
            self._save_layout_now()  # the previous scenario's, before the key changes
        self._layout_key = key or None

    def _saved_layout(self) -> tuple:
        _write_pending_saves()  # a change still to be saved, by this view or another
        if not self._layout_key:
            return "1x1", []
        value = _settings().value(f"{_LAYOUT_SETTINGS_PREFIX}/{self._layout_key}")
        try:
            saved = json.loads(value) if isinstance(value, str) else {}
        except ValueError:
            saved = {}
        plots = saved.get("plots") if isinstance(saved, dict) else None
        return (saved.get("layout", "1x1") if isinstance(saved, dict) else "1x1",
                [p for p in plots if isinstance(p, str)] if isinstance(plots, list) else [])

    def _save_layout(self) -> None:
        """Save the layout and plots shortly after the change (the QSettings
        write took ~15 ms of the click, M6a); a pending save is written
        before another scenario's layout is read."""
        global _SAVES_ON_QUIT
        app = QApplication.instance()
        if app is not None and _SAVES_ON_QUIT is not app:
            app.aboutToQuit.connect(_write_pending_saves)
            _SAVES_ON_QUIT = app
        _PENDING_SAVES.add(self)
        self._save_timer.start()

    def _save_layout_now(self) -> None:
        self._save_timer.stop()
        _PENDING_SAVES.discard(self)
        if self._layout_key and self._result is not None:
            settings = _settings()
            settings.setValue(f"{_LAYOUT_SETTINGS_PREFIX}/{self._layout_key}",
                              json.dumps({"layout": self._layout, "plots": self._shown}))
            settings.sync()

    def _refresh_suggestions(self) -> None:
        for chip in self._suggestion_chips:
            self._suggestion_flow.removeWidget(chip)
            chip.deleteLater()
        self._suggestion_chips = []
        result = self._result
        names = [name for name in self._featured if result is not None and name in result.series]
        for name in names:
            chip = QPushButton(self._chip_label(name))
            chip.setObjectName("suggestionChip")
            chip.setCheckable(True)
            chip.setAutoDefault(False)
            chip.setToolTip(name)
            chip.setProperty("series_name", name)
            chip.clicked.connect(lambda _checked=False, n=name: self.show_series(n))
            self._suggestion_flow.addWidget(chip)
            self._suggestion_chips.append(chip)
        self.suggestion_row.setVisible(bool(names))
        self._update_suggestion_states()

    def _chip_label(self, name: str) -> str:
        """The plot title, minus what every chip would repeat: the
        spacecraft when the result has only one, and the station ->
        spacecraft pair when there is only one (the tooltip and the plot
        title still name them)."""
        result = self._result
        label = _series_label(name, result.series[name])
        pairs = {_parse_access_pair(n)[:2] for n in result.series if _parse_access_pair(n) is not None}
        spacecraft = {n.split(".", 1)[0] for n in result.series if _parse_access_pair(n) is None}
        if len(spacecraft) == 1 and label.startswith(f"{next(iter(spacecraft))}: "):
            label = label.split(": ", 1)[1]
        if len(pairs) == 1:
            gs, sc = next(iter(pairs))
            label = label.removesuffix(f": {gs} -> {sc}")
        return label

    def _update_suggestion_states(self) -> None:
        for chip in self._suggestion_chips:
            chip.setChecked(chip.property("series_name") in self._shown)

    # -- what the grid shows ------------------------------------------------

    def shown_plots(self) -> list:
        """The plots in the grid, in order (series names, or ACCESS_TIMELINE)."""
        return list(self._shown)

    def plot_names(self) -> list:
        """Every plot the catalog offers, in catalog order."""
        return self.catalog.names()

    def current_series_name(self) -> str:
        """Code name of the selected plot's series ("" when there is none,
        or the selected plot is the access timeline)."""
        if 0 <= self._focused < len(self._shown) and self._shown[self._focused] != ACCESS_TIMELINE:
            return self._shown[self._focused]
        return ""

    def show_series(self, name: str) -> None:
        """Show ``name`` (a series or ACCESS_TIMELINE): select its cell when
        it is already in the grid, else put it in the selected cell."""
        if self._result is None or name not in self.catalog.names():
            return
        if name in self._shown:
            self.focus_plot(self._shown.index(name))
            return
        if self._shown:
            self._shown[min(self._focused, len(self._shown) - 1)] = name
        else:
            self._shown, self._focused = [name], 0
        self.catalog.set_shown(self._shown)
        self.catalog.select(name)
        self._save_layout()
        self._redraw()

    def focus_plot(self, index: int) -> None:
        """Select grid cell ``index`` (no reload)."""
        if not 0 <= index < len(self._shown):
            return
        self._focused = index
        if self.native_plots is not None:
            self.native_plots.select(index)
        else:
            self.web_view.page().runJavaScript(plot_page.focus_script(index))
        self.catalog.select(self._shown[index])
        self._update_suggestion_states()

    def set_layout(self, name: str) -> None:
        """Show the grid as ``name`` (a key of plot_page.LAYOUTS); plots past
        its last cell leave the grid."""
        if name not in plot_page.LAYOUTS:
            return
        self._layout = name
        self._shown = self._shown[:plot_page.capacity(name)]
        self._focused = min(self._focused, max(len(self._shown) - 1, 0))
        self.catalog.set_shown(self._shown)
        self._set_layout_combo(name)
        self._save_layout()
        self._redraw()

    def _set_layout_combo(self, name: str) -> None:
        self.layout_combo.blockSignals(True)
        self.layout_combo.setCurrentIndex(max(self.layout_combo.findData(name), 0))
        self.layout_combo.blockSignals(False)

    def _on_layout_chosen(self) -> None:
        self.set_layout(self.layout_combo.currentData())

    def _on_catalog_toggled(self, name: str, on: bool) -> None:
        if on and name not in self._shown:
            if len(self._shown) >= plot_page.MAX_PLOTS:
                self.catalog.set_shown(self._shown)  # untick: the grid is full
                from .feedback import show_toast

                show_toast(self.window(), f"The grid shows at most {plot_page.MAX_PLOTS} plots: clear one first",
                           kind="info")
                return
            self._shown.append(name)
            self._focused = len(self._shown) - 1
            if plot_page.capacity(self._layout) < len(self._shown):
                self._layout = plot_page.best_layout(len(self._shown), self.plot_view.width(),
                                                     self.plot_view.height())
                self._set_layout_combo(self._layout)
        elif not on and name in self._shown:
            index = self._shown.index(name)
            self._shown.remove(name)
            if self._focused >= index:
                self._focused = max(self._focused - 1, 0)
            if self._shown and plot_page.capacity(self._layout) > len(self._shown):
                # Fewer plots: the grid fits them again, so the space is used (the owner, 2026-11-12).
                self._layout = plot_page.best_layout(len(self._shown), self.plot_view.width(),
                                                     self.plot_view.height())
                self._set_layout_combo(self._layout)
        self._save_layout()
        self._redraw()

    # -- labels -------------------------------------------------------------

    def _update_warnings_label(self) -> None:
        """The shown run's warnings changed: say so (the Problems panel lists them)."""
        warnings = list(self._result.warnings) if self._result is not None else []
        if warnings != self._run_warnings:
            self._run_warnings = warnings
            self.run_warnings_changed.emit()

    def has_run_warning(self, text: str) -> bool:
        """``text`` is one of the shown run's warnings."""
        return any(str(w) == text for w in self._run_warnings)

    def run_warning_rows(self) -> list[tuple[str, str, str, str, str]]:
        """The shown run's warnings as Problems rows: (severity, text, shown
        text, tooltip, object), the tooltip the warning's rule
        (``warning_tip``), the object the run ("Run 2")."""
        run = self._current_run.name if self._current_run is not None else "Shown run"
        return [("warning", w, str(w), warning_tip(w), run) for w in self._run_warnings]

    def _update_provenance_label(self) -> None:
        provenance = self._result.provenance if self._result is not None else None
        if provenance is None:
            self.provenance_label.setText("")
            self.provenance_label.setToolTip("")
            return
        run = f"{self._current_run.name} · " if self._current_run is not None else ""  # U-22
        # Values used in place of computed ones (Phase 5b): named only when there are some.
        records = getattr(provenance, "value_marks", None) or []
        changed = value_mark_lines(records)
        overridden, edited = (sum(r.get("status") == status for r in records) for status in ("overridden", "edited"))
        marked = "".join(f" · {count} value{'s' if count != 1 else ''} {status}"
                         for status, count in (("overridden", overridden), ("edited", edited)) if count)
        self.provenance_label.setText(
            f"{run}SpaceMissionStudio {provenance.spacemissionstudio_version} · "
            f"Basilisk {provenance.basilisk_version} · {provenance.integrator.upper()}, "
            f"{provenance.dynamics_task_rate_s:g} s step · {_short_utc(provenance.run_started_utc)}{marked}"
        )
        tooltip = provenance.rng_seed_note
        if changed:
            tooltip += "\n\nValues used in place of the ones computed:\n" + "\n".join(changed)
        self.provenance_label.setToolTip(tooltip)

    def set_live_result(self, result: ResultSet, epoch_utc: str | None = None, final: bool = False) -> None:
        """Updates the plots with one chunk's worth of a still-running
        simulation (see ``gui.run_worker.RunWorker``'s ``progress`` signal /
        :meth:`engine.service.SimulationService.run_live`). Unlike
        :meth:`set_result`, this never rebuilds the catalog once it already
        holds this result's series names -- the set of series a live run
        reports is fixed from its very first callback (which series exist
        is decided by the scenario, not by how much data has been
        recorded), so rebuilding it every chunk would keep resetting
        whatever the user is looking at, fighting them while they watch it
        run.

        The actual ``QWebEngineView`` redraw is throttled to at most once
        per :data:`_LIVE_REDRAW_MIN_INTERVAL_MS` -- see that constant's
        own comment for the real bug this fixes (a fast-running scenario
        firing chunks faster than a full page reload can settle, which
        left the plot visibly stuck). :attr:`figures` are still rebuilt
        from ``result`` on every single call, throttled or not.

        ``final``: no chunk comes after this one (the run ended), so it is
        always drawn. Without it the plots stayed at the last chunk drawn,
        short of the run's end by up to that interval (decision LIVE-1).
        """
        is_first_update = self._result is None or set(self._result.series) != set(result.series)
        self._result = result
        self._epoch_utc = epoch_utc  # same every chunk of one run, but cheap enough not to bother guarding
        # Warnings can become non-empty partway through a long live run,
        # so they are updated on every call (a QLabel update is cheap).
        self._update_warnings_label()
        if is_first_update:
            self._fill_catalog(result)
            self.export_button.setEnabled(bool(result.series) and self._export_worker is None)
            self._update_provenance_label()
            self._update_event_buttons()
            self._redraw()
            self._live_redraw_elapsed.start()
            return
        # Throttled -- see _LIVE_REDRAW_MIN_INTERVAL_MS's own comment.
        # Skipping a chunk's WEBVIEW push only delays the display by at
        # most this interval; self.figures are kept fresh every chunk, a
        # user's own change (plot, layout, axis) redraws at once, and the
        # run's end (final) is never skipped: no later chunk would draw it.
        push = final or self._live_redraw_elapsed.elapsed() >= _LIVE_REDRAW_MIN_INTERVAL_MS
        self._allow_stale_events = not push
        try:
            self._update_figure()
        finally:
            self._allow_stale_events = False
        if push:
            self._push_figure_to_webview()
            self._live_redraw_elapsed.restart()

    # -- the time axis ------------------------------------------------------

    def _orbit_reference(self):
        """``(spacecraft, (time_s, numbers))`` the orbit-number axis uses, or
        ``(None, None)`` when no spacecraft recorded its position and
        velocity. The first shown series' spacecraft is preferred."""
        preferred = next((name.split(".", 1)[0] for name in self._shown if name != ACCESS_TIMELINE), None)
        result = self._result
        cached_result, cached_spacecraft, cached = self._orbit_cache
        spacecraft = orbit_number.reference_spacecraft(result, preferred)
        if cached_result is result and cached_spacecraft == spacecraft:
            return spacecraft, cached
        reference = orbit_number.for_result(result, spacecraft)
        self._orbit_cache = (result, spacecraft, reference)
        return spacecraft, reference

    def use_time_axis(self, axis: str) -> None:
        """Choose the time axis ``axis`` ("elapsed", "epoch" or "orbit":
        Settings › Plots › Time axis) for the plots."""
        self.x_axis_combo.setCurrentIndex(self.x_axis_combo.findData(axis))

    def _x_mode(self) -> str:
        """The axis actually drawn: "epoch", "orbit" or "elapsed" (the first
        two fall back to elapsed time when they can't be shown)."""
        chosen = self.x_axis_combo.currentData()
        if chosen == "epoch" and self._epoch_utc:
            try:
                time_system.elapsed_to_utc(self._epoch_utc, [0.0])
                return "epoch"
            except ValueError:
                return "elapsed"
        if chosen == "orbit" and self._orbit_reference()[1] is not None:
            return "orbit"
        return "elapsed"

    def _x_axis_values(self, time_s, result: ResultSet | None = None, epoch_utc: str | None = None):
        """Returns ``(x_values, axis_label)`` for ``time_s`` [s] of ``result``
        (default: the shown one). "Epoch (UTC)" needs a real epoch and
        "Orbit number" a spacecraft's position and velocity; without them
        the axis falls back to elapsed time rather than raising, matching
        this widget's "never crash the GUI over display preferences"
        behaviour."""
        mode = self._x_mode()
        epoch_utc = epoch_utc if epoch_utc is not None else self._epoch_utc
        time_s = np.asarray(time_s, dtype=float)
        if mode == "epoch" and epoch_utc:
            try:
                # time_s is TDB seconds since the epoch (engine.time_system).
                return list(time_system.elapsed_to_utc(epoch_utc, time_s)), "Epoch (UTC)"
            except ValueError:
                pass
        if mode == "orbit":
            spacecraft, reference = self._orbit_reference()
            if result is not None and result is not self._result:
                reference = orbit_number.for_result(result, spacecraft)
            if reference is not None:
                ref_t, ref_n = reference
                note = orbit_number.reference_note(self._result, spacecraft)
                suffix = ", from the X axis" if "X axis" in note else ""  # an equatorial orbit has no node
                return np.interp(time_s, ref_t, ref_n), f"Orbit number ({spacecraft}{suffix})"
        if units.plot_units() == "recorded":
            return time_s, ELAPSED_AXIS_TITLE_RECORDED
        return time_s / 3600.0, ELAPSED_AXIS_TITLE

    def _subtitle(self) -> str:
        """ "t0 = 2030-01-01 08:30:00 UTC" under a title, for an elapsed-time
        or orbit-number axis (U-30); the epoch axis shows UTC itself."""
        if self._x_mode() == "epoch" or not self._epoch_utc:
            return ""
        return f"t0 = {_utc_text(self._epoch_utc)}"

    # -- figures ------------------------------------------------------------

    def _compact(self) -> bool:
        """Several plots share the pane: smaller titles and margins."""
        return len(self._shown) > 1

    def _title(self, text: str) -> dict:
        subtitle = self._subtitle()
        return pt.title(TOKENS, text, subtitle, "body" if self._compact() else "section")

    def _margin(self, left: int = 70) -> dict:
        if self._compact():
            return dict(l=min(left, 62), r=16, t=52 if self._subtitle() else 36, b=40)
        return dict(l=left, r=30, t=78 if self._subtitle() else 60, b=50)

    def _build_figure(self, name: str, series: TimeSeries) -> go.Figure:
        display = _shown(name, series)
        display_data = series.data * display.factor
        x_values, x_label = self._x_axis_values(series.time_s)
        is_datetime_axis = self._x_mode() == "epoch" and x_label == "Epoch (UTC)"
        self._x_is_epoch = is_datetime_axis

        traces = []
        column_labels = self._column_labels(name, display)
        x_array = np.asarray(x_values, dtype=object if isinstance(x_values, list) else None)
        # A Monte Carlo batch's per-run series (columns run_0, run_1, ...):
        # the runs are interchangeable, so one thin, translucent colour and
        # one legend entry rather than a colour (and legend row) each.
        ensemble = len(series.columns) > 1 and all(str(c).startswith("run_") for c in series.columns)
        # Compared with another run, each trace says which run it is (U-22).
        own_run = (f" (Run {self._current_run.number})"
                   if self._current_run is not None and self.comparison_run() is not None else "")
        angle_unwrapped = False
        if display.wrap_period:
            drawn_columns, angle_unwrapped = _angle_columns(display_data, display.wrap_period,
                                                            unwrap=None if display.unwraps else False)
        for place, i in enumerate(_column_order(series, display)):
            column, hover = series.columns[i], None
            if display.wrap_period:
                x_shown, y_shown, hover = _angle_trace_points(x_array, display_data[:, i], drawn_columns[i],
                                                              display.wrap_period)
            else:
                keep = _display_indices(display_data[:, i])  # see _MAX_PLOT_POINTS_PER_LINE
                x_shown, y_shown = x_array[keep], display_data[keep, i]
            traces.append(go.Scatter(
                x=list(x_shown) if x_array.dtype == object else x_shown, y=y_shown, mode="lines",
                # an unwrapped angle's hover gives the value in [0, 360), as the readout (HF-09)
                **(dict(customdata=hover, hovertemplate="%{customdata:.4g}")
                   if hover is not None and not ensemble else {}),
                name=(f"Each run ({len(series.columns)})" if ensemble
                      else f"{column_labels.get(column, column)}{own_run}"),
                line=(dict(color=_SERIES_COLORS[0], width=1) if ensemble
                      else dict(color=_SERIES_COLORS[place % len(_SERIES_COLORS)], width=2)),
                **(dict(opacity=0.45, legendgroup="runs", showlegend=place == 0,
                        hovertemplate=f"Run {str(column)[4:]}: %{{y:.4g}}<extra></extra>") if ensemble else {}),
            ))
        # A plot in another frame: the compared run's copy is computed from its recorded series too.
        traces += self._comparison_traces(plot_frames.recorded_name(name), display, angle_unwrapped, shown_name=name)

        axis_common = pt.axis(TOKENS)
        y_title = units.axis_title(display.y_label, display.unit)  # "Inclination [°]" (UI audit B10)
        if display.wrap_period and y_title:  # "RAAN [°] (0 to 360)" (HF-09)
            y_title = f"{y_title} {_range_note(display.wrap_period, angle_unwrapped)}"
        y_axis = dict(axis_common, title_text=y_title)
        steady = _least_y_span(traces)
        if steady is not None:
            y_axis["autorangeoptions"] = dict(include=steady)
        x_axis = dict(axis_common, title_text=x_label)
        if not is_datetime_axis:
            # Never an offset/scientific tick notation (the complaint that
            # started this widget), and comma grouping for large numbers;
            # meaningless on a date axis, which Plotly formats itself.
            y_axis["exponentformat"] = "none"
            y_axis["separatethousands"] = True
            x_axis["exponentformat"] = "none"
            x_axis["separatethousands"] = True

        # One validated construction, traces and layout together (M6a): each
        # update_layout() parsed every key path again, ~60 ms a figure.
        return go.Figure(data=traces, layout=dict(
            title=self._title(_series_label(name, series)),
            xaxis=x_axis,
            yaxis=y_axis,
            **_template_layout(),
            # one hover row per run would list them all; show the run under the pointer
            hovermode="closest" if ensemble else "x unified",
            # a single series names itself in the title -- no legend box needed, unless compared
            showlegend=len(series.columns) > 1 or self.comparison_run() is not None,
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1,
                        font=dict(color=TOKENS["text.secondary"])),
            margin=self._margin(),
            shapes=self._event_shapes(name),
        ))

    def _events(self) -> list:
        """The result's events (engine.events), cached. A live run sends a
        new result every chunk: for a chunk that is not drawn (throttled)
        the events are read again at most every _EVENTS_REFRESH_S while the
        series stay the same (each read goes through the whole run so far);
        anything drawn has them fresh."""
        cached_result, cached, keys, when = self._events_cache
        result = self._result
        if cached_result is result:
            return cached
        now = time.monotonic()
        if (self._allow_stale_events and result is not None and keys == frozenset(result.series)
                and now - when < _EVENTS_REFRESH_S):
            return cached
        cached = event_model.extract_events(result)
        self._events_cache = (result, cached, frozenset(result.series) if result is not None else None, now)
        return cached

    def _event_x(self, times_s: list) -> list:
        """Event times [s] on the shown x axis."""
        x_values, _label = self._x_axis_values(np.asarray(times_s, dtype=float))
        return list(x_values) if isinstance(x_values, list) else [float(x) for x in x_values]

    def _event_shapes(self, name: str) -> list:
        """The run's events behind ``name``'s lines (U-27): a band from start
        to end of each; a mode change a dashed line at its start. Only the
        plot's own spacecraft's events. Bands and lines take the neutral
        ``chart.band``, so none shares a hue with a line (SRelD K-46); the
        buttons above the plots name and switch each kind."""
        parsed = _parse_access_pair(name)
        spacecraft = parsed[1] if parsed is not None else name.split(".", 1)[0]
        events = [e for e in self._events() if e.spacecraft == spacecraft and e.kind not in self._hidden_kinds]
        shapes = []
        for kind in event_model.KINDS:
            of_kind = [e for e in events if e.kind == kind]
            if not of_kind:
                continue
            if len(of_kind) > _MAX_BANDS_PER_KIND:
                self._band_notes.append(f"{_EVENT_LABELS[kind]} of {spacecraft}: {len(of_kind):,}, too many to draw "
                                        f"(see the Timeline)")
                continue
            colour = TOKENS["chart.band"]
            starts = self._event_x([e.start_s for e in of_kind])
            ends = self._event_x([e.end_s for e in of_kind])
            for start, end in zip(starts, ends):
                if kind == event_model.MODE:
                    shapes.append(dict(type="line", xref="x", yref="paper", x0=start, x1=start, y0=0, y1=1,
                                       layer="below", name=f"event-{kind}",
                                       line=dict(color=colour, width=1, dash="dash")))
                else:
                    shapes.append(dict(type="rect", xref="x", yref="paper", x0=start, x1=end, y0=0, y1=1,
                                       layer="below", name=f"event-{kind}", fillcolor=colour,
                                       opacity=_BAND_OPACITY, line=dict(width=0)))
        return shapes

    def _update_event_buttons(self) -> None:
        """Offer the kinds this run has."""
        present = {e.kind for e in self._events()}
        for kind, button in self._event_buttons.items():
            button.setVisible(kind in present)
        self.events_label.setVisible(bool(present))

    def _on_event_kind_toggled(self, kind: str, on: bool) -> None:
        (self._hidden_kinds.discard if on else self._hidden_kinds.add)(kind)
        self._redraw()

    def _build_plot(self, name: str) -> go.Figure | None:
        wait_for_pandas()  # plotly reads pandas; a batch's worker may be importing it (SRelD K-44)
        if name == ACCESS_TIMELINE:
            return self._build_access_timeline_figure()
        shown_name, series = self._in_frame(self._result, name, self._epoch_utc)
        return self._build_figure(shown_name, series) if series is not None else None

    def plot_frame(self) -> str:
        """The frame chosen for the plots: "recorded", "ecef" or "rtn"."""
        return self.frame_combo.currentData() or "recorded"

    def _in_frame(self, result: ResultSet | None, name: str, epoch_utc: str | None):
        """``(name shown, series)``: series ``name`` of ``result`` in the
        chosen plot frame (``engine.plot_frames.in_plot_frame``), or as recorded
        when that frame does not apply to it; ``(name, None)`` without it."""
        series = result.series.get(name) if result is not None else None
        frame = self.plot_frame()
        if series is None or frame == "recorded" or plot_frames.plot_frame_name(name, frame) is None:
            return name, series
        key = (name, frame, epoch_utc, id(result))
        cached = self._frame_cache.get(key)
        if cached is None or cached[0] is not result:
            provenance = result.provenance
            central = provenance.central_body if provenance is not None and provenance.central_body else "earth"
            try:
                framed = plot_frames.in_plot_frame(result.series, name, frame, epoch_utc=epoch_utc, central_body=central)
            except ValueError:  # an epoch the time scales cannot read: shown as recorded
                framed = None
            if len(self._frame_cache) >= _FRAME_CACHE_SIZE:
                self._frame_cache.clear()
            cached = self._frame_cache[key] = (result, framed)
        framed = cached[1]
        return (name, series) if framed is None else (framed.name, framed)

    def _figure_key(self) -> tuple:
        """What a figure shows besides its series: a figure built with
        another key is built again (M6a)."""
        mode = self._x_mode()
        other = self.comparison_run()
        return (mode, self._epoch_utc, self._compact(), self._orbit_reference()[0] if mode == "orbit" else None,
                frozenset(self._hidden_kinds), None if other is None else other.number,
                None if self._current_run is None else self._current_run.number, self._theme_generation,
                units.plot_units(), self.plot_frame())

    def _cached_plot(self, name: str) -> go.Figure | None:
        """``name``'s figure: the one built before when nothing it shows has
        changed, else a new one (M6a: showing another plot builds only that
        plot)."""
        if self._cache_result is not self._result:
            self._figure_cache, self._cache_result = {}, self._result
        key = self._figure_key()
        cached = self._figure_cache.get(name)
        if cached is not None and cached[0] == key:
            self._band_notes.extend(cached[2])
            return cached[1]
        notes = len(self._band_notes)
        fig = self._build_plot(name)
        self._figure_cache[name] = (key, fig, list(self._band_notes[notes:]))
        return fig

    def _update_figure(self) -> None:
        """Rebuilds :attr:`figures` from the current result and the shown
        plots -- cheap (no page reload), so it is kept fresh even on a chunk
        :meth:`set_live_result` otherwise throttles: other code (the save
        buttons, tests) reads :attr:`figure`/:attr:`figures` directly and
        must never see stale data just because the page push was skipped."""
        self.figures = []
        self._band_notes = []
        self._x_is_epoch = False
        if self._result is None:
            self.events_note.set_notes([])  # the last run's notes go with its plots (audit 2026-12 UX-16)
            self.events_note.setVisible(False)
            self._draw_check_timer.stop()
            self.draw_note.set_notes([])
            self.draw_note.setVisible(False)
            self._show_plot_empty()
            return
        built = [(name, self._cached_plot(name)) for name in self._shown]
        self._shown = [name for name, fig in built if fig is not None]
        self.figures = [fig for _name, fig in built if fig is not None]
        self._x_is_epoch = self._x_mode() == "epoch" and any(name != ACCESS_TIMELINE for name in self._shown)
        self._focused = min(self._focused, max(len(self.figures) - 1, 0))
        # One line per note: two plots of one spacecraft each left out its eclipses (audit 2026-12 UX-16).
        self._band_notes = list(dict.fromkeys(self._band_notes))
        self.events_note.set_notes(self._band_notes)
        self.events_note.setVisible(bool(self._band_notes))
        self._show_plot_empty()

    def _build_access_timeline_figure(self) -> go.Figure | None:
        """One Gantt-style chart of every
        ``{station}.access_to_{spacecraft}.has_access`` series in the result
        (roadmap item M5).

        Uses ELAPSED TIME ONLY, whatever the axis choice -- a horizontal
        bar on Plotly's date axis needs ``timedelta`` values, and the view's
        point is "every pass at a glance", which elapsed time serves. So in
        the grid its x axis is not linked to the others.
        """
        pairs: list = []
        for name, series in self._result.series.items():
            parsed = _parse_access_pair(name)
            if parsed is None or parsed[2] != "has_access":
                continue
            gs, sc, _field = parsed
            pairs.append((f"{gs} -> {sc}", series))
        pairs.sort(key=lambda item: item[0])

        fig = go.Figure()
        t_end_hr = max((float(series.time_s[-1]) for _label, series in pairs if len(series.time_s)),
                       default=0.0) / 3600.0
        if not pairs:
            fig.update_layout(
                annotations=[dict(
                    text="No ground-station access series in this result (no ground stations configured?)",
                    showarrow=False, font=dict(color=TOKENS["text.secondary"], size=SIZE["body"]),
                    xref="paper", yref="paper", x=0.5, y=0.5,
                )],
                **_template_layout(),
                xaxis=dict(visible=False), yaxis=dict(visible=False),
            )
            return fig

        for row_index, (pair_label, series) in enumerate(pairs):
            t_hours = series.time_s / 3600.0
            has_access = series.data[:, series.columns.index("has_access")] != 0
            color = _SERIES_COLORS[row_index % len(_SERIES_COLORS)]
            # Each contiguous True run in has_access is one thick line
            # segment; all of a pair's segments share ONE trace, separated
            # by None gaps. One trace per pass made thousands of traces on
            # a long run (2,865 for six pairs over a month), which Plotly
            # is slow to draw.
            padded = np.concatenate([[False], has_access, [False]])
            changes = np.flatnonzero(np.diff(padded.astype(int)))
            starts, ends = changes[0::2], changes[1::2] - 1
            if len(starts):
                xs: list = []
                ys: list = []
                for start, end in zip(starts, ends):
                    xs += [t_hours[start], t_hours[end], None]
                    ys += [pair_label, pair_label, None]
                # A tick at each end keeps a short pass visible on a long
                # run, where its segment is narrower than a pixel.
                fig.add_trace(go.Scatter(
                    x=xs, y=ys, mode="lines+markers", line=dict(color=color, width=16), connectgaps=False,
                    marker=dict(symbol="line-ns", size=16, line=dict(color=color, width=1)),
                    name=pair_label, hovertemplate=f"{pair_label}<br>%{{x:.3f}} hr<extra></extra>",
                ))
            else:
                # No access window at all for this pair: still a row (an
                # invisible trace), so it does not vanish from the chart.
                fig.add_trace(go.Scatter(
                    x=[t_hours[0]], y=[pair_label], mode="markers",
                    marker=dict(size=0, color=color), name=pair_label, legendgroup=pair_label,
                    hoverinfo="skip",
                ))

        axis_common = pt.axis(TOKENS)
        subtitle = f"t0 = {_utc_text(self._epoch_utc)}" if self._epoch_utc else ""
        title = "Ground Station Access Timeline"
        fig.update_layout(
            title=pt.title(TOKENS, title, subtitle),
            # Fixed to the run: the end-of-pass ticks would otherwise pad
            # the axis to before t = 0.
            xaxis=dict(axis_common, title_text=ELAPSED_AXIS_TITLE, exponentformat="none",
                       separatethousands=True, range=[0.0, t_end_hr]),
            yaxis=dict(axis_common, title_text=None, categoryorder="category descending"),
            **_template_layout(),
            showlegend=False,  # the y-axis category labels already name every pair -- a legend would be redundant
            margin=dict(l=160, r=30, t=78 if subtitle else 60, b=50),
        )
        return fig

    def _empty_text(self) -> str:
        return "Run a simulation to see results here" if self._result is None else \
            "Tick a plot in the catalog to show it here"

    def _empty_texts(self) -> tuple[str, str]:
        """The empty state's title and text: no run yet, or no plot ticked."""
        if getattr(self, "_result", None) is None:
            return "No results yet", "Run the scenario to see its plots here."
        return "No plot shown", "Tick a plot in the list to show it here."

    def _show_plot_empty(self) -> None:
        """The empty state over the grid while no plot is shown."""
        if not hasattr(self, "plot_empty"):
            return  # still building
        empty = not self.figures
        if empty:
            self.plot_empty.set_text(*self._empty_texts(), "Run" if getattr(self, "_result", None) is None else None)
            self.plot_empty.raise_()
        self.plot_empty.setVisible(empty)

    def _make_plot_view(self) -> None:
        """The widget the plots are drawn in: the C++ grid where the
        installation has it (``gui.native_plots``, decision CPP-8), else a
        web page with Plotly."""
        self.native_plots, self.web_view = None, None
        if native_plots.library():
            grid = self.native_plots = native_plots.NativePlots(self, lineage=True)
            self.plot_view = grid.widget
            grid.hovered.connect(lambda i, x: self._on_plot_message("hover", i, self._native_x(i, x)))
            grid.clicked.connect(lambda i, x: self._on_plot_message("click", i, self._native_x(i, x)))
            grid.selected.connect(lambda i: self._on_plot_message("focus", i, None))
            grid.lineage_asked.connect(lambda i: self._on_plot_message("lineage", i, None))
            return
        webengine_setup.guard_profile()  # the app's own pages only (network.md)
        self.web_view = self.plot_view = QWebEngineView()
        self.web_view.titleChanged.connect(self._on_page_title)
        self.web_view.loadFinished.connect(self._on_shell_loaded)
        # The page is written here and loaded from file: setHtml() cannot
        # reach the bundled plotly.js (a file:// URL) from a data URL.
        self._page_dir = temp_folders.temporary_directory(temp_folders.PLOT_PAGE)
        self._load_shell()

    def _native_x(self, index: int, x: float) -> str | None:
        """An x of the native plots as the web page reports it (:meth:`plot_x_to_elapsed_s`)."""
        if math.isnan(x):
            return None
        return native_plots.date_text(x) if self._x_is_epoch and not self._plot_is_hours(index) else repr(x)

    def _show_native(self) -> None:
        """Send :attr:`figures` to the C++ grid. It draws them at once; the
        signal that they are drawn comes later, as the page's does."""
        self.native_plots.show(self.figures, self._layout, self._focused,
                               [name != ACCESS_TIMELINE for name in self._shown])
        self._render_generation += 1
        generation = self._render_generation
        QTimer.singleShot(0, self, lambda: self._on_plot_message("drawn", generation, "ok"))

    def _load_shell(self) -> None:
        """Load the persistent page (M6a): plotly.js once; every change is
        then sent to it (:meth:`_push_figure_to_webview`). Loaded again only
        for a theme switch (its fonts and surface)."""
        self._page_ready = False
        self._page_cells, self._page_json = [], {}
        page = Path(self._page_dir.name) / "plots.html"
        if not page.parent.is_dir():
            return  # shutting down: Python removed the temporary directory first
        page.write_text(plot_page.shell_page(QUrl.fromLocalFile(str(_plotlyjs_path())).toString(), _page_style()),
                        encoding="utf-8")
        self.web_view.load(QUrl.fromLocalFile(str(page)))

    def _on_shell_loaded(self, _ok: bool) -> None:
        self._page_ready = True
        self._push_figure_to_webview()

    def _figure_json(self, fig: go.Figure) -> str:
        known = self._page_json.get(id(fig))
        if known is not None and known[0] is fig:
            return known[1]
        wait_for_pandas()  # as in _build_plot
        return fig.to_json()

    def _push_figure_to_webview(self) -> None:
        """Sends :attr:`figures` (already current -- see
        :meth:`_update_figure`) to the persistent page: only the figures a
        cell does not show already (M6a; it used to load a new page with
        plotly.js each time). The page answers when they are drawn
        (:attr:`plot_drawn`). See :meth:`set_live_result`'s throttling
        comment for why this is split from building the figures.
        """
        self._show_plot_empty()
        if self.native_plots is not None:
            self._show_native()
        elif self._page_ready:
            self._render_generation += 1
            if not self.figures:
                script = plot_page.render_script([], self._layout, 0, [], self._render_generation,
                                                 empty=self._empty_text())
                self._page_cells, self._page_json = [], {}
            else:
                sent = [None if i < len(self._page_cells) and self._page_cells[i] is fig else self._figure_json(fig)
                        for i, fig in enumerate(self.figures)]
                self._page_json = {id(fig): (fig, self._figure_json(fig) if text is None else text)
                                   for fig, text in zip(self.figures, sent)}
                self._page_cells = list(self.figures)
                script = plot_page.render_script(sent, self._layout, self._focused,
                                                 [name != ACCESS_TIMELINE for name in self._shown],
                                                 self._render_generation)
            self.web_view.page().runJavaScript(script)
        # Never force-enable while a save-as-PNG poll is in flight (a live
        # run redraws repeatedly while the user's earlier click is still
        # being polled) -- see _on_save_plot_png's re-entrancy guard.
        # _poll_plot_png's completion paths re-enable them.
        if self._png_poll_state is None:
            for button in (self.save_png_button, self.save_svg_button, self.export_all_button):
                button.setEnabled(bool(self.figures))
            self.export_all_button.setEnabled(bool(self.figures) and self._export_worker is None)

    def _on_page_loaded(self) -> None:
        self.apply_cursor_line()
        self._update_readout()

    # -- comparison ---------------------------------------------------------

    def set_runs(self, runs: list, current=None) -> None:
        """The session's runs (``gui.run_history.RunRecord``) and the one shown;
        the others are offered under "Compare with"."""
        chosen = self.compare_combo.currentData()
        named = self._current_run is not None and current is not None and self._current_run.name == current.name
        self._runs, self._current_run = list(runs), current
        self._refresh_run_exports()
        if self._run_warnings and not named:
            self.run_warnings_changed.emit()  # their rows name the run shown
        others = [r for r in self._runs if current is None or r.number != current.number]
        self.compare_combo.blockSignals(True)
        self.compare_combo.clear()
        self.compare_combo.addItem("(no comparison)", None)
        for record in reversed(others):
            self.compare_combo.addItem(record.label, record.number)
            tip = record.label + (f"\nFrom {record.file_text}" if hasattr(record, "file_text") else "")  # HF-06
            self.compare_combo.setItemData(self.compare_combo.count() - 1, tip, Qt.ItemDataRole.ToolTipRole)
        index = self.compare_combo.findData(chosen) if chosen is not None else 0
        self.compare_combo.setCurrentIndex(max(index, 0))
        self.compare_combo.blockSignals(False)
        comparable = bool(others) and current is not None
        self.compare_group.setVisible(comparable)
        for widget in (self.compare_label, self.compare_combo, self.diff_button):
            widget.setVisible(comparable)
        self._update_provenance_label()
        if chosen is not None or self.compare_combo.currentData() is not None:
            self._redraw()  # the comparison drawn changed; with none before or after, the plots are as they were (M5a)

    def comparison_run(self):
        number = self.compare_combo.currentData()
        return next((r for r in self._runs if r.number == number), None) if number is not None else None

    def input_differences(self) -> list:
        """``(input, shown run's value, compared run's value)`` rows."""
        from ..engine import scenario_diff

        other = self.comparison_run()
        if other is None or self._current_run is None:
            return []
        return scenario_diff.diff(self._current_run.scenario, other.scenario)

    def show_input_differences(self) -> None:
        from PySide6.QtWidgets import QDialog, QDialogButtonBox, QTableWidget, QTableWidgetItem

        from ..engine.scenario_diff import short

        other = self.comparison_run()
        rows = self.input_differences()
        dialog = make_window(QDialog(self))  # a window of its own, beside the plots it explains
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.setWindowTitle("Input differences")
        dialog.resize(760, 420)  # [px]
        table = QTableWidget(len(rows), 3, dialog)
        table.setTabKeyNavigation(False)  # read-only: Tab leaves the table; the arrows move in it (M9)
        table.setHorizontalHeaderLabels(["Input", f"Run {self._current_run.number} (shown)",
                                         f"Run {other.number}" if other else "-"])
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        set_table_look(table)  # the DataTable look (UI audit B9)
        for row, (path, mine, theirs) in enumerate(rows):
            for column, text in enumerate((path, short(mine), short(theirs))):
                item = QTableWidgetItem(text)
                item.setToolTip(str((path, mine, theirs)[column]))
                table.setItem(row, column, item)
        table.resizeColumnsToContents()
        table.horizontalHeader().setStretchLastSection(True)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, parent=dialog)
        buttons.rejected.connect(dialog.reject)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel(f"{len(rows)} input(s) differ." if rows else "The inputs are the same."))
        layout.addWidget(table)
        layout.addWidget(buttons)
        self.input_differences_window = dialog
        show_window(dialog)

    def _comparison_traces(self, name: str, display, angle_unwrapped: bool = False,
                           shown_name: str | None = None) -> list:
        """The compared run's copy of ``name``, dashed, in the same colours.
        A wrapping angle is unwrapped where it can be when the shown run's
        is (``angle_unwrapped``), so both lines read on one axis. A plot in
        another frame (``shown_name``) shows the compared run's copy in that
        frame too, or none when it cannot be computed for it."""
        other = self.comparison_run()
        if other is None:
            return []
        other_name, series = self._in_frame(other.result, name, other.epoch_utc or None)
        if series is None or series.data.shape[0] == 0 or other_name != (shown_name or name):
            return []
        if self._x_mode() == "epoch" and not other.epoch_utc:
            return []
        x_values, _label = self._x_axis_values(series.time_s, other.result, other.epoch_utc or None)
        x_values = np.asarray(x_values, dtype=object if isinstance(x_values, list) else None)
        data = series.data * display.factor
        labels = self._column_labels(name, display, other.scenario)
        traces = []
        if display.wrap_period:  # drawn as the shown run: unwrapped, or broken at the 0/360 wraps
            drawn_columns, _any = _angle_columns(data, display.wrap_period, unwrap=angle_unwrapped)
        for place, i in enumerate(_column_order(series, display)):
            column, hover = series.columns[i], None
            if display.wrap_period:
                x_shown, y_shown, hover = _angle_trace_points(x_values, data[:, i], drawn_columns[i],
                                                              display.wrap_period)
            else:
                keep = _display_indices(data[:, i])
                x_shown, y_shown = x_values[keep], data[keep, i]
            traces.append(go.Scatter(
                x=list(x_shown) if x_values.dtype == object else x_shown, y=y_shown, mode="lines",
                **(dict(customdata=hover, hovertemplate="%{customdata:.4g}") if hover is not None else {}),
                name=f"{labels.get(column, column)} (Run {other.number})", opacity=0.75,
                line=dict(color=_SERIES_COLORS[place % len(_SERIES_COLORS)], width=2, dash="dash"),
            ))
        return traces

    # -- the shared time cursor and the readout -----------------------------

    def set_time_cursor(self, cursor) -> None:
        """Follow ``cursor`` (a :class:`gui.time_cursor.TimeCursor`) and set it on a plot click."""
        self._time_cursor = cursor
        cursor.changed.connect(lambda _t: self._on_cursor_moved())
        self.apply_cursor_line()

    # The time cursor from the keyboard (docs/ux-standard.md, keyboard-only
    # use): a step is one sample of the selected plot's series.
    _CURSOR_KEYS = (
        ("Next sample", "Alt+Right", "step_cursor", 1),
        ("Previous sample", "Alt+Left", "step_cursor", -1),
        ("Ten samples on", "Alt+Shift+Right", "step_cursor", 10),
        ("Ten samples back", "Alt+Shift+Left", "step_cursor", -10),
        ("Next event", "Alt+PgDown", "cursor_to_event", 1),
        ("Previous event", "Alt+PgUp", "cursor_to_event", -1),
        ("Start of the run", "Alt+Home", "cursor_to_end", -1),
        ("End of the run", "Alt+End", "cursor_to_end", 1),
    )  # Clear time cursor (Alt+Backspace, MainWindow) clears it

    def _build_cursor_actions(self) -> list:
        """The time cursor's keyboard commands: shortcuts while Results has
        the focus (MainWindow registers them as the Time Cursor commands)."""
        actions = []
        for text, keys, method, amount in self._CURSOR_KEYS:
            action = QAction(text, self)
            action.setShortcut(QKeySequence(keys))
            action.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            action.setData((method, amount))
            action.triggered.connect(self._on_cursor_action)
            self.addAction(action)
            actions.append(action)
        return actions

    def _on_cursor_action(self) -> None:
        method, amount = self.sender().data()
        getattr(self, method)(amount)

    def _cursor_times(self) -> np.ndarray:
        """The sample times [s] the cursor steps through: the selected
        plot's series (the first shown series for the access timeline)."""
        result = self._result
        if result is None:
            return np.zeros(0)
        focused = self._shown[self._focused] if 0 <= self._focused < len(self._shown) else None
        candidates = [focused, *self._shown, *result.series]
        name = next((n for n in candidates if n in result.series), None)
        return np.asarray(result.series[name].time_s, dtype=float) if name is not None else np.zeros(0)

    def step_cursor(self, steps: int) -> None:
        """Move the cursor ``steps`` samples (back when negative); with no
        cursor, put it on the first sample (or the last, going back)."""
        times = self._cursor_times()
        if self._time_cursor is None or not len(times):
            return
        now = self._time_cursor.time_s
        if now is None:
            index = 0 if steps > 0 else len(times) - 1
        else:
            index = int(np.argmin(np.abs(times - now))) + steps
        self._time_cursor.set_time(float(times[min(max(index, 0), len(times) - 1)]))

    def cursor_to_end(self, direction: int) -> None:
        """The cursor to the run's first sample (``direction`` < 0) or last."""
        times = self._cursor_times()
        if self._time_cursor is not None and len(times):
            self._time_cursor.set_time(float(times[0] if direction < 0 else times[-1]))

    def cursor_to_event(self, direction: int) -> None:
        """The cursor to the start of the next (or previous) event of the
        kinds shown; from no cursor, the first (or last) event."""
        if self._time_cursor is None:
            return
        starts = sorted({e.start_s for e in self._events() if e.kind not in self._hidden_kinds})
        now = self._time_cursor.time_s
        if direction > 0:
            later = [t for t in starts if now is None or t > now + 1e-6]
            target = later[0] if later else None
        else:
            earlier = [t for t in starts if now is None or t < now - 1e-6]
            target = earlier[-1] if earlier else None
        if target is not None:
            self._time_cursor.set_time(float(target))

    def _on_cursor_moved(self) -> None:
        self.apply_cursor_line()
        self._update_readout()

    def _plot_is_hours(self, index: int) -> bool:
        """Plot ``index`` is drawn against elapsed hours (the access timeline always is)."""
        names = self._shown
        return (0 <= index < len(names) and names[index] == ACCESS_TIMELINE) or self._x_mode() == "elapsed"

    def plot_x_to_elapsed_s(self, x: str, index: int | None = None) -> float | None:
        """Elapsed (TDB) seconds of an x value of plot ``index`` (default:
        the selected one): hours, an orbit number, or UTC text on an epoch
        axis."""
        index = self._focused if index is None else index
        try:
            if self._plot_is_hours(index):
                return float(x) * 3600.0  # [s]
            if self._x_mode() == "orbit":
                _spacecraft, (ref_t, ref_n) = self._orbit_reference()
                return float(np.interp(float(x), np.maximum.accumulate(ref_n), ref_t))  # [s]
            clicked = datetime.fromisoformat(x.strip().replace("T", " "))
            epoch = parse_epoch_utc(self._epoch_utc)  # naive UTC, as the click (HF-08: an offset raised TypeError)
        except (TypeError, ValueError, AttributeError):
            return None
        first_guess = (clicked - epoch).total_seconds()  # [s]
        try:  # one correction for the TDB - UTC change since the epoch (time_system.elapsed_to_utc)
            back = time_system.elapsed_to_utc(self._epoch_utc, [first_guess])[0]
        except ValueError:
            return first_guess
        return first_guess + (clicked - back).total_seconds()  # [s]

    def _start_draw_checks(self, ok: bool = True) -> None:
        """The page drew: check that the plots show (UX-06), after each
        delay of :data:`_DRAW_CHECK_DELAYS_MS` while they still look blank.
        The native plots use no GPU: nothing to check."""
        self._draw_checks_left = list(_DRAW_CHECK_DELAYS_MS) if ok and self.figures and self.web_view else []
        self._draw_check_timer.stop()
        if self._draw_checks_left:
            self._draw_check_timer.start(self._draw_checks_left.pop(0))

    def _check_plots_drawn(self) -> None:
        if not self.figures or not self.plot_view.isVisible() or self.window().isMinimized():
            return  # nothing to see; the next draw checks again
        if not _looks_blank(self.plot_view.grab().toImage()):
            self.draw_note.set_notes([])
            self.draw_note.setVisible(False)
            return
        if self._draw_checks_left:  # a slow machine may not have shown the page yet
            self._draw_check_timer.start(self._draw_checks_left.pop(0))
            return
        self.draw_note.set_notes([_PLOTS_NOT_DRAWN_NOTE])
        self.draw_note.setVisible(True)
        _logger.warning("The plots did not draw: the web view shows one colour (audit 2026-12 UX-06)")

    def _on_page_title(self, title: str) -> None:
        message = plot_page.parse_message(title)
        if message is not None:
            self._on_plot_message(*message)

    def _on_plot_message(self, kind: str, index: int, x: str | None) -> None:
        """What happened on plot ``index`` (``plot_page.parse_message``'s kinds)."""
        if kind == "drawn":
            if index == self._render_generation:  # not an earlier render, overtaken
                self._on_page_loaded()
                self.plot_drawn.emit(x == "ok")
        elif kind == "focus":
            self.focus_plot(index)
        elif kind == "click" and x is not None:
            self.focus_plot(index)
            self._on_plot_clicked(x, index)
        elif kind == "hover":
            self._hover_time_s = self.plot_x_to_elapsed_s(x, index) if x is not None else None
            self._update_readout()
        elif kind == "lineage":
            explanation = self.series_explanation(index)
            if explanation is not None:
                self.calculation_requested.emit(explanation)

    def series_explanation(self, index: int):
        """How the series of plot ``index`` was made (the plot's mode-bar
        icon, slice TR-R1a-16): a trace of the whole series (kind
        "series": its samples, its span, where it was recorded) with its
        lineage. None for a plot without one series (the access timeline)."""
        from ..engine import lineage
        from ..engine.trace import Quantity, Ref, Trace

        name = self._shown[index] if 0 <= index < len(self._shown) else None
        series = self._result.series.get(name) if self._result is not None and name else None
        if series is None:
            return None
        made = self._result.lineage.get(name) or lineage.lineage_of(name, units=getattr(series, "units", ""))
        time = np.asarray(series.time_s, dtype=float)
        where = (f"{made.module_class} ({made.model_tag}), {made.message}.{made.field}" if made is not None
                 and made.message else made.function if made is not None and made.function else "not recorded")
        trace = Trace(self._chip_label(name), name, f"{time.size} samples", "[-]", f"{name} = {where}",
                      "SpaceMissionStudio's own", kind="series", equation_id="point.series",
                      inputs=(Quantity("first sample", "t_0", float(time[0]) if time.size else None, "[s]",
                                       f"last run: {name}", Ref("series", name, 0, 0)),
                              Quantity("last sample", "t_end", float(time[-1]) if time.size else None, "[s]",
                                       f"last run: {name}", Ref("series", name, 0, max(time.size - 1, 0)))),
                      notes=tuple(note for note in ((made.note if made is not None else ""),) if note))
        return Explanation(f"Series: {self._chip_label(name)}", [trace], made)

    def _on_plot_clicked(self, x: str, index: int | None = None) -> None:
        time_s = self.plot_x_to_elapsed_s(x, index)
        if time_s is not None and self._time_cursor is not None:
            self._time_cursor.set_time(time_s)

    def cursor_x_literal(self, index: int | None = None) -> str:
        """The cursor as a JavaScript x value for plot ``index`` (default:
        the selected one), or ``null``."""
        index = self._focused if index is None else index
        time_s = None if self._time_cursor is None else self._time_cursor.time_s
        if time_s is None or not 0 <= index < len(self.figures):
            return "null"
        if self._plot_is_hours(index):
            return repr(time_s / 3600.0)  # [h]
        if self._x_mode() == "orbit":
            _spacecraft, (ref_t, ref_n) = self._orbit_reference()
            return repr(float(np.interp(time_s, ref_t, ref_n)))
        try:
            moment = time_system.elapsed_to_utc(self._epoch_utc, [time_s])[0]
        except (ValueError, TypeError):
            return "null"
        return json.dumps(moment.isoformat(sep=" "))

    def apply_cursor_line(self) -> None:
        """Draw (or remove) the cursor line on every loaded plot, without a reload."""
        if not self.figures:
            return
        literals = [self.cursor_x_literal(i) for i in range(len(self.figures))]
        if self.native_plots is not None:
            at = [json.loads(literal) for literal in literals]
            self.native_plots.set_cursor([native_plots.milliseconds(x) if isinstance(x, str) else x for x in at])
            return
        self.web_view.page().runJavaScript(plot_page.cursor_script(literals, TOKENS['accent']))

    @property
    def result(self):
        """The run shown (an ``engine.results.ResultSet``), or None."""
        return self._result

    def readout_explanation(self):
        """Why this value? The trace of the readout's current row at the
        readout's time (``engine.point_trace``): the sample there, or the
        interpolation between two samples, as the readout reads it; a
        stepped or wrapping series holds its last sample. None without a
        row, a time or a trace."""
        row, time_s = self.readout.table.currentRow(), self.readout_time_s()
        point = self._readout_points[row] if 0 <= row < len(self._readout_points) else None
        if point is None or time_s is None or self._result is None:
            return None
        name, column, stepped = point
        return self.point_explanation(name, column, time_s, stepped)

    def plot_explanation(self):
        """Why this value? on a plot (its context menu, slice TR-R1a-16):
        the trace of the selected plot's series at the time cursor, which
        a click on a point sets. The column is the readout's row when it
        belongs to that series, else the first. None without a cursor or
        a series."""
        if self._time_cursor is None or self._time_cursor.time_s is None or self._result is None \
                or not 0 <= self._focused < len(self._shown):
            return None
        name = self._shown[self._focused]
        series = self._result.series.get(name)
        if series is None or self._in_frame(self._result, name, self._epoch_utc)[0] != name:
            return None  # none for a plot in another frame: its values are computed for the plot only
        row = self.readout.table.currentRow()
        point = self._readout_points[row] if 0 <= row < len(self._readout_points) else None
        column = point[1] if point is not None and point[0] == name else _column_order(series, _shown(name, series))[0]
        data = np.asarray(series.data, dtype=float).reshape(len(series.time_s), -1)
        stepped = _shown(name, series).wrap_period is not None or _is_stepped(data[:, column])
        return self.point_explanation(name, column, self._time_cursor.time_s, stepped)

    def point_explanation(self, name: str, column: int, time_s: float, stepped: bool):
        """The trace of series ``name``'s ``column`` at ``time_s``, as the
        readout reads it, with the series' lineage; None without one."""
        from ..engine import lineage, point_trace

        series = self._result.series.get(name) if self._result is not None else None
        if series is None:
            return None
        try:
            if stepped:
                index = max(int(np.searchsorted(np.asarray(series.time_s, dtype=float), time_s, side="right")) - 1, 0)
                traces = [point_trace.at(self._result, name, column, index=index)]
            else:
                traces = [point_trace.at(self._result, name, column, time_s=time_s)]
                traces += [point_trace.at(self._result, name, column, index=quantity.link.index)
                           for quantity in traces[0].inputs
                           if quantity.link is not None and quantity.link.kind == "series" and quantity.link.name == name
                           and traces[0].equation_id == "point.interpolated"]
        except (point_trace.PointTraceError, ValueError, ImportError):
            return None
        made = self._result.lineage.get(name) or lineage.lineage_of(name, units=getattr(series, "units", ""))
        return Explanation(f"{self._chip_label(name)} at t = {time_s / 3600.0:.4f} h", traces, made)

    def readout_time_s(self) -> float | None:
        """The time the readout shows: under the pointer, else the cursor's."""
        if self._hover_time_s is not None:
            return self._hover_time_s
        return None if self._time_cursor is None else self._time_cursor.time_s

    def _update_readout(self) -> None:
        """Every shown series' value at :meth:`readout_time_s` (U-25)."""
        time_s = self.readout_time_s()
        if time_s is None or self._result is None:
            self._readout_points = []
            self.readout.show_rows("Readout: click a plot or press Alt+Right to set the cursor, "
                                   "or point at a plot", [])
            return
        source = "pointer" if self._hover_time_s is not None else "cursor"
        heading = f"At t = {time_s / 3600.0:.4f} h"
        if self._epoch_utc:
            try:
                moment = time_system.elapsed_to_utc(self._epoch_utc, [time_s])[0]
                heading += f" · {moment.strftime('%Y-%m-%d %H:%M:%S')} UTC"
            except ValueError:
                pass
        spacecraft, reference = self._orbit_reference()
        if reference is not None:
            heading += f" · orbit {float(np.interp(time_s, reference[0], reference[1])):.3f} of {spacecraft}"
        blocks, points = [], []
        for recorded_name in self._shown:
            name, series = self._in_frame(self._result, recorded_name, self._epoch_utc)
            if series is None:
                continue
            display = _shown(name, series)
            labels = self._column_labels(name, display)
            if len(series.columns) == 1 and not labels and display.y_label:
                labels = {series.columns[0]: display.y_label}
            order = _column_order(series, display)
            lines = [(labels.get(series.columns[i], series.columns[i]), value_at(series, i, time_s, display.factor,
                                                           wraps=display.wrap_period is not None),
                      units.plot_unit(display.unit))
                     for i in order]
            blocks.append((self._chip_label(recorded_name) + ("" if name == recorded_name else
                                                              f", {self.frame_combo.currentText()}"), lines))
            data = np.asarray(series.data, dtype=float).reshape(len(series.time_s), -1)
            points.append(None)
            if name != recorded_name:  # computed for the plot: no trace of its own (Why this value? is off)
                points += [None] * len(series.columns)
                continue
            points += [(name, i, display.wrap_period is not None or _is_stepped(data[:, i]))
                       for i in order]
        self._readout_points = points
        self.readout.show_rows(f"{heading} ({source})", blocks)

    def _redraw(self) -> None:
        self._update_figure()
        self._push_figure_to_webview()
        self._update_suggestion_states()

    def _on_theme_changed(self, _mode: str) -> None:
        """Redraw the shown plots (or the empty page) in the new theme, after
        the switch itself has returned: the page (its fonts and surface) is
        loaded again, and the figures built again in the theme's colours."""
        self._theme_generation += 1
        QTimer.singleShot(0, self, self._reload_in_theme)

    def _reload_in_theme(self) -> None:
        self._update_figure()
        if self.native_plots is not None:
            self._push_figure_to_webview()
            return
        self._load_shell()  # its load sends the figures

    # -- export -------------------------------------------------------------

    def _on_export(self) -> None:
        if self._result is None:
            return
        out_dir = QFileDialog.getExistingDirectory(self, "Export results to CSV")
        if not out_dir or self._export_worker is not None:
            return
        result = self._result

        def done(paths) -> None:
            csv_count = sum(1 for key in paths if key != "provenance")
            export_log.record("plot_csv", out_dir)
            report(self, f"Exported {csv_count} CSV file(s) to {out_dir}", kind="success")

        self._start_export(lambda step: result.export_csv(Path(out_dir), progress=step), done,
                           lambda message: report(self, f"Could not export the results to {out_dir}: {message}"),
                           out_dir)

    # -- an export's files, written off the GUI thread (audit G2) ----------------------

    def _start_export(self, job, on_done, on_failed, folder: str) -> None:
        worker = _ExportWorker(job)
        # The widget's own methods, not lambdas: Qt disconnects them when the
        # widget is deleted, so an export that ends after it calls nothing.
        self._export_ends = (on_done, on_failed, folder)
        worker.progress.connect(self._on_export_progress)
        worker.finished_ok.connect(self._on_export_done)
        worker.failed.connect(self._on_export_failed)
        worker.cancelled.connect(self._on_export_cancelled)
        self._export_worker = worker
        self._refresh_run_exports()
        self.export_button.setEnabled(False)
        self.export_all_button.setEnabled(False)
        self.export_progress_label.setText("Exporting...")
        self.export_progress_label.show()
        self.export_cancel_button.setEnabled(True)
        self.export_cancel_button.show()
        _exports.add(worker)
        worker.finished.connect(lambda: _exports.discard(worker))
        worker.start()

    def _on_export_done(self, outcome) -> None:
        on_done = self._export_ends[0]
        self._end_export()
        on_done(outcome)

    def _on_export_failed(self, message: str) -> None:
        on_failed = self._export_ends[1]
        self._end_export()
        on_failed(message)

    def _on_export_cancelled(self, written: int) -> None:
        folder = self._export_ends[2]
        self._end_export()
        report(self, f"Export cancelled: {written} file(s) were written to {folder}", kind="warning")

    def _on_export_progress(self, written: int, total: int) -> None:
        self.export_progress_label.setText(f"Exporting {min(written + 1, total)} of {total} files...")

    def _cancel_export(self) -> None:
        if self._export_worker is not None:
            self._export_worker.request_cancel()
            self.export_cancel_button.setEnabled(False)
            self.export_progress_label.setText("Cancelling...")

    def run_exports_available(self) -> bool:
        """A run is shown and no export goes: the reproduction bundle and
        the OEM can start."""
        return (getattr(self, "_result", None) is not None and getattr(self, "_current_run", None) is not None
                and getattr(self, "_export_worker", None) is None)

    def _refresh_run_exports(self) -> None:
        self.run_exports_changed.emit(self.run_exports_available())

    def _end_export(self) -> None:
        self._export_worker = None
        self._refresh_run_exports()
        self.export_progress_label.hide()
        self.export_cancel_button.hide()
        self.export_button.setEnabled(self._result is not None and bool(self._result.series))
        self.export_all_button.setEnabled(bool(self.figures) and self._png_poll_state is None)

    def wait_for_export(self) -> None:
        """Let an export finish (the window is closing; tests)."""
        if self._export_worker is not None:
            self._export_worker.wait()

    def _on_export_bundle(self) -> None:
        """Results › Plots › Export... › Export all › Reproduction bundle...: the shown
        run as a reproduction bundle (``reproduction.export_bundle``), into
        an empty folder."""
        if self._result is None or self._current_run is None or self._export_worker is not None:
            return
        folder = QFileDialog.getExistingDirectory(self, "Export a reproduction bundle (choose an empty folder)")
        if folder:
            self.export_bundle(Path(folder))

    def export_bundle(self, folder: Path) -> None:
        """The shown run (its kept record's scenario and result) as a
        reproduction bundle in ``folder``, which must be empty, off the GUI
        thread."""
        from .. import reproduction
        from ..schema.scenario import Scenario

        if any(folder.iterdir()):
            report(self, f"{folder} is not empty: choose an empty folder for the bundle, so that it holds only this "
                         "run's files")
            return
        result, scenario = self._result, Scenario.from_dict(self._current_run.scenario)
        base_dir, epoch_utc = self.scenario_folder, self._epoch_utc
        command_summary = self.command_summary_of(result)

        def done(manifest) -> None:
            export_log.record("bundle", folder)
            missing = reproduction.missing_inputs(manifest)
            if missing:
                report(self, f"Exported the bundle to {folder}, without {len(missing)} file(s) the scenario refers "
                             f"to and that could not be found: {', '.join(missing[:3])}", kind="warning")
            else:
                report(self, f"Exported a reproduction bundle to {folder}", kind="success")

        self._start_export(lambda step: reproduction.export_bundle(folder, scenario, result, base_dir, epoch_utc,
                                                                   progress=step, command_summary=command_summary),
                           done,
                           lambda message: report(self, f"Could not export the bundle to {folder}: {message}"),
                           str(folder))

    def _on_export_oem(self) -> None:
        """Results › Plots › Export... › Export all › CCSDS ephemeris (OEM)...: the
        stride and interpolation, then a folder."""
        from .ccsds_dialogs import OemOptionsDialog

        if self._result is None or self._current_run is None or self._export_worker is not None:
            return
        counts = [len(series.time_s) for name, series in self._result.series.items()
                  if name.endswith(".position_N") and len(series.time_s)]
        if not counts:
            report(self, "This run recorded no spacecraft position: there is no ephemeris to export", kind="info")
            return
        options = OemOptionsDialog(max(counts), self)
        if options.exec() != QDialog.DialogCode.Accepted:
            return
        folder = QFileDialog.getExistingDirectory(self, "Export the ephemeris as CCSDS OEM (choose a folder)")
        if folder:
            self.export_oem(Path(folder), options.stride(), options.interpolation())

    def export_oem(self, folder: Path, stride: int = 1, interpolation: str = "hermite") -> None:
        """The shown run's ephemeris as one OEM per spacecraft in
        ``folder`` (``run --oem``), off the GUI thread."""
        from .. import ccsds_files
        from ..engine.results import output_path
        from ..schema.scenario import Scenario

        result, scenario = self._result, Scenario.from_dict(self._current_run.scenario)

        def job(step) -> list:
            messages = ccsds_files.oem_messages(result, scenario, stride, interpolation)
            folder.mkdir(parents=True, exist_ok=True)
            written = []
            for index, (name, text) in enumerate(messages.items()):
                step(index, len(messages))
                path = output_path(folder, f"{name}.oem")
                path.write_text(text, encoding="ascii")
                written.append(path)
            return written

        def done(written) -> None:
            export_log.record("ccsds_oem", folder)
            report(self, f"Exported {len(written)} CCSDS OEM file(s) to {folder}", kind="success")

        self._start_export(job, done, lambda message: report(self, f"Could not export the ephemeris to {folder}: "
                                                                   f"{message}"), str(folder))

    def _on_export_all(self, fmt: str) -> None:
        folder = QFileDialog.getExistingDirectory(self, f"Export the shown plots ({fmt.upper()}) and their data")
        if folder:
            self.export_all(Path(folder), fmt)

    def export_all(self, folder: Path, fmt: str = "png") -> None:
        """Every shown plot as ``fmt`` (png or svg) into ``folder``, numbered
        in grid order, with each plot's series as CSV and the run's
        provenance (U-29) and ``trace.json`` (TR-R1a-24). Rendering is asynchronous: the files are written
        when the page answers (see :meth:`_on_save_plot_png`)."""
        if not self.figures or self._png_poll_state is not None:
            return
        if self.native_plots is not None:
            self._write_all(self._native_pictures(range(len(self.figures)), fmt), folder, fmt)
            return
        self._start_render(f"""Promise.all([{', '.join(self._images_js(range(len(self.figures)), fmt))}]).then(function(urls) {{ window.{_PNG_RESULT_JS_VAR} = JSON.stringify(urls); }})""",
                           str(folder), fmt, self._on_all_rendered)

    def export_footer_lines(self) -> list[str]:
        """The visible footer of an exported image of the shown run (audit
        2026-12 HF-11; ``output_provenance.footer_lines``): none when the
        setting is off or the result has no provenance."""
        result = self._result
        provenance = result.provenance if result is not None else None
        if provenance is None or not export_settings.plot_footer():
            return []
        run_name = self._current_run.name if self._current_run is not None else ""
        return output_provenance.footer_lines(result.provenance_dict(), scenario_name=result.scenario_name,
                                              run_name=run_name)  # with STALE when the editor differs (HF-05 b)

    def _images_js(self, indexes, fmt: str) -> list[str]:
        """For each of the plots ``indexes``, a JS expression: the promise of its image. A light one is drawn on a
        plot of its own off the screen, with the shown one's zoom, and taken away again."""
        light = self._export_figures(indexes)
        scripts = []
        for index in indexes:
            shown = f"document.getElementById({plot_page.div_id(index)!r})"
            if index not in light:
                scripts.append(self._image_js(shown, fmt))
                continue
            scripts.append(f"""(function(gd) {{
                var figure = {light[index].to_json()}, off = document.createElement('div');
                Object.keys(gd.layout).forEach(function(key) {{
                    if (/^[xy]axis/.test(key) && gd.layout[key].range && gd.layout[key].autorange === false) {{
                        figure.layout[key] = Object.assign(figure.layout[key] || {{}},
                                                           {{range: gd.layout[key].range.slice(), autorange: false}});
                    }}
                }});
                off.style.cssText = 'position:fixed;left:100vw;top:0;width:100vw;height:100vh';
                document.body.appendChild(off);
                function gone() {{ Plotly.purge(off); off.remove(); }}
                return Plotly.newPlot(off, figure.data, figure.layout, {{staticPlot: true}})
                    .then(function() {{ return {self._image_js('off', fmt)}; }})
                    .then(function(url) {{ gone(); return url; }}, function(err) {{ gone(); throw err; }});
            }})({shown})""")
        return scripts

    def _image_js(self, plot_expr: str, fmt: str) -> str:
        """A JS expression: the promise of ``Plotly.toImage`` of the plot
        ``plot_expr`` at twice its size, with the provenance footer in a band
        under it (HF-11). The footer goes on a copy of the figure: the plot
        on screen does not change."""
        lines = [line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                 for line in self.export_footer_lines()]
        width, height = preferences.plot_size()
        return f"""(function(gd) {{
            var lines = {json.dumps(lines)}, opts = {{format: {fmt!r}, scale: 2, width: {width}, height: {height}}};
            var full = gd._fullLayout;
            if (!lines.length || !full) {{ return Plotly.toImage(gd, opts); }}
            var size = full._size || {{l: full.margin.l, b: full.margin.b}};
            var band = lines.length * {_FOOTER_LINE_PX} + {_FOOTER_PAD_PX};
            var layout = JSON.parse(JSON.stringify(gd.layout));
            layout.margin = Object.assign({{}}, layout.margin || {{}}, {{b: size.b + band}});
            layout.annotations = (layout.annotations || []).concat([{{
                text: lines.join('<br>'), xref: 'paper', yref: 'paper', x: 0, y: 0, xanchor: 'left',
                yanchor: 'top', xshift: {_FOOTER_PAD_PX} - size.l, yshift: -size.b - 4, showarrow: false,
                align: 'left', font: {{size: {_FOOTER_FONT_PX}, color: full.font.color}}}}]);
            layout.width = opts.width;  // Settings › Plots › Exported size, and the footer's band under it
            layout.height = opts.height = opts.height + band;
            return Plotly.toImage({{data: gd.data, layout: layout}}, opts);
        }})({plot_expr})"""

    def _plot_file_stem(self, index: int) -> str:
        name = self._shown[index] if index < len(self._shown) else "plot"
        return f"{index + 1:02d}_{'access_timeline' if name == ACCESS_TIMELINE else name}"

    def _export_figures(self, indexes) -> dict[int, go.Figure]:
        """The plots ``indexes`` built again in the light theme's colours on
        its page, when exports are always light (Settings › Plots, decision
        PREF-6); else none: a plot is exported as it is shown, without a
        page behind it."""
        if preferences.value(preferences.PLOT_COLOURS) != "light":
            return {}
        notes, is_epoch = list(self._band_notes), self._x_is_epoch
        with colours_of("light"):
            built = {index: self._build_plot(self._shown[index]) for index in indexes}
            figures = {index: figure.update_layout(paper_bgcolor=TOKENS["bg.surface"])
                       for index, figure in built.items() if figure is not None}
        self._band_notes, self._x_is_epoch = notes, is_epoch
        return figures

    def _native_pictures(self, indexes, fmt: str) -> list[bytes]:
        """The plots ``indexes`` as files of the C++ grid. Light ones take
        the shown ones' places for the moment of the drawing, so they keep
        the zoom and what the legend hides; the screen does not draw in
        between."""
        linked = [name != ACCESS_TIMELINE for name in self._shown]
        light = self._export_figures(indexes)
        if light:
            self.native_plots.show([light.get(k, figure) for k, figure in enumerate(self.figures)], self._layout,
                                   self._focused, linked)
        try:
            pictures = [self.native_plots.picture(index, fmt, self.export_footer_lines(), *preferences.plot_size())
                        for index in indexes]
        finally:
            if light:
                self.native_plots.show(self.figures, self._layout, self._focused, linked)
        return [native_plots.on_page(picture, fmt, light[index].layout.paper_bgcolor) if index in light else picture
                for index, picture in zip(indexes, pictures, strict=True)]

    def _on_all_rendered(self, data: object, folder: str, fmt: str) -> None:
        from .feedback import show_toast

        if isinstance(data, str) and data.startswith(_SAVE_PNG_ERROR_PREFIX):
            show_toast(self.window(), f"Export failed: {data[len(_SAVE_PNG_ERROR_PREFIX):]}", kind="error")
            return
        urls = json.loads(data) if isinstance(data, str) else None
        if not isinstance(urls, list) or len(urls) != len(self.figures):
            show_toast(self.window(), "Export failed: the plots could not be rendered", kind="error")
            return
        self._write_all(urls, folder, fmt)

    def _write_all(self, urls: list, folder: str | Path, fmt: str) -> None:
        """Write the rendered plots (:meth:`_decode_image`) and what goes with them, in a worker."""
        from .feedback import show_toast

        if self._export_worker is not None:
            return
        # What the files hold, taken now: the worker writes them while the
        # page may change (the decoding and writing are what took the time).
        stems = [self._plot_file_stem(index) for index in range(len(urls))]
        result = self._result
        # Each CSV starts with the lines that say its time scale, epoch and frame, as Export CSV's do (audit
        # 2026-12 HF-15): a plot's data sent alone is read the same way.
        series = [(name, result.series[name], result.csv_comments(name)) for name in self._shown
                  if result is not None and name in result.series]
        # A plot shown in another frame also writes what it shows, saying so (slice TR-R4-19).
        for name, _one, comments in list(series):
            shown_name, framed = self._in_frame(result, name, self._epoch_utc)
            if shown_name != name:
                series.append((shown_name, framed, plot_frames.plot_frame_comments(comments, name, shown_name,
                                                                              self.plot_frame())))
        provenance = result.provenance if result is not None else None
        record = result.provenance_record() if result is not None else {}
        matches_editor = result.scenario_matches_editor if result is not None else None
        decode = self._decode_image

        def job(step) -> tuple[int, int]:
            out_dir = Path(folder)
            out_dir.mkdir(parents=True, exist_ok=True)
            total = len(urls) + len(series) + 1 + (provenance is not None)
            for index, url in enumerate(urls):
                step(index, total)
                content = decode(url, fmt, provenance, matches_editor)
                path = output_path(out_dir, f"{stems[index]}.{fmt}")
                if isinstance(content, str):
                    path.write_text(content, encoding="utf-8")
                else:
                    path.write_bytes(content)
            for index, (name, one, comments) in enumerate(series):
                step(len(urls) + index, total)
                one.to_csv(output_path(out_dir, f"{name}.csv"), comments)
            if result is not None:  # how the run's numbers were computed (TR-R1a-24, ICD 5.3.3.11)
                from ..engine import events, trace_export

                step(len(urls) + len(series), total)
                trace_export.write(out_dir, result, events.extract_events(result))
            if provenance is not None:  # last: a test waits for it
                step(total - 1, total)
                (out_dir / "provenance.json").write_text(json.dumps(record, indent=2))
            step(total, total)
            return len(urls), len(series)

        def done(counts) -> None:
            export_log.record("plots_all", folder)
            show_toast(self.window(), f"Exported {counts[0]} plot(s) as {fmt.upper()} and {counts[1]} CSV file(s) "
                                      f"to {folder}")

        self._start_export(job, done, lambda message: show_toast(self.window(), f"Export failed: {message}",
                                                                 kind="error"), folder)

    _CURRENT = object()  # _decode_image: the shown result's provenance

    def _decode_image(self, data_url: object, fmt: str, provenance=_CURRENT, matches_editor=_CURRENT):
        """A rendered plot (the page's data URL, or the C++ grid's bytes) as
        a file's content: PNG bytes or SVG text, with the run's provenance embedded (``provenance``: the shown result's, or one
        taken when an export started; ``matches_editor``: whether the editor
        holds the run's scenario, audit HF-05 (b)). Raises ValueError when it
        is not one."""
        if provenance is self._CURRENT:
            provenance = self._result.provenance if self._result is not None else None
        if matches_editor is self._CURRENT:
            matches_editor = self._result.scenario_matches_editor if self._result is not None else None
        record = provenance.to_dict() if provenance is not None else {}
        if matches_editor is not None:
            record["scenario_matches_editor"] = bool(matches_editor)
        if fmt == "svg":
            prefix = "data:image/svg+xml,"
            if isinstance(data_url, bytes):
                svg_text = data_url.decode("utf-8")
            elif not isinstance(data_url, str) or not data_url.startswith(prefix):
                raise ValueError("Could not render the plot to an SVG image.")
            else:
                svg_text = urllib.parse.unquote(data_url[len(prefix):])
            if provenance is not None:  # provenance on every output (UX/UI guidelines)
                svg_text = output_provenance.svg_with_provenance(svg_text, provenance.summary_lines(), record)
            return svg_text
        prefix = "data:image/png;base64,"
        if isinstance(data_url, bytes):
            png_bytes = data_url
        elif not isinstance(data_url, str) or not data_url.startswith(prefix):
            raise ValueError("Could not render the plot to a PNG image.")
        else:
            png_bytes = base64.b64decode(data_url[len(prefix):])
        if provenance is not None:  # provenance on every output (UX/UI guidelines)
            png_bytes = output_provenance.png_with_provenance(png_bytes, record)
        return png_bytes

    def _on_save_png_clicked(self) -> None:
        """Save PNG...: no parameter, so ``clicked``'s ``checked`` is not
        taken as the format (audit 2026-12 UX-03)."""
        self._on_save_plot_png(fmt="png")

    def _on_save_plot_svg(self) -> None:
        """Thin wrapper around :meth:`_on_save_plot_png` -- see that
        method's own docstring for the whole dialog/kickoff/poll
        mechanism, which is format-agnostic and shared as-is. Kept separate
        so ``save_svg_button``'s handler has the same zero-argument shape
        every other button's does, and a test can call it by name.
        """
        self._on_save_plot_png(fmt="svg")

    def _on_save_plot_png(self, fmt: str = "png") -> None:
        """Saves the SELECTED plot (only -- see :meth:`export_all` for
        every shown plot, ``_on_export`` for every series) to a
        user-chosen location via a native "Save As" dialog, as either a PNG
        (``fmt="png"``, the default) or an SVG (``fmt="svg"``, via
        :meth:`_on_save_plot_svg`).

        Plotly's own modebar has a download-as-PNG icon, but inside an
        embedded ``QWebEngineView`` it triggers Chromium's OWN download
        machinery, which this app never wires up -- confirmed directly that
        clicking it does nothing observable here. This button instead
        renders the chart CLIENT-SIDE with the plotly.js already on the
        page (``Plotly.toImage()``), rather than pulling in a server-side
        renderer (``kaleido``) this project doesn't otherwise depend on.
        ``scale: 2`` asks for a sharper-than-screen render at the chart's
        current on-screen size.

        ``Plotly.toImage()`` is asynchronous (a ``Promise``), and
        ``QWebEnginePage.runJavaScript()`` does NOT await a returned
        ``Promise`` on this PySide6 version (confirmed directly: it silently
        returned an empty string), so the render is started into a
        page-global variable that :meth:`_poll_plot_png` polls --
        ``_SAVE_PNG_PENDING_SENTINEL`` distinguishes "still rendering" from
        a real result, since a bare JS ``null``/``undefined`` also bridges
        back as an empty string.
        """
        if self.figure is None:
            return
        if self._png_poll_state is not None:
            # Re-entrancy guard: a second save (either button, or Export
            # all) while a poll runs would overwrite self._png_poll_state
            # AND the page variable both polls share, orphaning the first
            # timer -- it would fire forever, writing the file and saying
            # "saved" again every poll interval.
            return
        default_name = f"{'access_timeline' if self._shown[self._focused] == ACCESS_TIMELINE else self.current_series_name()}.{fmt}"
        file_filter = "SVG images (*.svg)" if fmt == "svg" else "PNG images (*.png)"
        path, _ = QFileDialog.getSaveFileName(self, f"Save plot as {fmt.upper()}", default_name, file_filter)
        if not path:
            return
        if not path.lower().endswith(f".{fmt}"):
            path += f".{fmt}"
        if self.native_plots is not None:
            self._on_plot_png_rendered(self._native_pictures([self._focused], fmt)[0], path, fmt)
            return
        self._start_render(f"""{self._images_js([self._focused], fmt)[0]}
                .then(function(url) {{ window.{_PNG_RESULT_JS_VAR} = url; }})""",
                           path, fmt, self._on_plot_png_rendered)

    def _start_render(self, render_js: str, path: str, fmt: str, on_done) -> None:
        """Run ``render_js`` (which stores its answer in the page variable)
        once Plotly and the plots are loaded, then poll for the answer and
        hand it to ``on_done(value, path, fmt)``."""
        # Guards against a second click racing this one's own poll -- see
        # the re-entrancy guard in _on_save_plot_png.
        for button in (self.save_png_button, self.save_svg_button, self.export_all_button):
            button.setEnabled(False)
        # tryRender's retry loop guards a real (if narrow) race: the buttons
        # are enabled as soon as a page load starts, but the page loads
        # asynchronously -- an automated click (a test) could hit "Plotly is
        # not defined" (confirmed directly: this project's own test once did).
        kickoff_script = f"""
        window.{_PNG_RESULT_JS_VAR} = {_SAVE_PNG_PENDING_SENTINEL!r};
        (function tryRender(attemptsLeft) {{
            var el = document.getElementById({_PLOT_DIV_ID!r});
            if (typeof Plotly === 'undefined' || !el || !el.layout) {{
                if (attemptsLeft > 0) {{
                    setTimeout(function() {{ tryRender(attemptsLeft - 1); }}, 50);
                }} else {{
                    window.{_PNG_RESULT_JS_VAR} = '{_SAVE_PNG_ERROR_PREFIX}the plot had not finished loading';
                }}
                return;
            }}
            {render_js}
                .catch(function(err) {{
                    window.{_PNG_RESULT_JS_VAR} =
                        '{_SAVE_PNG_ERROR_PREFIX}' + (err && err.message ? err.message : err);
                }});
        }})(40);
        """
        self.web_view.page().runJavaScript(kickoff_script)

        poll_timer = QTimer(self)
        self._png_poll_state = {"path": path, "fmt": fmt, "timer": poll_timer, "attempts": 0,
                                "kickoff": kickoff_script, "on_done": on_done}
        poll_timer.timeout.connect(self._poll_plot_png)
        poll_timer.start(_SAVE_PNG_POLL_INTERVAL_MS)

    def _finish_poll(self, state: dict) -> None:
        state["timer"].stop()
        self._png_poll_state = None  # see _on_save_plot_png's own re-entrancy-guard comment
        for button in (self.save_png_button, self.save_svg_button, self.export_all_button):
            button.setEnabled(bool(self.figures))
        self.export_all_button.setEnabled(bool(self.figures) and self._export_worker is None)

    def _poll_plot_png(self) -> None:
        # runJavaScript() answers asynchronously, while the timer keeps
        # firing (SRelD K-08): a tick can arrive after the poll finished
        # (state None: the traceback in the CI logs), and on a slow machine
        # several queries could be in flight, each answer finishing the save
        # again (a second file write and "saved" dialog). One query at a
        # time, and answers to a finished poll are ignored.
        state = self._png_poll_state
        if state is None:
            return
        if state.get("in_flight"):
            # An answer that never comes must not stall the save: after a
            # second without one, ask again (a late answer is then ignored).
            state["waited_ticks"] = state.get("waited_ticks", 0) + 1
            if state["waited_ticks"] < _SAVE_PNG_MAX_WAIT_TICKS:
                return
        state["waited_ticks"] = 0
        state["attempts"] += 1
        state["in_flight"] = True

        def on_poll_result(value: object) -> None:
            state["in_flight"] = False
            if self._png_poll_state is not state:
                return  # this poll already finished (or was replaced)
            page_replaced = value in ("", None)
            if page_replaced and state["attempts"] < _SAVE_PNG_MAX_POLL_ATTEMPTS:
                # The result variable is gone: the page was reloaded since the
                # render started (a redraw loads a new page), and the pending
                # render went with it. Start it again on the new page; tryRender
                # waits for that page's Plotly. Seen in CI, where it was
                # reported as "Could not render the plot".
                self.web_view.page().runJavaScript(state["kickoff"])
                return
            if value == _SAVE_PNG_PENDING_SENTINEL or page_replaced:
                if state["attempts"] >= _SAVE_PNG_MAX_POLL_ATTEMPTS:
                    self._finish_poll(state)
                    report(self, f"Could not save the plot to {state['path']}: it did not render in time")
                return
            self._finish_poll(state)
            state.get("on_done", self._on_plot_png_rendered)(value, state["path"], state["fmt"])

        self.web_view.page().runJavaScript(f"window.{_PNG_RESULT_JS_VAR}", on_poll_result)

    def _on_plot_png_rendered(self, data_url: object, path: str, fmt: str = "png") -> None:
        """Writes the rendered plot (``Plotly.toImage()``'s data URL: base64
        for PNG, a percent-encoded TEXT data URL for SVG -- see
        :meth:`_decode_image`) to ``path``, with the run's provenance."""
        if isinstance(data_url, str) and data_url.startswith(_SAVE_PNG_ERROR_PREFIX):
            report(self, f"Could not save the plot to {path}: {data_url[len(_SAVE_PNG_ERROR_PREFIX):]}")
            return
        try:
            content = self._decode_image(data_url, fmt)
            if isinstance(content, str):
                Path(path).write_text(content, encoding="utf-8")
            else:
                Path(path).write_bytes(content)
        except (OSError, ValueError) as exc:
            report(self, f"Could not save the plot to {path}: {exc}")
            return
        export_log.record(f"plot_{fmt}", path)
        report(self, f"Saved the plot to {path}", kind="success")
