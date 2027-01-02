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

"""Run › Pipeline (slices TR-R2-13 to TR-R2-17, design section R2,
decisions TR-100 and TR-103 to TR-106): the modules of the scenario's
simulation in execution order, before and after a run, as a ``DataTable``
or as a lane graph.

The page shows the record of ``pipeline.json`` (``engine.pipeline_export``,
decision TR-97) that the run worker made (``ResultSet.pipeline``): the
command ``spacemissionstudio pipeline``, the file and this page show one
record. The page only turns the record into rows; it builds and runs
nothing on the GUI thread.

**Before a run** (slice TR-R2-17, decision TR-106): while the page shows
and no run is going, the editor's scenario is built without a run, 250 ms
after the last change, when it is not the scenario of the record shown.
The build runs in a child process (``gui.pipeline_process``, waited for by
``run_worker.PipelineWorker``), with the build journal on, as the
``pipeline`` command builds; so the inspector shows the parameters as
built. A line under the bar says what the page shows (before a run, or
the last run) and has **Cancel** while a build runs; a run's record
replaces the build's.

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

The table's rows are made when they show (``LazyRows``), and the page
filters and sorts them itself, so a record of 1000 spacecraft (20,000
modules) fills, sorts and filters in less than 50 ms (slice TR-R2-15).

**Graph** (slice TR-R2-14, decision TR-103) shows the same record as a
lane graph (:class:`LaneGraph`, a ``QGraphicsView``): the lanes grouped by
spacecraft (slice TR-R2-15, decision TR-104), one lane per spacecraft and
task, the lane's modules from left to right in execution order, and one
line per pair of connected modules, from the output side of the source to
the input side of the target. The **Spacecraft** chooser shows one
spacecraft with the shared modules, or all spacecraft up to
:data:`ALL_LIMIT` modules; above it, one spacecraft at a time. A module shows its tag,
its class and ``FSW`` for flight software. A click on a module selects it
and marks its connections with the accent. Ctrl+wheel, Ctrl++ and Ctrl+-
zoom; Ctrl+0 fits the graph. All colours come from the theme's tokens;
the graph restyles on a theme change. It is built only when it shows.

A module chosen in the table (its current row) or in the graph (a
click) shows in the **module inspector** beside them (slice TR-R2-16,
decision TR-105): its tag, class and owner; a sheet of its facts; **Open
model page**, the bundled model page that describes its class
(:data:`MODEL_PAGES`), in Help; its parameters as built, each with its
value, unit and source, from the record's build journal; and its messages
with their payloads and connections. A run of the app keeps the journal
(decision TR-99); a Monte Carlo case and a segmented run over 100 days
keep none, so there the inspector says where the parameters are.
**Override...** under the parameters replaces the picked value that an
engine default or Basilisk gives with a value override in the scenario,
with a reason (slice TR-R6-15, :mod:`.override_dialog`). **Drive from
a file...** under the messages drives the picked output message from a
CSV file, and **Replace with a plugin...** puts an installed plugin's
function in place of the module (slice TR-R6-17).

:func:`module_rows` gives the rows, :func:`lane_layout` the graph's
layout, and :func:`module_facts`, :func:`parameter_rows` and
:func:`message_rows` the inspector's content, without Qt, for tests and
text.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from operator import itemgetter

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QBrush, QColor, QFontMetrics, QKeySequence, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QApplication, QGraphicsItem, QGraphicsPathItem, QGraphicsRectItem, QGraphicsScene,
                               QGraphicsSimpleTextItem, QGraphicsView, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QSplitter, QStyle, QVBoxLayout, QWidget)

from .. import output_provenance
from ..engine import build_journal, pipeline_export
from . import theme
from . import override_dialog
from .data_table import DataTable, LazyRows, Row
from .theme import INSPECTOR_WIDTH, RADIUS, SPACE, set_role
from .value_sheet import ValueSheet
from .widgets import ComboBox, EmptyState, ScrollBody, SegmentedControl, set_off_reason

HEADERS = ("#", "Spacecraft", "Class", "Tag", "Task", "Rate [Hz]", "Priority")
ORDER, SPACECRAFT, CLASS, TAG, TASK, RATE, PRIORITY = range(len(HEADERS))
_NUMERIC = (ORDER, RATE, PRIORITY)
_CODE = (CLASS, TAG)  # identifiers: the monospace font
NO_RECORD = "No pipeline yet: run the scenario to list its modules."  # why the filter and Copy are off (UI-42)
FILTER_DELAY_MS = 250  # [ms] the pause in typing before the filter applies (CLAUDE.md, design rule 6)
PREBUILD_DELAY_MS = 250  # [ms] the pause after a change, or after the page shows, before a build without a run
BUILDING = "Building the scenario without a run to list its modules..."
FROM_BUILD = "Before a run: the scenario as built, not run. The parameters as built come from its build journal."
FROM_RUN = "From the last run."
BUILD_FAILED = "The scenario could not be built before a run: {reason}"
EMPTY_TEXT = ("Run the scenario. Its modules are listed here in execution order, with their spacecraft, class, "
              "tag, task, rate and priority.")


def _rate_text(rate_hz) -> str:
    return "-" if rate_hz is None else f"{rate_hz:g}"  # as the text table of the pipeline command


def _cells(module: dict) -> tuple[str, ...]:
    """The texts of a module's row (:data:`HEADERS`)."""
    return (str(module["index"]), pipeline_export.owner_text(module), module["class"] or "-", module["tag"],
            module["task"], _rate_text(module["rate_hz"]), str(module["priority"]))


def module_rows(record: dict | None) -> list[tuple[str, ...]]:
    """The texts of the page's rows (:data:`HEADERS`), one per module of
    the ``pipeline.json`` record ``record``, in execution order. Empty for
    no record (``{}`` or None)."""
    if not record:
        return []
    return [_cells(module) for module in record.get("modules", ())]


_SORT_KEYS = {  # the value a header click sorts a column by: numbers by value, texts as shown
    ORDER: itemgetter("index"), SPACECRAFT: pipeline_export.owner_text, CLASS: lambda m: m["class"] or "-",
    TAG: itemgetter("tag"), TASK: itemgetter("task"),
    RATE: lambda m: -1.0 if m["rate_hz"] is None else float(m["rate_hz"]), PRIORITY: itemgetter("priority")}


OVERRIDE_NOTE = "overridden"  # under the tag of a module with an override (slice TR-R6-18, decision OV-26)
_KIND_TEXT = {"value": "value", "message": "message from a file", "module": "plugin's function"}


def override_lines(marks: list[dict]) -> list[str]:
    """One line per override of a module (the record's ``overrides``):
    what it replaces, with what, and why."""
    return [f"Overridden: {mark['target']} by {_KIND_TEXT.get(mark['kind'], mark['kind'])} {mark['by']} "
            f"({mark['reason']})" for mark in marks]


class _ModuleRows(LazyRows):
    """The table's rows, made when the view shows them, so a record of a
    thousand spacecraft fills the table at once (slice TR-R2-15); sorted
    by each column's values. A module with an override has
    :data:`OVERRIDE_NOTE` under its tag and says what in its tooltip."""

    def __init__(self, modules: list[dict], record: dict | None = None) -> None:
        super().__init__(len(modules))
        self.modules = modules
        self.order = list(range(len(modules)))
        self.record = record or {}

    def module(self, index: int) -> dict:
        """The module of row ``index`` in the order shown."""
        return self.modules[self.order[index]]

    def make(self, index: int) -> Row:
        module = self.module(index)
        # The class's Python module on hover (the record's class_module), when it is known.
        tooltips = {CLASS: module["class_module"]} if module.get("class_module") else {}
        marks = pipeline_export.overrides_of(self.record, module["tag"]) if self.record.get("overrides") else []
        if marks:
            tooltips[TAG] = "\n".join(override_lines(marks))
        return Row(_cells(module), tooltips=tooltips, notes={TAG: OVERRIDE_NOTE} if marks else {})

    def sort(self, column: int, descending: bool) -> None:
        key = _SORT_KEYS.get(column)
        if key is None:
            return
        values = list(map(key, self.modules))  # itemgetter where it can: 20,000 modules in a few ms
        if column == ORDER and all(a < b for a, b in zip(values, values[1:])):
            # A record is in execution order (pipeline_export.in_order): the order needs no sort.
            self.order = list(range(len(values)))[::-1] if descending else list(range(len(values)))
            return
        self.order = sorted(range(len(values)), key=values.__getitem__, reverse=descending)


