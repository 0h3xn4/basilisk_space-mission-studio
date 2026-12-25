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
"""End of Life › Lifetime against altitude: the lifetime estimate at
several altitudes in one action (``engine.lifetime_sweep``), so a user
does not move the orbit and press Estimate lifetime once per altitude
(template recreatability audit TR-04: ``examples/altitude_lifetime_sweep.py``
had no counterpart in the app).

The sweep takes the page's solar activity, drag coefficient and look
ahead, and starts each altitude from the scenario's start with no deorbit
burn. It runs in a worker thread with progress and Cancel. A row of the
table opens that altitude's calculation in the Trace panel
(``calculation_requested``)."""

from __future__ import annotations

import math
from collections.abc import Callable

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QThread, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from . import analysis_traces, copy_as_script, trace_affordance
from .analysis_staleness import NOT_CURRENT, StaleAnalysisBanner, scenario_key
from .background_threads import start_detached
from .data_table import DataTable, Row
from .theme import PALETTE, SERIES_COLORS, set_role
from .value_sheet import NoteList
from .widgets import set_off_reason

#: A rule's verdict in the table: its icon, the icon's ink and the word's ink (design rule 1: the word says it
#: too). "not met" is a caution, as the page's rule badges show it.
_RULE_MARKS = {
    "met": ("circle-check", "status.normal", "status.normal.text"),
    "not met": ("triangle-alert", "status.caution", "status.caution.text"),
    "not known": ("circle-minus", "status.standby", "status.standby.text"),
}
_ALTITUDE_COLUMN, _LIFETIME_COLUMN, _FIRST_RULE_COLUMN = 0, 3, 4


def nice_ticks(low: float, high: float, count: int = 5) -> list:
    """About ``count`` round tick values (1, 2 or 5 times a power of ten apart) from ``low`` to ``high``."""
    raw = (high - low) / count
    if raw <= 0.0:
        return []
    magnitude = 10.0 ** math.floor(math.log10(raw))
    step = min((s * magnitude for s in (1.0, 2.0, 5.0, 10.0) if s * magnitude >= raw), default=raw)
    first = math.ceil(low / step) * step
    return [first + k * step for k in range(int((high - first) / step) + 1)]


class _SweepWorker(QThread):
    finished_ok = Signal(object)  # engine.lifetime_sweep.AltitudeSweep
    failed = Signal(str)
    progressed = Signal(float, str)  # fraction [0, 1], what it is doing

    def __init__(self, scenario, name, altitudes_km, sun_synchronous, options, parent=None):
        super().__init__(parent)
        self._args = (scenario, name, altitudes_km, sun_synchronous, options)
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        scenario, name, altitudes_km, sun_synchronous, options = self._args
        try:
            from ..engine import lifetime_sweep

            self.finished_ok.emit(lifetime_sweep.altitude_sweep(
                scenario, name, altitudes_km, sun_synchronous, progress=self.progressed.emit,
                should_cancel=lambda: self._cancelled, **options))
        except ImportError as exc:
            self.failed.emit(f"Basilisk is not installed/built ({exc}) – the lifetime uses its atmosphere model.")
        except (Exception, SystemExit) as exc:  # noqa: BLE001 -- shown on the page, never a crashed thread
            self.failed.emit("cancelled" if self._cancelled else str(exc))


