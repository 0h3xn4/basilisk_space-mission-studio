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

"""Run › Pipeline (slices TR-R2-13 and TR-R2-14, design section R2,
decisions TR-100 and TR-101): the modules of the last run's simulation in
execution order, as a lane graph above a ``DataTable``.

The page shows the record of ``pipeline.json`` (``engine.pipeline_export``,
decision TR-97) that the run worker made (``ResultSet.pipeline``): the
command ``spacemissionstudio pipeline``, the file and this page show one
record. The page only turns the record into rows; it builds and runs
nothing, so it does no heavy work on the GUI thread.

One row per module:

=============  ======================================================
Column         From the record's module
=============  ======================================================
#              ``index``, the execution index (the first sort)
Spacecraft     ``engine.pipeline_export.owner_text``: the spacecraft,
               ``shared`` or ``-``
Class          ``class`` (``-`` when it is not known)
Tag            ``tag``, the Basilisk model tag
Task           ``task``
Rate [Hz]      ``rate_hz`` (``-`` when the record has none)
Priority       ``priority``, the module's priority in its task
=============  ======================================================

A header click sorts by a column (numbers by value). The filter keeps the
modules whose spacecraft, class, tag or task contains its text (case does
not matter), after a pause in typing. Before a run, and after a run that
kept no record, the page shows its empty state with **Run**.

**The lane graph** (:class:`LaneGraph`, a ``QGraphicsView``) has one
lane per task, in the record's task order (execution order). The lane's
heading gives the task's name, its rate [Hz] and its count of modules.
Each module is a box in its lane, in execution order from left to right:
its tag (monospace) and its class. A flight software module has rounded
corners and ``FSW`` before its class, as the DOT output rounds it. Each
connection of the record is a line with an arrowhead from the source box
to the target box (its source and target messages on hover). Colours and
fonts are the theme's tokens; the graph draws again when the theme
changes. The scene is built only while the page shows (design rule 6), and
again when a new record or theme comes.

:func:`module_rows` gives the rows and :func:`lane_layout` the graph's
geometry without Qt, for tests and text.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFontMetrics, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (QFrame, QGraphicsScene, QGraphicsView, QHBoxLayout, QLineEdit, QPushButton,
                               QSplitter, QVBoxLayout, QWidget)

from ..engine import pipeline_export
from .data_table import DataTable, Row
from .theme import RADIUS, SPACE, TOKENS, mono_font, on_change, ui_font
from .widgets import EmptyState, set_off_reason

HEADERS = ("#", "Spacecraft", "Class", "Tag", "Task", "Rate [Hz]", "Priority")
ORDER, SPACECRAFT, CLASS, TAG, TASK, RATE, PRIORITY = range(len(HEADERS))
_NUMERIC = (ORDER, RATE, PRIORITY)
_CODE = (CLASS, TAG)  # identifiers: the monospace font
_FILTERED = (SPACECRAFT, CLASS, TAG, TASK)  # the columns the filter reads
NO_RECORD = "No pipeline yet: run the scenario to list its modules."  # why the filter and Copy are off (UI-42)
FILTER_DELAY_MS = 250  # [ms] the pause in typing before the filter applies (CLAUDE.md, design rule 6)


def _rate_text(rate_hz) -> str:
    return "-" if rate_hz is None else f"{rate_hz:g}"  # as the text table of the pipeline command


def module_rows(record: dict | None) -> list[tuple[str, ...]]:
    """The texts of the page's rows (:data:`HEADERS`), one per module of
    the ``pipeline.json`` record ``record``, in execution order. Empty for
    no record (``{}`` or None)."""
    if not record:
        return []
    return [(str(module["index"]), pipeline_export.owner_text(module), module["class"] or "-", module["tag"],
             module["task"], _rate_text(module["rate_hz"]), str(module["priority"]))
            for module in record.get("modules", ())]


def _sort_keys(module: dict, cells: tuple[str, ...]) -> tuple:
    """The values a header click sorts by: numbers by value, texts as shown."""
    rate = module["rate_hz"]
    return (module["index"], cells[SPACECRAFT], cells[CLASS], cells[TAG], cells[TASK],
            -1.0 if rate is None else float(rate), module["priority"])


# -- the lane graph (TR-R2-14) ------------------------------------------------------------------

LANE_HEADING_PX = 160  # [px] the lane headings' column (task name, rate, count)
BOX_WIDTH_PX = 168  # [px] a module's box
BOX_HEIGHT_PX = 40  # [px] two lines: the tag and the class
BOX_GAP_PX = 32  # [px] between two boxes of a lane (room for the arrows)
LANE_PAD_PX = 8  # [px] above and below the boxes of a lane
LANE_GAP_PX = 4  # [px] between two lanes: the canvas shows through (surfaces, not lines)
_TEXT_PAD_PX = 8  # [px] left of a box's or heading's text
_ARROW_PX = 8  # [px] an arrowhead's length
_LINE_PX = 1  # [px] the boxes' borders and the connections
GRAPH_SHARE = 0.6  # [-] the most of the page's height the graph takes at first (the table keeps the rest)


@dataclass
class Lane:
    """One task's lane: ``key`` (process, task), its heading's texts and
    ``top`` [px], ``height`` [px] in the scene."""

    key: tuple[str, str]
    name: str
    detail: str
    top: float
    height: float


@dataclass
class Box:
    """One module's box: the record's ``module``, its ``lane`` (index) and
    its rectangle (``x``, ``y``, ``width``, ``height``, [px])."""

    module: dict
    lane: int
    x: float
    y: float
    width: float = BOX_WIDTH_PX
    height: float = BOX_HEIGHT_PX


@dataclass
class LaneLayout:
    """The lane graph's geometry (:func:`lane_layout`): the lanes, a box
    per module key and each connection as ``(source key, target key,
    tooltip)``; ``width`` and ``height`` [px] of the whole graph."""

    lanes: list[Lane] = field(default_factory=list)
    boxes: dict[str, Box] = field(default_factory=dict)
    edges: list[tuple[str, str, str]] = field(default_factory=list)
    width: float = 0.0
    height: float = 0.0


def _task_detail(task: dict) -> str:
    count = task["modules"]
    return f"{_rate_text(task['rate_hz'])} Hz, {count} module{'' if count == 1 else 's'}"


def lane_layout(record: dict | None) -> LaneLayout:
    """The lane graph of the ``pipeline.json`` record ``record`` (see the
    module docstring); empty for no record. A connection whose source or
    target is not a module of the record, or that links a module to
    itself, is not drawn."""
    layout = LaneLayout()
    if not record or not record.get("modules"):
        return layout
    lane_of: dict[tuple[str, str], int] = {}
    for task in record.get("tasks", ()):
        lane_of[(task["process"], task["name"])] = len(layout.lanes)
        layout.lanes.append(Lane((task["process"], task["name"]), task["name"], _task_detail(task), 0.0, 0.0))
    columns: dict[int, int] = {}  # lane -> boxes placed so far
    for module in sorted(record["modules"], key=lambda m: m["index"]):
        key = (module["process"], module["task"])
        if key not in lane_of:  # a module of a task the record does not list: a lane of its own
            lane_of[key] = len(layout.lanes)
            layout.lanes.append(Lane(key, module["task"], f"{_rate_text(module['rate_hz'])} Hz", 0.0, 0.0))
        lane = lane_of[key]
        column = columns.get(lane, 0)
        columns[lane] = column + 1
        layout.boxes[module["key"]] = Box(module, lane, LANE_HEADING_PX + BOX_GAP_PX + column * (BOX_WIDTH_PX + BOX_GAP_PX),
                                          0.0)
    height = BOX_HEIGHT_PX + 2 * LANE_PAD_PX  # [px] every lane: one row of boxes
    for number, lane in enumerate(layout.lanes):
        lane.top, lane.height = number * (height + LANE_GAP_PX), height
    for box in layout.boxes.values():
        box.y = layout.lanes[box.lane].top + LANE_PAD_PX
    for connection in record.get("connections", ()):
        (source, out_message), (target, in_message) = connection["source"], connection["target"]
        if source in layout.boxes and target in layout.boxes and source != target:
            layout.edges.append((source, target, f"{source}.{out_message} -> {target}.{in_message} "
                                                 f"({connection['payload']})"))
    widest = max(columns.values(), default=0)
    layout.width = LANE_HEADING_PX + BOX_GAP_PX + widest * (BOX_WIDTH_PX + BOX_GAP_PX)
    layout.height = len(layout.lanes) * (height + LANE_GAP_PX) - LANE_GAP_PX
    return layout


def _edge_path(source: Box, target: Box) -> QPainterPath:
    """A connection from the right of ``source`` to the left of
    ``target``: a smooth curve, which bends out to the right and back when
    the target is not to the right of the source."""
    start = QPointF(source.x + source.width, source.y + source.height / 2)
    end = QPointF(target.x - _ARROW_PX, target.y + target.height / 2)
    reach = max(abs(end.x() - start.x()) / 2, float(BOX_GAP_PX))  # [px] how far the curve leaves each box
    path = QPainterPath(start)
    path.cubicTo(QPointF(start.x() + reach, start.y()), QPointF(end.x() - reach, end.y()), end)
    return path


def _arrowhead(target: Box) -> QPolygonF:
    tip = QPointF(target.x, target.y + target.height / 2)
    half = _ARROW_PX / 2  # [px]
    return QPolygonF([tip, QPointF(tip.x() - _ARROW_PX, tip.y() - half), QPointF(tip.x() - _ARROW_PX, tip.y() + half)])


def _elided(text: str, font, width: float) -> str:
    return QFontMetrics(font).elidedText(text, Qt.TextElideMode.ElideMiddle, int(width))


class LaneGraph(QGraphicsView):
    """The lane graph (see the module docstring). :meth:`set_record` keeps
    the record; the scene is made when the view shows (:meth:`build`).
    ``box_items``: module key -> its box; ``edge_items``: one per drawn
    connection; ``lane_items``: one background per lane."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setFrameShape(QFrame.Shape.NoFrame)  # surfaces, not lines
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.setAccessibleName("Pipeline lane graph")
        self.setToolTip("One lane per task; the modules in execution order; arrows from output to input. "
                        "Drag to move around.")
        self.record: dict = {}
        self.layout_: LaneLayout = LaneLayout()
        self.box_items: dict = {}
        self.edge_items: list = []
        self.lane_items: list = []
        self._stale = True
        on_change(self._on_theme)

    def set_record(self, record: dict | None) -> None:
        self.record = record or {}
        self._stale = True
        self.updateGeometry()
        if self.isVisible():
            self.build()

    def _on_theme(self, _mode=None) -> None:
        self._stale = True
        if self.isVisible():
            self.build()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        if self._stale:
            self.build()

    def content_height(self) -> int:
        """[px] The height of the whole graph of the record (one row of boxes a lane)."""
        lanes = len({(m["process"], m["task"]) for m in self.record.get("modules", ())})
        return lanes * (BOX_HEIGHT_PX + 2 * LANE_PAD_PX + LANE_GAP_PX) - LANE_GAP_PX if lanes else 0

    @property
    def stale(self) -> bool:
        """The scene does not show the record and theme yet (it is made when the view shows)."""
        return self._stale

    def build(self) -> None:
        """Make the scene from the record, in the theme's colours and fonts."""
        self._stale = False
        scene = self.scene()
        scene.clear()
        self.box_items, self.edge_items, self.lane_items = {}, [], []
        self.layout_ = layout = lane_layout(self.record)
        scene.setBackgroundBrush(QColor(TOKENS["bg.canvas"]))
        no_pen = QPen(Qt.PenStyle.NoPen)
        heading_font, detail_font = ui_font("small", "semibold"), ui_font("caption")
        tag_font, class_font = mono_font("small"), ui_font("caption")
        primary, secondary = QColor(TOKENS["text.primary"]), QColor(TOKENS["text.secondary"])
        for lane in layout.lanes:
            item = scene.addRect(QRectF(0, lane.top, layout.width, lane.height), no_pen,
                                 QBrush(QColor(TOKENS["bg.surface"])))
            self.lane_items.append(item)
            text_width = LANE_HEADING_PX - 2 * _TEXT_PAD_PX  # [px]
            name = scene.addSimpleText(_elided(lane.name, heading_font, text_width), heading_font)
            name.setBrush(primary)
            name.setPos(_TEXT_PAD_PX, lane.top + LANE_PAD_PX)
            name.setToolTip(f"Task {lane.name} (process {lane.key[0]})")
            detail = scene.addSimpleText(_elided(lane.detail, detail_font, text_width), detail_font)
            detail.setBrush(secondary)
            detail.setPos(_TEXT_PAD_PX, lane.top + LANE_PAD_PX + BOX_HEIGHT_PX / 2)
        # The connections in the secondary text colour: neutral, and 3:1 on the lanes (border.strong read too faint).
        line = QPen(secondary, _LINE_PX)
        arrow = QBrush(secondary)
        for source, target, tip in layout.edges:
            path = scene.addPath(_edge_path(layout.boxes[source], layout.boxes[target]), line)
            path.setToolTip(tip)
            head = scene.addPolygon(_arrowhead(layout.boxes[target]), no_pen, arrow)
            head.setToolTip(tip)
            self.edge_items.append(path)
        border = QPen(QColor(TOKENS["border.subtle"]), _LINE_PX)
        fill = QBrush(QColor(TOKENS["bg.raised"]))
        text_width = BOX_WIDTH_PX - 2 * _TEXT_PAD_PX  # [px]
        for key, box in layout.boxes.items():
            module = box.module
            outline = QPainterPath()
            radius = RADIUS["panel"] if module["flight_software"] else 0  # [px] flight software is rounded
            outline.addRoundedRect(QRectF(box.x, box.y, box.width, box.height), radius, radius)
            item = scene.addPath(outline, border, fill)
            item.setToolTip(_box_tooltip(module))
            item.setData(0, key)
            self.box_items[key] = item
            tag = scene.addSimpleText(_elided(module["tag"], tag_font, text_width), tag_font)
            tag.setBrush(primary)
            tag.setPos(box.x + _TEXT_PAD_PX, box.y + _TEXT_PAD_PX / 2)
            kind = ("FSW · " if module["flight_software"] else "") + (module["class"] or "-")
            text = scene.addSimpleText(_elided(kind, class_font, text_width), class_font)
            text.setBrush(secondary)
            text.setPos(box.x + _TEXT_PAD_PX, box.y + box.height / 2)
            for label in (tag, text):
                label.setToolTip(item.toolTip())
        scene.setSceneRect(QRectF(0, 0, layout.width, layout.height))