# -- the lane graph (slice TR-R2-14, decision TR-103) ------------------------------------------

LANE_LABEL_WIDTH = 168  # [px] the lane's title column, left of its first module
BOX_WIDTH = 184  # [px] a module
BOX_HEIGHT = 44  # [px] a module: its tag and its class, one line each
BOX_GAP = SPACE["xxl"]  # [px] between two modules of a lane: room for a connection
LANE_PAD = SPACE["md"]  # [px] above and below the modules of a lane
LANE_GAP = SPACE["xs"]  # [px] between two lanes: the canvas shows through
LANE_HEIGHT = BOX_HEIGHT + 2 * LANE_PAD  # [px]
TEXT_PAD = SPACE["sm"]  # [px] the text inset in a module and a lane title
ARC_RISE = (LANE_PAD * 2, 6.0, 96.0)  # [px] an arc's control height in a lane: at a span of 2, per further slot, most
ARROW = (6.0, 4.0)  # [px] an arrowhead's length and half width
ZOOM_STEP = 1.15  # [-] one wheel notch or key press
ZOOM_RANGE = (0.25, 2.0)  # [-] the smallest and largest zoom
GRAPH_ONLY_TABLE = "The filter and Copy apply to the table: choose Table to use them."  # why they are off (UI-42)
ALL_LIMIT = 300  # modules: the most that "All spacecraft" draws (about 30 ms to build, decision TR-104)
ALL_SPACECRAFT = "All spacecraft"
TOO_MANY = (f"More than {ALL_LIMIT} modules: the graph shows one spacecraft at a time, with the shared modules. "
            "The table lists every module.")


@dataclass(frozen=True)
class Lane:
    """The modules of one owner in one task: the owner
    (``pipeline_export.owner_text``: the spacecraft, ``shared`` or ``-``),
    the task's name, process and rate (``None`` when the record has none),
    the keys of its modules in execution order, the top of its band and
    its height [px] (more than :data:`LANE_HEIGHT` when arcs between its
    modules need room above them)."""

    owner: str
    name: str
    process: str
    rate_hz: float | None
    keys: tuple[str, ...]
    top: float
    height: float


@dataclass(frozen=True)
class Box:
    """One module: its key, its lane and its place in the lane (both from
    0), and its rectangle ``(x, y, width, height)`` [px]."""

    key: str
    lane: int
    slot: int
    rect: tuple[float, float, float, float]


@dataclass(frozen=True)
class Link:
    """The connections from the module ``source`` to the module
    ``target``, one line in the graph: each ``(output message, input
    message, payload)``, in the record's order."""

    source: str
    target: str
    messages: tuple[tuple[str, str, str], ...]


@dataclass(frozen=True)
class LaneLayout:
    """Where :class:`LaneGraph` draws each part of a record (see
    :func:`lane_layout`): its lanes, the box of each module by key, the
    links, the record's module dicts by key, and the ``width`` and
    ``height`` [px] of the whole."""

    lanes: tuple[Lane, ...]
    boxes: dict[str, Box]
    links: tuple[Link, ...]
    modules: dict[str, dict]
    width: float
    height: float


def lane_layout(record: dict | None, keep: Callable[[dict], bool] | None = None) -> LaneLayout:
    """The lane graph of the ``pipeline.json`` record ``record``, without
    Qt (:func:`layout_modules` of the record's modules). ``keep``: the
    modules to show (a module dict gives True), all when None; a
    connection shows only when both its modules show."""
    record = record or {}
    modules = [m for m in record.get("modules", ()) if keep is None or keep(m)]
    return layout_modules(modules, record.get("connections", ()), record.get("tasks", ()))


def layout_modules(modules, connections, tasks) -> LaneLayout:
    """The lane graph of ``modules`` (module dicts of a record), with the
    record's ``connections`` and ``tasks``, without Qt. The lanes are
    grouped by owner (slice TR-R2-15): the owners in the order of their
    first module in execution order, and in each owner one lane per task in
    the record's task order. Each lane's modules go from left to right in
    execution order. One :class:`Link` per pair of connected modules; a
    connection from a module to itself, or with a module not in
    ``modules``, is left out (the table and the command list it)."""
    modules = sorted(modules, key=lambda m: m["index"])
    task_order = {(task["process"], task["name"]): (number, task["rate_hz"]) for number, task in enumerate(tasks)}
    owners: dict[str, int] = {}
    groups: dict[tuple[str, str, str], list[dict]] = {}
    for module in modules:
        owner = pipeline_export.owner_text(module)
        owners.setdefault(owner, len(owners))
        groups.setdefault((owner, module["process"], module["task"]), []).append(module)
    unknown = (len(task_order), None)  # a task the record does not list: after the others
    order = sorted(groups, key=lambda key: (owners[key[0]], task_order.get(key[1:], unknown)[0]))
    place = {m["key"]: (lane, slot) for lane, key in enumerate(order) for slot, m in enumerate(groups[key])}
    pairs: dict[tuple[str, str], list[tuple[str, str, str]]] = {}
    for connection in connections:
        (source, out_message), (target, in_message) = connection["source"], connection["target"]
        if source != target and source in place and target in place:
            pairs.setdefault((source, target), []).append((out_message, in_message, connection["payload"]))
    links = tuple(Link(source, target, tuple(messages)) for (source, target), messages in pairs.items())
    room = [0.0] * len(order)  # per lane: the height of its highest arc
    for link in links:
        (lane, slot), (other_lane, other_slot) = place[link.source], place[link.target]
        if lane == other_lane and abs(other_slot - slot) > 1:
            room[lane] = max(room[lane], 0.75 * arc_rise(abs(other_slot - slot)))  # a cubic's peak: 3/4 of its rise
    lanes: list[Lane] = []
    boxes: dict[str, Box] = {}
    top = 0.0
    for number, key in enumerate(order):
        owner, process, task = key
        members = groups[key]
        for slot, module in enumerate(members):
            x = LANE_LABEL_WIDTH + slot * (BOX_WIDTH + BOX_GAP)
            boxes[module["key"]] = Box(module["key"], number, slot,
                                       (x, top + room[number] + LANE_PAD, BOX_WIDTH, BOX_HEIGHT))
        rate = task_order[(process, task)][1] if (process, task) in task_order else members[0].get("rate_hz")
        height = LANE_HEIGHT + room[number]
        lanes.append(Lane(owner, task, process, rate, tuple(m["key"] for m in members), top, height))
        top += height + LANE_GAP
    slots = max((len(lane.keys) for lane in lanes), default=0)
    width = LANE_LABEL_WIDTH + slots * (BOX_WIDTH + BOX_GAP)  # the last gap: room for a loop back
    height = top - (LANE_GAP if lanes else 0)
    return LaneLayout(tuple(lanes), boxes, links, {m["key"]: m for m in modules}, float(width), float(height))