class LifetimeAltitudeChart(QWidget):
    """The lifetime [years] against the altitude [km], one point per
    altitude, with the disposal rules' years as dashed lines. An altitude
    that did not come down within the look ahead is an open point at the
    look ahead. One series: the first categorical colour, no legend."""

    AXIS_TITLE = "Lifetime [years]"

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._points = []  # (altitude [km], lifetime [year], re-entered)
        self._rule_years = ()
        self.setMinimumHeight(200)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

    def sizeHint(self) -> QSize:
        return QSize(480, 220)

    def set_points(self, points, rule_years=()) -> None:
        """``points``: (altitude [km], lifetime [year], re-entered) each."""
        self._points = sorted(points)
        self._rule_years = tuple(rule_years)
        self.update()

    def points(self) -> list:
        return list(self._points)

    def paintEvent(self, event) -> None:  # noqa: N802 -- Qt override
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), QColor(PALETTE["surface"]))
        if not self._points:
            painter.end()
            return
        altitudes = [a for a, _years, _down in self._points]
        low_km, high_km = min(altitudes), max(altitudes)
        if high_km - low_km < 1.0:  # [km] one altitude: a span around it
            low_km, high_km = low_km - 25.0, high_km + 25.0  # [km]
        pad_km = 0.05 * (high_km - low_km)  # [km]
        low_km, high_km = low_km - pad_km, high_km + pad_km
        top_years = max(years for _a, years, _down in self._points) * 1.1 or 1.0  # [year]
        title_height = float(painter.fontMetrics().height())  # [px]
        plot = QRectF(52.0, title_height + 6.0, self.width() - 64.0, self.height() - 34.0 - title_height)

        def point(km, years):
            return QPointF(plot.left() + plot.width() * (km - low_km) / (high_km - low_km),
                           plot.bottom() - plot.height() * years / top_years)

        axis_pen, text_pen = QPen(QColor(PALETTE["border"])), QPen(QColor(PALETTE["text_muted"]))
        painter.setPen(axis_pen)
        painter.drawRect(plot)
        for years in nice_ticks(0.0, top_years):
            y = point(low_km, years).y()
            painter.setPen(axis_pen)
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            painter.setPen(text_pen)
            painter.drawText(QRectF(0.0, y - 8.0, plot.left() - 6.0, 16.0),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{years:g}")
        for km in nice_ticks(low_km, high_km):
            x = point(km, 0.0).x()
            painter.drawText(QRectF(x - 32.0, plot.bottom() + 4.0, 64.0, 16.0), Qt.AlignmentFlag.AlignHCenter,
                             f"{km:g} km")
        painter.drawText(QRectF(4.0, 0.0, plot.right(), title_height), Qt.AlignmentFlag.AlignLeft, self.AXIS_TITLE)
        rule_pen = QPen(QColor(PALETTE["warning"]))
        rule_pen.setStyle(Qt.PenStyle.DashLine)
        for years in self._rule_years:
            if years <= top_years:
                y = point(low_km, years).y()
                painter.setPen(rule_pen)
                painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
                painter.drawText(QRectF(plot.left() + 4.0, y - 16.0, 60.0, 14.0), Qt.AlignmentFlag.AlignLeft,
                                 f"{years:g} y")
        line = QPen(QColor(SERIES_COLORS[0]))
        line.setWidthF(2.0)
        painter.setPen(line)
        path = QPainterPath(point(*self._points[0][:2]))
        for km, years, _down in self._points[1:]:
            path.lineTo(point(km, years))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)
        for km, years, down in self._points:
            painter.setBrush(QColor(SERIES_COLORS[0]) if down else QColor(PALETTE["surface"]))
            painter.drawEllipse(point(km, years), 4.0, 4.0)
        painter.end()


