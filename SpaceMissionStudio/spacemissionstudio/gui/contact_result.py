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
"""The run and the numbers of the contact study selected on Scenario ›
Contact (``analyses.contact_study``, decisions MB-19 to MB-24).

**Run study** simulates the study in a worker, with Cancel. The section
then shows what it comes to, a drawing of one quantity over the time and
what the study says about itself. A result of another version of the
scenario reads "not current" until the study runs again (HF-02)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QThread, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QFileDialog, QGroupBox, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from ..analyses import contact_study
from . import copy_as_script, units
from .analysis_staleness import NOT_CURRENT, StaleAnalysisBanner, scenario_key
from .background_threads import start_detached
from .feedback import report
from .lifetime_sweep_section import nice_ticks
from .theme import PALETTE, SERIES_COLORS, set_role
from .value_sheet import NoteList, ValueSheet
from .widgets import ComboBox, connect_while_alive, set_off_reason

_RUN = "Run study"


class _ContactWorker(QThread):
    finished_ok = Signal(object)  # engine.contact.ContactResult
    failed = Signal(str)

    def __init__(self, scenario, name: str, parent=None):
        super().__init__(parent)
        self._scenario, self._name = scenario, name
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        try:
            self.finished_ok.emit(contact_study.contact_study(self._scenario, self._name, stop=lambda: self._cancelled))
        except ImportError as exc:
            self.failed.emit(f"Basilisk with MuJoCo is not installed ({exc}): the study runs its simulation.")
        except (Exception, SystemExit) as exc:  # noqa: BLE001 -- shown on the page, never a crashed thread
            self.failed.emit("cancelled" if self._cancelled else str(exc))


def first_touch(result) -> tuple[float, float] | None:
    """The time [s] around the first touch, with as much before and after
    it as it lasts, and at most 400 steps of a body that stays in contact.
    None without one."""
    if result.first_touch_s is None:
        return None
    pushing = np.linalg.norm(result.force_n, axis=1) > 0.0
    start = int(np.argmax(pushing))
    after = np.flatnonzero(~pushing[start:])
    end = start + int(after[0]) if len(after) else len(pushing) - 1
    steps = min(max(end - start, 5), 400)
    return float(result.t_s[max(start - steps, 0)]), float(result.t_s[min(start + 2 * steps, len(pushing) - 1)])


class ContactChart(QWidget):
    """One quantity of a study over the time [s], with a dashed line where
    the ports joined. One series: the first categorical colour, no legend."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._t = self._values = np.zeros(0)
        self._title, self._joined_at_s = "", None
        self.setMinimumHeight(200)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

    def sizeHint(self) -> QSize:
        return QSize(480, 220)

    def set_course(self, title: str, t_s, values, joined_at_s: float | None = None) -> None:
        self._title, self._t, self._values = title, np.asarray(t_s, dtype=float), np.asarray(values, dtype=float)
        self._joined_at_s = joined_at_s
        self.setAccessibleName(f"{title} over the time")
        self.update()

    def course(self) -> tuple:
        return self._t, self._values

    def _drawn(self, columns: int) -> tuple:
        """At most two points for a pixel column, the least and the largest: no short peak is lost."""
        count = len(self._t)
        if count <= 2 * columns:
            return self._t, self._values
        edges = np.linspace(0, count, columns + 1).astype(int)
        picked = sorted({start + int(find(self._values[start:end])) for start, end in zip(edges[:-1], edges[1:])
                         for find in (np.argmin, np.argmax)})
        return self._t[picked], self._values[picked]

    def paintEvent(self, event) -> None:  # noqa: N802 -- Qt override
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), QColor(PALETTE["surface"]))
        if len(self._t) < 2:
            painter.end()
            return
        start, end = float(self._t[0]), float(self._t[-1])  # [s]
        low, high = min(float(self._values.min()), 0.0), max(float(self._values.max()), 0.0)
        high += 0.05 * (high - low) or 1.0
        title_height = float(painter.fontMetrics().height())  # [px]
        plot = QRectF(62.0, title_height + 6.0, self.width() - 78.0, self.height() - 34.0 - title_height)  # [px]

        def point(t_s, value):
            return QPointF(plot.left() + plot.width() * (t_s - start) / (end - start),
                           plot.bottom() - plot.height() * (value - low) / (high - low))

        axis_pen, text_pen = QPen(QColor(PALETTE["border"])), QPen(QColor(PALETTE["text_muted"]))
        painter.setPen(axis_pen)
        painter.drawRect(plot)
        for value in nice_ticks(low, high):
            y = point(start, value).y()
            painter.setPen(axis_pen)
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            painter.setPen(text_pen)
            painter.drawText(QRectF(0.0, y - 8.0, plot.left() - 6.0, 16.0),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{value:.4g}")
        for t_s in nice_ticks(start, end):
            painter.drawText(QRectF(point(t_s, low).x() - 40.0, plot.bottom() + 4.0, 80.0, 16.0),
                             Qt.AlignmentFlag.AlignHCenter, f"{t_s:.5g} s")
        painter.drawText(QRectF(4.0, 0.0, plot.right(), title_height), Qt.AlignmentFlag.AlignLeft, self._title)
        line = QPen(QColor(SERIES_COLORS[0]))
        line.setWidthF(2.0)
        painter.setPen(line)
        painter.drawPolyline(QPolygonF([point(t_s, value) for t_s, value in zip(*self._drawn(max(int(plot.width()), 1)))]))
        if self._joined_at_s is not None and start <= self._joined_at_s <= end:
            joined = QPen(QColor(PALETTE["text_muted"]))
            joined.setStyle(Qt.PenStyle.DashLine)
            painter.setPen(joined)
            x = point(self._joined_at_s, low).x()
            painter.drawLine(QPointF(x, plot.top()), QPointF(x, plot.bottom()))
            left = x > plot.center().x()
            painter.drawText(QRectF(x - 84.0 if left else x + 4.0, plot.top() + 2.0, 80.0, 16.0),
                             Qt.AlignmentFlag.AlignRight if left else Qt.AlignmentFlag.AlignLeft, "Ports joined")
        painter.end()


class ContactResultSection(QGroupBox):
    """Run, Cancel and the numbers of the study shown (:meth:`show_study`)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Run and result", parent)
        self._scenario = None
        self._name = ""
        self._worker: _ContactWorker | None = None
        self._results: dict = {}  # study: (its ContactResult, scenario_key, the scenario)
        self._running = ("", None, None)  # (study, scenario_key, scenario) of the worker
        self._failure = ("", "")  # (study, what went wrong)
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        self.run_button = QPushButton(_RUN)  # secondary: the top bar's Run is the one accent
        self.run_button.clicked.connect(self._run_clicked)
        row.addWidget(self.run_button)
        self.csv_button = QPushButton("Save CSV...")
        self.csv_button.setToolTip("Write the positions, rates, force and distances of every step of this study as CSV.")
        self.csv_button.clicked.connect(self._save_clicked)
        row.addWidget(self.csv_button)
        row.addStretch(1)
        self.copy_script_button = copy_as_script.button(self, self.script_text)
        layout.addLayout(copy_as_script.row(row, self.copy_script_button))
        self.status_label = set_role(QLabel(""), tone="secondary")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        self.stale_banner = StaleAnalysisBanner(_RUN)
        self.stale_banner.rerun_requested.connect(self.run_study)
        layout.addWidget(self.stale_banner)
        self.body = QWidget()
        body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        self.sheet = ValueSheet("What the study gives")
        body.addWidget(self.sheet)
        picks = QHBoxLayout()
        picks.addWidget(QLabel("Show"))
        self.channel_combo = ComboBox()
        for key, title in contact_study.CHANNELS:
            self.channel_combo.addItem(title, userData=key)
        self.channel_combo.setToolTip("The quantity of the drawing.")
        self.channel_combo.currentIndexChanged.connect(self._draw)
        picks.addWidget(self.channel_combo)
        self.span_combo = ComboBox()
        self.span_combo.addItem("Whole study", userData=False)
        self.span_combo.addItem("First touch", userData=True)
        self.span_combo.setToolTip("The time of the drawing: a touch often lasts only some milliseconds.")
        self.span_combo.currentIndexChanged.connect(self._draw)
        picks.addWidget(self.span_combo)
        picks.addStretch(1)
        body.addLayout(picks)
        self.chart = ContactChart()
        body.addWidget(self.chart)
        self.notes = NoteList("warning")
        body.addWidget(self.notes)
        layout.addWidget(self.body)
        self._show()

    # -- what is shown -------------------------------------------------------------------------------------------
    @property
    def result(self):
        """The ContactResult of the study shown, or None."""
        return self._results.get(self._name, (None,))[0]

    def set_scenario(self, scenario) -> None:
        """The editor's scenario (None while it does not validate)."""
        self._scenario = scenario
        self._show()

    def show_study(self, name: str) -> None:
        """The study selected in the list; empty: none, and the section is hidden."""
        self._name = name
        self.setVisible(bool(name))
        self._show()

    def _off_reason(self) -> str:
        if self._worker is not None:
            return ""  # the button cancels
        if self._scenario is None or all(study.name != self._name for study in self._scenario.contact_studies):
            return "Off: the scenario has a problem. Fix it first."
        return ""

    def _show(self) -> None:
        running, reason = self._worker is not None, self._off_reason()
        self.run_button.setText("Cancel" if running else _RUN)
        self.run_button.setToolTip("Simulate the study: some seconds, up to minutes for a long or very stiff one.")
        set_off_reason(self.run_button, not reason, reason)
        result, key, _scenario = self._results.get(self._name, (None, None, None))
        stale = self.stale_banner.set_stale(key, self._scenario)
        self.body.setVisible(result is not None)
        no_result = "Off: the study has no result yet. Run it first."
        set_off_reason(self.csv_button, result is not None and not stale,
                       no_result if result is None else "Off: the result is not current. Run the study again.")
        copy_as_script.turn(self.copy_script_button, result is not None)
        self.status_label.setText(self._status(result))
        if result is None:
            return
        rows = contact_study.summary_rows(result)
        if stale:
            rows = [(label, NOT_CURRENT, "") for label, _value, _unit in rows]
        self.sheet.set_rows(units.display_rows(rows))
        self.notes.set_notes(list(result.notes))
        self._draw()

    def _status(self, result) -> str:
        if self._worker is not None:
            return f"{self._running[0]} is running..."
        if self._failure[0] == self._name:
            return self._failure[1]
        if result is None:
            return "This study has not run yet. It does not change the scenario's own runs."
        return f"{len(result.t_s) - 1} steps of {result.step_s * 1e3:.3g} ms."

    def _draw(self, *_args) -> None:
        result = self.result
        if result is None:
            return
        span = first_touch(result)
        set_off_reason(self.span_combo, span is not None, "Off: nothing touched in this study.")
        key = self.channel_combo.currentData()
        t_s, values = result.t_s, contact_study.channel(result, key)
        if span is not None and self.span_combo.currentData():
            inside = (t_s >= span[0]) & (t_s <= span[1])
            t_s, values = t_s[inside], values[inside]
        self.chart.set_course(self.channel_combo.currentText(), t_s, values, result.joined_at_s)

    # -- the run -------------------------------------------------------------------------------------------------
    def _run_clicked(self) -> None:
        if self._worker is not None:
            self.cancel()
            self.status_label.setText("Cancelling...")
        else:
            self.run_study()

    def run_study(self) -> None:
        """Start the study shown."""
        if self._worker is not None or not self._name or self._off_reason():
            return
        self._failure = ("", "")
        self._running = (self._name, scenario_key(self._scenario), self._scenario)
        self._worker = _ContactWorker(self._scenario, self._name)  # no parent (K-44)
        connect_while_alive(self._worker.finished_ok, self._done)
        connect_while_alive(self._worker.failed, self._failed)
        connect_while_alive(self._worker.finished, self._worker_done)
        self._show()
        start_detached(self._worker)

    def cancel(self) -> None:
        if self._worker is not None:
            self._worker.cancel()

    def wait_for_worker(self, timeout_ms: int = 600000) -> None:
        """Blocks until a running study ends (tests, shutdown)."""
        if self._worker is not None:
            self._worker.wait(timeout_ms)

    def _done(self, result) -> None:
        name, key, scenario = self._running
        self._results[name] = (result, key, scenario)

    def _failed(self, message: str) -> None:
        self._failure = (self._running[0], "Study cancelled." if message == "cancelled" else f"Could not run: {message}")

    def _worker_done(self) -> None:
        self._worker = None
        self._show()

    # -- files ---------------------------------------------------------------------------------------------------
    def _save_clicked(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save the contact study", f"{self._name}.csv", "CSV (*.csv)")
        if path:
            try:
                self.save(Path(path))
            except OSError as exc:
                report(self, f"Not saved: {exc}", kind="error")
            else:
                report(self, f"Saved {Path(path).name}", kind="success")

    def save(self, path: Path) -> Path:
        """Write the course of the study shown to ``path``."""
        path.write_text(contact_study.csv_text(self.result), encoding="utf-8", newline="")
        return path

    def script_text(self) -> str | None:
        """The study shown as a Python program (Copy as script)."""
        from ..engine.analysis_script import Figure, analysis_script, value

        result, _key, scenario = self._results.get(self._name, (None, None, None))
        if result is None:
            return None
        figures = [Figure("Touches [-]", "found.touches"), Figure("Largest force [N]", "found.peak_force_n"),
                   Figure("Impulse [N*s]", "found.impulse_n_s"), Figure("Ports joined [s]", "found.joined_at_s"),
                   Figure("Distance at the end [m]", "float(found.gap_m[-1])")]
        return analysis_script("the contact study", scenario, getattr(scenario, "_base_dir", None),
                               "contact_study.contact_study", {"name": value(self._name)}, figures,
                               prelude=["from spacemissionstudio.analyses import contact_study"])