def one_spacecraft(name: str) -> Callable[[dict], bool]:
    """The ``keep`` of :func:`lane_layout` for the spacecraft ``name``:
    its modules, the shared ones and those of no spacecraft (slice
    TR-R2-15). A scan of the record, about 4 ms for 1000 spacecraft."""
    return lambda module: not module["spacecraft"] or module["spacecraft"] == name


def arc_rise(span: int) -> float:
    """The control height [px] of an arc between two modules ``span``
    places apart in one lane: higher for a longer arc, so arcs nest."""
    low, step, high = ARC_RISE
    return min(high, low + step * (span - 2))


def link_path(source: Box, target: Box) -> QPainterPath:
    """The line of a :class:`Link` from ``source`` to ``target`` with its
    arrowhead at the target. Next modules of one lane: a straight line;
    other modules of one lane: an arc over the lane's modules, from top to
    top; modules of two lanes: a curve from the source's output side (its
    right) to the target's input side (its left)."""
    sx, sy, sw, sh = source.rect
    tx, ty, tw, th = target.rect
    path = QPainterPath()
    if source.lane == target.lane and target.slot == source.slot + 1:
        start, end = QPointF(sx + sw, sy + sh / 2), QPointF(tx, ty + th / 2)
        path.moveTo(start)
        path.lineTo(end)
        before = start
    elif source.lane == target.lane:
        start, end = QPointF(sx + sw / 2, sy), QPointF(tx + tw / 2, ty)
        rise = arc_rise(abs(target.slot - source.slot))
        path.moveTo(start)
        before = QPointF(end.x(), end.y() - rise)
        path.cubicTo(QPointF(start.x(), start.y() - rise), before, end)
    else:
        start, end = QPointF(sx + sw, sy + sh / 2), QPointF(tx, ty + th / 2)
        # Forward: a smooth curve over half the distance; backward: a short loop past the boxes' sides.
        reach = max(float(BOX_GAP), (end.x() - start.x()) / 2)
        path.moveTo(start)
        before = QPointF(end.x() - reach, end.y())
        path.cubicTo(QPointF(start.x() + reach, start.y()), before, end)
    dx, dy = end.x() - before.x(), end.y() - before.y()
    norm = (dx * dx + dy * dy) ** 0.5 or 1.0
    ux, uy = dx / norm, dy / norm
    length, half = ARROW
    path.moveTo(QPointF(end.x() - length * ux - half * uy, end.y() - length * uy + half * ux))
    path.lineTo(end)
    path.lineTo(QPointF(end.x() - length * ux + half * uy, end.y() - length * uy - half * ux))
    return path


def _elided(text: str, font, width: float) -> str:
    return QFontMetrics(font).elidedText(text, Qt.TextElideMode.ElideMiddle, int(width))


def _pen(token: str, width: float = 1.0) -> QPen:
    pen = QPen(QColor(theme.TOKENS[token]))
    pen.setWidthF(width)
    pen.setCosmetic(True)  # 1 px at every zoom
    return pen


def _module_tooltip(module: dict) -> str:
    lines = [module["key"], f"Class: {module['class'] or '-'}"]
    if module.get("class_module"):
        lines.append(f"Python module: {module['class_module']}")
    lines += [f"Spacecraft: {pipeline_export.owner_text(module)}", f"Task: {module['task']}",
              f"Rate: {_rate_text(module['rate_hz'])} Hz", f"Priority: {module['priority']}",
              f"Execution index: {module['index']}",
              f"Inputs: {len(module['inputs'])}, outputs: {len(module['outputs'])}"]
    if module.get("flight_software"):
        lines.append("Flight software")
    return "\n".join(lines)


class ModuleItem(QGraphicsPathItem):
    """A module of the lane graph: a raised box with its tag (monospace)
    and its class, ``FSW`` after the class for flight software and
    ``Override`` for a module with an override (``marks``, decision OV-26).
    It can be selected; it shows the hover background under the pointer."""

    def __init__(self, box: Box, module: dict, marks: list[dict] | None = None) -> None:
        super().__init__()
        self.key = box.key
        self.module = module
        x, y, w, h = box.rect
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(0, 0, w, h), RADIUS["control"], RADIUS["control"])
        self.setPath(shape)
        self.setPos(x, y)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.setAcceptHoverEvents(True)
        self.marks = list(marks or ())
        self.setToolTip("\n".join([_module_tooltip(module), *override_lines(self.marks)]))
        self.hovered = False
        inner = w - 2 * TEXT_PAD
        self.tag_text = QGraphicsSimpleTextItem(self)
        self.tag_text.setFont(theme.mono_font("small", "medium"))
        self.tag_text.setText(_elided(module["tag"], self.tag_text.font(), inner))
        self.class_text = QGraphicsSimpleTextItem(self)
        self.class_text.setFont(theme.ui_font("caption"))
        kind = module["class"] or "-"
        kind = f"{kind} · FSW" if module.get("flight_software") else kind
        self.class_text.setText(_elided(f"{kind} · Override" if self.marks else kind, self.class_text.font(), inner))
        line = h / 2
        for number, text in enumerate((self.tag_text, self.class_text)):
            text.setPos(TEXT_PAD, number * line + (line - text.boundingRect().height()) / 2)

    def restyle(self) -> None:
        """Its colours from the current theme; the focus ring when selected."""
        self.setBrush(QBrush(QColor(theme.TOKENS["bg.hover" if self.hovered else "bg.raised"])))
        self.setPen(_pen("border.focus", 2.0) if self.isSelected() else _pen("border.strong"))
        self.tag_text.setBrush(QBrush(QColor(theme.TOKENS["text.primary"])))
        self.class_text.setBrush(QBrush(QColor(theme.TOKENS["text.secondary"])))

    def paint(self, painter, option, widget=None) -> None:
        option.state &= ~QStyle.StateFlag.State_Selected  # the focus ring shows it, not Qt's dashed outline
        super().paint(painter, option, widget)

    def hoverEnterEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        self.hovered = True
        self.restyle()
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        self.hovered = False
        self.restyle()
        super().hoverLeaveEvent(event)


class LinkItem(QGraphicsPathItem):
    """A line from one module to another (:class:`Link`); its tooltip
    lists each connection as ``output -> input (payload)``."""

    def __init__(self, link: Link, path: QPainterPath) -> None:
        super().__init__(path)
        self.link = link
        self.setZValue(-1)  # under the modules, over the lanes
        self.setToolTip("\n".join(f"{link.source}.{out} -> {link.target}.{into} ({payload})"
                                  for out, into, payload in link.messages))

    def restyle(self, marked: bool) -> None:
        """Muted; the accent when it touches the selected module."""
        self.setPen(_pen("accent", 2.0) if marked else _pen("text.muted"))
        self.setZValue(0 if marked else -1)