class AltitudeSweepSection(QGroupBox):
    """The altitude sweep of the End of Life page. ``options()`` gives the
    page's ``max_years``, ``forecast_percentile`` and ``drag_coeff``;
    ``spacecraft()`` the spacecraft chosen on the page.
    ``calculation_requested(Explanation)``: a row's calculation."""

    calculation_requested = Signal(object)  # a gui.calculation_panel.Explanation

    def __init__(self, spacecraft: Callable[[], str], options: Callable[[], dict], parent=None):
        super().__init__("Lifetime against altitude", parent)
        self._spacecraft, self._options = spacecraft, options
        self._scenario = None
        self._worker: _SweepWorker | None = None
        self.sweep = None  # engine.lifetime_sweep.AltitudeSweep shown
        self._computed_key = None  # scenario_key of the scenario it was computed for (HF-02)
        self._computed_scenario = None
        self._sso_default = None  # (spacecraft, whether its orbit is Sun-synchronous) the tick was last set for
        layout = QVBoxLayout(self)
        hint = QLabel("The lifetime from the start of the scenario at each altitude, with the solar activity, the "
                      "drag coefficient and the look ahead above, and no deorbit burn.")
        hint.setWordWrap(True)
        set_role(hint, role="caption")
        layout.addWidget(hint)
        row = QHBoxLayout()
        row.addWidget(QLabel("Altitudes [km]"))
        self.altitudes_edit = QLineEdit()
        self.altitudes_edit.setToolTip("Comma-separated altitudes above the equator's radius [km]; empty: five "
                                       "around the spacecraft's own, 50 km apart.")
        self.altitudes_edit.setPlaceholderText("e.g. 400, 450, 500, 550")
        self.altitudes_edit.returnPressed.connect(self._sweep_clicked)
        row.addWidget(self.altitudes_edit, 1)
        self.sso_check = QCheckBox("Keep Sun-synchronous")
        self.sso_check.setToolTip("Set the inclination again at each altitude, so the orbit stays "
                                  "Sun-synchronous. On by default when the orbit is Sun-synchronous now.")
        row.addWidget(self.sso_check)
        self.sweep_button = QPushButton("Sweep altitudes")  # secondary: the top bar's Run is the one accent
        self.sweep_button.setToolTip("Estimate the lifetime at each altitude. A few seconds each; "
                                     "press again to cancel.")
        self.sweep_button.clicked.connect(self._sweep_clicked)
        row.addWidget(self.sweep_button)
        self.copy_script_button = copy_as_script.button(self, self.script_text)
        row.addWidget(self.copy_script_button)
        layout.addLayout(row)
        self.status_label = set_role(QLabel(""), tone="secondary")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        self.stale_banner = StaleAnalysisBanner("Sweep altitudes")  # computed for an earlier version (HF-02)
        self.stale_banner.rerun_requested.connect(self.compute)
        layout.addWidget(self.stale_banner)
        self.table = DataTable("No sweep yet. Give the altitudes and press Sweep altitudes.")
        layout.addWidget(self.table)
        self._install_traces()
        self.chart = LifetimeAltitudeChart()
        self.chart.setVisible(False)
        layout.addWidget(self.chart)
        self.notes_label = NoteList("warning")
        layout.addWidget(self.notes_label)
        self._update_enabled()

    # -- inputs ------------------------------------------------------------

    def set_scenario(self, scenario) -> None:
        """The editor's current scenario (None while it does not validate)."""
        self._scenario = scenario
        self._apply_sso_default()
        self._update_enabled()
        self._apply_staleness()

    def spacecraft_changed(self) -> None:
        """The page's spacecraft choice changed."""
        self._apply_sso_default()
        self._update_enabled()

    def _orbit(self):
        name = self._spacecraft()
        sc = next((s for s in self._scenario.spacecraft if s.name == name), None) if self._scenario else None
        return sc.orbit if sc is not None else None

    def _apply_sso_default(self) -> None:
        """Tick Keep Sun-synchronous when the spacecraft's orbit is
        Sun-synchronous, untick it when not, each time that changes (an
        edit elsewhere leaves the user's tick alone)."""
        from ..engine.lifetime_sweep import is_sun_synchronous

        orbit = self._orbit()
        if orbit is None or orbit.type != "classical_elements":
            return
        state = (self._spacecraft(), is_sun_synchronous(orbit))
        if state != self._sso_default:
            self._sso_default = state
            self.sso_check.setChecked(state[1])

    def _off_reason(self) -> str:
        if self._worker is not None:
            return ""  # the button cancels
        orbit = self._orbit()
        if orbit is None:
            return "Off: no spacecraft. Add one to the scenario, or fix its problems first."
        if orbit.type != "classical_elements":
            return (f"Off: the orbit is given as {orbit.type}. An altitude sweep needs it as classical elements "
                    "(Orbit › Type).")
        return ""

    def _update_enabled(self) -> None:
        reason = self._off_reason()
        self.sweep_button.setText("Cancel" if self._worker is not None else "Sweep altitudes")
        set_off_reason(self.sweep_button, not reason, reason)

    # -- computing ---------------------------------------------------------

    def _sweep_clicked(self) -> None:
        if self._worker is not None:
            self._worker.cancel()
            self.status_label.setText("Cancelling...")
        else:
            self.compute()

    def compute(self) -> None:
        from ..engine.lifetime_sweep import SweepError, parse_altitudes

        if self._worker is not None or self._off_reason():
            return
        try:
            altitudes = parse_altitudes(self.altitudes_edit.text())
        except SweepError as exc:
            self.status_label.setText(f"Altitudes: {exc}. Give numbers in km separated by commas, "
                                      "e.g. 400, 450, 500.")
            return
        self._computed_key = scenario_key(self._scenario)
        self._computed_scenario = self._scenario
        self._computed_inputs = (self._spacecraft(), altitudes or None, self.sso_check.isChecked(), self._options())
        self._worker = _SweepWorker(self._scenario, self._spacecraft(), altitudes or None,
                                    self.sso_check.isChecked(), self._options())  # no parent (K-44)
        self._worker.finished_ok.connect(self._show)
        self._worker.failed.connect(self._show_error)
        self._worker.progressed.connect(self._show_progress)
        self._worker.finished.connect(self._worker_done)
        self.status_label.setText("Sweeping...")
        self._update_enabled()
        start_detached(self._worker)

    def cancel(self) -> None:
        """Stop a running sweep (it ends after the step under way)."""
        if self._worker is not None:
            self._worker.cancel()

    def wait_for_worker(self, timeout_ms: int = 300000) -> None:
        """Blocks until a running sweep ends (tests, shutdown)."""
        if self._worker is not None:
            self._worker.wait(timeout_ms)

    def _worker_done(self) -> None:
        self._worker = None
        self._update_enabled()

    def _show_progress(self, _fraction: float, text: str) -> None:
        self.status_label.setText(f"Sweeping {text}...")

    def _show_error(self, message: str) -> None:
        self.status_label.setText("Sweep cancelled." if message == "cancelled" else f"Could not sweep: {message}")

    def _show(self, sweep) -> None:
        self.sweep = sweep
        copy_as_script.turn(self.copy_script_button, True)
        orbit_note = "kept Sun-synchronous" if sweep.sun_synchronous else "inclination kept"
        self.status_label.setText(f"{len(sweep.points)} altitudes for {sweep.spacecraft}, {orbit_note}. "
                                  "Pick a row and press Ctrl+Shift+I to see how its lifetime was computed.")
        self._apply_staleness()  # the scenario may have changed while it computed

    def script_text(self) -> str | None:
        """The sweep shown as a Python program (Copy as script): the
        scenario's values swept and ``engine.lifetime_sweep.altitude_sweep``
        with the altitudes and options asked."""
        from ..engine.analysis_script import Figure, analysis_script, value

        scenario = getattr(self, "_computed_scenario", None)
        if self.sweep is None or scenario is None:
            return None
        name, altitudes, sun_synchronous, options = self._computed_inputs
        arguments = {"name": value(name), "altitudes_km": value(altitudes), "sun_synchronous": value(sun_synchronous)}
        arguments.update({key: value(item) for key, item in options.items()})
        figures = [Figure(f"{point.altitude_km:g} km: lifetime [year]",
                          f"(found.points[{index}].lifetime.lifetime_years if found.points[{index}].lifetime "
                          "is not None else None)")
                   for index, point in enumerate(self.sweep.points)]
        return analysis_script("the lifetime against altitude", scenario, getattr(scenario, "_base_dir", None),
                               "lifetime_sweep.altitude_sweep", arguments, figures,
                               prelude=["from spacemissionstudio.engine import lifetime_sweep"])

    def _render(self, stale: bool) -> None:
        """The table, the chart and the notes of the sweep shown; a stale
        sweep's verdicts read "not current", never "met" (HF-02)."""
        from ..engine import lifetime as lt

        sweep = self.sweep
        rules = lt.disposal_rules(self._computed_scenario)
        rows, chart_points, notes = [], [], []
        for point in sweep.points:
            result = point.lifetime
            cells = [f"{point.altitude_km:g}", f"{point.inclination_deg:.2f}"]
            if result is None:
                cells += ["not estimated", "–"]
                verdicts = ["not known"] * len(rules)
                notes.append(f"{point.altitude_km:g} km: {point.error}")
            else:
                horizon_years = result.horizon_years or sweep.options.get("max_years") or 0.0  # [year]
                if result.reentered:
                    cells += [f"{result.reentry_utc:%Y-%m-%d}", f"{result.lifetime_years:.2f}"]
                    chart_points.append((point.altitude_km, result.lifetime_years, True))
                else:
                    cells += ["not within the look ahead", f"> {horizon_years:g}"]
                    chart_points.append((point.altitude_km, horizon_years, False))
                verdicts = ["not known" if not result.known(years) else "met" if result.meets(years) else "not met"
                            for years, _label, _key in rules]
                notes.extend(result.warnings)
            if stale:
                verdicts = [NOT_CURRENT] * len(rules)
            cells += verdicts
            marks = {_FIRST_RULE_COLUMN + column: _RULE_MARKS.get(verdict, _RULE_MARKS["not known"])
                     for column, verdict in enumerate(verdicts)}
            rows.append(Row(tuple(cells), tooltips={0: point.error} if point.error else {},
                            plain=frozenset({_LIFETIME_COLUMN} if result is None or not result.reentered else ()),
                            marks=marks))
        headers = ("Altitude [km]", "Inclination [deg]", "Re-entry (UTC)", "Lifetime [years]",
                   *(label for _years, label, _key in rules))
        self.table.set_table(headers, rows, numeric=(0, 1, 3), stretch=2)
        self.table.fit_rows()
        self.chart.set_points(chart_points, [years for years, _label, _key in rules])
        self.chart.setVisible(bool(chart_points))
        self.notes_label.set_notes(list(dict.fromkeys(notes)))  # the space-weather notes once, not per altitude

    # -- staleness and traces ----------------------------------------------

    def is_stale(self) -> bool:
        """Whether the sweep shown was computed for an earlier version of the scenario."""
        return self.sweep is not None and self.stale_banner.set_stale(self._computed_key, self._scenario)

    def _apply_staleness(self) -> None:
        if self.sweep is None:
            self.stale_banner.hide()
            return
        self._render(self.is_stale())

    def _install_traces(self) -> None:
        def provider():
            row, column = analysis_traces.current_cell(self.table)
            return self.explanation_of(row, column)

        trace_affordance.install(self.table.view, provider, self.calculation_requested.emit, icon_shown=False)

    def explanation_of(self, row: int | None, column: int | None = None):
        """The calculation of row ``row``'s estimate: its rule's trace first
        on a rule's column, else the lifetime's. None without one."""
        from ..engine import lifetime as lt

        points = self.sweep.points if self.sweep is not None else []
        if row is None or not 0 <= row < len(points) or points[row].end_of_life is None:
            return None
        point = points[row]
        keys = ["lifetime"]
        rules = lt.disposal_rules(self._computed_scenario)
        if column is not None and column >= _FIRST_RULE_COLUMN and column - _FIRST_RULE_COLUMN < len(rules):
            keys.insert(0, rules[column - _FIRST_RULE_COLUMN][2])
        return analysis_traces.explanation(f"End of Life: {self.sweep.spacecraft} at {point.altitude_km:g} km",
                                           point.end_of_life.traces, keys)
