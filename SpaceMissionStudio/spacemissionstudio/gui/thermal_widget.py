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
"""The thermal page (Thermal › Solve, Results and Studies; also Run ›
Thermal and Results › Thermal, thermal coherence review S2): the thermal
analysis of a run (``thermal.analysis``) for
a spacecraft with a thermal model. **Solve** solves its cases on a
background thread (seconds per case; sizing the heaters takes longer).
The page then has a tab each (decision T-41) for the temperatures with a
node's operating and survival bands, a node's heat flows by kind with the
orbit-average heat flows, the summary per case with the margins, the
heaters and radiators, the 3D model in its temperatures, the studies and
the notes; the findings go to the Problems panel, with one line here.
Limit violations go to the Timeline, and Results › 3D View can colour the
spacecraft by a case's temperatures (``analysis_changed``). **Save...**,
the page's one save entry point (a menu, UI audit UI-44), writes the
record, the tables and series (CSV) and the plots (SVG and PNG), each
with its provenance, or the temperature plot shown alone.

The plots on screen are made at their view's size and in the theme
(decision T-40) by a worker (:class:`_PlotRenderer`), again when the view
is resized (once the size holds still) and when the theme changes. The
files keep the fixed 900 x 420 picture of T-31: ``temperature_svg`` and
``flow_svg`` are that text, made when they are read.

The screen plots can be read and zoomed (thermal review TH-10,
``svg_plot.SvgPlotView.set_frame``): a read-out of every value under the
pointer, a drag across the time axis zooms both plots into that span, a
legend entry hides or shows its line, a click on a line in the
all-nodes plot picks that node, eclipses are shaded, and the time axis can
count orbits. None of it changes the exported files."""

from __future__ import annotations

from pathlib import Path

import re

from PySide6.QtCore import QByteArray, QRectF, Qt, QThread, Signal
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import output_provenance
from . import copy_as_script, export_log, trace_affordance, units
from .badges import StatusBadge
from .data_table import DataTable, Row
from .feedback import report
from .svg_plot import SvgPlotView, render_image, render_size
from .background_threads import start_detached
from .theme import FIELD_WIDTH, ROW_HEIGHT, SPACE, current_theme, on_change, set_role
from .theme.svg_plot_style import svg_plot_style
from .thermal_monitor import SolveMonitor, outcome_text
from .value_sheet import NoteList, ValueSheet, ValueTable
from .widgets import ComboBox, EmptyState, TabWidget, connect_while_alive, own_tooltip, set_off_reason

_ALL_NODES = "All nodes"
_FLOW_PLOT_MIN_PX = 160  # [px] the heat-flow plot's least height: the table below takes the rest (UI audit UI-21)
_UNLIMITED_PX = 16777215  # [px] Qt's QWIDGETSIZE_MAX: no height limit
#: The tabs, in their order (T-41).
TABS = ("Temperatures", "Heat flows", "Summary", "Heaters and radiators", "3D model", "Studies", "Notes")
_DRAWING = "Drawing the plot..."


def _text(value) -> str:
    if value is None:
        return "–"  # a figure the analysis does not give (a node without limits has no margin)
    if isinstance(value, float):
        return f"{value:.4g}"
    return str(value)


# A key's unit as the window writes it: an energy in watt-hours "Wh", as everywhere else (units.shown("W*h")).
_UNITS = (("_wh", "Wh"), ("_m2", "m²"), ("_w", "W"), ("_c", "°C"), ("_k", "K"))


def heading(key: str) -> str:
    """A table column's heading from its record key: "cold_margin_k" ->
    "Cold margin [K]"."""
    for suffix, unit in _UNITS:
        if key.endswith(suffix):
            return f"{key[:-len(suffix)].replace('_', ' ').capitalize()} [{unit}]"
    return key.replace("_", " ").capitalize()


def _two_lines(text: str) -> str:
    """A heading with its unit on a second line ("Conduction\n[W]"), so a
    table of many numbers fits the page (UI audit UI-21)."""
    return text.replace(" [", "\n[")


# -- the parameters a study varies, by their labels (UI audit UI-30) ----------------------------------

#: A record kind of the thermal model (``kind[name]`` in a path) and its label.
_RECORD_KINDS = {"faces": "Face", "nodes": "Node", "conductors": "Conductor", "heat_pipes": "Heat pipe",
                 "dissipations": "Dissipation", "heaters": "Heater", "parameters": "Parameter"}
#: A field and its label and unit (the code's spelling; ``units.label`` shows it).
_FIELDS = {"absorptance": ("absorptance", "-"), "emissivity": ("emissivity", "-"),
           "mli_effective_emittance": ("MLI effective emittance", "-"),
           "conductance_w_k": ("conductance", "W/K"), "contact_coefficient_w_m2_k": ("contact coefficient", "W/(m²·K)"),
           "power_w": ("power", "W"), "capacitance_j_k": ("heat capacity", "J/K"),
           "solar_flux_w_m2": ("solar flux", "W/m²"), "planet_ir_w_m2": ("planetary infrared", "W/m²"),
           "albedo": ("albedo", "-"), "area_scale": ("area scale", "-"), "value": ("value", ""),
           "age_years": ("mission age of the optics", "year")}
_PATH = re.compile(r"^(?P<kind>\w+)(?:\[(?P<name>[^\]]*)\])?\.(?P<field>\w+)$")


def parameter_label(path: str) -> tuple[str, str]:
    """``(label, unit)`` of a thermal model parameter by its path, as a study
    shows it: "faces[array +y:+z].absorptance" -> ("Face array +y, side +z:
    absorptance", "-"), "environment.solar_flux_w_m2" -> ("Environment:
    solar flux", "W/m²"). The user's names stay as they are; a path this
    does not know is its own label, with no unit."""
    match = _PATH.match(path.strip())
    if match is None:
        return path, ""
    kind, name, field = match.group("kind"), match.group("name"), match.group("field")
    if kind == "environment" and name is None:
        owner = "Environment"
    elif kind in _RECORD_KINDS and name is not None:
        part, _sep, side = name.partition(":")
        owner = f"{_RECORD_KINDS[kind]} {part}" + (f", side {side}" if side else "")
    else:
        return path, ""
    text, unit = _FIELDS.get(field, (field.replace("_", " "), ""))
    return f"{owner}: {text}", unit


def parameter_text(path: str) -> str:
    """A parameter's label with its unit, as a list shows it ("Heater
    battery heater A: power [W]"; no unit for a dimensionless one)."""
    label, unit = parameter_label(path)
    return units.label(f"{label} [{unit}]") if unit else label


def _override_note(note: str) -> str:
    """A case's override as the window names it: "dissipations[avionics].power_w
    = 15.0" -> "Dissipation avionics: power set to 15.0"; anything else as it is."""
    path, sep, value = note.partition(" = ")
    if not sep or _PATH.match(path) is None or parameter_label(path)[0] == path:
        return note
    label, unit = parameter_label(path)
    value = "empty" if value in ("''", '""') else value.strip("'")
    shown = units.suffix(unit) if unit and unit != "-" else ""
    return f"{label} set to {value}{shown}"


def case_notes(cases) -> list[str]:
    """The cases' notes, each once (UI audit UI-07): a note several cases
    share names them together ("cold, cold safe mode: S 1322 W/m²; ...");
    a note that starts with its case's own name loses the repeat (the
    preset environment's note "nominal: ..." of the case nominal read
    "nominal: nominal: ..."); a preset's name of another case says so;
    units as the window writes them."""
    from ..thermal.cases import DEFAULT_CASES

    shared: dict[str, list[str]] = {}
    for case in cases:
        for note in case.notes:
            shared.setdefault(note, [])
            if case.name not in shared[note]:
                shared[note].append(case.name)
    notes = []
    for note, names in shared.items():
        head, sep, rest = note.partition(": ")
        if sep and head in names:
            note = rest
        elif sep and head in DEFAULT_CASES:
            note = f"the {head} environment, {rest}"
        notes.append(f"{', '.join(names)}: {units.in_text(_override_note(note))}")
    return notes


# -- a node's temperatures against its limits (UI audit UI-07) ---------------------------------------

#: status: (words, icon, icon ink, text ink)
_STATUS = {
    "below survival": ("Below survival", "octagon-alert", "status.critical", "status.critical.text"),
    "above survival": ("Above survival", "octagon-alert", "status.critical", "status.critical.text"),
    "below operating": ("Below operating", "triangle-alert", "status.caution", "status.caution.text"),
    "above operating": ("Above operating", "triangle-alert", "status.caution", "status.caution.text"),
    "within": ("Within limits", "circle-check", "status.normal", "status.normal.text"),
    "none": ("No limits", "circle-minus", "text.secondary", "text.secondary"),
}


def node_status(node) -> str:
    """A key of :data:`_STATUS` for a ``thermal.results.NodeSummary``: the
    worst of its range against the survival, then the operating limits
    (``thermal.results.limit_status``, which its trace names)."""
    from ..thermal.results import limit_status

    return limit_status(node)


def _range(limits) -> str:
    return "–" if limits is None else f"{limits[0]:g} to {limits[1]:g}"


def summary_rows(analysis) -> tuple[list[str], list[Row]]:
    """Run › Thermal › Summary: per case and node the extremes, the mean, the
    operating range, the margins and the status, a word behind its icon
    (never the colour alone)."""
    headers = ["Case", "Node", "Min [°C]", "Max [°C]", "Mean [°C]", "Operating [°C]", "Cold margin [K]",
               "Hot margin [K]", "Status"]
    rows = []
    for case in analysis.cases:
        for node in case.summary:
            words, mark, ink, text_ink = _STATUS[node_status(node)]
            cells = (case.name, node.name, _text(node.min_c), _text(node.max_c), _text(node.mean_c),
                     _range(node.operating_c), _text(node.cold_margin_k), _text(node.hot_margin_k), words)
            tip = f"Operating {_range(node.operating_c)} °C; survival {_range(node.survival_c)} °C"
            rows.append(Row(cells, tooltips={8: tip, 5: tip}, plain=frozenset({1, 8}),
                            marks={8: (mark, ink, text_ink)}))
    return [_two_lines(h) for h in headers], rows


def worst_case_rows(analysis) -> tuple[list[str], list[Row], list[int], list[str]]:
    """Run › Thermal › Summary, "Worst case per node" (thermal review R5,
    TH-05): per node the coldest and the hottest temperature over every
    case with the case that gives each, the predicted range (the
    uncertainty margin added; shown only with one), the operating range,
    the margins and the status of the predicted range, and the acceptance
    and qualification ranges when the model sets them. Returns the
    headings, the rows, the numeric columns and each column's key (for the
    trace of a cell)."""
    found = analysis.worst_cases()
    margin = any(item.uncertainty_k for item in found)
    acceptance = any(item.acceptance_c is not None for item in found)
    qualification = any(item.qualification_c is not None for item in found)
    columns = [("node", "Node"), ("min_c", "Coldest [°C]"), ("cold_case", "Cold case"), ("max_c", "Hottest [°C]"),
               ("hot_case", "Hot case")]
    if margin:
        columns.append(("predicted", "Predicted [°C]"))
    columns += [("operating", "Operating [°C]"), ("cold_margin_k", "Cold margin [K]"),
                ("hot_margin_k", "Hot margin [K]")]
    if acceptance:
        columns.append(("acceptance", "Acceptance [°C]"))
    if qualification:
        columns.append(("qualification", "Qualification [°C]"))
    columns.append(("status", "Status"))
    keys = [key for key, _ in columns]
    rows = []
    for item in found:
        words, mark, ink, text_ink = _STATUS[item.status]
        values = {"node": item.name, "min_c": _text(item.min_c), "cold_case": item.cold_case,
                  "max_c": _text(item.max_c), "hot_case": item.hot_case,
                  "predicted": f"{item.predicted_c[0]:.4g} to {item.predicted_c[1]:.4g}",
                  "operating": _range(item.operating_c), "cold_margin_k": _text(item.cold_margin_k),
                  "hot_margin_k": _text(item.hot_margin_k), "acceptance": _range(item.acceptance_c),
                  "qualification": _range(item.qualification_c), "status": words}
        status = keys.index("status")
        tip = (f"Operating {_range(item.operating_c)} °C; survival {_range(item.survival_c)} °C"
               + (f"; predicted range: computed range ± {item.uncertainty_k:g} K uncertainty margin"
                  if item.uncertainty_k else ""))
        rows.append(Row(tuple(values[key] for key in keys), tooltips={status: tip},
                        plain=frozenset({0, keys.index("cold_case"), keys.index("hot_case"), status}),
                        marks={status: (mark, ink, text_ink)}))
    numeric = [i for i, key in enumerate(keys) if key in ("min_c", "max_c", "cold_margin_k", "hot_margin_k")]
    return [_two_lines(h) for _, h in columns], rows, numeric, keys


def margins_text(analysis) -> str:
    """The line above the worst-case table: which margins apply."""
    margins = analysis.prepared.spacecraft.thermal.margins
    if margins is None or margins.is_default():
        return ("Over every case. No uncertainty margin: the margins and the status use the computed temperatures "
                "(Spacecraft › Thermal model › Solver › Margins).")
    parts = [f"uncertainty margin {margins.uncertainty_k:g} K"]
    if margins.acceptance_k is not None:
        parts.append(f"acceptance margin {margins.acceptance_k:g} K")
    if margins.qualification_k is not None:
        parts.append(f"qualification margin {margins.qualification_k:g} K")
    return ("Over every case, with the " + ", ".join(parts) + ". The margins and the status use the predicted "
            "range, the computed range widened by the uncertainty margin.")


def flight_rows(analysis) -> list[list[str]]:
    """Run › Thermal › Notes, "Where each case flies" (R6): per case its
    epoch, whether it flew the run or a pass of its own, its attitude and
    its beta range."""
    rows = []
    for case in analysis.cases:
        flight = getattr(case, "flight", None) or {}
        if not flight:
            continue
        rows.append([case.name, flight["epoch_utc"], "Own pass" if flight["own_pass"] else "The run",
                     flight["attitude"] or "–", f"{flight['beta_min_deg']:.1f}", f"{flight['beta_max_deg']:.1f}"])
    return rows