class LaneGraph(QGraphicsView):
    """The lane graph of a ``pipeline.json`` record (module docstring).
    :meth:`set_record` keeps the record; the scene is built when the view
    shows (or by :meth:`rebuild`), so a hidden graph costs nothing.
    :attr:`spacecraft` is the spacecraft shown with the shared modules
    (:meth:`set_spacecraft`, slice TR-R2-15); None shows every module.
    ``module_chosen(str)``: the key of the module that a click selected
    alone (slice TR-R2-16)."""

    module_chosen = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.setAccessibleName("Pipeline lane graph")
        self.record: dict = {}
        self.spacecraft: str | None = None
        self.layout_data = lane_layout(None)
        self.modules: dict[str, ModuleItem] = {}
        self.links: list[LinkItem] = []
        self.lane_items: list[tuple[QGraphicsRectItem, QGraphicsSimpleTextItem, QGraphicsSimpleTextItem]] = []
        self.dirty = False
        self.scene().selectionChanged.connect(self._on_selection)
        theme.on_change(self._on_theme)

    def set_record(self, record: dict | None) -> None:
        """Keep ``record``; draw it now when the view shows, else when it
        next shows."""
        self.record = record or {}
        self.dirty = True
        if self.isVisible():
            self.rebuild()

    def set_spacecraft(self, spacecraft: str | None) -> None:
        """Show the spacecraft ``spacecraft`` with the shared modules (None:
        every module); drawn now when the view shows, else when it next
        shows."""
        if spacecraft == self.spacecraft and not self.dirty:
            return
        self.spacecraft = spacecraft
        self.dirty = True
        if self.isVisible():
            self.rebuild()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        if self.dirty:
            self.rebuild()

    def rebuild(self) -> None:
        """Make the scene's items from the record (:func:`lane_layout`)."""
        self.dirty = False
        scene = self.scene()
        scene.blockSignals(True)  # no selectionChanged for items about to go
        scene.clear()
        scene.blockSignals(False)
        self.modules, self.links, self.lane_items = {}, [], []
        keep = None if self.spacecraft is None else one_spacecraft(self.spacecraft)
        self.layout_data = data = lane_layout(self.record, keep)
        title_font, rate_font = theme.ui_font("small", "semibold"), theme.ui_font("caption")
        inner = LANE_LABEL_WIDTH - 2 * TEXT_PAD
        for lane in data.lanes:
            band = QGraphicsRectItem(0, lane.top, data.width, lane.height)
            band.setZValue(-2)
            band.setPen(QPen(Qt.PenStyle.NoPen))
            title = QGraphicsSimpleTextItem(_elided(f"{lane.owner} · {lane.name}", title_font, inner), band)
            title.setFont(title_font)
            count = len(lane.keys)
            rate = "-" if lane.rate_hz is None else f"{lane.rate_hz:g}"
            detail = QGraphicsSimpleTextItem(f"{rate} Hz · {count} module{'s' if count != 1 else ''}", band)
            detail.setFont(rate_font)
            mid = lane.top + lane.height - LANE_HEIGHT / 2  # beside the modules
            title.setPos(TEXT_PAD, mid - title.boundingRect().height())
            detail.setPos(TEXT_PAD, mid)
            band.setToolTip(f"{lane.owner}: task {lane.name} of process {lane.process}")
            scene.addItem(band)
            self.lane_items.append((band, title, detail))
        for key, box in data.boxes.items():
            item = ModuleItem(box, data.modules[key], pipeline_export.overrides_of(self.record,
                                                                                 data.modules[key]["tag"]))
            scene.addItem(item)
            self.modules[key] = item
        for link in data.links:
            item = LinkItem(link, link_path(data.boxes[link.source], data.boxes[link.target]))
            scene.addItem(item)
            self.links.append(item)
        scene.setSceneRect(QRectF(0, 0, data.width, data.height))  # the lines stay inside (lane_layout)
        self.restyle()

    def restyle(self) -> None:
        """Every colour from the current theme's tokens; the connections of
        the selected modules in the accent."""
        self.setBackgroundBrush(QBrush(QColor(theme.TOKENS["bg.canvas"])))
        for band, title, detail in self.lane_items:
            band.setBrush(QBrush(QColor(theme.TOKENS["bg.surface"])))
            title.setBrush(QBrush(QColor(theme.TOKENS["text.primary"])))
            detail.setBrush(QBrush(QColor(theme.TOKENS["text.secondary"])))
        selected = {key for key, item in self.modules.items() if item.isSelected()}
        for item in self.modules.values():
            item.restyle()
        for item in self.links:
            item.restyle(item.link.source in selected or item.link.target in selected)

    def _on_theme(self, _mode: str) -> None:
        self.restyle()

    def _on_selection(self) -> None:
        self.restyle()
        chosen = [key for key, item in self.modules.items() if item.isSelected()]
        if len(chosen) == 1:
            self.module_chosen.emit(chosen[0])

    def select(self, key: str | None) -> None:
        """Select the module ``key`` alone (None: none) and show it."""
        self.scene().clearSelection()
        item = self.modules.get(key) if key else None
        if item is not None:
            item.setSelected(True)
            self.ensureVisible(item)

    def zoom(self) -> float:
        """The current zoom [-] (1: one scene pixel per screen pixel)."""
        return self.transform().m11()

    def zoom_by(self, factor: float) -> None:
        """Zoom by ``factor`` [-], within :data:`ZOOM_RANGE`."""
        low, high = ZOOM_RANGE
        target = min(high, max(low, self.zoom() * factor))
        self.scale(target / self.zoom(), target / self.zoom())

    def fit(self) -> None:
        """Show the whole graph, never above 1:1."""
        self.resetTransform()
        rect = self.scene().sceneRect()
        if rect.isEmpty():
            return
        view = self.viewport().rect()
        share = min(view.width() / rect.width(), view.height() / rect.height(), 1.0)
        self.zoom_by(share)

    def wheelEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            notches = event.angleDelta().y() / 120
            if notches:
                self.zoom_by(ZOOM_STEP ** notches)
            event.accept()
            return
        super().wheelEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        control = event.modifiers() & Qt.KeyboardModifier.ControlModifier
        if event.matches(QKeySequence.StandardKey.ZoomIn) or (control and event.key() == Qt.Key.Key_Equal):
            self.zoom_by(ZOOM_STEP)
        elif event.matches(QKeySequence.StandardKey.ZoomOut):
            self.zoom_by(1 / ZOOM_STEP)
        elif control and event.key() == Qt.Key.Key_0:
            self.fit()
        else:
            super().keyPressEvent(event)


# -- the module inspector (slice TR-R2-16, decision TR-105) ------------------------------------

PARAMETER_HEADERS = ("Attribute", "Value", "Unit", "Source", "From")
MESSAGE_HEADERS = ("Direction", "Message", "Payload", "Connected")
SOURCE_TEXT = {  # a journal entry's source kind, as the inspector says it
    build_journal.FIELD: "Scenario field", build_journal.PARAMETER: "Parameter",
    build_journal.ENGINE_DEFAULT: "Engine default", build_journal.BASILISK_DEFAULT: "Basilisk default",
    build_journal.OVERRIDE: "Override"}
NO_JOURNAL = ("This run kept no build journal, so the parameters as built are not known here. "
              "The command spacemissionstudio pipeline --format json lists them.")
NO_ENTRIES = "The build journal has no parameter of this module."
NO_MODEL_PAGE = "No model page describes this module's class yet."
CONNECTED_SHOWN = 3  # the connections of a message named before "and N more"
# The model page section that describes a module's class (its docs in the inspector): (page, anchor) of the
# bundled model pages (help_dialog.MODELS); model_page_docs() makes the reference that Help opens.
MODEL_PAGES = {
    "Eclipse": ("dynamics-run-control", "shadows-shadowing_bodies"),
    "MsisAtmosphere": ("environment-and-data", "the-atmosphere"),
    "SpaceWeatherData": ("environment-and-data", "space-weather"),
    "SimpleInstrument": ("link-data-and-power", "data-handling"),
    "PartitionedStorageUnit": ("link-data-and-power", "data-handling"),
    "SpaceToGroundTransmitter": ("link-data-and-power", "data-handling"),
    "SimpleSolarPanel": ("link-data-and-power", "power"),
    "SimpleBattery": ("link-data-and-power", "power"),
    "SimplePowerSink": ("link-data-and-power", "power"),
    "mrpFeedback": ("flight-software-and-navigation", "the-attitude-controllers-gains-their-units"),
    "eulerRotation": ("flight-software-and-navigation", "the-modules"),
    "mrpRotation": ("flight-software-and-navigation", "the-modules"),
    "attRefCorrection": ("flight-software-and-navigation", "the-modules"),
    "mrpPD": ("flight-software-and-navigation", "the-modules"),
    "mrpSteering": ("flight-software-and-navigation", "the-modules"),
    "prvSteering": ("flight-software-and-navigation", "the-modules"),
    "rateServoFullNonlinear": ("flight-software-and-navigation", "the-modules"),
    "lowPassFilterTorqueCommand": ("flight-software-and-navigation", "the-modules"),
    "ModeManager": ("flight-software-and-navigation", "the-pointing-modes"),
    "rodMomentumManagement": ("flight-software-and-navigation", "the-attitude-controllers-gains-their-units"),
    "mtbMomentumManagement": ("flight-software-and-navigation", "the-attitude-controllers-gains-their-units"),  # in an older run
    "sunSafePoint": ("operations", "attitude-and-slews"),
    "hillPoint": ("operations", "attitude-and-slews"),
}


