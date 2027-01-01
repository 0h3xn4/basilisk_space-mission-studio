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

"""ScenarioExplainerWidget: renders ``engine.scenario_explainer.explain()``'s
structured output as a KPI-style stat-tile row, per-section colored
badges, and (for 2+ spacecraft) a comparison table -- never prose, never
a raw bullet-point list (both were tried first and explicitly rejected
by a real user). See that module's own docstring for the full design
rationale and the "don't regress this" discipline.

Shown as the Scenario tree's Overview page (UI overhaul M4b), driven by
``ScenarioEditorWidget.changed`` through :meth:`ScenarioExplainerWidget.request`:
250 ms after the last edit, the explanation is computed in a worker
thread and shown when it is still the latest. Does NOT touch or replace
``scenario_editor.py``'s own free-text ``description`` box -- that one is
hand-written, narrative/pedagogical prose for the 20 bundled templates
specifically; this is a terse, ALWAYS-CURRENT fact summary for any
scenario, built fresh from the scenario's actual current fields.

The Simulation section (slice TR-R2-18, decision TR-101) comes after the
other sections: a ``ValueSheet`` of the integrator, step and recording, a
``ValueTable`` of the tasks and one of the modules per spacecraft (from
the last run's ``pipeline.json`` record, :meth:`ScenarioExplainerWidget.set_pipeline`),
and ``NoteList``s of what is not modelled and of where the tasks come from.
"""

from __future__ import annotations

import copy
import logging

from PySide6.QtCore import QEvent, Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..engine.findings import explanation_lines
from ..engine.scenario_explainer import (
    FORCE_HEADERS,
    MODULE_HEADERS,
    MODULE_NUMERIC,
    TASK_HEADERS,
    TASK_NUMERIC,
    ScenarioExplanation,
    SimulationSummary,
    explain,
    orbit_rows,
    simulation_summary,
    tile_traces,
)
from ..schema.scenario import Scenario
from .flow_layout import FlowLayout
from .badges import ACCENT, DANGER, MUTED, SUCCESS, WARNING, set_badge
from .formation_diagram_widget import FormationDiagramWidget
from .roe_diagram_widget import RoeDiagramWidget
from . import trace_affordance, units
from .shell import INSET_INSIDE
from .theme import CONTENT_MAX_WIDTH_PX, PAGE_INSET, SPACE, set_role
from .value_sheet import NoteList, ValueSheet, ValueTable
from .widgets import set_table_look
from .workspace_panels import window_path
from .background_threads import start_detached

_LOG = logging.getLogger(__name__)

_FORMATION_SECTION_TITLE = "Formation / orbit maintenance"
SIMULATION_TITLE = "Simulation"
# How long after the last edit the explanation is asked for (design rule
# 6: typing-triggered recomputation is debounced).
EXPLAIN_SETTLE_MS = 250  # [ms]

_BADGE_KIND_COLORS = {
    "neutral": MUTED,
    "accent": ACCENT,
    "success": SUCCESS,
    "warning": WARNING,
    "danger": DANGER,
}


