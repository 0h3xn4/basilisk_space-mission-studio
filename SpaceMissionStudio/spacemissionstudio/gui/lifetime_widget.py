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

"""The "End of life" tab: when does a spacecraft come down, and does it
meet the disposal rules? Wraps :func:`engine.lifetime.end_of_life` --
from the scenario's start or the end of the last run, optionally after a
deorbit burn -- computed on a background thread (a few seconds)."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QThread, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from . import copy_as_script, export_log, trace_affordance
from .analysis_staleness import NOT_CURRENT, StaleAnalysisBanner, scenario_key
from .background_threads import start_detached
from .badges import MUTED, SUCCESS, WARNING, set_badge
from .feedback import report
from .calculation_panel import Explanation
from .chained_inputs_panel import ChainedInputsPanel
from .flow_layout import CappedColumn
from .lifetime_sweep_section import nice_ticks as _nice_ticks
from .scenario_explainer_widget import _clear_layout, _stat_tile
from .theme import CONTENT_MAX_WIDTH_PX, PALETTE, SERIES_COLORS, set_role
from .value_sheet import FoldSection, NoteList
from .widgets import ComboBox, EmptyState, NumberField, finish_form, set_off_reason

_FROM_START = "Start of scenario"
_FROM_LAST_RUN = "End of last run"
_NO_ESTIMATE = "Off: there is no estimate to export. Press Estimate lifetime first."


class _LifetimeWorker(QThread):
    finished_ok = Signal(object)  # engine.lifetime.EndOfLife
    failed = Signal(str)

    def __init__(self, scenario, spacecraft_name, result, deorbit_perigee_km, max_years, forecast_percentile=50.0,
                 parent=None, drag_coeff=None, propellant_kg=None):
        super().__init__(parent)
        self._args = (scenario, spacecraft_name, result, deorbit_perigee_km, max_years, forecast_percentile,
                      drag_coeff, propellant_kg)

    def run(self) -> None:
        try:
            from ..engine import lifetime
        except ImportError as exc:
            self.failed.emit(f"Basilisk is not installed/built ({exc}) – the lifetime uses its atmosphere model.")
            return
        scenario, name, result, perigee_km, max_years, percentile, drag_coeff, propellant_kg = self._args
        try:
            self.finished_ok.emit(lifetime.end_of_life(scenario, name, result, perigee_km, max_years,
                                                       forecast_percentile=percentile, drag_coeff=drag_coeff,
                                                       propellant_kg=propellant_kg))
        except lifetime.LifetimeError as exc:
            self.failed.emit(str(exc))
        except (Exception, SystemExit) as exc:  # noqa: BLE001 -- shown in the tab, never a crashed thread
            self.failed.emit(f"lifetime estimate failed: {exc}")


class AltitudeChart(QWidget):
    """Perigee and apogee altitude against years, with the 5- and 25-year
    marks and the re-entry altitude. The two altitudes take the first two
    categorical colours (data, not the accent: UI audit B10); the axis
    title carries the unit."""

    AXIS_TITLE = "Altitude [km]"

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._data = None  # (years, perigee_km, apogee_km, reentry_km, horizon_years)
        self.setMinimumHeight(220)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def sizeHint(self) -> QSize:
        return QSize(480, 260)

    def set_data(self, years, perigee_km, apogee_km, reentry_km: float, horizon_years: float,
                 rule_years=(5.0, 25.0)) -> None:
        """``rule_years``: the disposal rules' years, marked where they fit."""
        self._data = (list(years), list(perigee_km), list(apogee_km), reentry_km, horizon_years)
        self._rule_years = tuple(rule_years)
        self.update()

    def clear(self) -> None:
        self._data = None
        self.update()

    @staticmethod
    def legend_entries() -> list[tuple[str, str, Qt.PenStyle]]:
        """(name, colour, line style) of each line the chart draws, in the
        theme in use: perigee and apogee in the categorical palette's first
        two slots, the re-entry altitude dotted in the muted text colour."""
        return [("Perigee altitude", SERIES_COLORS[0], Qt.PenStyle.SolidLine),
                ("Apogee altitude", SERIES_COLORS[1], Qt.PenStyle.SolidLine),
                ("Re-entry altitude", PALETTE["text_muted"], Qt.PenStyle.DotLine)]

    def paintEvent(self, event) -> None:  # noqa: N802 -- Qt override
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), QColor(PALETTE["surface"]))
        if not self._data or len(self._data[0]) < 2:
            painter.end()
            return
        years, perigee, apogee, reentry_km, horizon = self._data
        # Scaled to the decay itself (a 3-month lifetime squeezed against a
        # 25-year axis is unreadable); the rule marks show when they fit,
        # and the badges above always say whether each rule is met.
        span_years = years[-1] * 1.05 if years[-1] > 0.0 else 1.0
        top_km = max(apogee) * 1.04
        bottom_km = min(reentry_km, min(perigee)) * 0.9
        title_height = float(painter.fontMetrics().height())  # [px] the axis title's line above the plot
        plot = QRectF(52.0, title_height + 6.0, self.width() - 64.0, self.height() - 34.0 - title_height)

        def point(year, km):
            return QPointF(plot.left() + plot.width() * year / span_years,
                           plot.bottom() - plot.height() * (km - bottom_km) / (top_km - bottom_km))

        axis_pen = QPen(QColor(PALETTE["border"]))
        painter.setPen(axis_pen)
        painter.drawRect(plot)
        text_pen = QPen(QColor(PALETTE["text_muted"]))
        for km in _nice_ticks(bottom_km, top_km):
            y = point(0.0, km).y()
            painter.setPen(axis_pen)
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            painter.setPen(text_pen)
            painter.drawText(QRectF(0.0, y - 8.0, plot.left() - 6.0, 16.0),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{km:g}")
        tick_unit = 1.0 / 12.0 if span_years < 1.0 else 1.0  # [year] months for a short decay
        for year in (tick * tick_unit for tick in _nice_ticks(0.0, span_years / tick_unit)):
            x = point(year, bottom_km).x()
            painter.setPen(text_pen)
            painter.drawText(QRectF(x - 30.0, plot.bottom() + 4.0, 60.0, 16.0), Qt.AlignmentFlag.AlignHCenter,
                             f"{year * 12.0:g} mo" if span_years < 1.0 else f"{year:g} y")
        painter.drawText(QRectF(4.0, 0.0, plot.right(), title_height), Qt.AlignmentFlag.AlignLeft, self.AXIS_TITLE)

        # the disposal-rule marks and the re-entry altitude
        rule_pen = QPen(QColor(PALETTE["warning"]))
        rule_pen.setStyle(Qt.PenStyle.DashLine)
        for mark, label in ((years_mark, f"{years_mark:g} y") for years_mark in getattr(self, "_rule_years", ())):
            if mark <= span_years:
                x = point(mark, bottom_km).x()
                painter.setPen(rule_pen)
                painter.drawLine(QPointF(x, plot.top()), QPointF(x, plot.bottom()))
                painter.drawText(QRectF(x + 3.0, plot.top() + 2.0, 40.0, 14.0), Qt.AlignmentFlag.AlignLeft, label)
        reentry_pen = QPen(QColor(PALETTE["text_muted"]))
        reentry_pen.setStyle(Qt.PenStyle.DotLine)
        painter.setPen(reentry_pen)
        y = point(0.0, reentry_km).y()
        painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))

        legend_x = plot.right() - 150.0
        entries = self.legend_entries()
        for row, (label, color, style) in enumerate(entries):
            y = plot.top() + 12.0 + 16.0 * row
            pen = QPen(QColor(color))
            pen.setWidthF(2.0)
            pen.setStyle(style)
            painter.setPen(pen)
            painter.drawLine(QPointF(legend_x, y), QPointF(legend_x + 18.0, y))
            painter.setPen(text_pen)
            painter.drawText(QRectF(legend_x + 24.0, y - 8.0, 120.0, 16.0), Qt.AlignmentFlag.AlignVCenter, label)
        for series, color in ((apogee, entries[1][1]), (perigee, entries[0][1])):
            path = QPainterPath(point(years[0], series[0]))
            for year, km in zip(years[1:], series[1:]):
                path.lineTo(point(year, km))
            pen = QPen(QColor(color))
            pen.setWidthF(2.0)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(path)
        painter.end()