def value_text(value) -> str:
    """A journal value as text: numbers to 6 significant figures, lists
    in brackets, ``-`` for none."""
    if value is None:
        return "-"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return f"{value:.6g}"
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(value_text(item) for item in value) + "]"
    if isinstance(value, dict):
        return "{" + ", ".join(f"{key}: {value_text(item)}" for key, item in value.items()) + "}"
    return str(value)


def module_facts(module: dict) -> list[tuple[str, str, str]]:
    """The inspector's sheet of the module: ``(name, value, unit)`` rows."""
    return [("Class", module["class"] or "-", ""), ("Python module", module["class_module"] or "-", ""),
            ("Spacecraft", pipeline_export.owner_text(module), ""), ("Device", module["device"] or "-", ""),
            ("Task", module["task"], ""), ("Rate", _rate_text(module["rate_hz"]), "Hz"),
            ("Priority", str(module["priority"]), ""), ("Execution index", str(module["index"]), ""),
            ("Flight software", "yes" if module["flight_software"] else "no", "")]


def parameter_entries(record: dict, module: dict) -> list[dict] | None:
    """The build journal's entries of the module's tag, in the order the
    build recorded them; None when the record has no journal (a Monte
    Carlo case or a segmented run: their builds keep none)."""
    journal = record.get("journal")
    if journal is None:
        return None
    return [entry for entry in journal if entry["module"] == module["tag"]]


def parameter_rows(record: dict, module: dict) -> list[tuple[str, ...]] | None:
    """The module's parameters as built (:data:`PARAMETER_HEADERS`): each
    of :func:`parameter_entries`, or None when the record has no journal."""
    entries = parameter_entries(record, module)
    if entries is None:
        return None
    return [(entry["attribute"], value_text(entry["value"]), entry["unit"] or "",
             SOURCE_TEXT.get(entry["source"], entry["source"]), entry["detail"] or "") for entry in entries]


def _joined(ends: list[str]) -> str:
    if not ends:
        return "-"
    more = len(ends) - CONNECTED_SHOWN
    return ", ".join(ends[:CONNECTED_SHOWN]) + (f" and {more} more" if more > 0 else "")


def message_entries(record: dict, module: dict) -> list[dict]:
    """The module's messages as :func:`message_rows` lists them, each a
    dict: ``direction`` ("In" or "Out"), ``message``, ``payload`` ("-"
    when not known) and ``readers`` (for an output: the
    ``<module>.<message>`` inputs connected to it)."""
    key = module["key"]
    readers: dict[str, list[str]] = {}
    for connection in record.get("connections", ()):
        (source, out_message), (target, in_message) = connection["source"], connection["target"]
        if source == key:
            readers.setdefault(out_message, []).append(f"{target}.{in_message}")
    payloads = module.get("payloads", {})
    return ([{"direction": "In", "message": message, "payload": payloads.get(message, "-"), "readers": []}
             for message in module["inputs"]]
            + [{"direction": "Out", "message": message, "payload": payloads.get(message, "-"),
                "readers": readers.get(message, [])} for message in module["outputs"]])


def message_rows(record: dict, module: dict) -> list[tuple[str, ...]]:
    """The module's messages (:data:`MESSAGE_HEADERS`): each input, then
    each output, with its payload and the messages it is connected to
    (``<module>.<message>``); an input whose source is not a module says
    so."""
    key = module["key"]
    sources: dict[str, list[str]] = {}
    targets: dict[str, list[str]] = {}
    for connection in record.get("connections", ()):
        (source, out_message), (target, in_message) = connection["source"], connection["target"]
        if target == key:
            sources.setdefault(in_message, []).append(f"{source}.{out_message}")
        if source == key:
            targets.setdefault(out_message, []).append(f"{target}.{in_message}")
    unresolved = {message for owner, message in record.get("unresolved", ()) if owner == key}
    payloads = module.get("payloads", {})
    rows = [("In", message, payloads.get(message, "-"),
             "no module (set by the build)" if message in unresolved and message not in sources
             else _joined(sources.get(message, []))) for message in module["inputs"]]
    rows += [("Out", message, payloads.get(message, "-"), _joined(targets.get(message, [])))
             for message in module["outputs"]]
    return rows


def model_page_docs(page: str, anchor: str) -> str:
    """The reference of a model page section that Help opens
    (``"docs/models/<page>.md#<anchor>"``, as ``help_dialog.model_page``
    reads it), made from its parts: the window names no file of the
    repository in its text (UI-43)."""
    return "/".join(("docs", "models", page + ".md")) + "#" + anchor


def model_page_of(module: dict) -> str | None:
    """The model page reference of the module's class
    (:data:`MODEL_PAGES`, :func:`model_page_docs`), or None."""
    entry = MODEL_PAGES.get(module["class"])
    return model_page_docs(*entry) if entry is not None else None