def _box_tooltip(module: dict) -> str:
    owner = pipeline_export.owner_text(module)
    return "\n".join((module["tag"], f"Class: {module['class'] or '-'}", f"Spacecraft: {owner}",
                      f"Task: {module['task']} ({_rate_text(module['rate_hz'])} Hz), priority {module['priority']}",
                      f"Execution index: {module['index']}") + (("Flight software",) if module["flight_software"]
                                                                  else ()))


class PipelineView(QWidget):
    """Run › Pipeline (see the module docstring). ``run_requested``: the
    empty state's Run."""

    run_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.record: dict = {}
        self._haystacks: list[str] = []  # per model row: the filtered columns, lower case
        self._fit_pending = False  # the graph's height is set at the next show (_fit_graph)
        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE["sm"])
        bar = QHBoxLayout()
        bar.setSpacing(SPACE["sm"])
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("Filter: a spacecraft, class, tag or task")
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.setAccessibleName("Filter the modules")
        self.filter_edit.textChanged.connect(self._on_filter_typed)
        bar.addWidget(self.filter_edit, 1)
        self.copy_button = QPushButton("Copy")
        self.copy_button.setToolTip("Copy the selected modules, or all modules shown, as tab-separated text (Ctrl+C)")
        bar.addWidget(self.copy_button)
        layout.addLayout(bar)

        # The one empty state (UI audit UI-15); its Run is secondary, the top bar's Run is the accent (UI-03).
        self.empty = EmptyState("No pipeline yet", "Run the scenario. Its modules are listed here in execution order, "
                                "with their spacecraft, class, tag, task, rate and priority.", "Run")
        self.empty_run_button = self.empty.button
        self.empty_run_button.clicked.connect(self.run_requested)
        layout.addWidget(self.empty, 1)

        self.graph = LaneGraph()
        self.table = DataTable("No module matches the filter.")
        self.table.set_sortable(ORDER)
        self.copy_button.clicked.connect(self.table.copy)
        # The graph above the table; the splitter's handle is the one line between them.
        self.splitter = QSplitter(Qt.Orientation.Vertical)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.addWidget(self.graph)
        self.splitter.addWidget(self.table)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 1)
        layout.addWidget(self.splitter, 1)

        self._filter_timer = QTimer(self)
        self._filter_timer.setSingleShot(True)
        self._filter_timer.setInterval(FILTER_DELAY_MS)
        self._filter_timer.timeout.connect(self.apply_filter)
        self.set_record(None)

    def set_record(self, record: dict | None) -> None:
        """Show the modules of the ``pipeline.json`` record ``record``
        (``ResultSet.pipeline``); None or ``{}``: the empty state."""
        self.record = record or {}
        modules = list(self.record.get("modules", ()))
        texts = module_rows(self.record)
        # The class's Python module on hover (the record's class_module), when it is known.
        rows = [Row(cells, keys=_sort_keys(module, cells),
                    tooltips={CLASS: module["class_module"]} if module.get("class_module") else {})
                for module, cells in zip(modules, texts, strict=True)]
        self._haystacks = ["\n".join(cells[c] for c in _FILTERED).lower() for cells in texts]
        if rows:
            self.table.set_table(HEADERS, rows, numeric=_NUMERIC, stretch=TAG, code=_CODE)
            self.table.sort_by(ORDER)
        else:
            self.table.clear()
        self.graph.set_record(self.record if rows else None)
        shown = bool(rows)
        self.splitter.setVisible(shown)
        self._fit_pending = shown
        self._fit_graph()
        self.empty.setVisible(not shown)
        set_off_reason(self.filter_edit, shown, NO_RECORD)
        set_off_reason(self.copy_button, shown, NO_RECORD)
        self.apply_filter()

    def _fit_graph(self) -> None:
        """The graph as tall as its lanes, up to :data:`GRAPH_SHARE` of the
        page, the table below; once a new record shows (again at the
        page's first show, when it was hidden)."""
        if not self._fit_pending or not self.isVisible():
            return
        self._fit_pending = False
        self.layout().activate()  # the splitter at its real height
        total = self.splitter.height()
        graph = min(self.graph.content_height() + 2 * self.graph.frameWidth() + SPACE["sm"], int(total * GRAPH_SHARE))
        self.splitter.setSizes([graph, max(total - graph, 1)])

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        self._fit_graph()

    def _on_filter_typed(self, _text: str) -> None:
        self._filter_timer.start()  # applied after a pause in typing

    def apply_filter(self) -> None:
        """Keep the modules whose spacecraft, class, tag or task contains
        the filter's text; say so when none does."""
        self._filter_timer.stop()
        needle = self.filter_edit.text().strip().lower()
        if not self._haystacks:
            return
        haystacks = self._haystacks
        self.table.set_row_filter(None if not needle else lambda row: needle in haystacks[row])
        self.table.stack.setCurrentWidget(self.table.view if self.table.row_count() else self.table.empty)
