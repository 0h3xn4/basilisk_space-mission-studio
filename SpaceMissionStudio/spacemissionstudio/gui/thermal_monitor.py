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
"""The Solve monitor of the thermal page (thermal coherence review TC-01,
TC-02; slice S1): what a thermal solve is doing while it does it.

A solve gave one changing sentence for minutes ("Solving the cold safe
mode case...", 178 s on template 33) under an empty state that said
"No thermal result. Press Solve". The monitor shows instead:

- the job: the case and stage now, a bar, the time elapsed and an
  estimate of the time left (from the cases already solved), and Cancel;
- a table of the cases: queued, running, solved, failed or cancelled,
  with the orbits the periodic start took, what was left to go on the
  last orbit, the heater-sizing steps and the time of each;
- a chart of the periodic start converging: what is left to go [K] on a
  log scale against the orbit, a line per case, and the tolerance;
- the log: every stage, orbit and sizing step with its time, which can
  be copied or exported as a text file.

The events come from ``thermal.progress`` (the engine reports them from
the worker); :meth:`SolveMonitor.on_event` takes them on the GUI thread.
After the solve the monitor keeps its record until the next one: the
page's **Solve log** button shows it again.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QSizePolicy, QSplitter,
                               QVBoxLayout, QWidget)

from ..thermal import progress
from .app_shell import RunProgressStrip, clock_text
from .data_table import DataTable, Row
from .theme import SPACE, TOKENS, current_theme, mono_font, on_change, palettes, set_role, ui_font
from .widgets import set_off_reason

#: The states of a case in the monitor's table, as it says them, with the status icon of each.
QUEUED, RUNNING, SOLVED, FAILED, CANCELLED = "Queued", "Running", "Solved", "Failed", "Cancelled"
_MARKS = {SOLVED: ("circle-check", "status.normal", "status.normal.text"),
          FAILED: ("octagon-alert", "status.critical", "status.critical.text"),
          RUNNING: ("circle-dot", "accent", "text.primary"),
          CANCELLED: ("circle-stop", "text.muted", "text.secondary")}
HEADERS = ("Case", "State", "Now", "Orbits", "Left to go [K]", "Sizing steps", "Time [s]")
_NUMERIC = (3, 4, 5, 6)
_CANCEL_TIP = "Stop the solve at its next step (an orbit, a heater-sizing step). The cases already solved are kept."


@dataclass
class CaseProgress:
    """What the monitor knows of one case."""

    name: str
    state: str = QUEUED
    stage: str = ""
    residuals: list[float] = field(default_factory=list)  # [K] what was left to go after each orbit
    tolerance_k: float | None = None
    sizing_steps: int = 0
    started_s: float | None = None  # [s] since the solve started
    ended_s: float | None = None
    error: str = ""

    def seconds(self, now_s: float) -> float | None:
        if self.started_s is None:
            return None
        return (self.ended_s if self.ended_s is not None else now_s) - self.started_s


def _stamp(seconds: float) -> str:
    """ "01:02.5": minutes and seconds since the solve started."""
    minutes, rest = divmod(max(seconds, 0.0), 60.0)
    return f"{int(minutes):02d}:{rest:04.1f}"


def estimate_fraction(cases: list[CaseProgress], now_s: float) -> float | None:
    """The share of the solve done (0 to 1): the cases done, plus the
    running case's time over the mean time of the cases done. None when
    that says nothing: before a case is done, and once the running case has
    taken 95 % of that mean (a case that needs many more orbits, such as a
    heater cycling slowly, would read "99 %, a second left" for minutes)."""
    if not cases:
        return None
    done = [c for c in cases if c.state in (SOLVED, FAILED) and c.seconds(now_s) is not None]
    if not done:
        return None
    mean = sum(c.seconds(now_s) for c in done) / len(done)
    running = next((c for c in cases if c.state == RUNNING), None)
    part = 0.0
    if running is not None and mean > 0.0:
        part = (running.seconds(now_s) or 0.0) / mean
        if part > 0.95:
            return None
    return min((len(done) + part) / len(cases), 1.0)


class ConvergenceChart(QWidget):
    """The periodic start converging: what is left to go [K] after each
    orbit, on a log scale, a line per case in the categorical palette, the
    tolerance a dashed line, and a legend. Painted from the theme's tokens
    (it repaints on a theme change)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(140)  # [px]
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.series: list[tuple[str, list[float]]] = []
        self.tolerance_k: float | None = None
        self.setAccessibleName("Convergence of the orbit-periodic start")
        on_change(self._on_theme)

    def _on_theme(self, _mode: str) -> None:
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802 -- Qt's name
        return QSize(360, 180)

    def set_series(self, series: list[tuple[str, list[float]]], tolerance_k: float | None) -> None:
        self.series = [(name, list(values)) for name, values in series if values]
        self.tolerance_k = tolerance_k
        self.setToolTip(self.text())
        self.update()

    def text(self) -> str:
        """The chart in words (its tooltip and accessible description)."""
        if not self.series:
            return "No orbit of a periodic start yet."
        parts = [f"{name}: {len(values)} orbits" + (f", {values[-1]:.3g} K left" if math.isfinite(values[-1]) else "")
                 for name, values in self.series]
        if self.tolerance_k is not None:
            parts.append(f"tolerance {self.tolerance_k:g} K")
        return "; ".join(parts)

    def paintEvent(self, _event) -> None:  # noqa: N802 -- Qt's name
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setFont(ui_font("caption"))
        metrics = painter.fontMetrics()
        text_ink = QColor(TOKENS["text.secondary"])
        left, top = metrics.horizontalAdvance("1e+00") + SPACE["sm"], SPACE["sm"]
        legend_h = metrics.height() + SPACE["xs"]
        bottom = metrics.height() + SPACE["sm"] + legend_h
        plot = QRectF(left, top, max(self.width() - left - SPACE["sm"], 10), max(self.height() - top - bottom, 10))
        painter.setPen(QPen(QColor(TOKENS["border.strong"]), 1))
        painter.drawLine(plot.bottomLeft(), plot.bottomRight())
        painter.drawLine(plot.bottomLeft(), plot.topLeft())
        values = [v for _name, series in self.series for v in series if v > 0.0 and math.isfinite(v)]
        if self.tolerance_k:
            values.append(self.tolerance_k)
        painter.setPen(text_ink)
        if not values:
            painter.drawText(plot, Qt.AlignmentFlag.AlignCenter, "No orbit of a periodic start yet")
            painter.end()
            return
        low = math.floor(math.log10(min(values)))
        high = math.ceil(math.log10(max(values)))
        if high <= low:
            high = low + 1
        orbits = max([len(series) for _name, series in self.series] + [2])

        def point(orbit: int, value: float) -> QPointF:
            x = plot.left() + plot.width() * (orbit - 1) / max(orbits - 1, 1)
            y = plot.bottom() - plot.height() * (math.log10(max(value, 10.0 ** low)) - low) / (high - low)
            return QPointF(x, y)

        for decade in range(low, high + 1):  # the axis: a label per decade
            y = point(1, 10.0 ** decade).y()
            painter.drawText(QRectF(0, y - metrics.height() / 2, left - SPACE["xs"], metrics.height()),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"1e{decade:+03d}")
        painter.drawText(QRectF(plot.left(), plot.bottom() + 2, plot.width(), metrics.height()),
                         Qt.AlignmentFlag.AlignRight, f"orbit (1 to {orbits}); K left to go, log scale")
        if self.tolerance_k:
            pen = QPen(QColor(TOKENS["text.muted"]), 1, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            y = point(1, self.tolerance_k).y()
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
        colours = palettes.categorical(current_theme())
        x = plot.left()
        legend_y = self.height() - legend_h
        for k, (name, series) in enumerate(self.series):
            colour = QColor(colours[k % len(colours)])
            painter.setPen(QPen(colour, 2))
            path, drawing = QPainterPath(), False
            for orbit, value in enumerate(series, start=1):
                if not (math.isfinite(value) and value > 0.0):  # the first orbit has nothing to compare with
                    drawing = False
                    continue
                if drawing:
                    path.lineTo(point(orbit, value))
                else:
                    path.moveTo(point(orbit, value))
                    drawing = True
            painter.drawPath(path)
            painter.drawLine(QPointF(x, legend_y + legend_h / 2), QPointF(x + 14, legend_y + legend_h / 2))
            painter.setPen(text_ink)
            label = name
            painter.drawText(QPointF(x + 18, legend_y + metrics.ascent()), label)
            x += 18 + metrics.horizontalAdvance(label) + SPACE["md"]
        if self.tolerance_k:
            painter.setPen(QPen(QColor(TOKENS["text.muted"]), 1, Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(x, legend_y + legend_h / 2), QPointF(x + 14, legend_y + legend_h / 2))
            painter.setPen(text_ink)
            painter.drawText(QPointF(x + 18, legend_y + metrics.ascent()), f"tolerance {self.tolerance_k:g} K")
        painter.end()


class SolveMonitor(QWidget):
    """The Solve monitor (module docstring). ``cancel_requested``: Cancel;
    ``results_requested``: Show results."""

    cancel_requested = Signal()
    results_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.cases: list[CaseProgress] = []
        self.lines: list[str] = []  # the log, one line each
        self.running = False
        self.outcome = ""  # the last solve's ending, in words
        self.spacecraft = self.run_name = ""
        self.started_utc: datetime | None = None
        self._now_s = 0.0
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, SPACE["md"], 0, 0)
        layout.setSpacing(SPACE["md"])
        head = QHBoxLayout()
        head.setSpacing(SPACE["sm"])
        self.title_label = set_role(QLabel("No solve yet"), role="section-title")
        head.addWidget(self.title_label)
        self.strip = RunProgressStrip()  # the job: phase, bar, elapsed, time left, Cancel (as a run's)
        self.strip.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.strip.phase_label.setMaximumWidth(16777215)
        self.strip.cancel_requested.connect(self.cancel_requested)
        head.addWidget(self.strip, 1)
        self.outcome_label = set_role(QLabel(""), tone="secondary")
        self.outcome_label.setWordWrap(True)
        self.outcome_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        head.addWidget(self.outcome_label, 1)
        self.results_button = QPushButton("Show results")
        self.results_button.setToolTip("The temperatures, heat flows and the other tabs of the cases solved")
        self.results_button.clicked.connect(self.results_requested)
        head.addWidget(self.results_button)
        layout.addLayout(head)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(SPACE["sm"])
        left_layout.addWidget(set_role(QLabel("Cases"), role="section-title"))
        self.table = DataTable("No case yet. Press Solve.")
        left_layout.addWidget(self.table, 1)
        left_layout.addWidget(set_role(QLabel("Orbit-periodic start"), role="section-title"))
        self.chart = ConvergenceChart()
        left_layout.addWidget(self.chart, 1)
        split.addWidget(left)
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(SPACE["sm"])
        log_head = QHBoxLayout()
        log_head.setSpacing(SPACE["sm"])
        log_head.addWidget(set_role(QLabel("Log"), role="section-title"))
        log_head.addStretch(1)
        self.copy_button = QPushButton("Copy log")
        self.copy_button.setToolTip("Copy the whole log to the clipboard")
        self.copy_button.clicked.connect(self.copy_log)
        log_head.addWidget(self.copy_button)
        # Not "Save...": the page has one Save... (UI-44); a log of the solve is an export of it.
        self.export_button = QPushButton("Export log...")
        self.export_button.setToolTip("Write the log as a text file, with the spacecraft, the run and the time of "
                                      "the solve at its top")
        log_head.addWidget(self.export_button)
        right_layout.addLayout(log_head)
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setFont(mono_font("small"))
        self.log_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)  # never sideways
        self.log_view.setAccessibleName("Solve log")
        right_layout.addWidget(self.log_view, 1)
        # The log keeps its newest line in sight, also when re-wrapping on a resize grows it, until the user
        # scrolls up to read an older line; scrolling back to the end follows again.
        self._following = True
        bar = self.log_view.verticalScrollBar()
        bar.valueChanged.connect(self._log_scrolled)
        bar.rangeChanged.connect(self._log_grew)
        split.addWidget(right)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 1)
        layout.addWidget(split, 1)
        self._refresh()

    # -- a solve ----------------------------------------------------------------------------------------------

    def start(self, spacecraft: str, run_name: str, cases: list[str], size_heaters: bool) -> None:
        """A solve of ``cases`` of ``spacecraft`` on ``run_name`` starts."""
        self.cases = [CaseProgress(name) for name in cases]
        self.lines = []
        self.log_view.clear()  # a new solve, a new log
        self._following = True
        self.running = True
        self.outcome = ""
        self.spacecraft, self.run_name = spacecraft, run_name
        self.started_utc = datetime.now(timezone.utc)
        self._now_s = 0.0
        on = f" on {run_name}" if run_name else ""
        self.title_label.setText(f"Solving {spacecraft}{on}")
        count = len(cases)
        self.strip.start(f"Starting: {count} case{'' if count == 1 else 's'}")
        self.strip.cancel_button.setToolTip(_CANCEL_TIP)
        self._log(0.0, f"solve of {spacecraft}{on}: {count} case{'' if count == 1 else 's'} "
                       f"({', '.join(cases)}); heater sizing {'on' if size_heaters else 'off'}")
        self._refresh()

    def _case(self, name: str) -> CaseProgress | None:
        return next((c for c in self.cases if c.name == name), None)

    def on_event(self, event: progress.Event) -> None:
        """One event of the solve (``thermal.progress.Event``)."""
        self._now_s = event.elapsed_s
        case = self._case(event.case) if event.case else None
        if event.kind == progress.CASE_START and case is not None:
            case.state, case.started_s, case.stage = RUNNING, event.elapsed_s, "starting"
        elif event.kind == progress.CASE_DONE and case is not None:
            case.state, case.ended_s, case.stage = SOLVED, event.elapsed_s, ""
        elif event.kind == progress.CASE_FAILED and case is not None:
            case.state, case.ended_s, case.stage, case.error = FAILED, event.elapsed_s, "", event.message
        elif event.kind == progress.ORBIT and case is not None:
            case.residuals.append(float(event.residual_k))
            case.tolerance_k = event.tolerance_k
            case.stage = f"periodic start, orbit {event.orbit}"
        elif event.kind == progress.SIZING and case is not None:
            case.sizing_steps += 1
            case.stage = f"sizing {event.heater}, step {case.sizing_steps}"
        elif event.kind == progress.STAGE and case is not None:
            case.stage = event.message
        where = f"{event.case}: " if event.case and event.kind != progress.CASE_START else ""
        self._log(event.elapsed_s, where + event.message)
        self._refresh()

    def finish(self, outcome: str) -> None:
        """The solve ended; ``outcome`` says how ("Solved 4 cases in 3:46")."""
        self.running = False
        for case in self.cases:
            if case.state in (QUEUED, RUNNING):
                case.state, case.stage = CANCELLED, ""
                if case.started_s is not None:
                    case.ended_s = self.strip.elapsed_s()
        self.outcome = outcome
        self._log(self.strip.elapsed_s(), outcome)
        self.strip.finish()
        self.title_label.setText(f"Solve of {self.spacecraft}" + (f" on {self.run_name}" if self.run_name else ""))
        self._refresh()

    def cancelling(self) -> None:
        self.strip.cancelling()
        self._log(self.strip.elapsed_s(), "Cancel asked for: stopping at the next step")
        self._refresh()

    def elapsed_s(self) -> float:
        return self.strip.elapsed_s()

    # -- showing ------------------------------------------------------------------------------------------------

    def _log_scrolled(self, value: int) -> None:
        self._following = value >= self.log_view.verticalScrollBar().maximum() - 4

    def _log_grew(self, _low: int, high: int) -> None:
        if self._following:
            self.log_view.verticalScrollBar().setValue(high)

    def _log(self, seconds: float, text: str) -> None:
        line = f"[{_stamp(seconds)}] {text}"
        self.lines.append(line)
        self.log_view.appendPlainText(line)

    def phase(self) -> str:
        """The job now, in a few words: "Case 2 of 4, hot: periodic start, orbit 5"."""
        running = next((c for c in self.cases if c.state == RUNNING), None)
        if running is None:
            return "Preparing the geometry and the fluxes" if self.running else self.outcome
        index = self.cases.index(running) + 1
        return f"Case {index} of {len(self.cases)}, {running.name}: {running.stage}"

    def _rows(self) -> list[Row]:
        rows = []
        for case in self.cases:
            seconds = case.seconds(self._now_s if self.running else self.strip.elapsed_s())
            cells = (case.name, case.state, case.stage if case.state == RUNNING else case.error,
                     str(len(case.residuals)) if case.residuals else "",
                     f"{case.residuals[-1]:.3g}" if case.residuals and math.isfinite(case.residuals[-1]) else "",
                     str(case.sizing_steps) if case.sizing_steps else "",
                     f"{seconds:.1f}" if seconds is not None else "")
            tips = {2: case.error} if case.error else {}
            mark = _MARKS.get(case.state)
            rows.append(Row(cells, tooltips=tips, marks={1: mark} if mark else {},
                            muted=frozenset({1}) if case.state == QUEUED else frozenset()))
        return rows

    def _refresh(self) -> None:
        self.table.set_table(HEADERS, self._rows(), numeric=_NUMERIC, stretch=2)
        tolerance = next((c.tolerance_k for c in self.cases if c.tolerance_k is not None), None)
        self.chart.set_series([(c.name, c.residuals) for c in self.cases], tolerance)
        if self.running:
            self.strip.set_phase(self.phase())
            fraction = estimate_fraction(self.cases, self._now_s)
            if fraction is not None:
                self.strip.set_fraction(fraction)
            elif self.strip.remaining_s() is not None or self.strip.bar.maximum() > 0:
                self.strip.set_busy()  # the estimate no longer holds: say nothing rather than mislead
        self.strip.setVisible(self.running)
        self.outcome_label.setVisible(not self.running and bool(self.outcome))
        self.outcome_label.setText(self.outcome)
        solved = any(c.state == SOLVED for c in self.cases)
        set_off_reason(self.results_button, solved, "Off: no case is solved yet.")
        has_log = bool(self.lines)
        set_off_reason(self.copy_button, has_log, "Off: the log is empty until a solve starts.")
        set_off_reason(self.export_button, has_log, "Off: the log is empty until a solve starts.")

    def log_text(self) -> str:
        """The log as text, with what it is a log of at the top."""
        started = self.started_utc.strftime("%Y-%m-%dT%H:%M:%SZ") if self.started_utc else ""
        head = [f"# Thermal solve of {self.spacecraft}" + (f" on {self.run_name}" if self.run_name else ""),
                f"# Started {started}" if started else "# Not started"]
        if self.outcome:
            head.append(f"# {self.outcome}")
        return "\n".join(head + self.lines) + "\n"

    def copy_log(self) -> None:
        QGuiApplication.clipboard().setText(self.log_text())

    def export_log(self, path: Path) -> Path:
        path = Path(path)
        path.write_text(self.log_text(), encoding="utf-8")
        return path


def outcome_text(solved: int, failed: list[tuple[str, str]], cancelled: bool, seconds: float, total: int) -> str:
    """How a solve ended, in one sentence: "Solved 4 cases in 3:46.",
    "Solved 3 of 4 cases in 2:10; hot failed: ...", "Cancelled after 1 of 4 cases (0:40)."."""
    took = clock_text(seconds)
    if cancelled:
        return f"Cancelled after {solved} of {total} case{'' if total == 1 else 's'} ({took})."
    if not failed:
        return f"Solved {solved} case{'' if solved == 1 else 's'} in {took}."
    which = "; ".join(f"{name} failed: {why}" for name, why in failed)
    return f"Solved {solved} of {total} cases in {took}; {which}."