class LifetimeWidget(QWidget):
    """``calculation_requested(Explanation)``: Show calculation was chosen."""

    calculation_requested = Signal(object)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._end_of_life = None  # the estimate shown
        self._scenario = None
        self._last_run = None  # (scenario, ResultSet) of the last completed run
        self._worker: _LifetimeWorker | None = None
        self._computed_key = None  # scenario_key of the editor's scenario the estimate shown was computed for
        self._computed_run = None  # the run it started from (End of last run), else None
        self._computed_name = ""  # the spacecraft of the estimate started last
        self._badges = []  # (badge, rule label, verdict kind, verdict text) of the estimate shown

        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.spacecraft_combo = ComboBox()
        form.addRow("Spacecraft", self.spacecraft_combo)
        self.from_combo = ComboBox()
        self.from_combo.addItems([_FROM_START, _FROM_LAST_RUN])
        self.from_combo.setToolTip("End of last run: its final orbit, with the propellant left.")
        form.addRow("From", self.from_combo)
        deorbit_row = QHBoxLayout()
        self.deorbit_check = QCheckBox("Lower perigee to")
        self.deorbit_check.setToolTip("One retrograde burn at apogee with the orbit thruster.")
        # A number field like every other (UI audit UI-26).
        self.deorbit_perigee_spin = NumberField("km", 130.0, 2000.0, decimals=0, value=250.0)
        self.deorbit_perigee_spin.setToolTip("The perigee the burn lowers the orbit to.")
        self.deorbit_check.toggled.connect(lambda on: set_off_reason(
            self.deorbit_perigee_spin, on, "Off: no deorbit burn. Tick Lower perigee to, to plan one."))
        set_off_reason(self.deorbit_perigee_spin, False, "Off: no deorbit burn. Tick Lower perigee to, to plan one.")
        deorbit_row.addWidget(self.deorbit_check)
        deorbit_row.addWidget(self.deorbit_perigee_spin)
        deorbit_row.addStretch(1)
        form.addRow("Deorbit burn", deorbit_row)
        self._activity_items = [("50th percentile (AD10 end of life)", 50.0), ("95th percentile", 95.0),
                                ("5th percentile", 5.0)]
        self.activity_combo = ComboBox()
        for label, _value in self._activity_items:
            self.activity_combo.addItem(label)
        self.activity_combo.setToolTip("NASA MSFC's predicted solar activity past the observations. "
                                       "ESA AD10 Sec. 5.9: 50th for end of life.")
        form.addRow("Solar activity", self.activity_combo)
        # The first item's coefficient is lifetime.default_drag_coeff (_apply_defaults).
        self._drag_items = [("", 2.2), ("The spacecraft's own", None)]  # [-]
        self.drag_combo = ComboBox()
        for label, _value in self._drag_items:
            self.drag_combo.addItem(label)
        form.addRow("Drag coefficient", self.drag_combo)
        self.horizon_spin = NumberField("years", 1.0, 100.0, decimals=0, value=30.0)
        form.addRow("Look ahead", self.horizon_spin)
        # The propellant at the start, edited before computing (Phase 8b): in place of the run's or the scenario's.
        propellant_row = QHBoxLayout()
        self.propellant_check = QCheckBox("Set to")
        self.propellant_check.setToolTip("Use this propellant at the start of the decay in place of what the last "
                                         "run left (or the scenario's); the calculation records it as edited")
        self.propellant_spin = NumberField("kg", 0.0, 1.0e5, decimals=3)
        self.propellant_spin.setToolTip("The propellant at the start of the decay.")
        self.propellant_check.toggled.connect(lambda on: set_off_reason(
            self.propellant_spin, on, "Off: the estimate uses the propellant that the last run left, "
                                      "or the scenario's. Tick Set to, to give another value."))
        set_off_reason(self.propellant_spin, False, "Off: the estimate uses the propellant that the last run "
                                                    "left, or the scenario's. Tick Set to, to give another value.")
        propellant_row.addWidget(self.propellant_check)
        propellant_row.addWidget(self.propellant_spin)
        propellant_row.addStretch(1)
        form.addRow("Propellant at the start", propellant_row)
        settings = QWidget()  # the settings at a form's width; the plot above keeps the page's
        settings.setLayout(form)
        form.setContentsMargins(0, 0, 0, 0)
        settings.setMaximumWidth(CONTENT_MAX_WIDTH_PX)
        inputs = QWidget()
        inputs_layout = CappedColumn(CONTENT_MAX_WIDTH_PX, inputs)
        inputs_layout.setContentsMargins(0, 0, 0, 0)
        inputs_layout.addWidget(settings)
        # What the estimate takes from the last run, before it computes (Phase 8b).
        self.chain_panel = ChainedInputsPanel()
        self.chain_panel.setMaximumWidth(CONTENT_MAX_WIDTH_PX)
        inputs_layout.addWidget(self.chain_panel)
        # The inputs fold away under the results (UI audit UI-10): the results come first.
        self.inputs = FoldSection("Inputs", inputs, folded=False)
        self.from_combo.currentIndexChanged.connect(lambda _index: self._show_chain())
        self.spacecraft_combo.currentIndexChanged.connect(lambda _index: self._show_chain())

        button_row = QHBoxLayout()
        self.compute_button = QPushButton("Estimate lifetime")
        self.compute_button.clicked.connect(self.compute)
        button_row.addWidget(self.compute_button)
        self.status_label = QLabel("")
        set_role(self.status_label, tone="secondary")
        self.status_label.setWordWrap(True)
        button_row.addWidget(self.status_label, 1)
        self.calculation_button = QPushButton("Show calculation")
        self.calculation_button.setToolTip("How the lifetime, the mass, the ballistic coefficient, the burn and each "
                                           "rule's verdict were computed")
        self.calculation_button.setEnabled(False)
        self.calculation_button.clicked.connect(self.show_calculation)
        button_row.addWidget(self.calculation_button)
        # The estimate as JSON, as `lifetime --out` writes it (Phase 9a): inputs, model, results with their
        # traces, the decay curve, the warnings and the provenance.
        self.export_button = QPushButton("Export JSON...")
        self.export_button.setToolTip("Write this estimate as JSON: its inputs, rules, results with how each was "
                                      "computed, the decay curve and the provenance")
        self.export_button.setEnabled(False)
        self.export_button.clicked.connect(self._on_export)
        button_row.addWidget(self.export_button)
        self.copy_script_button = copy_as_script.button(self, self.script_text)
        layout.addLayout(copy_as_script.row(button_row, self.copy_script_button))
        # Computed for an earlier version of the scenario (audit 2026-12, HF-02): said above the result.
        self.stale_banner = StaleAnalysisBanner("Estimate lifetime")
        self.stale_banner.rerun_requested.connect(self.compute)
        layout.addWidget(self.stale_banner)

        # Before an estimate: the empty state, not an empty plot box (UI audit UI-10).
        self.empty_state = EmptyState("No lifetime estimate yet", "Estimate lifetime follows the orbit's decay "
                                      "under drag from the start of the scenario or the end of the last run, with "
                                      "the inputs below.", compact=True)
        layout.addWidget(self.empty_state)
        self.results = QWidget()
        results = QVBoxLayout(self.results)
        results.setContentsMargins(0, 0, 0, 0)
        self.tiles_row = QHBoxLayout()
        results.addLayout(self.tiles_row)
        self.badges_row = QHBoxLayout()
        results.addLayout(self.badges_row)
        self.notes_label = NoteList("warning")
        results.addWidget(self.notes_label)
        self.chart = AltitudeChart()
        results.addWidget(self.chart, 1)
        hint = QLabel("Orbit-averaged drag with the scenario's atmosphere and space weather. "
                      "See User Manual, chapters 15 and 17.")
        hint.setWordWrap(True)
        set_role(hint, role="caption")
        results.addWidget(hint)
        self.results.setVisible(False)
        layout.addWidget(self.results, 1)
        layout.addWidget(self.inputs)
        # The lifetime at several altitudes in one action (template recreatability TR-04).
        from .lifetime_sweep_section import AltitudeSweepSection

        self.sweep_section = AltitudeSweepSection(self.spacecraft_combo.currentText, self.sweep_options)
        self.sweep_section.calculation_requested.connect(self.calculation_requested)
        self.spacecraft_combo.currentIndexChanged.connect(lambda _index: self.sweep_section.spacecraft_changed())
        layout.addWidget(self.sweep_section)
        # The preliminary re-entry casualty estimate from the 3D model (model analyses, Phase D).
        from .reentry_section import ReentrySection

        self.reentry_section = ReentrySection()
        layout.addWidget(self.reentry_section)
        finish_form(self)  # choices and numbers at their widths, one label column (UI audit UI-26)
        self._defaults = None  # the configuration's defaults the controls were last set to
        self._apply_defaults(None)
        self._update_from_choices()

    # -- inputs -------------------------------------------------------------

    def _apply_defaults(self, scenario) -> None:
        """Set the controls to the defaults in effect for ``scenario``
        (``lifetime.default_*``, config.parameters), when those differ from
        the ones last applied: a project file's defaults show, and an edit
        elsewhere in the scenario leaves the user's choices alone."""
        from ..engine import lifetime as lt

        defaults = tuple(lt.rule(name, scenario) for name in ("default_drag_coeff", "default_forecast_percentile",
                                                              "default_horizon_years", "default_deorbit_perigee_km"))
        if defaults == self._defaults:
            return
        self._defaults = defaults
        drag_coeff, percentile, horizon_years, perigee_km = defaults
        self._drag_items[0] = (f"{drag_coeff:g} (AD10 end of life)" if drag_coeff == 2.2  # [-] AD10 Sec. 5.2
                               else f"{drag_coeff:g} (the project's default)", drag_coeff)
        self.drag_combo.setItemText(0, self._drag_items[0][0])
        self.drag_combo.setCurrentIndex(0)
        self.drag_combo.setToolTip(f"lifetime.default_drag_coeff: Cd {drag_coeff:g}. ESA AD10 Sec. 5.2: Cd 2.2 at "
                                   "end of life (3.0 in operations).")
        self.activity_combo.setCurrentIndex([value for _label, value in self._activity_items].index(percentile))
        self.horizon_spin.setValue(horizon_years)
        self.deorbit_perigee_spin.setValue(perigee_km)

    def set_scenario(self, scenario) -> None:
        """The editor's current scenario (None while it does not validate)."""
        self._scenario = scenario
        if scenario is not None:
            self._apply_defaults(scenario)
        current = self.spacecraft_combo.currentText()
        names = [sc.name for sc in scenario.spacecraft] if scenario is not None else []
        if names != [self.spacecraft_combo.itemText(i) for i in range(self.spacecraft_combo.count())]:
            self.spacecraft_combo.clear()
            self.spacecraft_combo.addItems(names)
            if current in names:
                self.spacecraft_combo.setCurrentText(current)
        self._update_from_choices()
        self._apply_staleness()
        self.sweep_section.set_scenario(scenario)

    def sweep_options(self) -> dict:
        """The page's choices that the altitude sweep takes: the look ahead
        [year], the solar activity percentile and the drag coefficient."""
        return {"max_years": self.horizon_spin.value(),
                "forecast_percentile": self._activity_items[self.activity_combo.currentIndex()][1],
                "drag_coeff": self._drag_items[self.drag_combo.currentIndex()][1]}

    def set_last_run(self, scenario, result) -> None:
        """The scenario and results of the run that just finished."""
        self._last_run = (scenario, result) if scenario is not None and result is not None else None
        self._update_from_choices()
        self._apply_staleness()

    def is_stale(self) -> bool:
        """Whether the estimate shown was computed for an earlier version
        of the scenario, or from an earlier run than the last one."""
        if self._end_of_life is None or self._computed_key is None:
            return False
        if scenario_key(self._scenario) != self._computed_key:
            return True
        return self._computed_run is not None and (self._last_run is None or self._last_run[1] is not self._computed_run)

    def _apply_staleness(self) -> None:
        """The banner and the rule badges for the estimate shown (HF-02):
        a stale verdict reads "not current", never "met"."""
        stale = self.is_stale()
        if stale:
            self.stale_banner.show_stale(scenario_valid=self._scenario is not None)
        else:
            self.stale_banner.hide()
        for badge, label, kind, verdict in self._badges:
            badge.setText(f"{label}: {NOT_CURRENT if stale else verdict}")
            set_badge(badge, MUTED if stale else kind)
        set_off_reason(self.export_button, self._end_of_life is not None and not stale,
                       "Off: the estimate is not current. Estimate lifetime again first." if stale else _NO_ESTIMATE)

    def _update_from_choices(self) -> None:
        last_run_index = self.from_combo.findText(_FROM_LAST_RUN)
        item = self.from_combo.model().item(last_run_index)
        if item is not None:
            item.setEnabled(self._last_run is not None)
        if self._last_run is None and self.from_combo.currentText() == _FROM_LAST_RUN:
            self.from_combo.setCurrentText(_FROM_START)
        self.compute_button.setEnabled(self._worker is None and self.spacecraft_combo.count() > 0)
        self._show_chain()

    def _show_chain(self) -> None:
        """From the end of the last run: what the estimate takes from it,
        and whether the scenario changed since (``engine.chained_inputs``)."""
        name = self.spacecraft_combo.currentText()
        if self.from_combo.currentText() != _FROM_LAST_RUN or self._last_run is None or not name:
            self.chain_panel.clear()
            return
        from ..engine import chained_inputs

        run_scenario, result = self._last_run
        started = getattr(getattr(result, "provenance", None), "run_started_utc", "")
        heading = "From the end of the last run"
        try:
            quantities = chained_inputs.lifetime_inputs(run_scenario, result, name)
        except Exception as exc:  # noqa: BLE001 -- said here; the estimate gives the same reason
            self.chain_panel.show_inputs(heading, (), error=str(exc), started=started)
            return
        self.chain_panel.show_inputs(heading, quantities, chained_inputs.changed_since(run_scenario, self._scenario),
                                     started=started)

    # -- computing ----------------------------------------------------------

    def compute(self) -> None:
        name = self.spacecraft_combo.currentText()
        from_last_run = self.from_combo.currentText() == _FROM_LAST_RUN and self._last_run is not None
        scenario, result = self._last_run if from_last_run else (self._scenario, None)
        if scenario is None or not name:
            return
        if from_last_run and name not in {sc.name for sc in scenario.spacecraft}:
            self._show_error(f"{name} was not in the last run")
            return
        perigee_km = self.deorbit_perigee_spin.value() if self.deorbit_check.isChecked() else None
        self._computed_for = scenario  # its rules mark the result (_show)
        self._computed_key = scenario_key(self._scenario)  # the editor's scenario (HF-02)
        self._computed_run = result
        self._computed_name = name
        self._worker = _LifetimeWorker(scenario, name, result, perigee_km, self.horizon_spin.value(),
                                       self._activity_items[self.activity_combo.currentIndex()][1],  # no parent (K-44)
                                       drag_coeff=self._drag_items[self.drag_combo.currentIndex()][1],
                                       propellant_kg=self.propellant_spin.value() if self.propellant_check.isChecked()
                                       else None)
        self._worker.finished_ok.connect(self._show)
        self._worker.failed.connect(self._show_error)
        self._worker.finished.connect(self._worker_done)
        self.status_label.setText("Estimating...")
        self._update_from_choices()
        start_detached(self._worker)

    def export_record(self, path) -> Path:
        """The estimate shown as JSON at ``path`` (``engine.analysis_records.lifetime_record``)."""
        from ..engine import analysis_records

        end = self._end_of_life
        scenario = getattr(self, "_computed_for", None) or self._scenario
        options = end.options
        record = analysis_records.lifetime_record(scenario, self.spacecraft_combo.currentText(), end,
                                                  options["max_years"], options["forecast_percentile"],
                                                  options["drag_coeff"], options["deorbit_perigee_km"],
                                                  options.get("propellant_kg"))
        return analysis_records.write(Path(path), record)

    def script_text(self) -> str | None:
        """The estimate shown as a Python program (Copy as script): the
        scenario's values, its run when the estimate starts from the end
        of the last run, and ``api.lifetime`` with the estimate's options."""
        from ..engine.analysis_script import Figure, analysis_script, value

        end = self._end_of_life
        scenario = getattr(self, "_computed_for", None) or self._scenario
        if end is None or scenario is None:
            return None
        arguments = {"spacecraft": value(self._computed_name)}
        if end.from_end_of_run:
            arguments["result"] = "result"
        arguments.update({key: value(item) for key, item in end.options.items()})
        figures = [Figure("Lifetime [year]", "found.lifetime.lifetime_years"),
                   Figure("Re-entry (UTC)", "found.lifetime.reentry_utc"),
                   Figure("Re-entered within the look-ahead", "found.lifetime.reentered")]
        if end.deorbit is not None:
            figures.append(Figure("Deorbit burn delta-V [m/s]", "found.deorbit.delta_v_m_s"))
        return analysis_script("the lifetime estimate", scenario, getattr(scenario, "_base_dir", None),
                               "api.lifetime", arguments, figures, run=scenario if end.from_end_of_run else None)

    def _on_export(self) -> None:
        if self._end_of_life is None:
            return
        name, _ = QFileDialog.getSaveFileName(self, "Export the lifetime estimate", "lifetime.json", "JSON (*.json)")
        if not name:
            return
        path = Path(name) if Path(name).suffix == ".json" else Path(name).with_suffix(".json")
        try:
            self.export_record(path)
        except OSError as exc:
            report(self, f"Could not write {path}: {exc}")
            return
        export_log.record("lifetime_json", path)
        report(self, f"Exported the lifetime estimate to {path}", kind="success")

    def explanation(self) -> Explanation | None:
        if self._end_of_life is None:
            return None
        return _lifetime_explanation(self._end_of_life, self.spacecraft_combo.currentText())

    def show_calculation(self) -> None:
        explanation = self.explanation()
        if explanation is not None:
            self.calculation_requested.emit(explanation)

    def explanation_of(self, key: str) -> Explanation | None:
        """The estimate's explanation with its trace ``key`` first (a tile
        or a rule's badge, slice TR-R1a-15)."""
        explanation = self.explanation()
        if explanation is None or self._end_of_life is None:
            return None
        return explanation.starting_with(self._end_of_life.traces.get(key))

    def _trace(self, widget: QWidget, key: str, icon_shown: bool = True) -> None:
        if self._end_of_life is not None and key in self._end_of_life.traces:
            trace_affordance.install(widget, lambda: self.explanation_of(key), self.calculation_requested.emit,
                                     icon_shown=icon_shown)

    def _add_tile(self, tile: QWidget, key: str) -> None:
        """A tile of the estimate, with How was this computed? on the trace ``key``."""
        if self._end_of_life is not None and key in self._end_of_life.traces:
            tile.setFocusPolicy(Qt.FocusPolicy.StrongFocus)  # Ctrl+Shift+I reaches it from the keyboard
        self._trace(tile, key)
        self.tiles_row.addWidget(tile)

    def _worker_done(self) -> None:
        self._worker = None
        self._update_from_choices()

    def current_lifetime(self, name: str) -> str | None:
        """The lifetime of the estimate shown, as its tile says it ("4.2
        years", "> 25.0 years"), when it is spacecraft ``name``'s and current
        (the Orbit area's Overview, workspaces review O-1); None otherwise."""
        end = self._end_of_life
        if end is None or self._computed_name != name or self._worker is not None or self.is_stale():
            return None
        result = end.lifetime
        if result.reentered:
            return _years_text(result.lifetime_years)
        return f"> {result.horizon_years or end.options.get('max_years') or self.horizon_spin.value():.1f} years"

    def wait_for_worker(self, timeout_ms: int = 120000) -> None:
        """Blocks until a running estimate finishes (tests, shutdown). A
        running altitude sweep (minutes) is cancelled first; it ends after
        the step under way."""
        if self._worker is not None:
            self._worker.wait(timeout_ms)
        self.reentry_section.wait_for_worker(timeout_ms)
        self.sweep_section.cancel()
        self.sweep_section.wait_for_worker(timeout_ms)

    def _show_error(self, message: str) -> None:
        self.status_label.setText(message)
        self._clear_results()

    def _clear_results(self) -> None:
        self._end_of_life = None
        self._badges = []
        self.stale_banner.hide()
        self.calculation_button.setEnabled(False)
        set_off_reason(self.export_button, False, _NO_ESTIMATE)
        set_off_reason(self.copy_script_button, False, _NO_ESTIMATE)
        _clear_layout(self.tiles_row)
        _clear_layout(self.badges_row)
        self.notes_label.set_notes([])
        self.chart.clear()
        self.results.setVisible(False)
        self.empty_state.setVisible(True)

    def _show(self, end_of_life) -> None:
        from ..engine import lifetime as lt

        scenario = getattr(self, "_computed_for", None)
        self._clear_results()
        self._end_of_life = end_of_life
        self.empty_state.setVisible(False)
        self.results.setVisible(True)
        self.calculation_button.setEnabled(bool(end_of_life.traces))
        self.export_button.setEnabled(True)
        set_off_reason(self.copy_script_button, True, _NO_ESTIMATE)
        result = end_of_life.lifetime
        self.status_label.setText("From the end of the last run" if end_of_life.from_end_of_run
                                  else "From the start of the scenario")
        horizon_years = result.horizon_years or self.horizon_spin.value()  # [year] can stop at the data's end
        if result.reentered:
            self._add_tile(_stat_tile("Re-entry", f"{result.reentry_utc:%Y-%m-%d}"), "lifetime")
            self._add_tile(_stat_tile("Lifetime", _years_text(result.lifetime_years)), "lifetime")
        else:
            end_utc = result.start_utc + timedelta(days=horizon_years * 365.25)
            self._add_tile(_stat_tile("Re-entry", f"after {end_utc:%Y-%m}"), "lifetime")
            self._add_tile(_stat_tile("Lifetime", f"> {horizon_years:.1f} years"), "lifetime")
        self._add_tile(_stat_tile("Mass", f"{end_of_life.mass_kg:.1f} kg"), "mass")
        plan = end_of_life.deorbit
        if plan is not None:
            self._add_tile(_stat_tile("Deorbit burn", f"{plan.delta_v_m_s:.1f} m/s, {plan.propellant_kg:.2f} kg"),
                           "deorbit")
        self.tiles_row.addStretch(1)

        for years, label, key in lt.disposal_rules(scenario):
            unknown = not result.known(years)
            met = result.meets(years)
            verdict = 'not known' if unknown else 'met' if met else 'not met'
            badge = QLabel(f"{label}: {verdict}")
            kind = MUTED if unknown else SUCCESS if met else WARNING
            set_badge(badge, kind)
            self._badges.append((badge, label, kind, verdict))
            self._trace(badge, key, icon_shown=False)
            self.badges_row.addWidget(badge)
        self.badges_row.addStretch(1)

        notes = []
        if plan is not None and not plan.sufficient:
            notes.append(f"Not enough propellant for {plan.target_perigee_km:g} km: the "
                         f"{plan.propellant_available_kg:.2f} kg left lowers the perigee to {plan.perigee_km:.0f} km.")
        notes.extend(result.warnings)
        self.notes_label.set_notes(notes)
        self.chart.set_data([t / (365.25 * 86400.0) for t in result.time_s], result.perigee_altitude_km,
                            result.apogee_altitude_km, lt.rule("reentry_altitude_km", scenario), horizon_years,
                            [years for years, _label, _key in lt.disposal_rules(scenario)])
        self._apply_staleness()  # the scenario may have changed while it computed


def _lifetime_explanation(end_of_life, spacecraft_name: str) -> Explanation | None:
    """The lifetime's calculation first; the others are reached from it."""
    traces = dict(end_of_life.traces)
    first = traces.pop("lifetime", None)
    if first is None:
        return None
    return Explanation(f"End of Life: {spacecraft_name}", [first, *traces.values()])


def _years_text(years: float) -> str:
    return f"{years * 365.25:.0f} days" if years < 1.0 else f"{years:.1f} years"