def _figures(value: float, figures: int = 3) -> str:
    """``value`` with ``figures`` significant figures, a trailing zero
    kept ("4.90e+03", not "4.9e+03"): one column, one number of figures."""
    return f"{value:#.{figures}g}".replace(".e", "e").rstrip(".")


def solution_rows(analysis) -> list[list[str]]:
    """Run › Thermal › Notes: per case how it started and the solution's
    checks, one value per cell (they were sentences, UI audit UI-07), each
    column with three significant figures."""
    rows = []
    for case in analysis.cases:
        solution = case.solution
        periodic = solution.periodic
        start = ("Initial temperatures" if periodic is None else
                 "Periodic" if periodic.converged else "Not periodic")
        rows.append([case.name, start, "–" if periodic is None else str(periodic.orbits),
                     _figures(abs(solution.energy_residual_j)), _figures(solution.energy_throughput_j),
                     "–" if solution.step_check_k is None else _figures(solution.step_check_k)])
    return rows


def write_png(svg: str, path, scale: float = 2.0) -> Path:
    """Render ``svg`` (thermal.plots) to a PNG at ``path``."""
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    size = renderer.defaultSize()
    image = QImage(int(size.width() * scale), int(size.height() * scale), QImage.Format.Format_ARGB32)
    image.fill(QColor("white"))
    painter = QPainter(image)
    renderer.render(painter, QRectF(0, 0, image.width(), image.height()))
    painter.end()
    if not image.save(str(path), "PNG"):
        raise OSError(f"could not write {path}")
    return Path(path)


class _Section(QWidget):
    """A titled part of a tab (:func:`_section`). ``wanted`` [px], when set,
    is the content's height it asks for (Heat flows' table: its rows)."""

    wanted = 0

    def sizeHint(self):  # noqa: N802 -- Qt's name
        hint = super().sizeHint()
        if self.wanted:
            hint.setHeight(self.title_label.sizeHint().height() + self.layout().spacing() + self.wanted)
        return hint


def _section(title: str, content: QWidget, note: QWidget | None = None) -> QWidget:
    """A titled part of a tab: its section title, then ``content``. A
    surface, not a frame (no group box)."""
    section = _Section()
    layout = QVBoxLayout(section)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(SPACE["sm"])
    title_label = set_role(QLabel(title), role="section-title")
    layout.addWidget(title_label)
    if note is not None:
        layout.addWidget(note)
    layout.addWidget(content, 1)
    section.title_label = title_label
    return section


def _page() -> tuple[QWidget, QVBoxLayout]:
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(0, SPACE["md"], 0, 0)
    layout.setSpacing(SPACE["md"])
    return page, layout


# The page's workers have no parent and run to their end on their own
# (background_threads.start_detached): a page deleted while its worker ran
# destroyed the running QThread, and Qt ended the process (SRelD K-44,
# Windows CI 2026-12-11, audit 2026-12 CQ-01).


class _ThermalWorker(QThread):
    """Solves the cases in the background, reporting what it does to the
    Solve monitor (``reported``: ``thermal.progress.Event``), each case as
    soon as it is solved (``case_solved``: the analysis so far) or failed
    (``case_failed``), and stopping at the next step after :meth:`cancel`
    (``cancelled``: the analysis of the cases solved before, or None)."""

    progress = Signal(str)
    reported = Signal(object)  # thermal.progress.Event (not "event": QObject.event is a method)
    case_solved = Signal(object)  # thermal.analysis.ThermalAnalysis of the cases solved so far
    case_failed = Signal(str, str)  # the case, why
    cancelled = Signal(object)  # the analysis of the cases solved before Cancel, or None
    finished_ok = Signal(object)  # thermal.analysis.ThermalAnalysis
    failed = Signal(str)

    def __init__(self, scenario, result, name, base_dir, size_heaters, parent=None):
        super().__init__(parent)
        self._args = (scenario, result, name, base_dir, size_heaters)
        self.case_names: list[str] | None = None  # the cases to solve (None: all)
        self._monitor = None
        self._cancel_asked = False

    def cancel(self) -> None:
        """Stop at the next step (thermal.progress: an orbit, a sizing step, a stage)."""
        self._cancel_asked = True
        if self._monitor is not None:
            self._monitor.cancel()

    def run(self) -> None:
        from ..thermal import analysis, progress

        scenario, result, name, base_dir, size_heaters = self._args
        partial = [None]

        def solved(found) -> None:
            partial[0] = found
            self.case_solved.emit(found)

        self._monitor = monitor = progress.Monitor(self.reported.emit)
        if self._cancel_asked:
            monitor.cancel()
        try:
            with progress.watching(monitor):
                self.finished_ok.emit(analysis.analyse(scenario, result, name, base_dir, case_names=self.case_names,
                                                       size_heaters=size_heaters, progress=self.progress.emit,
                                                       on_case=solved, on_failure=self.case_failed.emit))
        except progress.SolveCancelled:
            self.cancelled.emit(partial[0])
        except analysis.ThermalAnalysisError as exc:
            self.failed.emit(str(exc))
        except (Exception, SystemExit) as exc:  # noqa: BLE001 -- shown on the page, never a crashed thread
            self.failed.emit(f"thermal analysis failed: {exc}")


class _StudyWorker(QThread):
    """A sweep, a sensitivity or a Monte Carlo (thermal.sweeps) off the GUI thread."""

    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, job, parent=None):
        super().__init__(parent)
        self._job = job

    def run(self) -> None:
        try:
            self.finished_ok.emit(self._job())
        except (Exception, SystemExit) as exc:  # noqa: BLE001 -- shown on the page, never a crashed thread
            self.failed.emit(str(exc))


class _PlotRenderer(QThread):
    """The screen copies of the plots shown (T-40), off the GUI thread:
    each plot's SVG at its view's size in the theme's style, its picture
    (``svg_plot.render_image``) and its frame (``thermal.plots.Frame``,
    TH-10), with the reading options (:data:`PLOT_OPTIONS`)."""

    rendered = Signal(int, object)  # the request's number, {"temperature": (svg, QImage, Frame), "flow": ... or None}
    failed = Signal(int, str)

    def __init__(self, number: int, case, node: str | None, sizes: dict, ratio: float, mode: str, parent=None,
                 time_unit: str = "h", options: dict | None = None):
        super().__init__(parent)
        self._number, self._case, self._node, self._sizes, self._ratio, self._mode = (number, case, node, sizes,
                                                                                      ratio, mode)
        self._time_unit = time_unit  # thermal.plots.TIME_UNITS or "orbit": Settings > Plot units (UI audit B10)
        self._options = dict(PLOT_OPTIONS, **(options or {}))

    def run(self) -> None:
        from ..thermal import plots

        try:
            style = svg_plot_style(self._mode)
            node, options = self._node, self._options
            seconds = plots._x_axis(self._case, self._time_unit)[0]
            zoom = options["zoom_s"]
            shared = {"style": style, "time_unit": self._time_unit, "show_eclipses": options["eclipses"],
                      "x_range": None if zoom is None else (zoom[0] / seconds, zoom[1] / seconds)}
            size = render_size(self._sizes["temperature"])
            figure = plots.temperature_figure(self._case, [node] if node else None, node, size.width(),
                                              size.height(), hidden=options["hidden_nodes"], **shared)
            pictures = {"temperature": (figure.svg, render_image(figure.svg, size, self._ratio, style["background"]),
                                        figure.frame), "flow": None}
            if node:
                size = render_size(self._sizes["flow"])
                figure = plots.heat_flow_figure(self._case, node, size.width(), size.height(),
                                                hidden=options["hidden_kinds"], **shared)
                pictures["flow"] = (figure.svg, render_image(figure.svg, size, self._ratio, style["background"]),
                                    figure.frame)
        except Exception as exc:  # noqa: BLE001 -- a plot that cannot be drawn says so; the analysis stays
            self.failed.emit(self._number, str(exc))
            return
        self.rendered.emit(self._number, pictures)


#: The screen plots' reading options (TH-10): the time span zoomed into [s] (None: all), the nodes and the kinds of
#: heat flow hidden from their legend, eclipses shaded, and the time axis ("time" or "orbit").
PLOT_OPTIONS = {"zoom_s": None, "hidden_nodes": frozenset(), "hidden_kinds": frozenset(), "eclipses": True,
                "axis": "time"}
_AXES = {"Time": "time", "Orbits": "orbit"}  # the Time axis list's entries

def plots_period_known(case) -> bool:
    """The case knows its orbit period (the Orbits time axis can be used)."""
    import math

    from ..thermal import plots

    return math.isfinite(plots.period_s(case))


_NO_EDITOR = object()  # ThermalWidget._editor before set_scenario: no editor feeds the page


# Why the Spacecraft choice is off: {no run yet: ..., a run without a thermal model: ...} (VS-05).
_NO_SPACECRAFT_TIPS = {
    True: "Off: no run yet. Run the scenario, then pick the spacecraft to solve.",
    False: "Off: no spacecraft of this run has a thermal model. Add one (the spacecraft's Thermal model), then "
           "run again.",
}