class ModuleInspector(QWidget):
    """The module chosen in the table or the graph (slice TR-R2-16): its
    tag and class, a sheet of its facts, **Open model page** (its docs),
    its parameters as built with the source of each (from the build
    journal) and its messages with their connections.
    ``model_page_requested(str)``: Open model page, with
    ``"docs/models/<page>.md#<anchor>"``; ``closed``: Close;
    ``override_requested(dict)``: **Override...** on the picked parameter,
    with its journal entry (slice TR-R6-15: offered where
    :func:`override_dialog.offer` allows it);
    ``message_override_requested(dict)``: **Drive from a file...** on the
    picked output message (``tag``, ``message``, ``payload``,
    ``readers``); ``module_override_requested(dict)``: **Replace with a
    plugin...**, with the module and the outputs other modules read
    (``read_outputs``; slice TR-R6-17)."""

    model_page_requested = Signal(str)
    closed = Signal()
    override_requested = Signal(dict)
    message_override_requested = Signal(dict)
    module_override_requested = Signal(dict)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.module: dict | None = None
        column = QVBoxLayout(self)
        column.setContentsMargins(SPACE["md"], SPACE["md"], SPACE["md"], SPACE["md"])
        column.setSpacing(SPACE["md"])
        top = QHBoxLayout()
        top.setSpacing(SPACE["sm"])
        self.tag_label = set_role(QLabel(""), role="section-title")
        self.tag_label.setFont(theme.mono_font("body", "semibold"))
        self.tag_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        top.addWidget(self.tag_label, 1)
        self.close_button = set_role(QPushButton(""), variant="ghost")
        self.close_button.setIcon(theme.icon("x", "text.secondary"))
        self.close_button.setToolTip("Close the module inspector")
        self.close_button.setAccessibleName("Close the module inspector")
        self.close_button.clicked.connect(self.closed)
        top.addWidget(self.close_button)
        column.addLayout(top)
        self.class_label = set_role(QLabel(""), tone="secondary")
        self.class_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        column.addWidget(self.class_label)
        self.model_page_button = set_role(QPushButton("Open model page"), variant="ghost")
        self.model_page_button.setToolTip("Open the model page that describes this module, in Help")
        self.model_page_button.clicked.connect(self._open_model_page)
        column.addWidget(self.model_page_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.facts = ValueSheet("Module", wrap=True)
        column.addWidget(self.facts)
        self.overrides_sheet = ValueSheet("Overrides", wrap=True)  # what the scenario replaces here (OV-26)
        self.overrides_sheet.setVisible(False)
        column.addWidget(self.overrides_sheet)
        self.parameters_title = set_role(QLabel("Parameters as built"), role="heading")
        column.addWidget(self.parameters_title)
        self.parameters = DataTable(NO_JOURNAL)
        self.parameters.empty_label.setWordWrap(True)
        self.parameters.set_single_pick()
        self.parameters.row_chosen.connect(self._offer_override)
        column.addWidget(self.parameters, 2)
        self._entries: list[dict] = []  # the journal entries of the parameter rows, in their order
        self.override_button = set_role(QPushButton("Override..."), variant="ghost")
        self.override_button.setToolTip("Replace the picked value in the scenario, with a reason: every run then "
                                        "sets it after the build")
        self.override_button.clicked.connect(self._request_override)
        set_off_reason(self.override_button, False, override_dialog.PICK_FIRST)
        column.addWidget(self.override_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.messages_title = set_role(QLabel("Messages"), role="heading")
        column.addWidget(self.messages_title)
        self.messages = DataTable("This module has no messages.")
        self.messages.set_single_pick()
        self.messages.row_chosen.connect(self._offer_message_override)
        column.addWidget(self.messages, 1)
        self._messages: list[dict] = []  # message_entries of the message rows, in their order
        replace = QHBoxLayout()
        replace.setSpacing(SPACE["sm"])
        self.message_override_button = set_role(QPushButton("Drive from a file..."), variant="ghost")
        self.message_override_button.setToolTip("Replace the picked output message with the rows of a CSV file, "
                                                "with a reason")
        self.message_override_button.clicked.connect(self._request_message_override)
        set_off_reason(self.message_override_button, False, override_dialog.PICK_MESSAGE)
        replace.addWidget(self.message_override_button)
        self.module_override_button = set_role(QPushButton("Replace with a plugin..."), variant="ghost")
        self.module_override_button.setToolTip("Put an installed plugin's function in place of this module, with "
                                               "a reason")
        self.module_override_button.clicked.connect(self._request_module_override)
        replace.addWidget(self.module_override_button)
        replace.addStretch(1)
        column.addLayout(replace)
        self._record: dict = {}

    def show_module(self, record: dict, module: dict) -> None:
        """Show ``module`` of the ``pipeline.json`` record ``record``."""
        self.module = module
        self.tag_label.setText(module["tag"])
        self.class_label.setText(f"{module['class'] or 'Unknown class'} · {pipeline_export.owner_text(module)}")
        set_off_reason(self.model_page_button, model_page_of(module) is not None, NO_MODEL_PAGE)
        self.facts.update_values(module_facts(module))  # the same nine rows: only their values change
        marks = pipeline_export.overrides_of(record, module["tag"])
        self.overrides_sheet.set_rows([(mark["target"], mark["by"], "") for mark in marks],
                                      sources=[f"{_KIND_TEXT.get(mark['kind'], mark['kind'])}: {mark['reason']}"
                                               for mark in marks])
        self.overrides_sheet.setVisible(bool(marks))
        parameters = parameter_rows(record, module)
        self._entries = parameter_entries(record, module) or []
        set_off_reason(self.override_button, False, override_dialog.PICK_FIRST)
        if parameters:
            self.parameters.set_table(PARAMETER_HEADERS, [Row(cells, tooltips={1: cells[1], 4: cells[4]})
                                                         for cells in parameters], stretch=4, code=(0,))
        else:
            self.parameters.clear()
            self.parameters.set_empty_text(NO_JOURNAL if parameters is None else NO_ENTRIES)
        self._record = record
        self._messages = message_entries(record, module)
        set_off_reason(self.message_override_button, False, override_dialog.PICK_MESSAGE)
        from .. import plugins  # the loaded plugins' functions (loaded once; slice TR-R6-17)

        set_off_reason(self.module_override_button, bool(plugins.available_module_overrides()),
                       override_dialog.NO_PLUGIN_OVERRIDES)
        messages = message_rows(record, module)
        if messages:
            files = {mark["target"].split(".", 1)[1]: mark["by"] for mark in marks if mark["kind"] == "message"}
            self.messages.set_table(MESSAGE_HEADERS, [
                Row(cells, tooltips={3: cells[3]},
                    notes={3: f"overridden by {files[cells[1]]}"} if cells[0] == "Out" and cells[1] in files else {})
                for cells in messages], stretch=3, code=(1, 2))
        else:
            self.messages.clear()

    def _offer_override(self, row: int) -> None:
        """Override... is on for the picked row when its value can be
        overridden; off, its tooltip says why."""
        reason = override_dialog.offer(self._entries[row]) if 0 <= row < len(self._entries) else \
            override_dialog.PICK_FIRST
        set_off_reason(self.override_button, not reason, reason)

    def picked_entry(self) -> dict | None:
        """The journal entry of the picked parameter row, or None."""
        row = self.parameters.chosen_row()
        return self._entries[row] if row is not None and 0 <= row < len(self._entries) else None

    def _request_override(self) -> None:
        entry = self.picked_entry()
        if entry is not None and not override_dialog.offer(entry):
            self.override_requested.emit(dict(entry))

    def _offer_message_override(self, row: int) -> None:
        reason = override_dialog.message_offer(self._messages[row]) if 0 <= row < len(self._messages) else \
            override_dialog.PICK_MESSAGE
        set_off_reason(self.message_override_button, not reason, reason)

    def picked_message(self) -> dict | None:
        """The picked message row (:func:`message_entries`), or None."""
        row = self.messages.chosen_row()
        return self._messages[row] if row is not None and 0 <= row < len(self._messages) else None

    def _request_message_override(self) -> None:
        picked = self.picked_message()
        if self.module is not None and picked is not None and not override_dialog.message_offer(picked):
            self.message_override_requested.emit(dict(picked, tag=self.module["tag"]))

    def _request_module_override(self) -> None:
        if self.module is not None:
            read = {entry["message"] for entry in message_entries(self._record, self.module)
                    if entry["direction"] == "Out" and entry["readers"]}
            self.module_override_requested.emit(dict(self.module, read_outputs=sorted(read)))

    def _open_model_page(self) -> None:
        page = model_page_of(self.module) if self.module is not None else None
        if page is not None:
            self.model_page_requested.emit(page)


_BUILDS: set = set()  # the PipelineWorkers whose threads run: kept until they end


class PipelineView(QWidget):
    """Run › Pipeline (see the module docstring). ``run_requested``: the
    empty state's Run. The segments Table and Graph choose the table or
    the lane graph (:attr:`graph`); Table at first. In Graph,
    :attr:`spacecraft_box` chooses the spacecraft shown (slice TR-R2-15):
    "All spacecraft" up to :data:`ALL_LIMIT` modules, else one spacecraft
    at a time with the shared modules. A module chosen in the table or the
    graph shows in :attr:`inspector` beside them (slice TR-R2-16);
    ``model_page_requested(str)``: its Open model page;
    ``override_requested(dict)``: its Override... (slice TR-R6-15), with
    the journal entry; ``message_override_requested(dict)`` and
    ``module_override_requested(dict)``: its Drive from a file... and
    Replace with a plugin... (slice TR-R6-17).

    Before a run (slice TR-R2-17, decision TR-106): while the page shows
    and :meth:`hold` is off (no run going), a scenario (:meth:`set_scenario`)
    that differs from the one of the record shown is built without a run in
    a :class:`~.run_worker.PipelineWorker`, :data:`PREBUILD_DELAY_MS` after
    the last change; the status line under the bar says what the page
    shows and has Cancel while a build runs. A run's record replaces it."""

    run_requested = Signal()
    model_page_requested = Signal(str)
    override_requested = Signal(dict)
    message_override_requested = Signal(dict)
    module_override_requested = Signal(dict)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.record: dict = {}
        self._modules: list[dict] = []
        self._by_key: dict[str, dict] | None = None  # the modules by key, made when one is inspected
        self.record_sha256: str | None = None  # the scenario of the record shown (output_provenance.scenario_sha256)
        self.record_source: str | None = None  # "run" or "build" (before a run); None without a record
        self._wanted = None  # (scenario, model_base_dir) to build before a run; None while it does not validate
        self._held = False  # a run is going: no build before a run starts
        self.worker = None  # the PipelineWorker of the build that runs, or None
        self._worker_sha256: str | None = None
        self._haystacks: list[str] | None = None  # per module: the filtered columns, lower case; made when needed
        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE["sm"])
        bar = QHBoxLayout()
        bar.setSpacing(SPACE["sm"])
        # Table or Graph: local commands of this page (one choice of two, as Form · JSON).
        self.view_control = SegmentedControl("Pipeline view")
        group = QActionGroup(self)
        self.table_action = QAction("Table", group, checkable=True, checked=True)
        self.table_action.setToolTip("Show the modules as a table that you can sort and filter")
        self.graph_action = QAction("Graph", group, checkable=True)
        self.graph_action.setToolTip("Show the modules as a lane graph, one lane per spacecraft and task, with "
                                     "their connections (Ctrl+wheel to zoom, Ctrl+0 to fit)")
        for action in (self.table_action, self.graph_action):
            self.view_control.add_action(action, action.text())
            action.toggled.connect(self._show_mode)
        bar.addWidget(self.view_control)
        self.spacecraft_box = ComboBox()
        self.spacecraft_box.setAccessibleName("Spacecraft in the graph")
        self.spacecraft_box.setToolTip("The spacecraft whose modules the graph shows, with the shared modules")
        self.spacecraft_box.currentIndexChanged.connect(self._on_spacecraft)
        bar.addWidget(self.spacecraft_box)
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

        # What the page shows (before a run, or the last run), and the build that runs with its Cancel (TR-R2-17).
        status = QHBoxLayout()
        status.setSpacing(SPACE["sm"])
        self.status_label = set_role(QLabel(""), role="caption")
        self.status_label.setWordWrap(True)
        status.addWidget(self.status_label, 1)
        self.cancel_build_button = QPushButton("Cancel")
        self.cancel_build_button.setToolTip("Stop building the scenario before a run")
        self.cancel_build_button.clicked.connect(self.cancel_build)
        self.cancel_build_button.hide()
        status.addWidget(self.cancel_build_button)
        layout.addLayout(status)

        # The one empty state (UI audit UI-15); its Run is secondary, the top bar's Run is the accent (UI-03).
        self.empty = EmptyState("No pipeline yet", EMPTY_TEXT, "Run")
        self.empty_run_button = self.empty.button
        self.empty_run_button.clicked.connect(self.run_requested)
        layout.addWidget(self.empty, 1)

        # The table or the graph, and the module inspector beside them (TR-R2-16), hidden until a module is chosen.
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        views = QWidget()
        views_layout = QVBoxLayout(views)
        views_layout.setContentsMargins(0, 0, 0, 0)
        self.splitter.addWidget(views)
        self.inspector = ModuleInspector()
        self.inspector.model_page_requested.connect(self.model_page_requested)
        self.inspector.override_requested.connect(self.override_requested)  # Override... (TR-R6-15)
        self.inspector.message_override_requested.connect(self.message_override_requested)  # (TR-R6-17)
        self.inspector.module_override_requested.connect(self.module_override_requested)
        self.inspector.closed.connect(self.close_inspector)
        self.inspector_area = ScrollBody(self.inspector)
        self.inspector_area.setMinimumWidth(INSPECTOR_WIDTH)
        self.splitter.addWidget(self.inspector_area)
        self.splitter.setStretchFactor(0, 1)
        self.inspector_area.hide()
        layout.addWidget(self.splitter, 1)

        # Lazy rows, filtered here and sorted by the rows themselves (as Run › Events): 25,000 modules stay quick.
        self.table = DataTable("No module matches the filter.", direct=True)
        self.table.set_presorted()
        self.table.sort_by(ORDER)
        self.copy_button.clicked.connect(self.table.copy)
        self.table.view.selectionModel().currentRowChanged.connect(self._on_table_row)
        views_layout.addWidget(self.table, 1)

        self.graph = LaneGraph()
        self.graph.module_chosen.connect(self.inspect)
        views_layout.addWidget(self.graph, 1)

        self._filter_timer = QTimer(self)
        self._filter_timer.setSingleShot(True)
        self._filter_timer.setInterval(FILTER_DELAY_MS)
        self._filter_timer.timeout.connect(self.apply_filter)
        self._prebuild_timer = QTimer(self)
        self._prebuild_timer.setSingleShot(True)
        self._prebuild_timer.setInterval(PREBUILD_DELAY_MS)
        self._prebuild_timer.timeout.connect(self.prebuild)
        self.set_record(None)

    def set_record(self, record: dict | None, scenario_sha256: str | None = None, source: str = "run") -> None:
        """Show the modules of the ``pipeline.json`` record ``record``
        (``ResultSet.pipeline``, or a build before a run: ``source``
        ``"build"``); None or ``{}``: the empty state. ``scenario_sha256``:
        its scenario's hash, so that the same scenario is not built again.
        A run's record ends a build before a run that is going."""
        if source == "run":
            self.cancel_build()
        self.record = record or {}
        has_modules = bool(self.record.get("modules"))
        self.record_sha256 = scenario_sha256 if has_modules else None
        self.record_source = source if has_modules else None
        self._modules = list(self.record.get("modules", ()))
        self._haystacks = None
        self._by_key = None
        self.graph.set_record(self.record if self._modules else None)
        self._fill_spacecraft()
        self._show_mode()
        self.apply_filter()
        self._show_status()
        inspected = self.inspector.module
        if self.inspector_area.isVisibleTo(self) and inspected is not None:
            self.inspect(inspected["key"])  # the same module of the new record, or the inspector closes

    # -- before a run (TR-R2-17) -----------------------------------------------------------------
    def set_scenario(self, scenario, model_base_dir: str | None = None) -> None:
        """The scenario of the editor (None while it does not validate) and
        the folder its relative paths start from; built before a run when
        the page shows (class docstring)."""
        self._wanted = (scenario, model_base_dir) if scenario is not None else None
        if self.isVisible():
            self._prebuild_timer.start()

    def hold(self, running: bool) -> None:
        """A run starts (``running``) or ends: no build before a run while
        one is going; one that runs is cancelled."""
        self._held = running
        if running:
            self._prebuild_timer.stop()
            self.cancel_build()
        elif self.isVisible():
            self._prebuild_timer.start()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        self._prebuild_timer.start()  # only when the page shows: a build loads the SPICE kernels (seconds)

    def prebuild(self) -> bool:
        """Start a build of the wanted scenario without a run, unless a
        run is going, the page shows its record already, or that build
        runs; True when one starts."""
        self._prebuild_timer.stop()
        if self._held or self._wanted is None or not self.isVisible():
            return False
        scenario, model_base_dir = self._wanted
        sha256 = output_provenance.scenario_sha256(scenario)
        if sha256 == self.record_sha256 or (self.worker is not None and self._worker_sha256 == sha256):
            return False
        self.cancel_build()
        from .run_worker import PipelineWorker

        worker = self.worker = PipelineWorker(scenario, model_base_dir)
        self._worker_sha256 = sha256
        # Bound slots: Qt drops them with the page, so a build that ends after the window closed calls nothing.
        worker.finished_ok.connect(self._on_built)
        worker.failed.connect(self._on_build_failed)
        worker.cancelled.connect(self._on_build_cancelled)
        _BUILDS.add(worker)
        worker.finished.connect(lambda worker=worker: _BUILDS.discard(worker))
        worker.start()
        self._show_status()
        return True

    def cancel_build(self) -> None:
        """Cancel the build before a run that runs (its child process ends at once)."""
        worker, self.worker = self.worker, None
        if worker is not None:
            worker.request_cancel()
            self._show_status()

    def wait_for_build(self, timeout_ms: int = 120000) -> None:  # [ms]
        """Wait for the build before a run that runs (tests; closing)."""
        worker = self.worker
        if worker is not None:
            worker.wait(timeout_ms)
            QApplication.processEvents()

    def shut_down(self) -> None:
        """The window closes: cancel a build and wait for its thread."""
        self._prebuild_timer.stop()
        for worker in list(_BUILDS):
            worker.request_cancel()
            worker.wait()

    def _on_built(self, record: dict) -> None:
        if self.sender() is not self.worker:
            return  # cancelled, or another scenario's
        self.worker = None
        self.set_record(record, self._worker_sha256, source="build")

    def _on_build_failed(self, reason: str) -> None:
        if self.sender() is not self.worker:
            return
        self.worker = None
        self._show_status(BUILD_FAILED.format(reason=reason))

    def _on_build_cancelled(self) -> None:
        if self.sender() is self.worker:
            self.worker = None
            self._show_status()

    def _show_status(self, problem: str = "") -> None:
        """The status line, Cancel and the empty state's text: building,
        what the record shown is, or why a build failed."""
        building = self.worker is not None
        if building:
            text = BUILDING
        elif problem:
            text = problem
        else:
            text = {"build": FROM_BUILD, "run": FROM_RUN}.get(self.record_source, "")
        self.status_label.setText(text)
        self.status_label.setVisible(bool(text))
        self.cancel_build_button.setVisible(building)
        if building and not self._modules:
            self.empty.set_text("Building the pipeline", "The scenario is built without a run to list its modules. "
                                "This takes a few seconds.")
        elif problem and not self._modules:
            self.empty.set_text("No pipeline yet", f"{problem}. {EMPTY_TEXT}", "Run")
        else:
            self.empty.set_text("No pipeline yet", EMPTY_TEXT, "Run")

    def inspect(self, key: str) -> None:
        """Show the module ``key`` of the record in the inspector; close
        the inspector when the record has no such module."""
        if self._by_key is None:
            self._by_key = {module["key"]: module for module in self._modules}
        module = self._by_key.get(key)
        if module is None:
            self.close_inspector()
            return
        self.inspector.show_module(self.record, module)
        if not self.inspector_area.isVisibleTo(self):
            self.inspector_area.show()
            wide = INSPECTOR_WIDTH * 3 // 2  # [px] room for the parameters' five columns; the splitter moves it
            self.splitter.setSizes([max(self.splitter.width() - wide, INSPECTOR_WIDTH), wide])

    def close_inspector(self) -> None:
        """Hide the inspector (its Close)."""
        self.inspector_area.hide()
        self.inspector.module = None

    def _on_table_row(self, current, _previous) -> None:
        rows = self.table.model.rows
        if current.isValid() and isinstance(rows, _ModuleRows) and current.row() < len(rows):
            self.inspect(rows.module(current.row())["key"])

    def _fill_spacecraft(self) -> None:
        """The chooser's entries: "All spacecraft" (off above
        :data:`ALL_LIMIT` modules when there are spacecraft to choose),
        then each spacecraft. The spacecraft chosen before stays when the
        new record has it; else the first entry that is on."""
        box = self.spacecraft_box
        before = box.currentText()
        names = list(self.record.get("spacecraft", ())) if self._modules else []
        all_on = len(self._modules) <= ALL_LIMIT or not names
        box.blockSignals(True)
        box.clear()
        box.addItem(ALL_SPACECRAFT)
        box.addItems(names)
        item = box.model().item(0)
        item.setEnabled(all_on)
        item.setToolTip("" if all_on else TOO_MANY)
        if before in names or (before == ALL_SPACECRAFT and all_on):
            box.setCurrentText(before)
        else:
            box.setCurrentIndex(0 if all_on else 1)
        box.blockSignals(False)
        own_tip = "The spacecraft whose modules the graph shows, with the shared modules"
        box.setToolTip(own_tip if all_on else f"{own_tip}. {TOO_MANY}")
        self.graph.set_spacecraft(self.chosen_spacecraft())

    def chosen_spacecraft(self) -> str | None:
        """The spacecraft the graph shows; None: all."""
        return None if self.spacecraft_box.currentIndex() <= 0 else self.spacecraft_box.currentText()

    def show_spacecraft(self, name: str | None) -> None:
        """Choose the spacecraft ``name`` (None: all), as in the chooser."""
        self.spacecraft_box.setCurrentIndex(0 if name is None else self.spacecraft_box.findText(name))

    def _on_spacecraft(self, _index: int) -> None:
        self.graph.set_spacecraft(self.chosen_spacecraft())

    def show_graph(self, graph: bool = True) -> None:
        """Choose Graph (``graph``) or Table, as a click on its segment."""
        (self.graph_action if graph else self.table_action).setChecked(True)

    def _show_mode(self, _checked: bool = True) -> None:
        """Show the empty state, the table or the graph; the filter and
        Copy are on for the table only, each saying why when off; the
        spacecraft chooser shows with the graph."""
        shown = bool(self._modules)
        graph = self.graph_action.isChecked()
        self.table.setVisible(shown and not graph)
        self.graph.setVisible(shown and graph)
        self.splitter.setVisible(shown)
        self.spacecraft_box.setVisible(shown and graph)
        self.empty.setVisible(not shown)
        if not shown:
            self.close_inspector()
        reason = NO_RECORD if not shown else GRAPH_ONLY_TABLE
        set_off_reason(self.filter_edit, shown and not graph, reason)
        set_off_reason(self.copy_button, shown and not graph, reason)

    def _on_filter_typed(self, _text: str) -> None:
        self._filter_timer.start()  # applied after a pause in typing

    def apply_filter(self) -> None:
        """Keep the modules whose spacecraft, class, tag or task contains
        the filter's text, in the order of the sorted column; say so when
        none does."""
        self._filter_timer.stop()
        if not self._modules:
            self.table.clear()
            return
        needle = self.filter_edit.text().strip().lower()
        modules = self._modules
        if needle:
            if self._haystacks is None:
                self._haystacks = ["\n".join((pipeline_export.owner_text(m), m["class"] or "-", m["tag"],
                                              m["task"])).lower() for m in modules]
            modules = [m for m, text in zip(modules, self._haystacks, strict=True) if needle in text]
        header = self.table.view.horizontalHeader()
        column, order = header.sortIndicatorSection(), header.sortIndicatorOrder()
        if not 0 <= column < len(HEADERS):
            column, order = ORDER, Qt.SortOrder.AscendingOrder
        # Sorted before the table gets them: one model reset and one repaint, not two (design rule 6).
        rows = _ModuleRows(modules, self.record)
        rows.sort(column, order == Qt.SortOrder.DescendingOrder)
        self.table.set_table(HEADERS, rows, numeric=_NUMERIC, stretch=TAG, code=_CODE)
        if (header.sortIndicatorSection(), header.sortIndicatorOrder()) != (column, order):
            self.table.sort_by(column, order)