def _clear_layout(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.hide()  # gone now, not only once the event loop gets to the deferred delete
            widget.deleteLater()
        elif item.layout() is not None:
            _clear_layout(item.layout())


def _stat_tile(label: str, value: str, unit: str = "") -> QFrame:
    """A tile: its label, and under it one value with its unit beside it in
    the secondary tone (never a sentence of numbers, UI audit UI-14), as a
    card of Results › Overview."""
    frame = QFrame()
    frame.setObjectName("statTile")
    frame.setFrameShape(QFrame.Shape.NoFrame)
    set_role(frame, role="card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(SPACE["md"], SPACE["sm"], SPACE["md"], SPACE["sm"])
    layout.setSpacing(SPACE["xs"])
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(SPACE["xs"])
    value_label = QLabel(value)
    set_role(value_label, role="value")
    value_label.setWordWrap(True)
    value_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    row.addWidget(value_label)
    if unit:
        row.addWidget(set_role(QLabel(unit), tone="secondary"), 0, Qt.AlignmentFlag.AlignBottom)
    row.addStretch(1)
    label_label = QLabel(label)
    set_role(label_label, role="caption")
    layout.addLayout(row)
    layout.insertWidget(0, label_label)
    layout.addStretch(1)  # a tile made taller by its neighbour keeps its text at the top
    return frame


def _badge_label(text: str, kind: str) -> QLabel:
    label = QLabel(text)
    set_badge(label, _BADGE_KIND_COLORS.get(kind, MUTED))
    return label


def _badge_button(text: str, kind: str) -> QPushButton:
    """A badge that opens something: the badge's look, a button's focus and
    keyboard use."""
    button = QPushButton(text)
    button.setFlat(True)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    set_badge(button, _BADGE_KIND_COLORS.get(kind, MUTED))
    return button


# The start values of every new scenario (ScenarioEditorWidget.reset_to_default, SimSettings).
NEW_SCENARIO_EPOCH_UTC = "2030-01-01T00:00:00"
TO_CHECK_TITLE = "To check"


def defaults_to_check(scenario: Scenario) -> list[str]:
    """The key values that are still the start values of a new scenario
    (audit 2026-12 HF-16): they look like inputs, but nobody chose them.
    The epoch is kept (decided as recommended: no empty epoch); the page
    lists it instead."""
    from ..schema.scenario import SimSettings

    found = []
    if scenario.epoch_utc.strip() == NEW_SCENARIO_EPOCH_UTC:
        found.append("Epoch: 2030-01-01 00:00 UTC is the start value of every new scenario. Eclipses, the beta "
                     "angle, space weather and lifetime depend on the date: set the one of your mission "
                     "(Scenario › Epoch).")
    if scenario.sim_settings.duration_days == SimSettings().duration_days:
        found.append(f"Duration: {SimSettings().duration_days:g} day is the start value. Set how long the run "
                     "must be (Scenario › Environment).")
    return found


class _ExplainWorker(QThread):
    """``explain(scenario)`` off the GUI thread; ``done`` carries the
    request's number and the explanation, or None when it failed (logged)."""

    done = Signal(int, object)

    def __init__(self, number: int, scenario: Scenario, pipeline: dict | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.number, self._scenario, self._pipeline = number, scenario, pipeline

    def run(self) -> None:
        try:
            explanation = (explain(self._scenario), orbit_rows(self._scenario), tile_traces(self._scenario),
                           simulation_summary(self._scenario, self._pipeline))
        except Exception:  # noqa: BLE001 -- the page shows its placeholder, never a crashed thread
            _LOG.exception("explaining the scenario failed")
            explanation = None
        self.done.emit(self.number, explanation)


class ScenarioExplainerWidget(QWidget):
    """``set_scenario(Optional[Scenario])`` rebuilds the whole display
    from scratch (clear + repopulate -- mirrors
    ``scenario_editor.py``'s own ``_refresh_propagation_summary()``
    pattern), inside a ``QScrollArea`` so it never forces the window
    taller. ``None`` (e.g. the scenario currently fails validation) shows
    a short placeholder instead of crashing.
    """

    model_requested = Signal(str)  # a 3D model badge was clicked: the spacecraft's name
    #: "How was this computed?" on a tile (gui.calculation_panel.Explanation; slice TR-R1b-13).
    calculation_requested = Signal(object)
    explained = Signal()  # what request() asked for is shown (its explanation or the placeholder)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        # request(): the latest scenario asked for, its number, the number
        # shown, and the worker computing one (one at a time).
        self._requested: Scenario | None = None
        self._number = self._shown = 0
        self._worker: _ExplainWorker | None = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(EXPLAIN_SETTLE_MS)
        self._timer.timeout.connect(self._start_worker)
        self.warning_count = 0  # pre-run warnings currently shown (see engine.scenario_checks)
        self.model_buttons: list = []  # the 3D model badges, as buttons
        self.tiles: list[tuple[str, str, str]] = []  # the tiles shown: (label, value, unit as shown)
        self.tile_frames: list[QFrame] = []
        self.tile_traces: dict = {}  # the trace of each tile, by its label (engine.scenario_explainer.tile_traces)
        self._pipeline: dict | None = None  # the last run's pipeline.json record (set_pipeline)
        # The Simulation section's parts as shown (None when it is not shown), for tests and copying.
        self.simulation_sheet: ValueSheet | None = None
        self.task_table: ValueTable | None = None
        self.module_table: ValueTable | None = None
        self.not_modelled_list: NoteList | None = None
        self.force_table: ValueTable | None = None  # the force model (slice TR-R4-03)
        self.never_modelled_list: NoteList | None = None
        self.simulation_notes: NoteList | None = None
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        # Text wraps to the panel's width (the side panel is narrow), never a
        # sideways scroll bar; tiles and badges flow onto further lines.
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer_layout.addWidget(scroll)

        content = QWidget()
        # The text at its widest, and the scroll bar at the window's edge, not in the middle of the page (LK-7).
        content.setMaximumWidth(CONTENT_MAX_WIDTH_PX)
        self._content_layout = QVBoxLayout(content)
        self._content_layout.setContentsMargins(PAGE_INSET, PAGE_INSET, PAGE_INSET, PAGE_INSET)
        scroll.setWidget(content)
        self.setProperty(INSET_INSIDE, True)  # it scrolls itself: the page inset is inside (UI audit UI-16)

        self._placeholder_label = QLabel(
            "The scenario has a problem (see Problems): fix it to see its summary here."
        )
        self._placeholder_label.setWordWrap(True)
        set_role(self._placeholder_label, tone="secondary")
        self._content_layout.addWidget(self._placeholder_label)

        self._headline_label = QLabel()
        set_role(self._headline_label, role="section-title")
        self._headline_label.setWordWrap(True)
        self._content_layout.addWidget(self._headline_label)

        tiles_box = QWidget()
        self._tiles_row = FlowLayout(tiles_box, spacing=SPACE["sm"], level=True)
        self._content_layout.addWidget(tiles_box)

        # The start values nobody changed (audit 2026-12 HF-16), above the sections.
        self.to_check: list[str] = []
        self._to_check_box = QWidget()
        self._to_check_box.setObjectName("explainSection")
        to_check_layout = QVBoxLayout(self._to_check_box)
        to_check_layout.setContentsMargins(0, 0, 0, SPACE["sm"])
        to_check_layout.setSpacing(SPACE["xs"])
        to_check_layout.addWidget(set_role(QLabel(TO_CHECK_TITLE), role="heading"))
        self._to_check_label = QLabel()
        self._to_check_label.setWordWrap(True)
        set_role(self._to_check_label, tone="caution")
        to_check_layout.addWidget(self._to_check_label)
        self._to_check_box.setVisible(False)
        self._content_layout.addWidget(self._to_check_box)

        self._sections_layout = QVBoxLayout()
        self._sections_layout.setSpacing(SPACE["md"])
        self._content_layout.addLayout(self._sections_layout)

        self._simulation_layout = QVBoxLayout()
        self._simulation_layout.setContentsMargins(0, SPACE["sm"], 0, 0)
        self._simulation_layout.setSpacing(SPACE["sm"])
        self._content_layout.addLayout(self._simulation_layout)

        self._table = QTableWidget()
        self._table.setTabKeyNavigation(False)  # read-only: Tab leaves the table; the arrows move in it (M9)
        self._table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._table.verticalHeader().setVisible(False)  # the Spacecraft column already names each row
        self._table.horizontalHeader().setStretchLastSection(True)
        set_table_look(self._table)  # the DataTable look: headings left, no grid lines, rows at ROW_HEIGHT (B9)
        self._table.installEventFilter(self)  # refit the height when the width changes
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self._table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        # Fitted to its rows (below), so it never scrolls vertically.
        self._table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._content_layout.addWidget(self._table)

        self._content_layout.addStretch(1)

        self.set_scenario(None)

    def _fit_table_height(self) -> None:
        """Fit the table to its rows instead of leaving a tall, mostly
        empty grid -- and, when it is wider than the pane, add room for its
        horizontal scroll bar so the last row isn't cut off."""
        table = self._table
        height = table.horizontalHeader().height() + 2 * table.frameWidth() + 2
        height += sum(table.rowHeight(r) for r in range(table.rowCount()))
        if table.horizontalHeader().length() > table.width() - 2 * table.frameWidth():
            height += table.horizontalScrollBar().sizeHint().height()
        if table.height() != height:
            table.setFixedHeight(height)

    def eventFilter(self, watched, event):  # noqa: N802 -- Qt API name
        if watched is self._table and event.type() == QEvent.Type.Resize and self._table.rowCount():
            self._fit_table_height()
        return super().eventFilter(watched, event)

    def set_scenario(self, scenario: Scenario | None) -> None:
        self.warning_count = 0  # pre-run warnings shown (see engine.scenario_checks)
        self._show_to_check(scenario)
        if scenario is None:
            self.model_buttons = []
            self.tiles, self.tile_frames, self.tile_traces = [], [], {}
            self._placeholder_label.setVisible(True)
            self._headline_label.setVisible(False)
            _clear_layout(self._tiles_row)
            _clear_layout(self._sections_layout)
            self._show_simulation(None)
            self._table.setVisible(False)
            self._table.setRowCount(0)
            self._table.setColumnCount(0)
            return

        self._show_explanation(explain(scenario), orbit_rows(scenario), tile_traces(scenario),
                               simulation_summary(scenario, self._pipeline))

    def set_pipeline(self, record: dict | None) -> None:
        """The record of ``pipeline.json`` of the last run (``ResultSet.pipeline``),
        or None: the Simulation section's tasks and modules come from it
        once the next explanation is shown (``request`` or ``set_scenario``).
        A record of another scenario is not shown (decision TR-101)."""
        self._pipeline = dict(record) if record else None

    # -- asked for after an edit, computed in a worker ---------------------------------
    def request(self, scenario: Scenario | None) -> None:
        """Show ``scenario``'s explanation :data:`EXPLAIN_SETTLE_MS` after the
        last request, computed off the GUI thread; an answer a later
        request overtook is dropped. None shows the placeholder at once."""
        self._number += 1
        self._requested = scenario
        if scenario is None:
            self._timer.stop()
            self._shown = self._number
            self.set_scenario(None)
            self.explained.emit()
            return
        self._timer.start()

    @property
    def pending(self) -> bool:
        """A request not yet shown (waiting, or being computed)."""
        return self._shown != self._number

    def _start_worker(self) -> None:
        if self._worker is not None or self._requested is None:
            return  # one at a time: its end starts the latest
        # A copy: the editor's lists hold the same config objects, and an
        # edit replaces them while the worker reads.
        worker = _ExplainWorker(self._number, copy.deepcopy(self._requested), self._pipeline)  # no parent (K-44)
        worker.done.connect(self._on_explained)
        worker.finished.connect(self._on_worker_finished)
        self._worker = worker
        start_detached(worker)

    def _on_explained(self, number: int, explanation) -> None:
        if number != self._number:
            return  # a later request is waiting or being computed
        self._shown = number
        if explanation is None:
            self.set_scenario(None)
        else:
            self._show_to_check(self._requested)
            self._show_explanation(*explanation)
        self.explained.emit()

    def _show_to_check(self, scenario: Scenario | None) -> None:
        self.to_check = defaults_to_check(scenario) if scenario is not None else []
        self._to_check_label.setText("\n".join(f"• {line}" for line in self.to_check))
        self._to_check_box.setVisible(bool(self.to_check))

    def _on_worker_finished(self) -> None:
        self._worker = None
        if self.pending and not self._timer.isActive():
            self._start_worker()  # a request arrived while it ran, and its wait is over

    def wait_for_worker(self, timeout_ms: int = 30000) -> None:
        """Blocks until a running explanation finishes (shutdown, tests)."""
        if self._worker is not None:
            self._worker.wait(timeout_ms)

    def shut_down(self) -> None:
        """No further explanation (the window closes): a waiting request is
        dropped and a running one waited for."""
        self._timer.stop()
        self._requested = None
        self.wait_for_worker()
        if self._worker is not None and self._worker.isFinished():
            # Its finished signal is still queued for the event loop, which
            # a closing window may not run again: let it go now.
            self._on_worker_finished()

    def _show_explanation(self, explanation: ScenarioExplanation, orbit: list | None = None,
                          traces: dict | None = None, simulation: SimulationSummary | None = None) -> None:
        """``orbit``: the orbit tile as rows (``scenario_explainer.orbit_rows``),
        shown in its place, one tile per value; ``traces``: each tile's
        trace by its label (``scenario_explainer.tile_traces``);
        ``simulation``: the Simulation section
        (``scenario_explainer.simulation_summary``), None for none."""
        self._placeholder_label.setVisible(False)
        self._headline_label.setVisible(True)
        self.tile_traces = dict(traces or {})
        self._render(explanation, orbit or [])
        self._show_simulation(simulation)

    def tile_explanation(self, label: str):
        """The explanation of the tile ``label``: its trace, with the other
        tiles' after it; None for a tile without one. The title names the
        spacecraft of a scenario of one, so a field of its orbit opens in
        its form."""
        from .calculation_panel import Explanation

        trace = self.tile_traces.get(label)
        if trace is None:
            return None
        title = f"Explain: {self._headline_label.text()}"
        count = self.tile_traces.get("Spacecraft")
        if count is not None and len(count.inputs) == 1:
            title += f", {count.inputs[0].value}"
        return Explanation(title, [trace] + [other for other in self.tile_traces.values() if other is not trace])

    def _on_model_badge(self) -> None:
        self.model_requested.emit(self.sender().property("spacecraft"))

    def _render(self, explanation: ScenarioExplanation, orbit: list) -> None:
        self.model_buttons = []
        self.warning_count = sum(len(s.notes) for s in explanation.sections if s.title == "Check before running")
        self._headline_label.setText(explanation.headline)

        _clear_layout(self._tiles_row)
        self.tiles = []
        for tile in explanation.stat_tiles:
            if tile.label == "Orbit" and orbit:
                self.tiles += units.display_rows(orbit)  # one tile per value, not "Classical 97.03 deg, ..."
            else:
                self.tiles.append((tile.label, tile.value, ""))
        self.tile_frames = [_stat_tile(*tile) for tile in self.tiles]
        for (label, _value, _unit), frame in zip(self.tiles, self.tile_frames):
            if label in self.tile_traces:  # How was this computed? (TR-R1b-13)
                frame.setFocusPolicy(Qt.FocusPolicy.TabFocus)
                trace_affordance.install(frame, lambda label=label: self.tile_explanation(label),
                                         self.calculation_requested.emit)
            self._tiles_row.addWidget(frame)

        _clear_layout(self._sections_layout)
        for section in explanation.sections:
            section_widget = QWidget()
            # Transparent: the theme's base "QWidget" rule otherwise painted
            # each section as a grey band across this tab's white pane.
            section_widget.setObjectName("explainSection")
            section_layout = QVBoxLayout(section_widget)
            section_layout.setContentsMargins(0, 0, 0, 0)
            section_layout.setSpacing(SPACE["xs"])

            title_label = QLabel(section.title)
            set_role(title_label, role="heading")
            section_layout.addWidget(title_label)

            if section.badges:
                badges_box = QWidget()
                badges_row = FlowLayout(badges_box, spacing=6)
                for badge in section.badges:
                    if badge.spacecraft:
                        button = _badge_button(badge.label, badge.kind)
                        button.setToolTip(f"Open the 3D model editor for {badge.spacecraft}")
                        button.setProperty("spacecraft", badge.spacecraft)
                        button.clicked.connect(self._on_model_badge)
                        self.model_buttons.append(button)
                        badges_row.addWidget(button)
                    else:
                        badges_row.addWidget(_badge_label(badge.label, badge.kind))
                section_layout.addWidget(badges_box)

            for note in section.notes:
                note_label = QLabel(window_path(note))
                note_label.setWordWrap(True)
                set_role(note_label, tone="secondary")
                # a warning's rule (engine.findings), on hover, its paths written with "›" (UI-23)
                rule = window_path("\n".join(explanation_lines(note)))
                if rule:
                    note_label.setToolTip(rule)
                    note_label.setAccessibleDescription(rule)
                section_layout.addWidget(note_label)

            # The formation-geometry diagram(s) belong right alongside the
            # section whose badges they illustrate -- "Station-keeping"/
            # "Phasing-keeping" badges name the mechanism, the diagram
            # depicts it (per the dataviz skill's own "depict the
            # mechanism, not its name" guidance, and direct user feedback
            # that an earlier badges-only design still lacked "depth of
            # information").
            if section.title == _FORMATION_SECTION_TITLE:
                for diagram in explanation.formation_diagrams:
                    section_layout.addWidget(FormationDiagramWidget(diagram))
                for diagram in explanation.roe_diagrams:
                    section_layout.addWidget(RoeDiagramWidget(diagram))

            self._sections_layout.addWidget(section_widget)

        if explanation.spacecraft_table:
            columns = []
            for row in explanation.spacecraft_table:
                for key in row.facts:
                    if key not in columns:
                        columns.append(key)
            self._table.setVisible(True)
            self._table.setColumnCount(1 + len(columns))
            self._table.setHorizontalHeaderLabels(["Spacecraft"] + columns)
            self._table.setRowCount(len(explanation.spacecraft_table))
            for row_index, row in enumerate(explanation.spacecraft_table):
                self._table.setItem(row_index, 0, QTableWidgetItem(row.name))
                for col_index, column in enumerate(columns, start=1):
                    self._table.setItem(row_index, col_index, QTableWidgetItem(row.facts.get(column, "")))
            self._table.resizeColumnsToContents()
            self._fit_table_height()
        else:
            self._table.setVisible(False)
            self._table.setRowCount(0)
            self._table.setColumnCount(0)

    def _show_simulation(self, summary: SimulationSummary | None) -> None:
        """The Simulation section (decision TR-101): values in a sheet and
        tables, never a sentence of numbers (design rule 4)."""
        _clear_layout(self._simulation_layout)
        self.simulation_sheet = self.task_table = self.module_table = None
        self.not_modelled_list = self.simulation_notes = None
        self.force_table = self.never_modelled_list = None
        if summary is None:
            return
        self._simulation_layout.addWidget(set_role(QLabel(SIMULATION_TITLE), role="heading"))
        self.simulation_sheet = ValueSheet("Integration and recording", summary.settings)
        self._simulation_layout.addWidget(self.simulation_sheet)
        if summary.forces:
            self.force_table = ValueTable("Force model", FORCE_HEADERS, summary.forces)
            self.force_table.wrap_column(2)  # the model: never wider than the pane
            self._simulation_layout.addWidget(self.force_table)
        if summary.tasks:
            self.task_table = ValueTable("Tasks, in execution order", TASK_HEADERS, summary.tasks,
                                         numeric=TASK_NUMERIC)
            self._simulation_layout.addWidget(self.task_table)
        if summary.modules:
            self.module_table = ValueTable("Modules per spacecraft", MODULE_HEADERS, summary.modules,
                                           numeric=MODULE_NUMERIC)
            self._simulation_layout.addWidget(self.module_table)
        if summary.notes:
            self.simulation_notes = NoteList("note", summary.notes)
            self._simulation_layout.addWidget(self.simulation_notes)
        if summary.not_modelled:
            self._simulation_layout.addWidget(set_role(QLabel("Not modelled"), role="caption"))
            self.not_modelled_list = NoteList("note", summary.not_modelled)
            self._simulation_layout.addWidget(self.not_modelled_list)
        if summary.never_modelled:
            self._simulation_layout.addWidget(set_role(QLabel("Not in any run of this app"), role="caption"))
            self.never_modelled_list = NoteList("note", summary.never_modelled)
            self._simulation_layout.addWidget(self.never_modelled_list)