class ThermalWidget(QWidget):
    """Run › Thermal."""

    events_changed = Signal(list)  # the thermal limit events of the analysis shown (engine.events.Event)
    monte_carlo_saved = Signal(str)  # the folder a thermal Monte Carlo was saved in (the Monte Carlo view opens it)
    analysis_changed = Signal(object, object)  # the analysis shown (or None) and the run's result it belongs to
    problems_changed = Signal()  # problem_rows() changed
    problems_requested = Signal()  # "Show in Problems": the main window shows the Problems panel
    show_in_3d_view = Signal(str)  # a case to show on Results › 3D View
    calculation_requested = Signal(object)  # "How was this computed?" (gui.calculation_panel.Explanation)
    run_requested = Signal()  # the empty state's Run (thermal review TH-08)
    thermal_model_requested = Signal(str)  # the empty state's "Edit thermal model": the spacecraft, or ""
    solve_state_changed = Signal(str, str)  # a status chip's state (app_shell.CHIP_STATES) and text, as a solve goes

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._scenario = self._result = self._base_dir = None
        self._run_name = ""  # "Run 4": the status line names the run solved on
        self._run_sha = None  # output_provenance.scenario_sha256_except_thermal of the run's scenario
        self._run_whole_sha: str | None = None  # output_provenance.scenario_sha256 of it, None until asked
        # The editor's scenario (set_scenario): None while it does not validate; _NO_EDITOR when no editor
        # feeds the page (a test, a script), and then the run's own scenario is solved.
        self._editor = _NO_EDITOR
        self._solvable = None  # the scenario Solve solves: the editor's when only thermal models differ (TH-01)
        self._off_reason = ""  # why Solve is off when the editor's scenario cannot be solved on the run
        self._edited = False  # the solvable scenario's thermal models differ from the run's
        self._solved_sha = None  # output_provenance.scenario_sha256 of the scenario the analysis shown solved
        self._solving_edited = self._solved_edited = False  # that scenario's thermal models were edited after the run
        self._stored_note = ""  # the analysis shown is a solve stored with its run (S6): when, and why out of date
        self.analysis = None
        self.study: dict | None = None  # the last sweep or sensitivity, kept over solves (TH-09)
        self._worker: _ThermalWorker | None = None
        self._study_worker: _StudyWorker | None = None
        self._study_result = None  # what a study's result goes to (set by _study)
        self._plot_worker: _PlotRenderer | None = None
        self._plot_number = 0  # the newest plot request; an older picture is dropped
        self._plot_pending = False  # a request came while the worker was busy
        self._export_cache: tuple = (None, "", "")  # (case and node, temperature SVG, heat-flow SVG) as the files
        self.plot_options = dict(PLOT_OPTIONS)  # how the screen plots are read (TH-10)
        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE["sm"])
        top = QHBoxLayout()
        top.setSpacing(SPACE["sm"])
        top.addWidget(QLabel("Spacecraft"))
        self.spacecraft_combo = ComboBox()
        self.spacecraft_combo.setSizeAdjustPolicy(ComboBox.SizeAdjustPolicy.AdjustToContents)
        self.spacecraft_combo.setMaximumWidth(FIELD_WIDTH["choice"])  # a drop-down list's width (UI audit UI-26)
        self.spacecraft_combo.setPlaceholderText("No run yet")  # off while empty (VS-05)
        self.spacecraft_combo.setEnabled(False)
        self.spacecraft_combo.setToolTip(_NO_SPACECRAFT_TIPS[True])
        self.spacecraft_combo.currentTextChanged.connect(lambda _name: self._clear())
        top.addWidget(self.spacecraft_combo)
        self.size_check = QCheckBox("Size the heaters")
        self.size_check.setChecked(True)
        self.size_check.setToolTip("Find each heater's least constant power that holds its 'on' temperature in "
                                   "every case (takes longer)")
        top.addWidget(self.size_check)
        self.solve_button = QPushButton("Solve")
        self.solve_button.setToolTip("Solve the thermal cases of the spacecraft's thermal model as the editor "
                                     "has it, on the orbit and attitude of the last run")
        self.solve_button.clicked.connect(self.solve)
        top.addWidget(self.solve_button)
        # Which cases Solve solves (TC-10): all, or those ticked here.
        self.cases_button = QPushButton("All cases")
        self.cases_button.setToolTip("The cases Solve solves: all of them, or only those ticked here")
        self.cases_menu = QMenu(self.cases_button)
        self.cases_menu.aboutToShow.connect(self._fill_cases_menu)
        self.cases_button.setMenu(self.cases_menu)
        self._skipped_cases: set[str] = set()  # cases the user unticked
        top.addWidget(self.cases_button)
        # One entry point for every file the page writes (UI audit UI-44): it had three buttons.
        self.save_button = QPushButton("Save...")
        self.save_button.setToolTip("Save the thermal analysis: everything to a folder, the temperature plot "
                                    "shown as SVG or PNG, or the case's network for another thermal tool, each with "
                                    "its provenance")
        self.save_menu = QMenu(self.save_button)
        self.save_menu.setToolTipsVisible(True)
        self.save_all_action = self.save_menu.addAction("Everything to a folder...")
        self.save_all_action.setToolTip("The record (thermal.json), the tables and series (CSV) and the plots (SVG "
                                        "and PNG), each with its provenance")
        self.save_all_action.triggered.connect(self._save_clicked)
        self.save_menu.addSeparator()
        self.save_svg_action = self.save_menu.addAction("Temperature plot as SVG...")
        self.save_svg_action.setToolTip("The temperature plot of the case and node shown, 900 x 420, with its "
                                        "provenance")
        self.save_svg_action.triggered.connect(lambda: self._save_plot("svg"))
        self.save_png_action = self.save_menu.addAction("Temperature plot as PNG...")
        self.save_png_action.setToolTip("The temperature plot of the case and node shown, 900 x 420 at twice the "
                                        "pixels, with its provenance")
        self.save_png_action.triggered.connect(lambda: self._save_plot("png"))
        self.save_menu.addSeparator()
        self.save_network_action = self.save_menu.addAction("Thermal network for other tools...")
        self.save_network_action.setToolTip("The network of the case shown for another thermal tool (thermal review "
                                            "R11): nodes, conductors and loads as CSV, an ESATAN-style and a "
                                            "SINDA-style deck")
        self.save_network_action.triggered.connect(self._save_network_clicked)
        self.save_button.setMenu(self.save_menu)
        top.addWidget(self.save_button)
        self.copy_script_button = copy_as_script.button(self, self.script_text)
        top.addStretch(1)
        self._toolbar = top  # add_tool_button: the window's Open in own window button goes last
        layout.addLayout(copy_as_script.row(top, self.copy_script_button))

        # The case and node every tab shows, then one short status line and the findings (UI audit UI-07, UI-44).
        status = QHBoxLayout()
        status.setSpacing(SPACE["sm"])
        self.choices = QWidget()
        choices = QHBoxLayout(self.choices)
        choices.setContentsMargins(0, 0, 0, 0)
        choices.setSpacing(SPACE["sm"])
        self.case_label = QLabel("Case")
        choices.addWidget(self.case_label)
        self.case_combo = ComboBox()
        self.case_combo.setSizeAdjustPolicy(ComboBox.SizeAdjustPolicy.AdjustToContents)
        self.case_combo.setMaximumWidth(FIELD_WIDTH["choice"])
        self.case_combo.setToolTip("The case the plots, the tables, the 3D model and the studies show")
        self.case_combo.currentTextChanged.connect(lambda _name: self._show_case())
        self.case_label.setBuddy(self.case_combo)
        choices.addWidget(self.case_combo)
        self.node_label = QLabel("Node")
        choices.addSpacing(SPACE["sm"])
        choices.addWidget(self.node_label)
        self.node_combo = ComboBox()
        self.node_combo.setSizeAdjustPolicy(ComboBox.SizeAdjustPolicy.AdjustToContents)
        self.node_combo.setMaximumWidth(FIELD_WIDTH["choice"])
        self.node_combo.setToolTip("All nodes, or one with its operating and survival ranges and its heat flows")
        self.node_combo.currentTextChanged.connect(lambda _name: self._show_plots())
        self.node_label.setBuddy(self.node_combo)
        choices.addWidget(self.node_combo)
        # How the plots are read (TH-10): on the Temperatures and Heat flows tabs only.
        self.plot_choices = QWidget()
        plot_row = QHBoxLayout(self.plot_choices)
        plot_row.setContentsMargins(SPACE["sm"], 0, 0, 0)
        plot_row.setSpacing(SPACE["sm"])
        self.axis_label = QLabel("Time axis")
        plot_row.addWidget(self.axis_label)
        self.axis_combo = ComboBox()
        self.axis_combo.addItems(list(_AXES))
        self.axis_combo.setSizeAdjustPolicy(ComboBox.SizeAdjustPolicy.AdjustToContents)
        self.axis_combo.setToolTip("The plots' time axis: time from the run's start, or orbits (time over the "
                                   "orbit period)")
        self.axis_combo.currentTextChanged.connect(self._on_axis_chosen)
        self.axis_label.setBuddy(self.axis_combo)
        plot_row.addWidget(self.axis_combo)
        self.eclipse_check = QCheckBox("Eclipses")
        self.eclipse_check.setChecked(True)
        self.eclipse_check.setToolTip("Shade the times the spacecraft is in the planet's shadow on the plots")
        self.eclipse_check.toggled.connect(lambda on: self._set_plot_option("eclipses", on))
        plot_row.addWidget(self.eclipse_check)
        self.zoom_out_button = QPushButton("Zoom out")
        self.zoom_out_button.setToolTip("Show the whole time span again (Esc or a double-click on a plot)")
        self.zoom_out_button.clicked.connect(lambda: self._set_plot_option("zoom_s", None))
        self.zoom_out_button.setVisible(False)
        plot_row.addWidget(self.zoom_out_button)
        choices.addWidget(self.plot_choices)
        status.addWidget(self.choices)
        self.status_label = set_role(QLabel(""), tone="secondary")
        self.status_label.setWordWrap(True)
        self.status_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        status.addWidget(self.status_label, 1)
        self.findings_label = StatusBadge("caution")  # the count behind its icon, never the colour alone
        status.addWidget(self.findings_label)
        self.problems_button = QPushButton("Show in Problems")  # a command: a framed button, not a link (UI-44)
        self.problems_button.setToolTip("Open the Problems panel (Ctrl+J): the thermal findings (limit violations, "
                                        "shading, the checks) are listed there")
        self.problems_button.clicked.connect(self.problems_requested.emit)
        status.addWidget(self.problems_button)
        self.log_button = QPushButton("Solve log")
        self.log_button.setToolTip("The Solve monitor of the last solve: its cases, the periodic start converging "
                                   "and the log of every step")
        self.log_button.clicked.connect(self.show_monitor)
        self.log_button.setVisible(False)
        status.addWidget(self.log_button)
        layout.addLayout(status)

        self.stack = QStackedWidget()
        self.empty_state = EmptyState("No thermal result", action="Edit thermal model")
        self.empty_state.button.setToolTip("The spacecraft's thermal model in the Scenario Editor")
        self.empty_state.button.clicked.connect(
            lambda: self.thermal_model_requested.emit(self.spacecraft_combo.currentText()))
        self.empty_run_button = self.empty_state.add_action("Run")
        self.empty_run_button.setToolTip("Run the scenario: Solve then solves its thermal model on that run")
        self.empty_run_button.clicked.connect(self.run_requested)
        self.stack.addWidget(self.empty_state)
        self.tabs = TabWidget()
        self.tabs.setObjectName("thermalViews")
        self.stack.addWidget(self.tabs)
        self.monitor = SolveMonitor()  # what a solve is doing (TC-01, TC-02), shown while it solves
        self.monitor.cancel_requested.connect(self.cancel_solve)
        self.monitor.results_requested.connect(self.show_results)
        self.monitor.export_button.clicked.connect(self._export_log_clicked)
        self.stack.addWidget(self.monitor)
        self._solve_failures: list[tuple[str, str]] = []  # (case, why) of the solve going or last done
        self._solve_total = 0
        layout.addWidget(self.stack, 1)
        self._build_temperatures()
        self._build_heat_flows()
        self._build_summary()
        self._build_heaters()
        self._build_model_view()
        self._build_studies()
        self._build_notes()
        self._install_traces()
        connect_while_alive(self.tabs.currentChanged, self._on_tab)  # sent when a page is deleted (K-44)
        on_change(self._on_theme_changed)
        self._clear()

    # -- "How was this computed?" (TR-R1b-06) ------------------------------------
    #: A column of the summary table and the trace of its node; an input's column (the operating range) gives
    #: the node's status.
    _SUMMARY_KEYS = {2: "min_c", 3: "max_c", 4: "mean_c", 6: "cold_margin_k", 7: "hot_margin_k", 8: "status"}

    def _install_traces(self) -> None:
        """The action on the summary, heat-flow, heater and radiator tables:
        the trace of the current cell's value (thermal.results' traces,
        TR-R1b-05)."""
        self.flows_table = self.tables["flows"][1]
        self.heaters_table = self.tables["heaters"][1]
        self.radiators_table = self.tables["radiators"][1]
        self._columns: dict[str, list] = {}  # a case table's column keys, as filled (case left out)
        trace_affordance.install(self.summary_table.view, self._summary_explanation, self.calculation_requested.emit,
                                 icon_shown=False)
        trace_affordance.install(self.worst_table.view, self._worst_explanation, self.calculation_requested.emit,
                                 icon_shown=False)
        for key in ("flows", "heaters", "radiators"):
            table = self.tables[key][1]
            trace_affordance.install(table.view, lambda key=key, table=table: self._case_explanation(key, table),
                                     self.calculation_requested.emit, icon_shown=False)

    @staticmethod
    def _cell(table: DataTable) -> tuple:
        index = table.view.currentIndex()
        if index.isValid():
            source = table.proxy.mapToSource(index)
            return source.row(), source.column()
        return table.chosen_row(), None

    def explanation(self, case, keys) -> object:
        """The explanation of the first of ``keys`` that ``case`` traces, with
        the case's other traces after it; None when none has one."""
        from .calculation_panel import Explanation

        if self.analysis is None or case is None:
            return None
        first = next((case.traces[key] for key in keys if key in case.traces), None)
        if first is None:
            return None
        return Explanation(f"Thermal: {self.analysis.spacecraft}, {case.name}",
                           [first] + [trace for trace in case.traces.values() if trace is not first])

    def _summary_explanation(self):
        if self.analysis is None:
            return None
        row, column = self._cell(self.summary_table)
        pairs = [(case, node) for case in self.analysis.cases for node in case.summary]
        if row is None or row >= len(pairs):
            return None
        case, node = pairs[row]
        base = f"node/{node.name}/"
        return self.explanation(case, [base + self._SUMMARY_KEYS.get(column, "status"), base + "status"])

    def _worst_explanation(self):
        """A cell of the worst-case table: the trace of the driving case's
        coldest or hottest temperature, margin or status (R5)."""
        if self.analysis is None:
            return None
        row, column = self._cell(self.worst_table)
        found = self.analysis.worst_cases()
        if row is None or row >= len(found):
            return None
        item = found[row]
        key = self._worst_keys[column] if column is not None and column < len(self._worst_keys) else "status"
        cold = key in ("min_c", "cold_case", "cold_margin_k") or (key == "status" and item.status.startswith("below"))
        case = self.analysis.case(item.cold_case if cold else item.hot_case)
        field = {"min_c": "min_c", "cold_case": "min_c", "max_c": "max_c", "hot_case": "max_c",
                 "cold_margin_k": "cold_margin_k", "hot_margin_k": "hot_margin_k"}.get(key, "status")
        base = f"node/{item.name}/"
        return self.explanation(case, [base + field, base + "status"])

    def _case_explanation(self, key: str, table: DataTable):
        """A cell of the heat-flow, heater or radiator table of the case shown."""
        case = self._case()
        columns = self._columns.get(key, [])
        row, column = self._cell(table)
        if case is None or row is None or not columns:
            return None
        if key == "flows":
            node = list(case.orbit_average)[row]
            name = columns[column] if column is not None and 0 < column < len(columns) else ""
            kind = name[:-2] if name.endswith("_w") else "solar"  # the node's column: its first flow
            return self.explanation(case, [f"flow/{node}/{kind}", f"flow/{node}/solar"])
        if key == "heaters":
            heater = case.heaters[row].name
            name = columns[column] if column is not None and column < len(columns) else ""
            return self.explanation(case, [f"heater/{heater}/{name}", f"heater/{heater}/orbit_average_w"])
        radiator = case.radiators[row].node
        name = columns[column] if column is not None and column < len(columns) else ""
        return self.explanation(case, [f"radiator/{radiator}/{name}", f"radiator/{radiator}/rejected_w"])

    # -- the tabs -----------------------------------------------------------------
    def add_tool_button(self, button: QWidget) -> None:
        """A button of the window's at the end of the page's top row (Open in
        own window: it moves with the page, gui.breakout)."""
        self._toolbar.addWidget(button)

    def _build_temperatures(self) -> None:
        page, layout = _page()
        self.temperature_plot = SvgPlotView("Temperatures", _DRAWING)
        self.temperature_plot.size_settled.connect(self._request_plots)
        self._connect_reading(self.temperature_plot, "hidden_nodes")
        self.temperature_plot.series_picked.connect(self._pick_node)
        layout.addWidget(self.temperature_plot, 1)
        self.temperature_page = page
        self.tabs.addTab(page, TABS[0])

    def _build_heat_flows(self) -> None:
        page, layout = _page()
        self.flow_plot = SvgPlotView("Heat flows", _DRAWING)
        self.flow_plot.size_settled.connect(self._request_plots)
        self._connect_reading(self.flow_plot, "hidden_kinds")
        # The plot takes what the table leaves, never less than its least height (UI audit UI-21).
        self.flow_plot.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Ignored)
        self.flow_plot.setMinimumHeight(_FLOW_PLOT_MIN_PX)
        layout.addWidget(self.flow_plot, 1)
        # One compact line until a node is picked, so the table below gets the room (UI audit UI-21).
        self.flow_empty = EmptyState("No node picked", "The plot shows the heat flows into one node, by kind: pick "
                                     "it in the Node list above.", compact=True)
        layout.addWidget(self.flow_empty, 0)
        self.tables: dict[str, tuple[QWidget, DataTable]] = {}
        table = DataTable("No heat flow in this case.")
        table.set_fit_width()
        self.tables["flows"] = (_section("Orbit-average heat flows [W] (positive in)", table), table)
        self.tables["flows"][0].title_label.setToolTip("A kind of heat flow that is zero for every node of the case "
                                                       "is hidden; the header's context menu shows it again")
        layout.addWidget(self.tables["flows"][0], 0)
        self.flow_page = page
        self.tabs.addTab(page, TABS[1])

    def _fit_flow_table(self) -> None:
        """Heat flows: the table asks to be as tall as its rows, and the plot
        takes what is left, never less than its least height (UI audit
        UI-21: the table showed two rows at 1280 x 720); short of room the
        table gives way first, down to two rows. With no plot shown, the
        table takes the tab."""
        section, table = self.tables["flows"]
        layout = self.flow_page.layout()
        view = table.view
        header = max(view.horizontalHeader().height(), view.horizontalHeader().sizeHint().height())
        table.setMinimumHeight(header + 2 * ROW_HEIGHT + 2 * view.frameWidth())
        if self.flow_plot.isHidden():
            layout.setStretchFactor(section, 1)
            section.wanted = 0
            table.setMaximumHeight(_UNLIMITED_PX)
        else:
            layout.setStretchFactor(section, 0)
            rows = sum(view.rowHeight(r) for r in range(table.row_count())) if table.row_count() else ROW_HEIGHT
            bar = view.horizontalScrollBar()
            section.wanted = header + rows + 2 * view.frameWidth() + (
                bar.sizeHint().height() if bar.maximum() > 0 else 0)
            table.setMaximumHeight(section.wanted)
        section.updateGeometry()

    def _build_summary(self) -> None:
        page, layout = _page()
        self.worst_table = DataTable("No case solved.")
        self.worst_table.set_fit_width()
        self.margins_label = set_role(QLabel(""), tone="secondary")
        self.margins_label.setWordWrap(True)
        self.worst_group = _section("Worst case per node", self.worst_table, self.margins_label)
        layout.addWidget(self.worst_group, 1)
        self._worst_keys: list[str] = []
        self.summary_table = DataTable("No case solved.")
        self.summary_table.set_fit_width()
        self.summary_group = _section("Summary per case", self.summary_table)
        layout.addWidget(self.summary_group, 1)
        # Thermal sensors that read a node (thermal review R14): shown only when the model ties one.
        table = DataTable("No thermal sensor reads a node in this case.")
        table.set_fit_width()
        self.tables["sensors"] = (_section("Thermal sensors on nodes, last orbit", table), table)
        self.tables["sensors"][0].title_label.setToolTip(
            "Each thermal sensor that the thermal model ties to a node: the node's temperature beside the sensor's "
            "own reading in the run, over the same time; the difference is node minus sensor")
        self.tables["sensors"][0].setVisible(False)
        layout.addWidget(self.tables["sensors"][0], 0)
        self.summary_page = page
        self.tabs.addTab(page, TABS[2])

    def _build_heaters(self) -> None:
        page, layout = _page()
        for key, title in (("heaters", "Heaters"), ("radiators", "Radiators")):
            table = DataTable(f"No {key} in this case.")
            table.set_fit_width()
            self.tables[key] = (_section(title, table), table)
            layout.addWidget(self.tables[key][0], 1)
        self.heaters_empty = EmptyState("No heaters or radiators",
                                        "The thermal model has no heater and no face marked as a radiator (Spacecraft "
                                        "› Thermal model).")
        layout.addWidget(self.heaters_empty, 1)
        self.heaters_page = page
        self.tabs.addTab(page, TABS[3])

    _COLOUR_MODES = ("Hottest over the run", "Coldest over the run", "Mean over the run", "At a time")

    def _build_model_view(self) -> None:
        """The 3D model in its temperatures: the thermal viewer with
        readouts (``gui.thermal_viewer``, slice S4; the banded map of
        decision TM-08). Its web view is made the first time the tab is
        shown. Its controls keep their names on this page (tests, the
        page's own code)."""
        from .thermal_viewer import ThermalViewer

        page, layout = _page()
        self.viewer = ThermalViewer()
        self.viewer.show_in_3d_view.connect(self.show_in_3d_view)
        self.viewer.export_requested.connect(self._save_map)
        self.model_group = self.viewer  # the tab's content (the name of 2.11.0's group)
        for name in ("colour_combo", "time_slider", "time_label", "view_3d_button", "map_bar", "bands_combo",
                     "auto_range_check", "range_low", "range_high", "palette_combo", "edges_check",
                     "save_map_button"):
            setattr(self, name, getattr(self.viewer, name))
        layout.addWidget(self.viewer, 1)
        self.model_page = page
        self.tabs.addTab(page, TABS[4])

    @property
    def model_view(self):
        """The viewer's ``gui.model_view_widget.ModelViewWidget`` (None until
        the tab is first shown)."""
        return self.viewer.model_view

    def set_time_cursor(self, cursor) -> None:
        """The 3D model's time bar follows and moves the app's time cursor."""
        self.viewer.set_time_cursor(cursor)

    def map_options(self) -> dict:
        """The banded map's options from its controls
        (``thermal_map.map_spec``'s keywords)."""
        return self.viewer.map_options()

    def temperature_map(self):
        """The ``thermal_map.TemperatureMap`` of the case shown by the
        colour mode (None without a case)."""
        return self.viewer.temperature_map()

    def _save_map(self) -> None:
        case = self._case()
        if case is None or self.model_view is None:
            return
        stem = f"thermal_{case.name}_temperature_map".replace(" ", "_").replace("/", "_")
        path, _ = QFileDialog.getSaveFileName(self, "Save the temperature map as PNG", f"{stem}.png", "PNG (*.png)")
        if path:
            self.save_map(Path(path))

    def save_map(self, path: Path) -> Path:
        """The temperature map shown, as a PNG picture, with its provenance."""
        from ..engine.analysis_records import _plain

        self.model_view.picture().save(str(path), "PNG")
        record = self._record()
        output_provenance.write_sidecar(path, dict(_plain(record["provenance"]), kind=record["kind"],
                                                   plot=path.stem, spacecraft=record["spacecraft"]))
        export_log.record("thermal", path)
        return path

    def _build_studies(self) -> None:
        """Sweeps, sensitivity and the thermal Monte Carlo of the case shown
        (thermal.sweeps, T-36): solved on the same fluxes, no new run. The
        parameter is chosen by its label from the thermal model's own
        (UI audit UI-30); "Other parameter" takes any path, as a case's
        overrides do."""
        page, layout = _page()
        self.studies_group = QWidget()
        studies = QVBoxLayout(self.studies_group)
        studies.setContentsMargins(0, 0, 0, 0)
        studies.setSpacing(SPACE["sm"])
        row = QHBoxLayout()
        row.setSpacing(SPACE["sm"])
        parameter_label_ = QLabel("Parameter")
        row.addWidget(parameter_label_)
        self.sweep_parameter = ComboBox()
        self.sweep_parameter.setMaximumWidth(FIELD_WIDTH["choice"])
        # Short enough not to widen the page (its own window on a small screen); a long label ends in
        # "…", the whole of it in the list and the tooltip.
        self.sweep_parameter.setMinimumContentsLength(12)
        self.sweep_parameter.currentIndexChanged.connect(lambda _index: self._parameter_chosen())
        parameter_label_.setBuddy(self.sweep_parameter)
        row.addWidget(self.sweep_parameter)
        self.sweep_path = QLineEdit()  # "Other parameter": a path, as in a case's overrides
        self.sweep_path.setPlaceholderText("environment.albedo")
        self.sweep_path.setToolTip("A parameter of the thermal model by its path, as in a case's overrides")
        self.sweep_path.setMaximumWidth(FIELD_WIDTH["choice"])
        self.sweep_path.setAccessibleName("Parameter path")
        row.addWidget(self.sweep_path, 1)
        values_label = QLabel("Values")
        row.addSpacing(SPACE["sm"])
        row.addWidget(values_label)
        self.sweep_values = QLineEdit()
        self.sweep_values.setPlaceholderText("0.1, 0.2, 0.3")
        self.sweep_values.setToolTip("The values to solve the case at, separated by commas, in the parameter's unit")
        self.sweep_values.setMaximumWidth(FIELD_WIDTH["number"])
        values_label.setBuddy(self.sweep_values)
        row.addWidget(self.sweep_values, 1)
        self.sweep_unit = set_role(QLabel(""), tone="secondary")
        row.addWidget(self.sweep_unit)
        self.sweep_button = QPushButton("Sweep")
        self.sweep_button.setToolTip("Solve the case at each value")
        self.sweep_button.clicked.connect(self.run_sweep)
        row.addWidget(self.sweep_button)
        row.addStretch(1)
        studies.addLayout(row)
        studies.addLayout(self._goal_seek_row())
        studies.addLayout(self._correlation_row())
        row = QHBoxLayout()
        row.setSpacing(SPACE["sm"])
        self.sensitivity_button = QPushButton("Sensitivity")
        self.sensitivity_button.setToolTip("Move each optic, conductance, dissipation, heater power, the sunlight and "
                                           "the infrared 10 % up and down, one at a time, and rank their effect")
        self.sensitivity_button.clicked.connect(self.run_sensitivity)
        row.addWidget(self.sensitivity_button)
        self.monte_carlo_button = QPushButton("Monte Carlo...")
        self.monte_carlo_button.setToolTip("Run the thermal model's Monte Carlo (its monte_carlo section) and show "
                                           "it in the Monte Carlo view")
        self.monte_carlo_button.clicked.connect(self._monte_carlo_clicked)
        row.addWidget(self.monte_carlo_button)
        row.addStretch(1)
        # Beside the study, not in Save...'s menu (UI-44 keeps that one to the page's own files).
        self.export_study_button = QPushButton("Export table as CSV...")
        self.export_study_button.setToolTip("The sweep or sensitivity table shown, with its provenance (thermal "
                                            "review TH-09); Save... › Everything to a folder writes it too")
        self.export_study_button.clicked.connect(self._save_study_clicked)
        self._enable_study_export(False)
        row.addWidget(self.export_study_button)
        studies.addLayout(row)
        self.study_label = set_role(QLabel(""), tone="secondary")
        self.study_label.setWordWrap(True)
        studies.addWidget(self.study_label)
        self.study_table = DataTable("No study yet.")
        self.study_table.set_fit_width()
        studies.addWidget(self.study_table, 1)
        self.study_empty = EmptyState("No study yet", "Sweep a parameter, rank the parameters by their effect, or "
                                      "run the thermal Monte Carlo of the case shown.")
        studies.addWidget(self.study_empty, 1)
        self._show_study_table(False)
        self._set_parameters([])
        layout.addWidget(self.studies_group, 1)
        self.studies_page = page
        self.tabs.addTab(page, TABS[5])

    def _goal_seek_row(self) -> QVBoxLayout:
        """Goal seek (thermal review R12): the value of the parameter
        chosen above, between two values, at which a node's highest,
        lowest or mean temperature reaches a target (thermal.goal_seek).
        Two rows, as the correlation's: in one, the page was 742 px at its
        least, over the Breakouts' least width."""
        rows = QVBoxLayout()
        rows.setSpacing(SPACE["sm"])
        row = QHBoxLayout()
        row.setSpacing(SPACE["sm"])
        rows.addLayout(row)
        goal_label = QLabel("Goal")
        row.addWidget(goal_label)
        self.seek_node = ComboBox()
        self.seek_node.setAccessibleName("Goal node")
        self.seek_node.setToolTip("The node whose temperature the goal seek holds at the target")
        self.seek_node.setMinimumContentsLength(10)
        goal_label.setBuddy(self.seek_node)
        row.addWidget(self.seek_node)
        self.seek_quantity = ComboBox()
        self.seek_quantity.setAccessibleName("Goal temperature")
        for key, text in (("max", "highest"), ("min", "lowest"), ("mean", "mean")):
            self.seek_quantity.addItem(text, key)
        self.seek_quantity.setToolTip("The node's highest, lowest or mean temperature in the case")
        row.addWidget(self.seek_quantity)
        at_label = QLabel("at")
        row.addWidget(at_label)
        self.seek_target = QLineEdit()
        self.seek_target.setPlaceholderText("30")
        self.seek_target.setToolTip("The temperature to reach [°C]")
        self.seek_target.setMaximumWidth(FIELD_WIDTH["number"])
        at_label.setBuddy(self.seek_target)
        row.addWidget(self.seek_target)
        row.addWidget(set_role(QLabel("°C"), tone="secondary"))
        row.addStretch(1)
        row = QHBoxLayout()
        row.setSpacing(SPACE["sm"])
        rows.addLayout(row)
        row.addWidget(QLabel("Seek"))
        row.addWidget(set_role(QLabel("the parameter from"), tone="secondary"))
        self.seek_low = QLineEdit()
        self.seek_low.setAccessibleName("Lowest value to try")
        self.seek_low.setPlaceholderText("0.2")
        self.seek_low.setToolTip("The lowest value of the parameter chosen above to try, in its unit")
        self.seek_low.setMaximumWidth(FIELD_WIDTH["number"])
        row.addWidget(self.seek_low)
        row.addWidget(set_role(QLabel("to"), tone="secondary"))
        self.seek_high = QLineEdit()
        self.seek_high.setAccessibleName("Highest value to try")
        self.seek_high.setPlaceholderText("0.9")
        self.seek_high.setToolTip("The highest value of the parameter chosen above to try, in its unit")
        self.seek_high.setMaximumWidth(FIELD_WIDTH["number"])
        row.addWidget(self.seek_high)
        self.seek_button = QPushButton("Seek")
        self.seek_button.setToolTip("Find the value of the parameter chosen above at which the node reaches the "
                                    "target: the case is solved a few times, no new run")
        self.seek_button.clicked.connect(self.run_goal_seek)
        row.addWidget(self.seek_button)
        row.addStretch(1)
        return rows

    def _correlation_row(self) -> QVBoxLayout:
        """Correlation (thermal review R13): compare the case shown with
        measured temperatures, and fit the parameter chosen above between
        two values so the case comes closest (thermal.correlation). Two
        rows, so the page stays as narrow as before (the Breakouts' least
        width)."""
        rows = QVBoxLayout()
        rows.setSpacing(SPACE["sm"])
        row = QHBoxLayout()
        row.setSpacing(SPACE["sm"])
        rows.addLayout(row)
        row.addWidget(QLabel("Measured"))
        self.measured = None  # thermal.correlation.Measurements read, or None
        self.measured_button = QPushButton("Measured temperatures...")
        self.measured_button.setToolTip("Read temperatures measured in a test or in flight: a CSV file with a "
                                        "time_s or time_utc column, then a column per node or thermal sensor")
        self.measured_button.clicked.connect(self._on_measured)
        row.addWidget(self.measured_button)
        self.measured_label = set_role(QLabel("No file"), tone="secondary")
        row.addWidget(self.measured_label)
        self.compare_button = QPushButton("Compare")
        self.compare_button.setToolTip("Compare the case shown with the measured temperatures, column by column")
        self.compare_button.clicked.connect(self.run_comparison)
        row.addWidget(self.compare_button)
        row.addStretch(1)
        row = QHBoxLayout()
        row.setSpacing(SPACE["sm"])
        rows.addLayout(row)
        row.addWidget(QLabel("Fit"))
        row.addWidget(set_role(QLabel("the parameter from"), tone="secondary"))
        self.fit_low = QLineEdit()
        self.fit_low.setAccessibleName("Lowest value to fit")
        self.fit_low.setPlaceholderText("0.2")
        self.fit_low.setToolTip("The lowest value the fit may give the parameter chosen above, in its unit")
        self.fit_low.setMaximumWidth(FIELD_WIDTH["number"])
        row.addWidget(self.fit_low)
        row.addWidget(set_role(QLabel("to"), tone="secondary"))
        self.fit_high = QLineEdit()
        self.fit_high.setAccessibleName("Highest value to fit")
        self.fit_high.setPlaceholderText("0.9")
        self.fit_high.setToolTip("The highest value the fit may give the parameter chosen above, in its unit")
        self.fit_high.setMaximumWidth(FIELD_WIDTH["number"])
        row.addWidget(self.fit_high)
        self.fit_button = QPushButton("Fit")
        self.fit_button.setToolTip("Fit the parameter chosen above between the two values so the case comes "
                                   "closest to the measurements; proposes a value, changes no file")
        self.fit_button.clicked.connect(self.run_fit)
        row.addWidget(self.fit_button)
        row.addStretch(1)
        return rows

    def _on_measured(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Measured temperatures", "", "CSV (*.csv);;All files (*)")
        if path:
            self.read_measured(path)

    def read_measured(self, path) -> bool:
        """Read the measured temperatures of CSV ``path``; the label says
        what was read, or why not."""
        from ..thermal import correlation

        try:
            self.measured = correlation.read_measurements(path)
        except correlation.CorrelationError as exc:
            self.measured = None
            self.measured_label.setText("No file")
            self.study_label.setText(str(exc))
            self._enable_studies()
            return False
        count = int((self.measured.values_c == self.measured.values_c).sum())  # NaN: a missing sample
        self.measured_label.setText(f"{self.measured.source}: {len(self.measured.names)} columns, {count} samples")
        self._enable_studies()
        return True

    def run_comparison(self) -> None:
        from ..thermal import correlation, sweeps

        if self.measured is None:
            return
        prepared, case, measured = self.analysis.prepared, self._case_config(), self.measured

        def job():
            solved = sweeps._solve(prepared, case, {})
            return correlation.compare(solved, measured, sweeps._resolved(prepared, case))

        self._study(f"Comparing the {case.name} case with {measured.source}...", job,
                    lambda found: self._show_comparison(case.name, found))

    def run_fit(self) -> None:
        from ..thermal import correlation

        path = self.sweep_parameter_path()
        try:
            low, high = (units.typed_number(field.text()) for field in (self.fit_low, self.fit_high))
        except ValueError:
            self.study_label.setText("Fit: give the lowest and the highest value as numbers.")
            return
        if not path or self.measured is None:
            self.study_label.setText("Fit: choose a parameter above and read the measured temperatures.")
            return
        prepared, case, measured = self.analysis.prepared, self._case_config(), self.measured
        parameters = [correlation.FitParameter(path, low, high)]
        self._study(f"Fitting {parameter_label(path)[0]} to {measured.source}...",
                    lambda: correlation.fit(prepared, case, measured, parameters),
                    lambda found: self._show_fit(found, measured.source))

    def _comparison_table(self, found):
        headers = ["Column", "Node", "Samples", "Mean\n[K]", "Std\n[K]", "Largest\n[K]", "RMS\n[K]"]
        values = [[r.name, r.node, r.count, r.mean_k, r.std_k, r.max_abs_k, r.rms_k] for r in found.rows]
        rows = [Row((v[0], v[1], str(v[2]), *(f"{x:+.2f}" if k == 0 else f"{x:.2f}" for k, x in enumerate(v[3:]))))
                for v in values]
        return headers, rows, values

    def _show_comparison(self, case: str, found) -> None:
        headers, rows, values = self._comparison_table(found)
        self.study_table.set_table(headers, rows, numeric=range(2, len(headers)), stretch=-1)
        self._show_study_table(True)
        title = (f"The {case} case against {self.measured.source if self.measured else 'the measurements'}: RMS "
                 f"{found.rms_k:.2f} K over {found.count} samples (predicted less measured).")
        if found.left_out:
            title += " Left out: " + "; ".join(found.left_out) + "."
        self.study_label.setText(title)
        self._set_study("comparison", case, title, "", ["column", "node", "samples", "mean [K]", "std [K]",
                                                       "largest [K]", "rms [K]"], values)

    def _show_fit(self, found, source: str) -> None:
        parameter = found.parameters[0]
        label, unit = parameter_label(parameter.path)
        headers = ["Solve", units.label(f"Value [{unit}]") if unit else "Value", "RMS\n[K]"]
        rows = [Row((str(k + 1), _text(v[0]), f"{rms:.3f}")) for k, (v, rms) in enumerate(found.solves)]
        self.study_table.set_table(headers, rows, numeric=range(len(headers)), stretch=-1)
        self._show_study_table(True)
        state = "proposes" if found.converged else f"did not converge in {len(found.solves)} solves; its best is"
        title = (f"Fit to {source} in the {found.case} case {state} {label} = {found.values[0]:.4g} (from "
                 f"{found.start[0]:.4g}): RMS {found.before.rms_k:.2f} K before, {found.after.rms_k:.2f} K after. "
                 "The thermal model is not changed.")
        self.study_label.setText(title)
        columns = ["solve", f"value [{unit}]" if unit else "value", "rms [K]"]
        self._set_study("fit", found.case, title, parameter.path, columns,
                        [[k + 1, v[0], rms] for k, (v, rms) in enumerate(found.solves)])

    def run_goal_seek(self) -> None:
        from ..thermal import goal_seek

        path = self.sweep_parameter_path()
        try:
            target, low, high = (units.typed_number(field.text())
                                 for field in (self.seek_target, self.seek_low, self.seek_high))
        except ValueError:
            self.study_label.setText("Goal seek: give the target and the two values to try as numbers.")
            return
        node, quantity = self.seek_node.currentText(), self.seek_quantity.currentData()
        if not path or not node:
            self.study_label.setText("Goal seek: choose a parameter above and a node.")
            return
        prepared, case = self.analysis.prepared, self._case_config()
        self._study(f"Seeking {parameter_label(path)[0]} for {node} at {target:g} °C...",
                    lambda: goal_seek.seek(prepared, case, path, node, quantity, target, low, high),
                    lambda found: self._show_goal_seek(case.name, found))

    def _show_goal_seek(self, case: str, found) -> None:
        label, unit = parameter_label(found.path)
        words = {"max": "highest", "min": "lowest", "mean": "mean"}[found.quantity]
        headers = ["Solve", units.label(f"Value [{unit}]") if unit else "Value", f"{found.node}\n{words}\n[°C]"]
        rows = [Row((str(k + 1), _text(value), _text(reached))) for k, (value, reached) in enumerate(found.solves)]
        self.study_table.set_table(headers, rows, numeric=range(len(headers)), stretch=-1)
        self._show_study_table(True)
        outcome = (f"{label} = {found.value:.4g} gives {found.achieved_c:.2f} °C" if found.converged else
                   f"not found within {len(found.solves)} solves; the closest, {label} = {found.value:.4g}, gives "
                   f"{found.achieved_c:.2f} °C")
        title = (f"Goal seek in the {case} case: {found.node}'s {words} temperature at {found.target_c:g} °C. "
                 f"{outcome}.")
        self.study_label.setText(title)
        columns = ["solve", f"value [{unit}]" if unit else "value", f"{found.node} {found.quantity} [degC]"]
        values = [[k + 1, value, reached] for k, (value, reached) in enumerate(found.solves)]
        self._set_study("goal seek", case, title, found.path, columns, values)

    _OTHER_PARAMETER = "Other parameter, by its path"

    def _set_parameters(self, paths: list[str]) -> None:
        """The parameters the Parameter list offers: each by its label and
        unit, its path on hover; then "Other parameter"."""
        self.sweep_parameter.blockSignals(True)
        self.sweep_parameter.clear()
        for path in paths:
            self.sweep_parameter.addItem(parameter_text(path), path)
            self.sweep_parameter.setItemData(self.sweep_parameter.count() - 1, path, Qt.ItemDataRole.ToolTipRole)
        self.sweep_parameter.addItem(self._OTHER_PARAMETER, None)
        self.sweep_parameter.setItemData(self.sweep_parameter.count() - 1, "Any parameter of the thermal model by "
                                         "its path, as in a case's overrides", Qt.ItemDataRole.ToolTipRole)
        self.sweep_parameter.blockSignals(False)
        self._parameter_chosen()

    def _parameter_chosen(self) -> None:
        path = self.sweep_parameter.currentData()
        self.sweep_path.setVisible(path is None)
        unit = parameter_label(path)[1] if path else ""
        self.sweep_unit.setText(units.shown(unit) if unit and unit != "-" else "")
        own_tooltip(self.sweep_parameter, f"{path}: its path in the thermal model" if path else
                    "The parameter to sweep, by its label; its path in the thermal model on hover")

    def choose_parameter(self, path: str) -> None:
        """Sweep ``path``: its entry in the Parameter list, else Other with the path."""
        index = self.sweep_parameter.findData(path)
        if index < 0:
            index = self.sweep_parameter.count() - 1
            self.sweep_path.setText(path)
        self.sweep_parameter.setCurrentIndex(index)

    def sweep_parameter_path(self) -> str:
        """The path of the parameter chosen ("" for none)."""
        path = self.sweep_parameter.currentData()
        return (path if path is not None else self.sweep_path.text()).strip()

    def _build_notes(self) -> None:
        """Each case's start and solution checks in a table, the run's beta
        angle in a sheet, then the notes, each once (UI audit UI-07: they
        were sentences of numbers, "nominal: nominal: ...")."""
        page, layout = _page()
        # The table and the sheet do not set the page's least width (the page's own window on a small
        # screen, where Windows' wider fonts made it wider than the screen); the page has no scroll
        # area of its own, so below the table's width its right edge is cut.
        values_box = QWidget()
        values = QHBoxLayout(values_box)
        values.setContentsMargins(0, 0, 0, 0)
        values.setSpacing(SPACE["xl"])
        self.solution_table = ValueTable("Solution per case", ["Case", "Start", "Orbits", "Energy residual [J]",
                                                               "Energy throughput [J]", "Half-step change [K]"],
                                         numeric=(2, 3, 4, 5))
        self.solution_table.setToolTip("Start: from the orbit-periodic state, or the initial temperatures. Energy "
                                       "residual: how far the energy balance is from closing, of the energy "
                                       "throughput. Half-step change: how much half the time step changes the "
                                       "temperatures.")
        values.addWidget(self.solution_table, 0, Qt.AlignmentFlag.AlignTop)
        self.environment_sheet = ValueSheet("Over the run")
        values.addWidget(self.environment_sheet, 0, Qt.AlignmentFlag.AlignTop)
        values.addStretch(1)
        values_box.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Maximum)
        self.notes_values = values_box
        layout.addWidget(values_box)
        # Where and how each case flies (thermal review R6, TH-04): the run's orbit, or a pass of its own.
        self.flight_table = ValueTable("Where each case flies", ["Case", "Epoch (UTC)", "Orbit", "Attitude",
                                                                  "Beta lowest [°]", "Beta highest [°]"],
                                       numeric=(4, 5))
        self.flight_table.setToolTip("The run's orbit, epoch and attitude, or the case's own orbit and attitude "
                                     "pass at its epoch, beta angle or attitude (Spacecraft › Thermal model › "
                                     "Cases).")
        self.flight_table.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Maximum)
        layout.addWidget(self.flight_table)
        self.notes_title = set_role(QLabel("Notes"), role="heading")
        layout.addWidget(self.notes_title)
        self.notes_list = NoteList("note", empty="No notes.", fold_after=3)
        layout.addWidget(self.notes_list)
        layout.addStretch(1)
        self.notes_page = page
        self.tabs.addTab(page, TABS[6])

    def _on_tab(self, _index: int) -> None:
        self.plot_choices.setVisible(self.tabs.currentWidget() in (self.temperature_page, self.flow_page))
        if self.tabs.currentWidget() is self.model_page:
            self.viewer.activate()
        else:
            self.viewer.deactivate()

    def part_temperatures(self) -> dict:
        """``{part: degC}`` for the case shown, by the colour mode: each part
        takes its node's temperature."""
        case = self._case()
        if case is None:
            return {}
        mode = self.colour_combo.currentText()
        index = min(self.time_slider.value(), len(case.time_s) - 1)
        values = {}
        for node in self.analysis.prepared.spacecraft.thermal.nodes:
            series = case.temperature_c(node.name)
            value = {self._COLOUR_MODES[0]: series.max(), self._COLOUR_MODES[1]: series.min(),
                     self._COLOUR_MODES[2]: series.mean()}.get(mode, series[index])
            values.update({part: float(value) for part in node.parts})
        return values

    def _show_model_colours(self) -> None:
        """The viewer shows the case shown (or nothing)."""
        case = self._case()
        self.viewer.set_case(case, self.analysis.prepared if case is not None else None)

    @staticmethod
    def has_thermal(scenario) -> bool:
        return scenario is not None and any(getattr(sc, "thermal", None) is not None for sc in scenario.spacecraft)

    def set_run(self, scenario, result, base_dir=None, run_name: str = "") -> None:
        """The run whose spacecraft can be solved (None: nothing); ``run_name``
        ("Run 4") is named on the status line."""
        self._scenario, self._result, self._base_dir = scenario, result, base_dir
        self._run_name = run_name if scenario is not None else ""
        self._run_sha = output_provenance.scenario_sha256_except_thermal(scenario) if scenario is not None else None
        self._run_whole_sha = None
        self._compare()
        self._fill_spacecraft(self._names())
        self._clear()

    def set_scenario(self, scenario) -> None:
        """The scenario in the editor, after each change (None while it does
        not validate). Solve solves its thermal models on the run when they
        are all that changed since the run, and is off with the reason
        otherwise (thermal review TH-01: Solve solved the run's old model)."""
        self._editor = scenario
        self._compare()
        names = self._names()
        current = [self.spacecraft_combo.itemText(i) for i in range(self.spacecraft_combo.count())]
        if names != current:  # a thermal model added or removed: keep the spacecraft chosen when it stays
            chosen = self.spacecraft_combo.currentText()
            self._fill_spacecraft(names, chosen)
            if self.spacecraft_combo.currentText() != chosen or self.analysis is None:
                self._clear()
                return
        self._enable_solve()
        if self.analysis is None:
            self._clear()  # the empty state says what Solve needs now
        else:
            self.status_label.setText(self._solved_text())

    def _compare(self) -> None:
        """What Solve solves now (``_solvable``), or why it cannot
        (``_off_reason``), from the run's and the editor's scenarios."""
        self._solvable, self._off_reason, self._edited = self._scenario, "", False
        if self._scenario is None or self._editor is _NO_EDITOR:
            return
        if self._editor is None:
            self._solvable = None
            self._off_reason = ("Off: the scenario in the editor has errors. Fix them (Problems, Ctrl+J), then "
                                "solve.")
            return
        if output_provenance.scenario_sha256_except_thermal(self._editor) == self._run_sha:
            self._solvable = self._editor
            if self._run_whole_sha is None:
                self._run_whole_sha = output_provenance.scenario_sha256(self._scenario)
            self._edited = output_provenance.scenario_sha256(self._editor) != self._run_whole_sha
            return
        self._solvable = None
        with_model = [[sc.name for sc in s.spacecraft if sc.thermal is not None] for s in (self._scenario, self._editor)]
        if with_model[0] != with_model[1] and [sc.name for sc in self._scenario.spacecraft] == \
                [sc.name for sc in self._editor.spacecraft]:
            self._off_reason = ("Off: a thermal model was added or removed after the run. Re-run first: a run "
                                "records what a thermal model needs only when the scenario has one.")
        else:
            self._off_reason = ("Off: the run is older than the scenario. The orbit, the attitude, the 3D model or "
                                "another setting changed after it. Re-run first, then solve.")

    def _fill_spacecraft(self, names: list[str], chosen: str = "") -> None:
        """The Spacecraft choice holds ``names`` (``chosen`` selected when it
        is one of them, else the first), without a change signal. Empty, it
        is off and says why instead of showing a blank field (visual sweep
        VS-05)."""
        combo = self.spacecraft_combo
        combo.blockSignals(True)
        combo.clear()
        combo.addItems(names)
        if names:  # with a placeholder, Qt selects no first entry by itself
            combo.setCurrentIndex(names.index(chosen) if chosen in names else 0)
        combo.setPlaceholderText("No run yet" if self._scenario is None else "No thermal model")
        combo.setEnabled(bool(names))
        combo.setToolTip("" if names else _NO_SPACECRAFT_TIPS[self._scenario is None])  # says why it is off (UI-42)
        combo.blockSignals(False)

    def _names(self) -> list[str]:
        """The spacecraft with a thermal model, in the scenario Solve solves
        (the run's while the editor's cannot be solved on it)."""
        scenario = self._solvable if self._solvable is not None else self._scenario
        return [sc.name for sc in scenario.spacecraft if sc.thermal is not None] if scenario is not None else []

    def _solved_text(self) -> str:
        """The status line of the analysis shown: how many cases, on which
        run, with which thermal model, and whether the editor's model is
        still the one solved."""
        count = len(self.analysis.cases)
        text = f"Solved {count} case{'' if count == 1 else 's'}"
        if self._run_name:
            text += f" on {self._run_name}"
        if self._solved_edited:
            text += " with the thermal model as edited after the run"
        text += "."
        if self._stored_note:
            text += " " + self._stored_note
        if self._editor is not _NO_EDITOR and self._solved_sha is not None and (
                self._editor is None or output_provenance.scenario_sha256(self._editor) != self._solved_sha):
            text += (" The thermal model in the editor changed after this solve: these are not its temperatures. "
                     "Press Solve again." if self._solvable is not None and self._solvable is self._editor else
                     " The scenario in the editor changed after this solve: these are not its temperatures.")
        return text

    def _clear(self) -> None:
        had = self.analysis is not None
        self.analysis = None
        self._solved_inputs = None
        copy_as_script.turn(self.copy_script_button, False)
        self._export_cache = (None, "", "")
        self.viewer.set_case(None, None)
        self._plot_number += 1  # a picture still being made is not wanted
        ready = self._result is not None and self.spacecraft_combo.count() > 0
        self.status_label.setText("")  # the empty state says what to do
        if ready and self._off_reason:
            self.empty_state.set_text("No thermal result", self._off_reason.removeprefix("Off: "),
                                      "Edit thermal model")
        elif ready:
            on = f" on {self._run_name}" if self._run_name else " on this run"
            self.empty_state.set_text("No thermal result", "Press Solve to solve the thermal cases of "
                                      f"{self.spacecraft_combo.currentText()}{on}.", "Edit thermal model")
        else:
            self.empty_state.set_text("No thermal result", "Give a spacecraft a thermal model (Spacecraft › Thermal "
                                      "model) and run the scenario, then solve it here.", "Edit thermal model")
        if self._worker is None or self.stack.currentWidget() is not self.monitor:
            self.stack.setCurrentWidget(self.empty_state)
        self.choices.setVisible(False)
        for group, _table in self.tables.values():
            group.setVisible(False)
        self.temperature_plot.clear()
        self.flow_plot.clear()
        self.flow_plot.setVisible(False)
        self.flow_empty.setVisible(True)
        self.findings_label.setVisible(False)
        self.problems_button.setVisible(False)
        self.notes_list.set_notes([])
        self.solution_table.set_rows([])
        self.environment_sheet.set_rows([])
        self.flight_table.set_rows([])
        set_off_reason(self.save_button, False, "Off: nothing is solved yet. Press Solve first.")
        self._enable_solve()
        self._enable_studies()
        self.events_changed.emit([])
        if had:
            self.problems_changed.emit()
        self.analysis_changed.emit(None, None)

    # -- solving ------------------------------------------------------------

    def solve(self) -> None:
        name = self.spacecraft_combo.currentText()
        if self._worker is not None or self._result is None or not name:
            return
        if self._solvable is None:
            return  # the editor's scenario cannot be solved on this run: Solve is off and says why
        self._solved_sha = output_provenance.scenario_sha256(self._solvable)
        self._solving_edited = self._edited
        self._stored_note = ""  # a new solve: its own temperatures
        everything = self._case_names()
        chosen = [case for case in everything if case not in self._skipped_cases] or everything
        self._worker = worker = _ThermalWorker(self._solvable, self._result, name, self._base_dir,
                                               self.size_check.isChecked())
        worker.case_names = chosen if chosen != everything else None
        self._solving_inputs = (self._solvable, self._scenario, name, self._base_dir, self.size_check.isChecked(),
                                worker.case_names)
        self._solve_failures, self._solve_total = [], len(chosen)
        connect_while_alive(worker.progress, self._on_progress)
        connect_while_alive(worker.finished_ok, self._solved)
        connect_while_alive(worker.failed, self._failed)
        connect_while_alive(worker.finished, self._worker_done)
        # The monitor's signals: a stand-in worker (a test's) may not have them.
        for signal, slot in (("reported", self._on_event), ("case_solved", self._on_case_solved),
                             ("case_failed", self._on_case_failed), ("cancelled", self._on_cancelled)):
            if hasattr(worker, signal):
                connect_while_alive(getattr(worker, signal), slot)
        set_off_reason(self.solve_button, False, "Off: the cases are being solved.")
        set_off_reason(self.cases_button, False, "Off: the cases are being solved.")
        self.monitor.start(name, self._run_name, chosen, self.size_check.isChecked())
        self.stack.setCurrentWidget(self.monitor)
        self.log_button.setVisible(False)
        self.status_label.setText("Building the fluxes on every facet...")
        self.solve_state_changed.emit("running", f"Thermal: solving {len(chosen)} case"
                                                 f"{'' if len(chosen) == 1 else 's'}")
        start_detached(worker)

    def _on_progress(self, text: str) -> None:
        self.status_label.setText(text.capitalize() + "...")

    def _on_event(self, event) -> None:
        """One step of the solve (``thermal.progress.Event``): the monitor and the status line."""
        self.monitor.on_event(event)
        if self.monitor.running:
            self.status_label.setText(self.monitor.phase() + "...")
            if event.case_count:
                done = sum(1 for case in self.monitor.cases if case.state in ("Solved", "Failed"))
                self.solve_state_changed.emit("running", f"Thermal: case {min(done + 1, event.case_count)} of "
                                                         f"{event.case_count}")

    def _on_case_solved(self, analysis) -> None:
        """A case is solved: the tabs show the cases so far, behind the monitor."""
        self.show_analysis(analysis)

    def _on_case_failed(self, case: str, why: str) -> None:
        self._solve_failures.append((case, why))

    def _on_cancelled(self, analysis) -> None:
        solved = len(analysis.cases) if analysis is not None else 0
        self.monitor.finish(outcome_text(solved, self._solve_failures, True, self.monitor.elapsed_s(),
                                         self._solve_total))
        self.log_button.setVisible(True)
        if analysis is not None:
            self.show_analysis(analysis)
            self.status_label.setText(self._solved_text() + " " + self.monitor.outcome)
        else:
            self.status_label.setText(self.monitor.outcome)
        self.solve_state_changed.emit("cancelled", "Thermal: cancelled")

    def _solved(self, analysis) -> None:
        """Every case chosen is done (some may have failed)."""
        self.monitor.finish(outcome_text(len(analysis.cases), self._solve_failures, False,
                                         self.monitor.elapsed_s(), self._solve_total))
        self.log_button.setVisible(True)
        self.show_analysis(analysis)
        self._solved_inputs = getattr(self, "_solving_inputs", None)
        copy_as_script.turn(self.copy_script_button, self._solved_inputs is not None)
        self.show_results()
        if self._solve_failures:
            self.status_label.setText(self._solved_text() + " " + self.monitor.outcome)
        state = "problems" if self._solve_failures else "done"
        self.solve_state_changed.emit(state, f"Thermal: {self.monitor.outcome.rstrip('.')}")

    def script_text(self) -> str | None:
        """The solve shown as a Python program (Copy as script): the run's
        scenario run again, the scenario solved (the editor's, when only
        its thermal models changed since the run) and ``api.thermal`` with
        the cases and heater sizing of the solve."""
        from ..engine.analysis_script import Figure, analysis_script, value

        inputs = getattr(self, "_solved_inputs", None)
        if self.analysis is None or inputs is None:
            return None
        scenario, run, name, base_dir, size_heaters, cases = inputs
        arguments = {"spacecraft": value(name), "cases": value(cases), "base_dir": "SCENARIO_FOLDER",
                     "size_heaters": value(size_heaters)}
        figures = []
        for index, case in enumerate(self.analysis.cases):
            figures += [Figure(f"{case.name}: hottest [degC]", f"max(node.max_c for node in found.cases[{index}].summary)"),
                        Figure(f"{case.name}: coldest [degC]", f"min(node.min_c for node in found.cases[{index}].summary)")]
        return analysis_script("the thermal analysis", scenario, base_dir, "api.thermal", dict(result="result",
                               **arguments), figures, run=run, subject="scenario")

    def cancel_solve(self) -> None:
        """Stop the solve going at its next step (Cancel)."""
        if self._worker is not None and hasattr(self._worker, "cancel"):
            self._worker.cancel()
            self.monitor.cancelling()

    def show_monitor(self) -> None:
        """The Solve monitor of the solve going or last done (Solve log)."""
        self.stack.setCurrentWidget(self.monitor)

    def show_results(self) -> None:
        """The tabs of the analysis shown (Show results)."""
        if self.analysis is not None and self.analysis.cases:
            self.stack.setCurrentWidget(self.tabs)

    def _case_names(self) -> list[str]:
        """The cases of the chosen spacecraft's thermal model, as Solve would solve them."""
        from ..thermal.cases import cases_of

        scenario = self._solvable if self._solvable is not None else self._scenario
        name = self.spacecraft_combo.currentText()
        spacecraft = next((sc for sc in getattr(scenario, "spacecraft", []) if sc.name == name), None)
        if spacecraft is None or getattr(spacecraft, "thermal", None) is None:
            return []
        try:
            return [case.name for case in cases_of(spacecraft.thermal)]
        except Exception:  # noqa: BLE001 -- a model the editor is half-way through: no list until it reads
            return []

    def _fill_cases_menu(self) -> None:
        self.cases_menu.clear()
        names = self._case_names()
        for name in names:
            action = self.cases_menu.addAction(name)
            action.setCheckable(True)
            action.setChecked(name not in self._skipped_cases)
            action.toggled.connect(lambda on, n=name: self._tick_case(n, on))
        if names:
            self.cases_menu.addSeparator()
            every = self.cases_menu.addAction("All cases")
            every.triggered.connect(lambda: self._tick_case(None, True))
        self._refresh_cases_button()

    def _tick_case(self, name: str | None, on: bool) -> None:
        if name is None:
            self._skipped_cases.clear()
        elif on:
            self._skipped_cases.discard(name)
        else:
            self._skipped_cases.add(name)
        self._refresh_cases_button()

    def _refresh_cases_button(self) -> None:
        names = self._case_names()
        chosen = [n for n in names if n not in self._skipped_cases]
        if not chosen or len(chosen) == len(names):
            self.cases_button.setText("All cases")
        else:
            self.cases_button.setText(f"{len(chosen)} of {len(names)} cases")

    def _export_log_clicked(self) -> None:
        stem = f"thermal_solve_{self.monitor.spacecraft}".replace(" ", "_").replace("/", "_")
        path, _ = QFileDialog.getSaveFileName(self, "Export the solve log", f"{stem}.log", "Log (*.log *.txt)")
        if path:
            self.monitor.export_log(Path(path))
            export_log.record("thermal", Path(path))

    def wait_for_worker(self, timeout_ms: int = 300000) -> None:
        for worker in (self._worker, self._study_worker, self._plot_worker):
            if worker is not None:
                worker.wait(timeout_ms)

    # -- studies --------------------------------------------------------------

    def _study(self, text: str, job, done) -> None:
        if self._study_worker is not None or self.analysis is None:
            return
        self.study_label.setText(text)
        for button in (self.sweep_button, self.seek_button, self.sensitivity_button, self.monte_carlo_button,
                       self.compare_button, self.fit_button):
            set_off_reason(button, False, "Off: a study is running. It ends by itself.")
        self._study_worker = worker = _StudyWorker(job)
        self._study_result = done
        connect_while_alive(worker.finished_ok, self._on_study_result)
        connect_while_alive(worker.failed, self._on_study_failed)
        connect_while_alive(worker.finished, self._study_done)
        start_detached(worker)

    def _on_study_result(self, found) -> None:
        self._study_result(found)

    def _on_study_failed(self, message: str) -> None:
        self.study_label.setText(message)

    def _study_done(self) -> None:
        self._study_worker = None
        self._enable_studies()

    def _enable_studies(self) -> None:
        """The study buttons on, or off with why (UI audit UI-30)."""
        solved = self.analysis is not None
        for button in (self.sweep_button, self.seek_button, self.sensitivity_button):
            set_off_reason(button, solved, "Off: nothing is solved yet. Press Solve first.")
        measured = getattr(self, "measured", None) is not None
        for button in (self.compare_button, self.fit_button):
            set_off_reason(button, solved and measured, "Off: nothing is solved yet. Press Solve first." if not solved
                           else "Off: read the measured temperatures first.")
        monte_carlo = solved and self.analysis.prepared.spacecraft.thermal.monte_carlo is not None
        set_off_reason(self.monte_carlo_button, monte_carlo,
                       "Off: the thermal model has no Monte Carlo section. Add its runs and dispersions in "
                       "Spacecraft › Thermal model › Cases, then solve again." if solved else
                       "Off: nothing is solved yet. Press Solve first.")

    def _case_config(self):
        from ..thermal import cases as thermal_cases

        name = self.case_combo.currentText()
        return next(c for c in thermal_cases.cases_of(self.analysis.prepared.spacecraft.thermal) if c.name == name)

    def run_sweep(self) -> None:
        from ..thermal import sweeps

        path = self.sweep_parameter_path()
        try:
            values = [float(v) for v in self.sweep_values.text().replace(";", ",").split(",") if v.strip()]
        except ValueError:
            self.study_label.setText("Values: numbers separated by commas.")
            return
        if not path or not values:
            self.study_label.setText("Give a parameter and its values.")
            return
        prepared, case = self.analysis.prepared, self._case_config()
        self._study(f"Sweeping {parameter_label(path)[0]}...", lambda: sweeps.sweep(prepared, case, path, values),
                    lambda points: self._show_sweep(path, case.name, points))

    def _keep_study(self, analysis) -> None:
        """After a solve: the last study stays, with its table, marked as
        made on an earlier solve; a study of another spacecraft goes (thermal
        review TH-09: a new solve lost it)."""
        if self.study is not None and self.study["spacecraft"] != analysis.spacecraft:
            self.study = None
        self._enable_study_export(self.study is not None)
        if self.study is None:
            self._show_study_table(False)
            self.study_label.setText("")
            return
        self.study["earlier"] = True
        self._show_study_table(True)
        self.study_label.setText(self.study["title"] + " Made on an earlier solve: run it again to update it.")

    def _set_study(self, kind: str, case: str, title: str, parameter: str, columns: list[str], rows: list) -> None:
        """The study just shown, kept for Save and the record (TH-09)."""
        self.study = {"kind": kind, "spacecraft": self.analysis.spacecraft, "case": case, "parameter": parameter,
                      "title": title, "columns": columns, "rows": rows, "earlier": False}
        self._enable_study_export(True)

    def _enable_study_export(self, enabled: bool) -> None:
        set_off_reason(self.export_study_button, enabled, "Off: no study yet. Run a sweep or a sensitivity first.")

    def _show_study_table(self, shown: bool) -> None:
        self.study_table.setVisible(shown)
        self.study_empty.setVisible(not shown)

    def _show_sweep(self, path: str, case: str, points) -> None:
        label, unit = parameter_label(path)
        nodes = [n.name for n in points[0].summary]
        # The user's node names as they are ("array +y", not "Array +y"; UI audit B11), each over its
        # extreme, over its unit: a column is as wide as the node's name, so the table fits beside the
        # Inspector at 1280 px with Windows' wider text too (2.13.1: "min [°C]" on one line; 2.22.0).
        headers = [units.label(f"Value [{unit}]") if unit else "Value"]
        headers += [f"{node}\n{end}\n[°C]" for node in nodes for end in ("min", "max")]
        rows = []
        for point in points:
            by_node = {n.name: n for n in point.summary}
            rows.append(Row((_text(point.value), *(_text(getattr(by_node[node], f"{end}_c")) for node in nodes
                                                   for end in ("min", "max")))))
        # Numbers to compare: every column whole; the table scrolls sideways only when its headings do not fit.
        self.study_table.set_table(headers, rows, numeric=range(len(headers)), stretch=-1)
        self._show_study_table(True)
        title = f"Sweep of {label} in the {case} case: each node's extremes at each value."
        self.study_label.setText(title)
        columns = [f"value [{unit}]" if unit else "value"]
        columns += [f"{node} {end} [degC]" for node in nodes for end in ("min", "max")]
        values = []
        for point in points:
            by_node = {n.name: n for n in point.summary}
            values.append([point.value, *(getattr(by_node[node], f"{end}_c") for node in nodes
                                          for end in ("min", "max"))])
        self._set_study("sweep", case, title, path, columns, values)

    def run_sensitivity(self) -> None:
        from ..thermal import sweeps

        prepared, case = self.analysis.prepared, self._case_config()
        self._study("Varying each parameter up and down by 10 %...",
                    lambda: sweeps.sensitivity(prepared, case), lambda found: self._show_sensitivity(case.name, found))

    def _show_sensitivity(self, case: str, found) -> None:
        rows, notes = found
        table = []
        for row in rows:
            node = max(row.changes, key=lambda n: max(abs(v) for v in row.changes[n]))
            d_min, d_max, d_mean = row.changes[node]
            table.append({"parameter": parameter_text(row.path), "value": row.value, "step": row.step,
                          "largest change_k": row.largest_k, "node": node, "min change_k": d_min,
                          "max change_k": d_max, "mean change_k": d_mean})
        self._fill(self.study_table, table, tips={0: [row.path for row in rows]})
        self._show_study_table(bool(table))
        left_out = f" Left out: {'; '.join(notes)}." if notes else ""
        title = (f"Sensitivity in the {case} case: each parameter 10 % up and down (optics kept within 0 to 1), "
                 f"the change between the two, largest first.{left_out}")
        self.study_label.setText(title)
        columns = ["path", "parameter", "value", "step", "largest change [K]", "node", "min change [K]",
                   "max change [K]", "mean change [K]"]
        values = [[row.path, entry["parameter"], entry["value"], entry["step"], entry["largest change_k"],
                   entry["node"], entry["min change_k"], entry["max change_k"], entry["mean change_k"]]
                  for row, entry in zip(rows, table, strict=True)]
        self._set_study("sensitivity", case, title, "", columns, values)

    def _monte_carlo_clicked(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Save the thermal Monte Carlo to a folder")
        if folder:
            self.run_monte_carlo(Path(folder))

    def run_monte_carlo(self, folder: Path) -> None:
        from ..engine import monte_carlo_results
        from ..thermal import sweeps

        prepared = self.analysis.prepared
        config = prepared.spacecraft.thermal.monte_carlo

        def job():
            batch = sweeps.monte_carlo(prepared, config)
            monte_carlo_results.save(batch, folder)
            return batch

        self._study(f"Running {config.runs} thermal Monte Carlo runs...", job,
                    lambda batch: self._monte_carlo_done(folder, batch))

    def _monte_carlo_done(self, folder: Path, batch) -> None:
        self.study_label.setText(f"Thermal Monte Carlo: {len(batch.runs)} runs saved in {folder}; the Monte Carlo "
                                 "view shows them.")
        self.monte_carlo_saved.emit(str(folder))

    def _worker_done(self) -> None:
        self._worker = None
        if self.monitor.running:  # a stand-in worker that ended without a word
            self.monitor.finish("The solve ended.")
        self._enable_solve()

    def _enable_solve(self) -> None:
        cases_off = ("Off: the cases are being solved." if self._worker is not None else
                     "" if self._case_names() else "Off: there is no thermal model to solve yet.")
        set_off_reason(self.cases_button, not cases_off, cases_off)
        self._refresh_cases_button()
        if self._worker is not None:
            set_off_reason(self.solve_button, False, "Off: the cases are being solved.")
        elif self._result is None or self.spacecraft_combo.count() == 0:
            set_off_reason(self.solve_button, False, "Off: there is no run of a spacecraft with a thermal model. "
                           "Run a scenario whose spacecraft has one (Spacecraft › Thermal model).")
        elif self._off_reason:
            set_off_reason(self.solve_button, False, self._off_reason)
        else:
            set_off_reason(self.solve_button, True, "")

    def _failed(self, message: str) -> None:
        self.status_label.setText(message)
        self.monitor.finish(f"Failed: {message}")  # the monitor keeps showing, with the log up to the failure
        self.log_button.setVisible(True)
        self.solve_state_changed.emit("failed", "Thermal: the solve failed")

    # -- showing ------------------------------------------------------------

    def show_analysis(self, analysis) -> None:
        """Show ``analysis`` (a thermal.analysis.ThermalAnalysis)."""
        self.analysis = analysis
        self._export_cache = (None, "", "")
        cases = analysis.cases
        # One short line (UI audit UI-07): each case's start and checks are on Notes, the findings in Problems.
        self._solved_edited = self._solving_edited
        self.status_label.setText(self._solved_text())
        env = analysis.prepared.environment
        headers, rows, numeric, self._worst_keys = worst_case_rows(analysis)
        self.worst_table.set_table(headers, rows, numeric=numeric, stretch=len(headers) - 1)
        self.margins_label.setText(margins_text(analysis))
        headers, rows = summary_rows(analysis)
        self.summary_table.set_table(headers, rows, numeric=range(2, 8), stretch=len(headers) - 1)
        findings = analysis.findings()
        self.findings_label.set_text(f"{len(findings)} finding{'' if len(findings) == 1 else 's'}")
        self.findings_label.setVisible(bool(findings))
        self.problems_button.setVisible(bool(findings))
        self.solution_table.set_rows(solution_rows(analysis))
        beta_rows = [("Beta angle, lowest", f"{float(env.beta_deg.min()):.1f}", "°"),
                     ("Beta angle, highest", f"{float(env.beta_deg.max()):.1f}", "°")]
        year = getattr(analysis.prepared, "beta_year", None)
        if year is not None:  # the year after the run's epoch (R6, TH-04)
            beta_rows += [("Beta over the year, lowest", f"{year[0]:.1f}", "°"),
                          ("Beta over the year, highest", f"{year[1]:.1f}", "°")]
        self.environment_sheet.set_rows(beta_rows)
        self.flight_table.set_rows(flight_rows(analysis))
        self.notes_list.set_notes(case_notes(cases))
        self.case_combo.blockSignals(True)
        self.case_combo.clear()
        self.case_combo.addItems([c.name for c in cases])
        self.case_combo.blockSignals(False)
        self.choices.setVisible(bool(cases))
        if self.stack.currentWidget() is not self.monitor:  # while the monitor shows, it stays (S1)
            self.stack.setCurrentWidget(self.tabs if cases else self.empty_state)
        self._keep_study(analysis)
        from ..thermal import sweeps

        self._set_parameters(sweeps.default_parameters(analysis.prepared.spacecraft.thermal))
        kept = self.seek_node.currentText()
        self.seek_node.clear()
        self.seek_node.addItems(analysis.prepared.spacecraft.thermal.node_names())
        if kept:
            self.seek_node.setCurrentText(kept)
        self._enable_studies()
        set_off_reason(self.save_button, True, "")
        self._show_case()
        self.events_changed.emit(analysis.events())
        self.problems_changed.emit()
        self.analysis_changed.emit(analysis, self._result)

    def problem_rows(self) -> list:
        """The findings of the analysis shown as Problems rows ``(severity,
        text, shown text)``: limit violations, the shading warning, a start
        that did not converge, a step that is too long."""
        if self.analysis is None:
            return []
        return [("warning", str(finding), str(finding)) for finding in self.analysis.findings()]

    def _case(self):
        if self.analysis is None or not self.case_combo.currentText():
            return None
        return self.analysis.case(self.case_combo.currentText())

    def _show_case(self) -> None:
        from ..thermal import records

        case = self._case()
        if case is None:
            return
        self.plot_options["zoom_s"] = None  # another case may be flown on its own pass (R6): its own times
        self.zoom_out_button.setVisible(False)
        self._update_axis_choice(case)
        current = self.node_combo.currentText()
        self.node_combo.blockSignals(True)
        self.node_combo.clear()
        self.node_combo.addItems([_ALL_NODES, *case.network.names])
        self.node_combo.setCurrentIndex(max(self.node_combo.findText(current), 0))
        self.node_combo.blockSignals(False)
        tables = records.tables(self.analysis)
        for key, name in (("flows", "thermal_heat_flows"), ("heaters", "thermal_heaters"),
                          ("radiators", "thermal_radiators"), ("sensors", "thermal_sensors")):
            rows = [r for r in tables.get(name, []) if r["case"] == case.name]
            group, table = self.tables[key]
            group.setVisible(bool(rows))
            if rows:
                shown = [{k: v for k, v in r.items() if k != "case"} for r in rows]
                self._fill(table, shown)
                self._columns[key] = list(shown[0])
                if key == "flows":  # a kind of heat no node has in this case is noise: hidden, on the header's menu
                    table.set_hidden_columns([i for i, k in enumerate(shown[0]) if i and all(
                        isinstance(r[k], (int, float)) and r[k] == 0 for r in shown)])
        self.heaters_empty.setVisible(self.tables["heaters"][0].isHidden() and self.tables["radiators"][0].isHidden())
        self._show_plots()
        self._show_model_colours()

    def _node(self, case) -> str | None:
        node = self.node_combo.currentText()
        return node if node in case.network.names else None

    def _show_plots(self) -> None:
        case = self._case()
        if case is None:
            return
        node = self._node(case)
        self.flow_plot.setVisible(bool(node))
        self.flow_empty.setVisible(not node)
        self._fit_flow_table()
        self._request_plots()

    # -- the plots: the files' text, and the screen's pictures (T-40) ---------------

    def _exported(self) -> tuple[str, str]:
        """The plots shown as the files have them (T-31's defaults), made
        once per case and node."""
        case = self._case()
        if case is None:
            return "", ""
        node = self._node(case)
        key = (id(case), node)
        if self._export_cache[0] != key:
            from ..thermal import plots

            self._export_cache = (key, plots.temperature_svg(case, [node] if node else None, node),
                                  plots.heat_flow_svg(case, node) if node else "")
        return self._export_cache[1], self._export_cache[2]

    @property
    def temperature_svg(self) -> str:
        """The temperature plot shown, as Save SVG writes it ("" without one)."""
        return self._exported()[0]

    @property
    def flow_svg(self) -> str:
        """The heat-flow plot of the node shown, as the files have it ("" for all nodes)."""
        return self._exported()[1]

    def _request_plots(self) -> None:
        """Make the screen's pictures of the case and node shown, at the
        views' sizes and in the theme, in the worker; one request at a
        time, the newest wins."""
        case = self._case()
        if case is None:
            return
        self._plot_number += 1
        self.temperature_plot.waiting = _DRAWING
        if self._plot_worker is not None:
            self._plot_pending = True
            return
        sizes = {"temperature": self.temperature_plot.size(), "flow": self.flow_plot.size()}
        axis = self.plot_options["axis"] if plots_period_known(case) else "time"
        unit = "orbit" if axis == "orbit" else "s" if units.plot_units() == "recorded" else "h"
        worker = _PlotRenderer(self._plot_number, case, self._node(case), sizes, self.devicePixelRatioF(),
                               current_theme(), time_unit=unit, options=self.plot_options)
        connect_while_alive(worker.rendered, self._on_rendered)
        connect_while_alive(worker.failed, self._on_render_failed)
        connect_while_alive(worker.finished, self._plot_done, sender=worker)
        self._plot_worker = worker
        start_detached(worker)

    def _plot_done(self, worker) -> None:
        if self._plot_worker is worker:
            self._plot_worker = None
        if self._plot_pending:
            self._plot_pending = False
            self._request_plots()

    def _on_rendered(self, number: int, pictures: dict) -> None:
        if number != self._plot_number or self.analysis is None:
            return  # an older request's, or the analysis is gone
        svg, image, frame = pictures["temperature"]
        self.temperature_plot.set_image(svg, image)
        self.temperature_plot.set_frame(frame)
        if pictures["flow"] is not None:
            svg, image, frame = pictures["flow"]
            self.flow_plot.set_image(svg, image)
            self.flow_plot.set_frame(frame)

    def _on_render_failed(self, number: int, message: str) -> None:
        if number == self._plot_number:
            self.temperature_plot.waiting = f"The plot could not be drawn: {message}"
            self.temperature_plot.clear()

    def _on_theme_changed(self, _mode: str) -> None:
        self._request_plots()

    # -- reading the plots (TH-10) ------------------------------------------------------------------------------
    def _connect_reading(self, view: SvgPlotView, hidden_key: str) -> None:
        view.legend_clicked.connect(lambda name: self._toggle_series(hidden_key, name))
        view.zoom_requested.connect(lambda low, high: self._set_plot_option("zoom_s", (low, high)))
        view.zoom_reset.connect(lambda: self._set_plot_option("zoom_s", None))

    def _set_plot_option(self, key: str, value) -> None:
        """Set one of :attr:`plot_options` and draw the plots again."""
        if self.plot_options.get(key) == value:
            return
        self.plot_options[key] = value
        if key == "zoom_s":
            self.zoom_out_button.setVisible(value is not None)
        elif key == "eclipses" and self.eclipse_check.isChecked() != bool(value):
            self.eclipse_check.setChecked(bool(value))
        self._request_plots()

    def _toggle_series(self, key: str, name: str) -> None:
        """A legend entry was clicked: hide or show its line ("Eclipse":
        the eclipse bands; a node's operating or survival band stays)."""
        if name == "Eclipse":
            self._set_plot_option("eclipses", not self.plot_options["eclipses"])
            return
        frame = (self.temperature_plot if key == "hidden_nodes" else self.flow_plot).frame()
        lines = {s.name for s in frame.series} | set(frame.hidden) if frame is not None else set()
        if name not in lines:
            return  # a band's entry
        hidden = set(self.plot_options[key])
        hidden.symmetric_difference_update({name})
        self._set_plot_option(key, frozenset(hidden))

    def _pick_node(self, name: str) -> None:
        """A line of the all-nodes plot was clicked: show that node (its
        ranges and its heat flows)."""
        if self.node_combo.findText(name) >= 0 and self.node_combo.currentText() != name:
            self.node_combo.setCurrentText(name)

    def _on_axis_chosen(self, text: str) -> None:
        self._set_plot_option("axis", _AXES.get(text, "time"))

    def _update_axis_choice(self, case) -> None:
        """Orbits only when the case knows its orbit period; Eclipses only
        when it knows its sunlight (each says why when off)."""
        known = plots_period_known(case)
        self.axis_combo.setEnabled(known)
        self.axis_combo.setToolTip("The plots' time axis: time from the run's start, or orbits (time over the orbit "
                                   "period)" if known else "Off: this case does not know its orbit period, so the "
                                   "time axis shows time")
        lit = getattr(case, "sunlight", None) is not None
        self.eclipse_check.setEnabled(lit)
        self.eclipse_check.setToolTip("Shade the times the spacecraft is in the planet's shadow on the plots" if lit
                                      else "Off: this case does not carry the run's sunlight")

    @staticmethod
    def _fill(table: DataTable, rows: list[dict], tips: dict | None = None) -> None:
        """``rows`` of a record table under their headings, the unit on a
        second line; the columns of numbers right-aligned, those of names
        (a node, a heater) left (UI audit B11: a node's name was set right);
        ``tips``: per column, a tooltip per row."""
        columns = list(rows[0]) if rows else []
        numeric = [i for i, c in enumerate(columns)
                   if any(isinstance(r.get(c), (int, float)) and not isinstance(r.get(c), bool) for r in rows)]
        tips = tips or {}
        table.set_table([_two_lines(heading(c)) for c in columns],
                        [Row(tuple(_text(r.get(c)) for c in columns),
                             tooltips={col: tip[i] for col, tip in tips.items() if i < len(tip)})
                         for i, r in enumerate(rows)], numeric=numeric, stretch=0)

    # -- saving -------------------------------------------------------------

    def _record(self) -> dict:
        from ..thermal import records

        record = records.record(self.analysis.prepared.scenario, self.analysis, self._result)
        if self.study is not None:
            record["studies"] = [records.study_record(self.study)]
        return record

    def _save_study_clicked(self) -> None:
        if self.study is None:
            return
        stem = f"thermal_{self.study['kind']}_{self.study['case']}".replace(" ", "_")
        path, _ = QFileDialog.getSaveFileName(self, "Save the study table as CSV", f"{stem}.csv", "CSV (*.csv)")
        if path:
            try:
                self.save_study(Path(path))
            except OSError as exc:
                report(self, f"Could not write {path}: {exc}")
                return
            report(self, f"Saved {Path(path).name}", kind="success")

    def save_study(self, path: Path) -> Path:
        """The last study's table as CSV, with its provenance (TH-09)."""
        from ..thermal import records

        records.write_study(self.study, path, self._record())
        export_log.record("thermal", path)
        return path

    def _save_clicked(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Save the thermal analysis to a folder")
        if folder:
            try:
                written = self.save(Path(folder))
            except OSError as exc:
                report(self, f"Could not write {folder}: {exc}")
                return
            report(self, f"Saved {len(written)} files to {folder}", kind="success")

    def save(self, folder: Path) -> list[Path]:
        """The record, the tables and series and the plots in ``folder``."""
        from ..engine import analysis_records
        from ..thermal import records

        record = self._record()
        folder.mkdir(parents=True, exist_ok=True)
        written = [analysis_records.write(folder / "thermal.json", record)]
        written += records.write_tables(self.analysis, folder, record)
        written += records.write_plots(self.analysis, folder, record, png=write_png)
        if self.study is not None:
            stem = f"thermal_{self.study['kind']}_{self.study['case']}".replace(" ", "_").replace("/", "_")
            written.append(records.write_study(self.study, folder / f"{stem}.csv", record))
        export_log.record("thermal", folder)
        return written

    def _save_network_clicked(self) -> None:
        if self._case() is None:
            return
        folder = QFileDialog.getExistingDirectory(self, "Save the thermal network of the case shown to a folder")
        if folder:
            try:
                written = self.save_network(Path(folder))
            except OSError as exc:
                report(self, f"Could not write {folder}: {exc}")
                return
            report(self, f"Saved the {self._case().name} network as {len(written)} files to {folder}",
                   kind="success")

    def save_network(self, folder: Path) -> list[Path]:
        """The network of the case shown (``thermal.exchange``, R11) in
        ``folder``, each file with its provenance."""
        from .. import output_provenance
        from ..engine.analysis_records import _plain
        from ..thermal import exchange

        case = self._case()
        record = self._record()
        written = exchange.write_network(case, folder, spacecraft=record["spacecraft"], run=self._run_name)
        for path in written:
            output_provenance.write_sidecar(path, dict(_plain(record["provenance"]), kind=record["kind"],
                                                       network=case.name, spacecraft=record["spacecraft"]))
        export_log.record("thermal", folder)
        return written

    def _save_plot(self, fmt: str) -> None:
        if not self.temperature_svg:
            return
        case = self._case()
        node = self.node_combo.currentText()
        stem = f"thermal_{case.name}_" + ("temperature" if node == _ALL_NODES else f"{node}_temperature")
        path, _ = QFileDialog.getSaveFileName(self, f"Save the temperature plot as {fmt.upper()}",
                                              f"{stem.replace(' ', '_')}.{fmt}", f"{fmt.upper()} (*.{fmt})")
        if path:
            self.save_plot(Path(path), fmt)

    def save_plot(self, path: Path, fmt: str) -> Path:
        """The temperature plot shown, as SVG or PNG, with its provenance."""
        from .. import output_provenance
        from ..engine.analysis_records import _plain

        if fmt == "svg":
            path.write_text(self.temperature_svg, encoding="utf-8")
        else:
            write_png(self.temperature_svg, path)
        record = self._record()
        output_provenance.write_sidecar(path, dict(_plain(record["provenance"]), kind=record["kind"],
                                                   plot=path.stem, spacecraft=record["spacecraft"]))
        export_log.record("thermal", path)
        return path

    # -- the Thermal area (thermal coherence review S2) ---------------------------------------------------------
    def page_state(self) -> dict:
        """What the Thermal area's workflow strip says of this page (TC-08):
        the spacecraft chosen, the run, whether Solve is on and why not,
        whether it solves, how many cases are shown, and whether the
        scenario in the editor changed after that solve (``stale``; only
        its thermal models: ``stale_model_only``)."""
        stale = (self.analysis is not None and self._editor is not _NO_EDITOR and self._solved_sha is not None and (
            self._editor is None or output_provenance.scenario_sha256(self._editor) != self._solved_sha))
        return {"spacecraft": self.spacecraft_combo.currentText(), "run": self._run_name,
                "result": self._result, "has_run": self._result is not None, "solving": self._worker is not None,
                "can_solve": self.solve_button.isEnabled(), "off_reason": self._off_reason,
                "cases": len(self.analysis.cases) if self.analysis is not None else 0,
                "stale": stale, "stale_model_only": stale and self._solvable is not None
                and self._solvable is self._editor}

    def solve_snapshot(self):
        """The solve shown, with what showing it again needs
        (:class:`.thermal_solves.SolveSnapshot`), or None (TC-09)."""
        from .thermal_solves import SolveSnapshot

        if self.analysis is None or self._result is None:
            return None
        return SolveSnapshot(self._run_name, self.spacecraft_combo.currentText(), self._scenario, self._result,
                             self._base_dir, self.analysis, self._solved_sha, self._solved_edited,
                             stored_note=self._stored_note)

    def restore_solve(self, snapshot) -> bool:
        """Show a kept solve again (TC-09): its run, when not the run shown,
        and its spacecraft, without solving. False while a solve runs or
        when its spacecraft is not in the run."""
        if self._worker is not None:
            return False
        if snapshot.result is not self._result:
            self.set_run(snapshot.scenario, snapshot.result, snapshot.base_dir, snapshot.run_name)
        combo = self.spacecraft_combo
        index = combo.findText(snapshot.spacecraft)
        if index < 0:
            return False
        if index != combo.currentIndex():
            combo.blockSignals(True)
            combo.setCurrentIndex(index)
            combo.blockSignals(False)
        self._solved_sha, self._solving_edited = snapshot.solved_sha, snapshot.solved_edited
        self._stored_note = getattr(snapshot, "stored_note", "")
        self.show_analysis(snapshot.analysis)
        return True
