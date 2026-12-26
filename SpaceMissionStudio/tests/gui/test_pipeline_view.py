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

"""Run › Pipeline (slices TR-R2-13 and TR-R2-14, decisions TR-100 and
TR-103): the modules of the last run's ``pipeline.json`` record as a
sortable, filterable ``DataTable`` with an empty state, reachable in the
shell, and the same rows as the ``pipeline`` command's text table; and as
a lane graph, one lane per task, in the theme's colours."""

import time
from pathlib import Path
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


def _module(key, index, task="dynTask", rate_hz=10.0, priority=0, class_name="C"):
    return {"key": key, "tag": key, "class": class_name, "class_module": "Basilisk.simulation.x" if class_name else "",
            "process": "dynProcess", "process_priority": 0, "task": task, "task_priority": 0,
            "task_period_s": 1.0 / rate_hz, "rate_hz": rate_hz, "priority": priority, "index": index,
            "inputs": [], "outputs": [], "payloads": {}}


def _record():
    """A record made by hand (no Basilisk): a shared module, two modules of
    sat-1 in a 10 Hz task, one of sat-2 in a 0.5 Hz task, given out of
    execution order."""
    from spacemissionstudio.engine import pipeline_export

    found = {"modules": {
        "sat-2_ctrl": _module("sat-2_ctrl", 3, task="fswTask", rate_hz=0.5, priority=5, class_name="MrpFeedback"),
        "eclipse": _module("eclipse", 0, priority=30, class_name="Eclipse"),
        "sat-1": _module("sat-1", 1, priority=20, class_name="Spacecraft"),
        "sat-1_nav": _module("sat-1_nav", 2, priority=10, class_name=""),
    }, "connections": [], "unresolved": []}
    scenario = SimpleNamespace(name="hand made", spacecraft=[SimpleNamespace(name="sat-1"),
                                                             SimpleNamespace(name="sat-2")])
    record = pipeline_export.build(found, scenario)
    assert pipeline_export.problems(record) == []
    return record


@pytest.fixture
def view(qtbot):
    from spacemissionstudio.gui.pipeline_view import PipelineView

    page = PipelineView()
    qtbot.addWidget(page)
    page.resize(900, 500)  # [px]
    page.show()
    return page


def _column(page, column):
    return [page.table.cell(row, column) for row in range(page.table.row_count())]


def test_module_rows_follow_the_record_in_execution_order():
    """One row per module, in execution order: index, owner (as the text
    table: the spacecraft, ``shared``), class (``-`` when unknown), tag,
    task, rate and priority. No record gives no rows."""
    from spacemissionstudio.gui.pipeline_view import HEADERS, module_rows

    assert HEADERS == ("#", "Spacecraft", "Class", "Tag", "Task", "Rate [Hz]", "Priority")
    assert module_rows(_record()) == [
        ("0", "shared", "Eclipse", "eclipse", "dynTask", "10", "30"),
        ("1", "sat-1", "Spacecraft", "sat-1", "dynTask", "10", "20"),
        ("2", "sat-1", "-", "sat-1_nav", "dynTask", "10", "10"),
        ("3", "sat-2", "MrpFeedback", "sat-2_ctrl", "fswTask", "0.5", "5")]
    assert module_rows(None) == [] and module_rows({}) == []


def test_the_page_rows_are_the_pipeline_commands_rows():
    """The page and the ``pipeline`` command's text table read one record:
    each module's index, owner, class, tag, task, rate and priority are the
    same in both."""
    from spacemissionstudio.engine import pipeline_export
    from spacemissionstudio.gui.pipeline_view import module_rows

    lines = pipeline_export.text(_record()).splitlines()
    header = lines.index(next(line for line in lines if line.split()[:2] == ["#", "Spacecraft"]))
    command = [line.split() for line in lines[header + 1:header + 5]]
    # The text table: #, Spacecraft, Device, Module (the key, here the tag), Class, Task, Rate, Priority, ...
    assert [(row[0], row[1], row[4], row[3], row[5], row[6], row[7]) for row in command] == module_rows(_record())


def test_the_empty_state_offers_run_before_a_run(view, qtbot):
    """Before a run the page shows its empty state with Run, and nothing
    to filter or copy; Run asks for a run."""
    assert view.empty.isVisible() and not view.table.isVisible()
    assert view.empty.title_label.text() == "No pipeline yet"
    assert view.empty_run_button.text() == "Run" and view.empty_run_button.isVisible()
    assert not view.filter_edit.isEnabled() and not view.copy_button.isEnabled()
    assert view.filter_edit.toolTip().startswith("No pipeline yet: run the scenario")  # why it is off (UI-42)
    assert view.copy_button.toolTip().startswith("No pipeline yet: run the scenario")
    with qtbot.waitSignal(view.run_requested, timeout=1000):
        view.empty_run_button.click()
    view.set_record(_record())
    view.set_record({})  # a run that kept no record
    assert view.empty.isVisible() and not view.table.isVisible()


def test_the_table_lists_the_modules_with_numbers_right_aligned(view):
    """A record fills the table in execution order; the numeric columns
    (#, rate with its unit in the header, priority) are right-aligned."""
    from PySide6.QtCore import Qt

    from spacemissionstudio.gui.pipeline_view import CLASS, ORDER, PRIORITY, RATE, TAG

    view.set_record(_record())
    assert view.table.isVisible() and not view.empty.isVisible()
    assert view.filter_edit.isEnabled() and view.copy_button.isEnabled()
    assert view.copy_button.toolTip().startswith("Copy the selected modules")  # its own tooltip again
    assert _column(view, TAG) == ["eclipse", "sat-1", "sat-1_nav", "sat-2_ctrl"]
    assert view.table.header_text(RATE) == "Rate [Hz]"
    for column in (ORDER, RATE, PRIORITY):
        assert view.table.cell_alignment(0, column) & int(Qt.AlignmentFlag.AlignRight), column
    assert not view.table.cell_alignment(0, TAG) & int(Qt.AlignmentFlag.AlignRight)
    assert view.table.cell_tooltip(0, CLASS) == "Basilisk.simulation.x"
    assert view.table.text().splitlines()[0] == "#\tSpacecraft\tClass\tTag\tTask\tRate [Hz]\tPriority"


def test_a_header_click_sorts_numbers_by_value(view):
    """Rate and priority sort by value, not as text ("0.5" < "10", "5" <
    "10"); a sort by # gives the execution order back."""
    from PySide6.QtCore import Qt

    from spacemissionstudio.gui.pipeline_view import ORDER, PRIORITY, RATE, TAG

    view.set_record(_record())
    view.table.sort_by(PRIORITY)
    assert _column(view, PRIORITY) == ["5", "10", "20", "30"]
    view.table.sort_by(RATE, Qt.SortOrder.DescendingOrder)
    assert _column(view, RATE)[-1] == "0.5"
    view.table.sort_by(ORDER)
    assert _column(view, TAG) == ["eclipse", "sat-1", "sat-1_nav", "sat-2_ctrl"]


def test_the_filter_keeps_matching_modules_after_a_pause(view, qtbot):
    """The filter reads the spacecraft, class, tag and task, in any case,
    after a pause in typing; no match says so in the table's place; an
    empty filter shows every module again."""
    from spacemissionstudio.gui.pipeline_view import FILTER_DELAY_MS, TAG

    view.set_record(_record())
    view.filter_edit.setText("SAT-1")
    assert view.table.row_count() == 4  # not yet: typing is debounced
    qtbot.waitUntil(lambda: view.table.row_count() == 2, timeout=FILTER_DELAY_MS * 8)
    assert _column(view, TAG) == ["sat-1", "sat-1_nav"]
    view.filter_edit.setText("fswtask")
    view.apply_filter()
    assert _column(view, TAG) == ["sat-2_ctrl"]
    view.filter_edit.setText("mrpfeedback")
    view.apply_filter()
    assert _column(view, TAG) == ["sat-2_ctrl"]
    view.filter_edit.setText("no such module")
    view.apply_filter()
    assert view.table.row_count() == 0
    assert view.table.stack.currentWidget() is view.table.empty
    assert view.table.empty_label.text() == "No module matches the filter."
    view.filter_edit.clear()
    view.apply_filter()
    assert view.table.row_count() == 4 and view.table.stack.currentWidget() is view.table.view


def test_a_new_record_keeps_the_filter(view):
    """A new run's record is filtered by the text already typed."""
    from spacemissionstudio.gui.pipeline_view import TAG

    view.set_record(_record())
    view.filter_edit.setText("eclipse")
    view.apply_filter()
    view.set_record(_record())
    assert _column(view, TAG) == ["eclipse"]


# -- the lane graph (TR-R2-14, decision TR-103) ------------------------------------------------

def _graph_record():
    """A record by hand (no Basilisk) for the lane graph: the shared
    eclipse and three modules of sat-1 in a 10 Hz dynamics task, one flight
    software module of sat-2 in a 0.5 Hz task; two connections from sat-1
    to sat-1_nav (one line), one across the tasks, one from the shared
    module, one arc over a module, one to itself and one from an unknown
    module (both left out)."""
    record = _record()
    actuator = dict(next(m for m in record["modules"] if m["key"] == "sat-1_nav"),
                    key="sat-1_act", tag="sat-1_act", index=4, priority=5, **{"class": "Actuator"})
    record["modules"].append(actuator)
    for module in record["modules"]:
        module["flight_software"] = module["key"] == "sat-2_ctrl"
    record["connections"] = [
        {"source": ["sat-1", "scStateOutMsg"], "target": ["sat-1_nav", "scStateInMsg"], "payload": "SCStatesMsg"},
        {"source": ["sat-1", "scMassOutMsg"], "target": ["sat-1_nav", "massInMsg"], "payload": "SCMassPropsMsg"},
        {"source": ["sat-1_nav", "attOutMsg"], "target": ["sat-2_ctrl", "attInMsg"], "payload": "NavAttMsg"},
        {"source": ["eclipse", "eclipseOutMsg"], "target": ["sat-1", "eclipseInMsg"], "payload": "EclipseMsg"},
        {"source": ["sat-1", "cmdOutMsg"], "target": ["sat-1_act", "cmdInMsg"], "payload": "CmdMsg"},
        {"source": ["sat-1", "loopOutMsg"], "target": ["sat-1", "loopInMsg"], "payload": "X"},
        {"source": ["gone", "outMsg"], "target": ["sat-1", "inMsg"], "payload": "X"}]
    return record


def test_lane_layout_groups_lanes_by_spacecraft_and_task():
    """One lane per owner and task (slice TR-R2-15: grouped by spacecraft,
    the owners in the order of their first module), each lane's modules
    from left to right in execution order; one link per pair of connected
    modules with each of its messages; a link to the module itself or from
    an unknown module is left out. Nothing for no record."""
    from spacemissionstudio.gui.pipeline_view import BOX_GAP, BOX_WIDTH, LANE_HEIGHT, lane_layout

    layout = lane_layout(_graph_record())
    assert [(lane.owner, lane.name, lane.rate_hz, lane.keys) for lane in layout.lanes] == [
        ("shared", "dynTask", 10.0, ("eclipse",)), ("sat-1", "dynTask", 10.0, ("sat-1", "sat-1_nav", "sat-1_act")),
        ("sat-2", "fswTask", 0.5, ("sat-2_ctrl",))]
    assert [(key, box.lane, box.slot) for key, box in layout.boxes.items()] == [
        ("eclipse", 0, 0), ("sat-1", 1, 0), ("sat-1_nav", 1, 1), ("sat-1_act", 1, 2), ("sat-2_ctrl", 2, 0)]
    xs = [layout.boxes[key].rect[0] for key in ("sat-1", "sat-1_nav", "sat-1_act")]
    assert xs[1] - xs[0] == xs[2] - xs[1] == BOX_WIDTH + BOX_GAP  # [px]
    tops = [layout.boxes[key].rect[1] for key in ("eclipse", "sat-1", "sat-2_ctrl")]
    assert tops == sorted(tops)  # each lane below the one before
    assert layout.lanes[1].height > LANE_HEIGHT  # room for the arc from sat-1 over sat-1_nav
    assert layout.lanes[0].height == layout.lanes[2].height == LANE_HEIGHT
    assert [(link.source, link.target, len(link.messages)) for link in layout.links] == [
        ("sat-1", "sat-1_nav", 2), ("sat-1_nav", "sat-2_ctrl", 1), ("eclipse", "sat-1", 1), ("sat-1", "sat-1_act", 1)]
    assert layout.links[0].messages[1] == ("scMassOutMsg", "massInMsg", "SCMassPropsMsg")
    assert layout.width >= layout.boxes["sat-1_act"].rect[0] + BOX_WIDTH
    empty = lane_layout(None)
    assert empty.lanes == () and empty.boxes == {} and empty.links == () and empty.height == 0


def test_lane_layout_keep_leaves_modules_out():
    """``keep`` leaves out the other modules, the lanes left empty and the
    links to them."""
    from spacemissionstudio.gui.pipeline_view import lane_layout

    layout = lane_layout(_graph_record(), keep=lambda module: module["spacecraft"] == "sat-1")
    assert [lane.keys for lane in layout.lanes] == [("sat-1", "sat-1_nav", "sat-1_act")]
    assert [(link.source, link.target) for link in layout.links] == [("sat-1", "sat-1_nav"), ("sat-1", "sat-1_act")]


def test_one_spacecraft_keeps_its_modules_and_the_shared_ones():
    """``one_spacecraft(name)`` (slice TR-R2-15) keeps that spacecraft's
    modules and the shared ones, with the links between them in the
    record's order."""
    from spacemissionstudio.gui.pipeline_view import lane_layout, one_spacecraft

    record = _graph_record()
    one = lane_layout(record, one_spacecraft("sat-1"))
    assert [(lane.owner, lane.keys) for lane in one.lanes] == [
        ("shared", ("eclipse",)), ("sat-1", ("sat-1", "sat-1_nav", "sat-1_act"))]
    assert [(link.source, link.target) for link in one.links] == [
        ("sat-1", "sat-1_nav"), ("eclipse", "sat-1"), ("sat-1", "sat-1_act")]
    other = lane_layout(record, one_spacecraft("sat-2"))
    assert [lane.keys for lane in other.lanes] == [("eclipse",), ("sat-2_ctrl",)] and other.links == ()
    assert [lane.keys for lane in lane_layout(record, one_spacecraft("no such spacecraft")).lanes] == [("eclipse",)]


def test_link_paths_end_with_an_arrow_at_the_target():
    """A link starts at the source's output side and ends at the target's
    input side: next modules of a lane by a straight line, others of a
    lane by an arc over the lane, modules of two lanes by a curve."""
    from spacemissionstudio.gui.pipeline_view import lane_layout, link_path

    layout = lane_layout(_graph_record())
    boxes = layout.boxes

    def ends(source, target):
        path = link_path(boxes[source], boxes[target])
        arrow_tip = path.elementAt(path.elementCount() - 2)
        return path.elementAt(0), arrow_tip

    start, tip = ends("sat-1", "sat-1_nav")  # next in the lane
    x, y, w, h = boxes["sat-1"].rect
    assert (start.x, start.y) == (x + w, y + h / 2)
    assert (tip.x, tip.y) == (boxes["sat-1_nav"].rect[0], y + h / 2)
    start, tip = ends("sat-1", "sat-1_act")  # over sat-1_nav: top to top
    assert start.y == tip.y == y
    start, tip = ends("sat-1_nav", "sat-2_ctrl")  # to another lane
    target = boxes["sat-2_ctrl"].rect
    assert (tip.x, tip.y) == (target[0], target[1] + target[3] / 2)


def test_graph_shows_the_lane_graph_in_place_of_the_table(app_look, view, qtbot):
    """Table at first; Graph shows the lane graph (one item per module,
    a lane per spacecraft and task, a line per link), built only when it
    shows; the filter and Copy are off in the graph and say why; Table
    comes back.

    In the app's look (``app_look``): the bundled fonts are registered only
    when the theme is applied, so in a worker where no earlier test applied
    it, a module's class was measured in a system font and elided on the
    Windows runner ("MrpFeed…k · FSW")."""
    from PySide6.QtGui import QFontInfo

    from spacemissionstudio.gui.pipeline_view import GRAPH_ONLY_TABLE
    from spacemissionstudio.gui.theme.typography import UI_FONT_FAMILY

    view.set_record(_graph_record())
    assert view.table_action.isChecked() and view.table.isVisible() and not view.graph.isVisible()
    assert not view.spacecraft_box.isVisible()  # a choice of the graph
    assert view.graph.dirty and view.graph.modules == {}  # not built while hidden
    view.show_graph()
    assert view.graph.isVisible() and not view.table.isVisible() and not view.empty.isVisible()
    assert view.spacecraft_box.isVisible() and view.chosen_spacecraft() is None  # small: all spacecraft
    assert not view.graph.dirty
    assert list(view.graph.modules) == ["eclipse", "sat-1", "sat-1_nav", "sat-1_act", "sat-2_ctrl"]
    assert len(view.graph.lane_items) == 3 and len(view.graph.links) == 4
    ctrl = view.graph.modules["sat-2_ctrl"]
    assert QFontInfo(ctrl.class_text.font()).family() == UI_FONT_FAMILY  # the font the elision measures
    assert ctrl.tag_text.text() == "sat-2_ctrl" and ctrl.class_text.text() == "MrpFeedback · FSW"
    assert view.graph.modules["sat-1_nav"].class_text.text() == "-"
    assert "Rate: 0.5 Hz" in ctrl.toolTip() and "Flight software" in ctrl.toolTip()
    assert view.graph.links[0].toolTip().splitlines() == [
        "sat-1.scStateOutMsg -> sat-1_nav.scStateInMsg (SCStatesMsg)",
        "sat-1.scMassOutMsg -> sat-1_nav.massInMsg (SCMassPropsMsg)"]
    assert view.graph.lane_items[2][1].text() == "sat-2 · fswTask"
    assert view.graph.lane_items[2][2].text() == "0.5 Hz · 1 module"
    assert not view.filter_edit.isEnabled() and not view.copy_button.isEnabled()
    assert view.filter_edit.toolTip().startswith(GRAPH_ONLY_TABLE)
    view.set_record({})  # no record: the empty state, whatever the mode
    assert view.empty.isVisible() and not view.graph.isVisible() and not view.spacecraft_box.isVisible()
    view.set_record(_graph_record())
    assert view.graph.isVisible() and len(view.graph.modules) == 5  # shown: built at once
    view.show_graph(False)
    assert view.table.isVisible() and not view.graph.isVisible() and view.filter_edit.isEnabled()


def test_graph_colours_are_theme_tokens_and_follow_a_theme_change(view, restored_theme):
    """Every colour of the graph is a token of the current theme: the
    canvas, the lanes, the modules and their text, the lines; after a
    theme change the graph has the new theme's tokens."""
    from spacemissionstudio.gui import theme

    view.set_record(_graph_record())
    view.show_graph()
    graph = view.graph

    def colours():
        module, link = graph.modules["sat-1"], graph.links[0]
        band, title, detail = graph.lane_items[0]
        return {"bg": graph.backgroundBrush().color().name(), "lane": band.brush().color().name(),
                "title": title.brush().color().name(), "detail": detail.brush().color().name(),
                "box": module.brush().color().name(), "border": module.pen().color().name(),
                "tag": module.tag_text.brush().color().name(), "class": module.class_text.brush().color().name(),
                "line": link.pen().color().name()}

    def expected():
        t = {key: value.lower() for key, value in theme.TOKENS.items()}
        return {"bg": t["bg.canvas"], "lane": t["bg.surface"], "title": t["text.primary"],
                "detail": t["text.secondary"], "box": t["bg.raised"], "border": t["border.strong"],
                "tag": t["text.primary"], "class": t["text.secondary"], "line": t["text.muted"]}

    theme.apply_theme(restored_theme, "light")
    assert colours() == expected()
    theme.apply_theme(restored_theme, "dark")
    assert colours() == expected()
    assert colours()["bg"] == theme.tokens.tokens("dark")["bg.canvas"].lower()


def test_a_selected_module_marks_its_connections(view):
    """A selected module has the focus ring; its links are in the accent,
    over the others; the other links stay muted."""
    from spacemissionstudio.gui import theme

    view.set_record(_graph_record())
    view.show_graph()
    graph = view.graph
    graph.select("sat-2_ctrl")
    accent, muted = theme.TOKENS["accent"].lower(), theme.TOKENS["text.muted"].lower()
    assert graph.modules["sat-2_ctrl"].isSelected()
    assert graph.modules["sat-2_ctrl"].pen().color().name() == theme.TOKENS["border.focus"].lower()
    assert [link.pen().color().name() for link in graph.links] == [muted, accent, muted, muted]
    assert graph.links[1].zValue() > graph.links[0].zValue()
    graph.select(None)
    assert [link.pen().color().name() for link in graph.links] == [muted] * 4


def test_graph_zooms_with_the_keys_within_its_range(view, qtbot):
    """Ctrl++ and Ctrl+- zoom by one step within the zoom range; Ctrl+0
    fits the graph, never above 1:1."""
    from PySide6.QtCore import Qt

    from spacemissionstudio.gui.pipeline_view import ZOOM_RANGE, ZOOM_STEP

    view.set_record(_graph_record())
    view.show_graph()
    graph = view.graph
    assert graph.zoom() == pytest.approx(1.0)
    qtbot.keyClick(graph, Qt.Key.Key_Minus, Qt.KeyboardModifier.ControlModifier)
    assert graph.zoom() == pytest.approx(1 / ZOOM_STEP)
    qtbot.keyClick(graph, Qt.Key.Key_Equal, Qt.KeyboardModifier.ControlModifier)
    assert graph.zoom() == pytest.approx(1.0)
    for _ in range(40):
        graph.zoom_by(ZOOM_STEP)
    assert graph.zoom() == pytest.approx(ZOOM_RANGE[1])
    qtbot.keyClick(graph, Qt.Key.Key_0, Qt.KeyboardModifier.ControlModifier)
    assert graph.zoom() <= 1.0


# -- one spacecraft at a time (TR-R2-15, decision TR-104) -------------------------------------

_GUI_THREAD_MS = 50.0  # [ms] CLAUDE.md design rule 6, "Never freeze"


def _constellation(count, per=20, shared=10):
    """A record by hand of ``count`` spacecraft, shaped as the record of
    template 23 (19 modules of its spacecraft, 10 shared, about 35
    connections a spacecraft): ``shared`` shared modules, then ``per``
    modules for each spacecraft (the last 4 in a flight software task),
    each module linked to the next, and the first shared modules to the
    first modules of each spacecraft."""
    def module(key, index, spacecraft, task):
        return {"key": key, "tag": key, "class": "Module", "class_module": "Basilisk.simulation.x",
                "process": "dynProcess", "process_priority": 0, "task": task, "task_priority": 0,
                "task_period_s": 1.0, "rate_hz": 1.0, "priority": 0, "index": index, "inputs": [], "outputs": [],
                "payloads": {}, "spacecraft": spacecraft, "device": "", "shared": not spacecraft,
                "flight_software": task == "fswTask"}

    modules = [module(f"env{n}", n, "", "dynTask") for n in range(shared)]
    connections = []
    names = [f"sat-{n}" for n in range(count)]
    for name in names:
        for slot in range(per):
            modules.append(module(f"{name}_m{slot}", len(modules), name, "fswTask" if slot >= per - 4 else "dynTask"))
            if slot:
                connections.append({"source": [f"{name}_m{slot - 1}", "outMsg"],
                                    "target": [f"{name}_m{slot}", "inMsg"], "payload": "Msg"})
        connections += [{"source": [f"env{n}", "outMsg"], "target": [f"{name}_m{n}", "envInMsg"], "payload": "Msg"}
                        for n in range(shared // 2)]
    tasks = [{"name": task, "process": "dynProcess", "process_priority": 0, "priority": 0, "period_s": 1.0,
              "rate_hz": 1.0, "modules": 0} for task in ("dynTask", "fswTask")]
    return {"pipeline_format": 1, "scenario": "constellation", "spacecraft": names, "summary": {}, "tasks": tasks,
            "modules": modules, "connections": connections, "unresolved": [], "journal": None}


def _best_ms(step, setup=lambda: None, tries=3):
    """[ms] The quickest of ``tries`` runs of ``step`` with the events it
    posts (each after ``setup``, not timed): the work, not the runner's
    noise."""
    from PySide6.QtWidgets import QApplication

    took = []
    for _ in range(tries):
        setup()
        QApplication.processEvents()
        start = time.perf_counter()
        step()
        QApplication.processEvents()
        took.append(1000.0 * (time.perf_counter() - start))
    return min(took)


def test_a_small_record_offers_all_spacecraft_and_each_one(view):
    """Up to ALL_LIMIT modules the chooser offers "All spacecraft" (the
    first choice) and each spacecraft; one spacecraft shows its modules
    with the shared ones, and the choice stays for a new record that has
    that spacecraft."""
    from spacemissionstudio.gui.pipeline_view import ALL_SPACECRAFT

    view.set_record(_graph_record())
    view.show_graph()
    box = view.spacecraft_box
    assert [box.itemText(i) for i in range(box.count())] == [ALL_SPACECRAFT, "sat-1", "sat-2"]
    assert box.model().item(0).isEnabled() and view.chosen_spacecraft() is None
    view.show_spacecraft("sat-2")
    assert view.chosen_spacecraft() == "sat-2" and view.graph.spacecraft == "sat-2"
    assert list(view.graph.modules) == ["eclipse", "sat-2_ctrl"]
    view.set_record(_graph_record())
    assert view.chosen_spacecraft() == "sat-2" and list(view.graph.modules) == ["eclipse", "sat-2_ctrl"]
    view.show_spacecraft(None)
    assert len(view.graph.modules) == 5


def test_a_large_record_shows_one_spacecraft_at_a_time(view):
    """Above ALL_LIMIT modules "All spacecraft" is off and says why; the
    graph shows the first spacecraft with the shared modules; the table
    lists every module."""
    from spacemissionstudio.gui.pipeline_view import ALL_LIMIT, TOO_MANY

    record = _constellation(20)
    assert len(record["modules"]) > ALL_LIMIT
    view.set_record(record)
    view.show_graph()
    box = view.spacecraft_box
    assert not box.model().item(0).isEnabled() and box.model().item(0).toolTip() == TOO_MANY
    assert TOO_MANY in box.toolTip()
    assert view.chosen_spacecraft() == "sat-0"
    assert len(view.graph.modules) == 30 and {lane.owner for lane in view.graph.layout_data.lanes} == {
        "shared", "sat-0"}
    view.show_spacecraft("sat-19")
    assert "sat-19_m0" in view.graph.modules and "sat-0_m0" not in view.graph.modules
    assert view.table.model.rowCount() == len(record["modules"])


@pytest.mark.timing
def test_1000_spacecraft_stay_responsive(view, restored_theme):
    """A record of 1000 spacecraft (20,010 modules, 24,000 connections):
    each step on the GUI thread takes less than 50 ms (design rule 6):
    fill the page, sort, filter, clear the filter, show the graph (one
    spacecraft), choose another spacecraft, restyle the graph for the
    other theme, show the table again, inspect a module (TR-R2-16)."""
    from spacemissionstudio.gui import theme
    from spacemissionstudio.gui.pipeline_view import PRIORITY, TAG

    record = _constellation(1000)
    took = {
        "fill": _best_ms(lambda: view.set_record(record)),
        "sort": _best_ms(lambda: view.table.sort_by(PRIORITY)),
        "filter": _best_ms(lambda: (view.filter_edit.setText("sat-999_"), view.apply_filter())),
        "clear filter": _best_ms(lambda: (view.filter_edit.clear(), view.apply_filter()),
                                 setup=lambda: (view.filter_edit.setText("sat-999_"), view.apply_filter())),
        "show graph": _best_ms(view.show_graph, setup=lambda: (view.show_graph(False),
                                                               view.graph.set_record(record))),
        "choose spacecraft": _best_ms(lambda: view.show_spacecraft("sat-500"),
                                      setup=lambda: view.show_spacecraft("sat-1")),
        "restyle": _best_ms(lambda: (theme.state.select("dark"), view.graph.restyle()),
                            setup=lambda: theme.state.select("light")),
        "show table": _best_ms(lambda: view.show_graph(False), setup=view.show_graph),
        "inspect a module": _best_ms(lambda: view.inspect("sat-500_m3"), setup=view.close_inspector),
    }
    assert max(took.values()) < _GUI_THREAD_MS, took
    assert view.table.model.rowCount() == 20010 and view.table.cell(0, TAG) == "env0"
    view.show_graph()
    assert view.chosen_spacecraft() == "sat-500" and len(view.graph.modules) == 30


# -- the module inspector (TR-R2-16, decision TR-105) ------------------------------------------

def _inspected_record():
    """:func:`_graph_record` with messages on its modules (from its
    connections), an input of sat-1 that no module writes, and a build
    journal: two entries of sat-1 (a field and a Basilisk default) and one
    of the task."""
    record = _graph_record()
    modules = {module["key"]: module for module in record["modules"]}
    for connection in record["connections"]:
        (source, out_message), (target, in_message) = connection["source"], connection["target"]
        if source in modules and target in modules and source != target:
            modules[source]["outputs"].append(out_message)
            modules[source]["payloads"][out_message] = connection["payload"] + "Payload"
            modules[target]["inputs"].append(in_message)
            modules[target]["payloads"][in_message] = connection["payload"] + "Payload"
    modules["sat-1"]["inputs"].append("thrInMsg")
    record["unresolved"] = [["sat-1", "thrInMsg"]]
    record["journal"] = [
        {"module": "sat-1", "module_class": "Spacecraft", "attribute": "hub.mHub", "value": 750.0,
         "source": "field", "detail": "spacecraft[0].dry_mass_kg", "unit": "kg"},
        {"module": "dynTask", "module_class": "", "attribute": "TaskData.TaskPeriod", "value": 100000000,
         "source": "field", "detail": "sim_settings.dynamics_task_rate_s (s to ns)", "unit": "ns"},
        {"module": "sat-1", "module_class": "Spacecraft", "attribute": "hub.r_BcB_B", "value": [0.0, 0.0, 0.25],
         "source": "basilisk_default", "detail": "", "unit": "m"}]
    return record


def test_value_text_and_the_module_sheet():
    """A journal value reads as text (6 significant figures, lists in
    brackets, ``-`` for none); the module sheet has its class, Python
    module, spacecraft, device, task, rate with its unit, priority,
    execution index and flight software."""
    from spacemissionstudio.gui.pipeline_view import module_facts, value_text

    assert value_text(750.0) == "750" and value_text(1.0 / 3.0) == "0.333333" and value_text(None) == "-"
    assert value_text([0.0, 0.25, True]) == "[0, 0.25, true]" and value_text({"a": 2}) == "{a: 2}"
    ctrl = next(m for m in _inspected_record()["modules"] if m["key"] == "sat-2_ctrl")
    assert module_facts(ctrl) == [
        ("Class", "MrpFeedback", ""), ("Python module", "Basilisk.simulation.x", ""), ("Spacecraft", "sat-2", ""),
        ("Device", "ctrl", ""), ("Task", "fswTask", ""), ("Rate", "0.5", "Hz"), ("Priority", "5", ""),
        ("Execution index", "3", ""), ("Flight software", "yes", "")]


def test_parameters_as_built_come_from_the_journal():
    """The parameters of a module are the journal's entries of its tag, in
    build order, with value, unit, source and where it came from; none
    when the record has no journal (a run of the app), an empty list when
    the journal has none of this module."""
    from spacemissionstudio.gui.pipeline_view import parameter_rows

    record = _inspected_record()
    sat = next(m for m in record["modules"] if m["key"] == "sat-1")
    assert parameter_rows(record, sat) == [
        ("hub.mHub", "750", "kg", "Scenario field", "spacecraft[0].dry_mass_kg"),
        ("hub.r_BcB_B", "[0, 0, 0.25]", "m", "Basilisk default", "")]
    eclipse = next(m for m in record["modules"] if m["key"] == "eclipse")
    assert parameter_rows(record, eclipse) == []
    assert parameter_rows(dict(record, journal=None), sat) is None


def test_messages_name_what_they_are_connected_to():
    """Each input, then each output, with its payload and the messages it
    is connected to; an input that no module writes says so; a long list
    ends in "and N more"."""
    from spacemissionstudio.gui.pipeline_view import message_rows

    record = _inspected_record()
    sat = next(m for m in record["modules"] if m["key"] == "sat-1")
    assert message_rows(record, sat) == [
        ("In", "eclipseInMsg", "EclipseMsgPayload", "eclipse.eclipseOutMsg"),
        ("In", "thrInMsg", "-", "no module (set by the build)"),
        ("Out", "scStateOutMsg", "SCStatesMsgPayload", "sat-1_nav.scStateInMsg"),
        ("Out", "scMassOutMsg", "SCMassPropsMsgPayload", "sat-1_nav.massInMsg"),
        ("Out", "cmdOutMsg", "CmdMsgPayload", "sat-1_act.cmdInMsg")]
    record["connections"] += [{"source": ["eclipse", "eclipseOutMsg"], "target": [f"x{n}", "eclipseInMsg"],
                               "payload": "EclipseMsg"} for n in range(4)]
    eclipse = next(m for m in record["modules"] if m["key"] == "eclipse")
    assert message_rows(record, eclipse) == [
        ("Out", "eclipseOutMsg", "EclipseMsgPayload", "sat-1.eclipseInMsg, x0.eclipseInMsg, x1.eclipseInMsg and 2 more")]


def test_each_model_page_of_a_module_class_is_bundled_and_names_it():
    """Each entry of MODEL_PAGES is a bundled model page with a heading of
    its anchor, and that section names the class (as Basilisk spells the
    module, in any case) or, for two, what the module is: msisAtmosphere
    is NRLMSISE-00, spaceWeatherData gives its F10.7 and Ap."""
    import re

    from spacemissionstudio.gui.help_dialog import heading_slug, model_page
    from spacemissionstudio.gui.pipeline_view import MODEL_PAGES, model_page_docs

    aliases = {"MsisAtmosphere": "NRLMSISE-00", "SpaceWeatherData": "F10.7 and Ap"}
    for name, entry in MODEL_PAGES.items():
        docs = model_page_docs(*entry)
        found = model_page(docs)
        assert found is not None, docs
        path, anchor = found
        text = path.read_text(encoding="utf-8")
        sections = [part for part in re.split(r"^(?=#{1,3} )", text, flags=re.MULTILINE) if part.strip()]
        section = next((part for part in sections if heading_slug(part.splitlines()[0].lstrip("#")) == anchor),
                       None) if anchor else text
        assert section is not None, (name, docs)
        assert aliases.get(name, name).lower() in section.lower(), (name, docs)


def test_a_module_chosen_in_the_graph_shows_in_the_inspector(view, qtbot):
    """A module selected in the graph shows in the inspector beside it: its
    tag, class and owner, its sheet, its parameters as built and its
    messages; Open model page asks for its page; a module without a page
    has the button off and says why; Close hides the inspector."""
    from spacemissionstudio.gui.pipeline_view import MODEL_PAGES, NO_MODEL_PAGE, model_page_docs

    view.set_record(_inspected_record())
    view.show_graph()
    assert view.inspector_area.isHidden()
    view.graph.select("sat-1")
    assert view.inspector_area.isVisible() and view.inspector.module["key"] == "sat-1"
    inspector = view.inspector
    assert inspector.tag_label.text() == "sat-1" and inspector.class_label.text() == "Spacecraft · sat-1"
    assert inspector.facts.value("Task") == "dynTask"
    assert inspector.parameters.row_count() == 2 and inspector.parameters.cell(0, 0) == "hub.mHub"
    assert inspector.messages.row_count() == 5 and inspector.messages.cell(1, 3) == "no module (set by the build)"
    assert not inspector.model_page_button.isEnabled()  # no model page names the Spacecraft module
    assert inspector.model_page_button.toolTip().startswith(NO_MODEL_PAGE)
    view.graph.select("eclipse")
    assert inspector.module["key"] == "eclipse" and inspector.model_page_button.isEnabled()
    with qtbot.waitSignal(view.model_page_requested, timeout=1000) as asked:
        inspector.model_page_button.click()
    assert asked.args == [model_page_docs(*MODEL_PAGES["Eclipse"])]
    view.graph.select("sat-2_ctrl")
    assert inspector.module["key"] == "sat-2_ctrl"
    assert inspector.parameters.row_count() == 0
    assert inspector.parameters.empty_label.text() == "The build journal has no parameter of this module."
    inspector.close_button.click()
    assert view.inspector_area.isHidden()


def test_a_table_row_shows_in_the_inspector_and_a_new_record_follows(view):
    """The current row of the table shows its module in the inspector, in
    the order shown; a new record keeps the module when it has it, else
    the inspector closes; a record without a journal says why the
    parameters are not known."""
    from PySide6.QtCore import QItemSelectionModel

    from spacemissionstudio.gui.pipeline_view import NO_JOURNAL, PRIORITY

    record = _inspected_record()
    view.set_record(record)
    view.table.sort_by(PRIORITY)  # 5, 5, 10, 20, 30: sat-2_ctrl and sat-1_act first
    selection = view.table.view.selectionModel()
    selection.setCurrentIndex(view.table.model.index(2, 0), QItemSelectionModel.SelectionFlag.ClearAndSelect)
    assert view.inspector_area.isVisible() and view.inspector.module["key"] == "sat-1_nav"
    view.set_record(dict(record, journal=None))
    assert view.inspector.module["key"] == "sat-1_nav"
    assert view.inspector.parameters.empty_label.text() == NO_JOURNAL
    view.set_record(_record())  # it has sat-1_nav too
    assert view.inspector_area.isVisible()
    view.inspect("sat-1_act")  # not in this record
    assert view.inspector_area.isHidden() and view.inspector.module is None
    view.inspect("sat-1")
    view.set_record({})
    assert view.inspector_area.isHidden()


# -- before a run (TR-R2-17, decision TR-106) ---------------------------------------------------

def _template_scenario():
    """Template 22 as a Scenario (no Basilisk)."""
    import json

    from spacemissionstudio.schema.scenario import Scenario

    return Scenario.from_dict(json.loads((_TEMPLATES / "22_starter_first_leo_satellite.json").read_text()))


@pytest.fixture
def fake_build(monkeypatch):
    """``pipeline_process.build_record`` replaced: it records each call and
    gives :func:`_inspected_record`, raises ``fake_build.error``, or, with
    ``fake_build.block``, waits for Cancel."""
    import threading

    from spacemissionstudio.gui import pipeline_process

    state = SimpleNamespace(calls=[], error=None, block=False, started=threading.Event())

    def build_record(scenario, model_base_dir=None, should_cancel=lambda: False):
        state.calls.append((scenario.name, model_base_dir))
        state.started.set()
        while state.block:
            if should_cancel():
                raise pipeline_process.PipelineBuildCancelled
            time.sleep(0.01)  # [s]
        if state.error:
            raise pipeline_process.PipelineBuildError(state.error)
        return _inspected_record()

    monkeypatch.setattr(pipeline_process, "build_record", build_record)
    return state


def test_the_page_builds_before_a_run_only_when_it_shows(view, qtbot, fake_build):
    """A scenario given while the page is hidden is not built; once the
    page shows it is built, after the pause, without a run; the page then
    shows that record, says so, and does not build the same scenario
    again."""
    from spacemissionstudio.gui.pipeline_view import FROM_BUILD, PREBUILD_DELAY_MS

    scenario = _template_scenario()
    view.hide()
    view.set_scenario(scenario, "/models")
    qtbot.wait(PREBUILD_DELAY_MS * 2)
    assert fake_build.calls == [] and view.worker is None
    view.show()
    qtbot.waitUntil(lambda: view.record_source == "build", timeout=10000)
    assert fake_build.calls == [(scenario.name, "/models")]
    assert view.table.model.rowCount() == 5 and view.status_label.text() == FROM_BUILD
    assert not view.cancel_build_button.isVisible()
    view.inspect("sat-1")
    assert view.inspector.parameters.row_count() == 2  # its journal: the parameters as built
    view.set_scenario(scenario, "/models")
    assert not view.prebuild() and len(fake_build.calls) == 1  # the same scenario: not built again


def test_a_run_holds_the_build_and_its_record_wins(view, qtbot, fake_build):
    """While a run is going no build starts; one that runs is cancelled; a
    run's record replaces a build's, and the same scenario is then not
    built again; another scenario is."""
    from spacemissionstudio import output_provenance
    from spacemissionstudio.gui.pipeline_view import BUILDING, FROM_RUN

    scenario = _template_scenario()
    view.set_scenario(scenario)
    view.hold(True)
    assert not view.prebuild() and fake_build.calls == []
    view.hold(False)
    fake_build.block = True
    assert view.prebuild()
    assert fake_build.started.wait(5)  # [s]
    assert view.status_label.text() == BUILDING and view.cancel_build_button.isVisible()
    assert view.empty.title_label.text() == "Building the pipeline" and view.empty_run_button.isHidden()
    worker = view.worker
    view.hold(True)  # a run starts: the build is cancelled
    assert view.worker is None
    worker.wait(5000)  # [ms]
    view.set_record(_record(), output_provenance.scenario_sha256(scenario))  # the run's record
    view.hold(False)
    assert view.record_source == "run" and view.status_label.text() == FROM_RUN
    assert not view.prebuild()
    other = _template_scenario()
    other.name = "another"
    fake_build.block = False
    view.set_scenario(other)
    assert view.prebuild()
    qtbot.waitUntil(lambda: view.record_source == "build", timeout=10000)


def test_a_failed_build_says_why_and_cancel_stops_one(view, qtbot, fake_build):
    """A build that fails says why on the status line and in the empty
    state, with Run; Cancel stops a build that runs."""
    from spacemissionstudio.gui.pipeline_view import BUILD_FAILED

    fake_build.error = "the build failed: no such kernel"
    view.set_scenario(_template_scenario())
    assert view.prebuild()
    qtbot.waitUntil(lambda: view.worker is None, timeout=10000)
    text = BUILD_FAILED.format(reason="the build failed: no such kernel")
    assert view.status_label.text() == text
    assert view.empty.text_label.text().startswith(text) and view.empty_run_button.isVisible()
    fake_build.error, fake_build.block = None, True
    fake_build.started.clear()
    view.set_scenario(_template_scenario(), "/elsewhere")
    assert view.prebuild()
    assert fake_build.started.wait(5)  # [s]
    worker = view.worker
    view.cancel_build_button.click()
    assert view.worker is None and not view.cancel_build_button.isVisible()
    assert worker.wait(5000)  # [ms] ended at once
    assert view.record_source is None


@pytest.mark.requires_basilisk
def test_the_child_process_builds_with_the_journal_and_cancel_ends_it():
    """``pipeline_process.build_record`` builds template 22 without a run
    in a child process: the record lists its modules and has the build
    journal; Cancel ends a build at once."""
    from spacemissionstudio.engine import pipeline_export
    from spacemissionstudio.gui import pipeline_process

    record = pipeline_process.build_record(_template_scenario(), str(_TEMPLATES))
    assert pipeline_export.problems(record) == []
    assert record["summary"]["modules"] > 5 and "my-sat" in {m["spacecraft"] for m in record["modules"]}
    assert record["journal"] and any(entry["module"] == "my-sat" for entry in record["journal"])
    start = time.monotonic()
    with pytest.raises(pipeline_process.PipelineBuildCancelled):
        pipeline_process.build_record(_template_scenario(), should_cancel=lambda: True)
    assert time.monotonic() - start < 10.0  # [s] the child is ended, not waited for


# -- in the main window -------------------------------------------------------------------------

@pytest.fixture
def window(qtbot, monkeypatch, tmp_path):
    """A main window with template 22 open, its autosave in ``tmp_path``."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui import autosave
    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    assert w.open_path(_TEMPLATES / "22_starter_first_leo_satellite.json")
    qtbot.waitUntil(lambda: not w.run_history.loading, timeout=10000)
    return w


def test_run_pipeline_is_reachable_from_the_palette(window):
    """Run › Pipeline is a tab of the Run area after Plan; the palette's
    "Go to > Run > Pipeline" shows it; its empty state's Run follows the
    Run command."""
    tabs = window.run_views
    names = [tabs.tabText(i) for i in range(tabs.count())]
    assert names.index("Pipeline") == names.index("Plan") + 1
    assert tabs.widget(names.index("Pipeline")) is window.pipeline_view
    entry = next(e for e in window.palette_entries() if e.label == "Go to > Run > Pipeline")
    window.shell.show_area("home")
    entry.run()
    assert window.shell.current_area() == "run" and window.current_view() is window.pipeline_view
    assert window.pipeline_view.empty_run_button in window._empty_run_buttons()


def test_open_model_page_of_the_inspector_opens_help(window):
    """The inspector's Open model page (TR-R2-16) opens the module's model
    page in a Help window at its section, as the Trace panel's does."""
    from spacemissionstudio.gui.help_dialog import heading_slug
    from spacemissionstudio.gui.pipeline_view import MODEL_PAGES, model_page_docs

    page = window.pipeline_view
    page.set_record(_inspected_record())
    page.inspect("eclipse")
    page.inspector.model_page_button.click()
    dialog = window._model_dialog
    assert dialog is not None and dialog.isVisible()
    assert dialog.windowTitle() == "Model page: dynamics-run-control"
    assert heading_slug(dialog.browser.textCursor().block().text()) == model_page_docs(*MODEL_PAGES["Eclipse"]).partition("#")[2]
    dialog.close()


@pytest.mark.requires_basilisk
def test_the_page_fills_before_a_run(window, qtbot):
    """Run › Pipeline, shown before any run, builds the open scenario
    without a run in a child process and lists its modules; the inspector
    shows a module's parameters as built from the build's journal."""
    from spacemissionstudio.gui.pipeline_view import FROM_BUILD

    page = window.pipeline_view
    window.show()  # the page builds only when it shows
    window.show_view(page)
    qtbot.waitUntil(lambda: page.record_source == "build" or "could not" in page.status_label.text(),
                    timeout=180000)
    assert page.record_source == "build", page.status_label.text()
    assert page.table.model.rowCount() > 5 and page.status_label.text() == FROM_BUILD
    page.inspect("my-sat")
    assert page.inspector.parameters.row_count() > 0
    assert page.inspector.parameters.cell(0, 3) in {"Scenario field", "Parameter", "Engine default", "Basilisk default"}


def test_a_finished_run_fills_the_page_and_opening_a_scenario_clears_it(window, qtbot):
    """The run's record (``ResultSet.pipeline``, made in the run worker)
    fills Run › Pipeline when the run ends; a cancelled run's too; opening
    a scenario clears it."""
    from spacemissionstudio.engine.results import ResultSet

    from run_driver import start_run

    start_run(window).finished_ok.emit(ResultSet(scenario_name="test", series={}, pipeline=_record()), None)
    qtbot.waitUntil(lambda: not window.run_end_pending, timeout=10000)
    assert window.pipeline_view.table.row_count() == 4 and window.pipeline_view.empty.isHidden()
    qtbot.waitUntil(lambda: not window.run_history.saving, timeout=10000)

    window._clear_run_views()
    assert window.pipeline_view.table.row_count() == 0 and not window.pipeline_view.empty.isHidden()

    start_run(window).cancelled.emit(ResultSet(scenario_name="test", series={}, pipeline=_record()), None)
    qtbot.waitUntil(lambda: not window.run_end_pending, timeout=10000)
    assert window.pipeline_view.table.row_count() == 4
    qtbot.waitUntil(lambda: not window.run_history.saving, timeout=10000)


# -- Override... of a value (TR-R6-15, decisions OV-17 to OV-20) --------------------------------

def test_override_is_offered_for_defaults_and_overrides_of_numbers_only():
    """Override... replaces a value that an engine default, Basilisk or an
    override gives, when it is a number or a list of at most 36 numbers on
    an attribute path; a value the scenario gives is changed in its form."""
    from spacemissionstudio.gui import override_dialog as od

    entry = {"module": "sat-1", "attribute": "hub.r_BcB_B", "value": [0.0, 0.0, 0.25], "source": "basilisk_default"}
    assert od.offer(entry) == ""
    assert od.offer(dict(entry, source="engine_default", value=3)) == ""
    assert od.offer(dict(entry, source="override", value=[[1.0, 0.0], [0.0, 1.0]])) == ""
    assert od.offer(dict(entry, source="field")) == od.FROM_SCENARIO
    assert od.offer(dict(entry, source="parameter")) == od.FROM_SCENARIO
    for value in (None, "sat-1.scStateOutMsg", True, [1.0, "a"], [0.0] * 37, [], float("nan")):
        assert od.offer(dict(entry, source="engine_default", value=value)) == od.NOT_NUMBERS, value
    assert od.offer(dict(entry, attribute="addDataNodeToModel()", value=1.0)) == od.NOT_AN_ATTRIBUTE


def test_a_typed_value_reads_as_the_attribute_holds_it():
    """One number for a number; the numbers of a list or a matrix in order,
    in brackets, with commas or spaces; whole numbers stay whole; a wrong
    count, a word or a fraction for a whole number says what is wrong."""
    from spacemissionstudio.gui.override_dialog import parse_value, value_text

    assert parse_value("1.5", 0.25) == 1.5 and isinstance(parse_value("2", 0.25), float)
    assert parse_value(" 7 ", 3) == 7 and isinstance(parse_value("7", 3), int)
    assert parse_value("[1, 2, 3]", [0.0, 0.0, 0.25]) == [1.0, 2.0, 3.0]
    assert parse_value("1 2;3", [0.0, 0.0, 0.25]) == [1.0, 2.0, 3.0]
    assert parse_value("[[1, 0], [0, 2]]", [[1.0, 0.0], [0.0, 1.0]]) == [1.0, 0.0, 0.0, 2.0]
    with pytest.raises(ValueError, match="holds 3 numbers; 2 given"):
        parse_value("1, 2", [0.0, 0.0, 0.25])
    with pytest.raises(ValueError, match="holds one number; 2 given"):
        parse_value("1 2", 0.5)
    with pytest.raises(ValueError, match="'x' is not a number"):
        parse_value("x", 0.5)
    with pytest.raises(ValueError, match="whole numbers; 2.5 is not one"):
        parse_value("2.5", 3)
    with pytest.raises(ValueError, match="not a finite number"):
        parse_value("inf", 0.5)
    assert value_text(0.1) == "0.1" and value_text([0.0, 0.25]) == "[0.0, 0.25]" and value_text(3) == "3"
    assert value_text([[1.0, 0.0], [0.0, 1.0]]) == "[1.0, 0.0, 0.0, 1.0]"


def _pick(table, row):
    from PySide6.QtCore import QItemSelectionModel

    index = table.proxy.mapFromSource(table.model.index(row, 0)) if table.proxy is not table.model else \
        table.model.index(row, 0)
    table.view.selectionModel().select(index, QItemSelectionModel.SelectionFlag.ClearAndSelect
                                       | QItemSelectionModel.SelectionFlag.Rows)


def test_override_in_the_inspector_is_on_for_a_picked_default(view, qtbot):
    """Override... is off until a parameter is picked; off for a scenario
    field, saying why; on for a Basilisk default, and it asks for the
    override of the picked journal entry. Another module turns it off."""
    from spacemissionstudio.gui import override_dialog

    view.set_record(_inspected_record())
    view.inspect("sat-1")
    button = view.inspector.override_button
    assert button.text() == "Override..." and not button.isEnabled()
    assert button.toolTip().startswith(override_dialog.PICK_FIRST)
    _pick(view.inspector.parameters, 0)  # hub.mHub, a scenario field
    assert not button.isEnabled() and button.toolTip().startswith(override_dialog.FROM_SCENARIO)
    _pick(view.inspector.parameters, 1)  # hub.r_BcB_B, a Basilisk default
    assert button.isEnabled()
    with qtbot.waitSignal(view.override_requested, timeout=1000) as asked:
        button.click()
    assert asked.args[0]["attribute"] == "hub.r_BcB_B" and asked.args[0]["value"] == [0.0, 0.0, 0.25]
    view.inspect("eclipse")
    assert not button.isEnabled()


def test_the_override_dialog_needs_a_value_that_reads_and_a_reason(qtbot):
    """Save is off until the value reads and a reason is given, and the
    line under the form says what is missing; the result is a value
    override of the attribute. Started from an override, it shows its
    value and reason and offers Remove override."""
    from spacemissionstudio.gui.override_dialog import NO_REASON, OverrideValueDialog
    from spacemissionstudio.schema.overrides import OverrideConfig

    entry = {"module": "sat-1", "attribute": "hub.r_BcB_B", "value": [0.0, 0.0, 0.25], "source": "basilisk_default",
             "unit": "m"}
    dialog = OverrideValueDialog(entry)
    qtbot.addWidget(dialog)
    assert dialog.target_label.text() == "sat-1.hub.r_BcB_B" and dialog.built_label.text() == \
        "[0.0, 0.0, 0.25] m (Basilisk default)"
    assert dialog.remove_button is None and not dialog.save_button.isEnabled()
    assert dialog.problem_label.text() == NO_REASON
    dialog.value_edit.setText("0, 0")
    dialog.reason_edit.setText("Centre of mass measured on the flight model")
    assert not dialog.save_button.isEnabled() and "holds 3 numbers" in dialog.problem_label.text()
    assert dialog.override() is None
    dialog.value_edit.setText("0, 0.01, 0.3")
    assert dialog.save_button.isEnabled() and dialog.problem_label.text() == ""
    assert dialog.override() == OverrideConfig(kind="value", target="sat-1.hub.r_BcB_B", value=[0.0, 0.01, 0.3],
                                               reason="Centre of mass measured on the flight model")
    existing = OverrideConfig(kind="value", target="sat-1.hub.r_BcB_B", value=[0.0, 0.0, 0.3], reason="Measured")
    again = OverrideValueDialog(dict(entry, source="override", value=[0.0, 0.0, 0.3]), existing)
    qtbot.addWidget(again)
    assert again.value_edit.text() == "[0.0, 0.0, 0.3]" and again.reason_edit.text() == "Measured"
    assert again.remove_button is not None
    again.remove_button.click()
    assert again.removed and again.result() == again.DialogCode.Accepted


def test_override_puts_the_value_in_the_scenario_and_undo_takes_it_back(window, qtbot, monkeypatch):
    """The inspector's Override... (TR-R6-15) opens the dialog; Save puts
    the value override in the scenario, which becomes modified, and the
    scenario still validates; the dialog again starts from it, and Remove
    override takes it out; Undo brings the last state back."""
    from spacemissionstudio.gui.override_dialog import OverrideValueDialog

    answers = []

    def answer(dialog):
        shown.append((dialog.value_edit.text(), dialog.reason_edit.text(), dialog.remove_button is not None))
        value, reason, remove = answers[0]
        if remove:
            dialog.remove_button.click()
            return 1
        dialog.value_edit.setText(value)
        dialog.reason_edit.setText(reason)
        return 1

    shown = []
    monkeypatch.setattr(OverrideValueDialog, "exec", answer)
    editor = window.scenario_editor
    assert editor.overrides() == [] and not window._dirty
    entry = {"module": "my-sat", "module_class": "Spacecraft", "attribute": "hub.r_BcB_B", "value": [0.0, 0.0, 0.0],
             "source": "basilisk_default", "detail": "", "unit": "m"}
    answers[:] = [("0 0 0.1", "Measured on the flight model", False)]
    window.pipeline_view.override_requested.emit(entry)
    assert [(o.kind, o.target, o.value, o.reason) for o in editor.overrides()] == [
        ("value", "my-sat.hub.r_BcB_B", [0.0, 0.0, 0.1], "Measured on the flight model")]
    assert window._dirty and editor.to_scenario().overrides[0].value == [0.0, 0.0, 0.1]
    window._record_history()
    answers[:] = [("0 0 0.2", "Measured again", False)]
    window.pipeline_view.override_requested.emit(entry)
    assert [o.value for o in editor.overrides()] == [[0.0, 0.0, 0.2]]
    assert shown == [("[0.0, 0.0, 0.0]", "", False), ("[0.0, 0.0, 0.1]", "Measured on the flight model", True)]
    window._record_history()
    answers[:] = [("", "", True)]
    window.pipeline_view.override_requested.emit(entry)
    assert editor.overrides() == []
    window._record_history()
    window.on_undo()
    assert [o.value for o in editor.overrides()] == [[0.0, 0.0, 0.2]]


# -- a message from a file, a plugin's function in place of a module (TR-R6-17, OV-22 to OV-24) -

def _choice(name, inputs, outputs, title=""):
    from spacemissionstudio.plugins import ModuleOverride

    return ModuleOverride("acme", name, lambda t, i, s: {}, tuple(inputs), tuple(outputs), title)


def test_messages_and_choices_that_an_override_can_replace():
    """An output message that another module reads, with a known payload,
    can be driven from a file; an input, an unread output or an unknown
    payload says why not. A plugin's function fits a module when its
    messages are the module's and it writes every output that is read.
    A file inside the scenario's folder is kept relative to it."""
    from spacemissionstudio.gui import override_dialog as od
    from spacemissionstudio.gui.pipeline_view import message_entries

    record = _inspected_record()
    sat = next(m for m in record["modules"] if m["key"] == "sat-1")
    sat["outputs"].append("spareOutMsg")
    sat["payloads"]["spareOutMsg"] = "SpareMsgPayload"
    entries = message_entries(record, sat)
    assert [(e["direction"], e["message"]) for e in entries][:3] == [("In", "eclipseInMsg"), ("In", "thrInMsg"),
                                                                     ("Out", "scStateOutMsg")]
    by_name = {e["message"]: e for e in entries}
    assert by_name["scStateOutMsg"]["readers"] == ["sat-1_nav.scStateInMsg"]
    assert od.message_offer(by_name["scStateOutMsg"]) == ""
    assert od.message_offer(by_name["eclipseInMsg"]) == od.NOT_AN_OUTPUT
    assert od.message_offer(by_name["spareOutMsg"]) == od.NOT_READ
    assert od.message_offer(dict(by_name["scStateOutMsg"], payload="-")) == od.NO_PAYLOAD
    read = {"scStateOutMsg", "cmdOutMsg"}
    assert od.module_fit(_choice("a", ["eclipseInMsg"], ["scStateOutMsg", "cmdOutMsg"]), sat, read) == ""
    assert "does not have: navInMsg" in od.module_fit(_choice("b", ["navInMsg"], ["scStateOutMsg"]), sat, read)
    assert od.module_fit(_choice("c", [], ["scStateOutMsg"]), sat, read) == \
        "acme:c does not write cmdOutMsg, which another module reads."
    assert od.scenario_path("/s/data/ref.csv", "/s") == "data/ref.csv"
    assert od.scenario_path("/other/ref.csv", "/s") == "/other/ref.csv"
    assert od.scenario_path("/s/ref.csv", None) == "/s/ref.csv"


def test_the_inspector_offers_a_file_for_an_output_and_a_plugin_for_the_module(view, qtbot, monkeypatch):
    """Drive from a file... is off until an output that another module
    reads is picked, and asks for it with the module's tag; Replace with a
    plugin... is off while no plugin declares a function, and asks for the
    module with the outputs other modules read."""
    from spacemissionstudio import plugins
    from spacemissionstudio.gui import override_dialog

    monkeypatch.setattr(plugins, "available_module_overrides", lambda: [])
    view.set_record(_inspected_record())
    view.inspect("sat-1")
    inspector = view.inspector
    file_button, plugin_button = inspector.message_override_button, inspector.module_override_button
    assert not file_button.isEnabled() and file_button.toolTip().startswith(override_dialog.PICK_MESSAGE)
    assert not plugin_button.isEnabled() and plugin_button.toolTip().startswith(override_dialog.NO_PLUGIN_OVERRIDES)
    _pick(inspector.messages, 0)  # eclipseInMsg, an input
    assert not file_button.isEnabled() and file_button.toolTip().startswith(override_dialog.NOT_AN_OUTPUT)
    _pick(inspector.messages, 2)  # scStateOutMsg, read by sat-1_nav
    assert file_button.isEnabled()
    with qtbot.waitSignal(view.message_override_requested, timeout=1000) as asked:
        file_button.click()
    assert (asked.args[0]["tag"], asked.args[0]["message"], asked.args[0]["payload"]) == (
        "sat-1", "scStateOutMsg", "SCStatesMsgPayload")
    monkeypatch.setattr(plugins, "available_module_overrides", lambda: [_choice("a", [], ["cmdOutMsg"])])
    view.inspect("eclipse")
    view.inspect("sat-1")
    assert plugin_button.isEnabled()
    with qtbot.waitSignal(view.module_override_requested, timeout=1000) as asked:
        plugin_button.click()
    assert asked.args[0]["tag"] == "sat-1"
    assert asked.args[0]["read_outputs"] == ["cmdOutMsg", "scMassOutMsg", "scStateOutMsg"]


def test_the_message_dialog_takes_a_csv_file_and_keeps_it_relative(qtbot, monkeypatch, tmp_path):
    """Save is off until a CSV file and a reason are given; Choose... keeps
    a file inside the scenario's folder relative to it; the result is a
    message override; started from one, it offers Remove override."""
    from PySide6.QtWidgets import QFileDialog

    from spacemissionstudio.gui.override_dialog import NO_REASON, NOT_CSV, OverrideMessageDialog
    from spacemissionstudio.schema.overrides import OverrideConfig

    dialog = OverrideMessageDialog("sat-1.scStateOutMsg", "SCStatesMsgPayload", base_dir=str(tmp_path))
    qtbot.addWidget(dialog)
    assert dialog.target_label.text() == "sat-1.scStateOutMsg" and dialog.payload_label.text() == "SCStatesMsgPayload"
    assert not dialog.save_button.isEnabled() and dialog.problem_label.text() == NOT_CSV
    monkeypatch.setattr(QFileDialog, "getOpenFileName",
                        staticmethod(lambda *a, **k: (str(tmp_path / "data" / "states.csv"), "")))
    dialog.choose_file()
    assert dialog.file_edit.text() == "data/states.csv" and dialog.problem_label.text() == NO_REASON
    dialog.reason_edit.setText("the states from the ground segment")
    assert dialog.save_button.isEnabled()
    assert dialog.override() == OverrideConfig(kind="message", target="sat-1.scStateOutMsg",
                                               reason="the states from the ground segment", file="data/states.csv")
    again = OverrideMessageDialog("sat-1.scStateOutMsg", "SCStatesMsgPayload", dialog.override())
    qtbot.addWidget(again)
    assert again.file_edit.text() == "data/states.csv" and again.remove_button is not None


@pytest.mark.requires_basilisk
def test_write_a_template_writes_the_payloads_columns_in_a_worker(qtbot, tmp_path):
    """Write a template... writes the payload's columns and one row of its
    defaults in a worker; the file field then names it."""
    from spacemissionstudio.gui.override_dialog import OverrideMessageDialog

    dialog = OverrideMessageDialog("sat-1_hillPoint.attRefOutMsg", "AttRefMsgPayload", base_dir=str(tmp_path))
    qtbot.addWidget(dialog)
    dialog.write_template(str(tmp_path / "reference.csv"))
    qtbot.waitUntil(lambda: dialog.template_worker is None, timeout=60000)
    text = (tmp_path / "reference.csv").read_text(encoding="utf-8")
    assert text.startswith("# payload: AttRefMsgPayload\ntime_s,") and "sigma_RN[0]" in text
    assert dialog.file_edit.text() == "reference.csv" and dialog.status_label.text().startswith("Template written")


def test_the_module_dialog_offers_the_plugins_functions_that_fit(qtbot):
    """The dialog lists the plugins' functions, shows what the chosen one
    reads and writes, and keeps Save off while it does not fit the module;
    a plugin of an override that is not loaded now stays chosen."""
    from spacemissionstudio.gui.override_dialog import NO_PLUGIN_OVERRIDES, OverrideModuleDialog
    from spacemissionstudio.schema.overrides import OverrideConfig

    module = {"tag": "sat-1_hillPoint", "inputs": ["transNavInMsg"], "outputs": ["attRefOutMsg"]}
    choices = [_choice("inertial", ["transNavInMsg"], ["attRefOutMsg"], "Inertial hold"),
               _choice("other", ["navInMsg"], ["attRefOutMsg"])]
    dialog = OverrideModuleDialog(module, choices, {"attRefOutMsg"})
    qtbot.addWidget(dialog)
    assert [dialog.choice_box.itemText(i) for i in range(2)] == ["acme:inertial: Inertial hold", "acme:other"]
    assert dialog.reads_label.text() == "transNavInMsg" and dialog.writes_label.text() == "attRefOutMsg"
    dialog.reason_edit.setText("hold inertial for the test")
    assert dialog.save_button.isEnabled()
    assert dialog.override() == OverrideConfig(kind="module", target="sat-1_hillPoint",
                                               reason="hold inertial for the test", plugin="acme:inertial")
    dialog.choice_box.setCurrentIndex(1)
    assert not dialog.save_button.isEnabled() and "does not have: navInMsg" in dialog.problem_label.text()
    empty = OverrideModuleDialog(module, [])
    qtbot.addWidget(empty)
    assert empty.problem_label.text() == NO_PLUGIN_OVERRIDES and empty.override() is None
    kept = OverrideModuleDialog(module, choices, existing=OverrideConfig(
        kind="module", target="sat-1_hillPoint", reason="r", plugin="gone:law"))
    qtbot.addWidget(kept)
    assert kept.choice_box.currentText() == "gone:law (not loaded)" and kept.save_button.isEnabled()
    assert kept.override().plugin == "gone:law"


def test_message_and_module_overrides_go_into_the_scenario(window, monkeypatch):
    """Run › Pipeline's Drive from a file... and Replace with a plugin...
    open their dialogs; Save puts the override in the scenario, which
    still validates; Remove override takes it out."""
    from spacemissionstudio import plugins
    from spacemissionstudio.gui.override_dialog import OverrideMessageDialog, OverrideModuleDialog

    def message_answer(dialog):
        dialog.file_edit.setText("states.csv")
        dialog.reason_edit.setText("from the ground")
        return 1

    def module_answer(dialog):
        dialog.reason_edit.setText("inertial hold")
        return 1

    monkeypatch.setattr(OverrideMessageDialog, "exec", message_answer)
    monkeypatch.setattr(OverrideModuleDialog, "exec", module_answer)
    monkeypatch.setattr(plugins, "available_module_overrides",
                        lambda: [_choice("inertial", ["transNavInMsg"], ["attRefOutMsg"])])
    editor = window.scenario_editor
    window.pipeline_view.message_override_requested.emit(
        {"tag": "my-sat", "message": "scStateOutMsg", "payload": "SCStatesMsgPayload", "readers": ["x.y"],
         "direction": "Out"})
    window.pipeline_view.module_override_requested.emit(
        {"tag": "my-sat_hillPoint", "inputs": ["transNavInMsg"], "outputs": ["attRefOutMsg"],
         "read_outputs": ["attRefOutMsg"]})
    assert [(o.kind, o.target, o.file, o.plugin) for o in editor.overrides()] == [
        ("message", "my-sat.scStateOutMsg", "states.csv", ""), ("module", "my-sat_hillPoint", "", "acme:inertial")]
    assert len(editor.to_scenario().overrides) == 2

    def remove(dialog):
        dialog.remove_button.click()
        return 1

    monkeypatch.setattr(OverrideModuleDialog, "exec", remove)
    window.pipeline_view.module_override_requested.emit({"tag": "my-sat_hillPoint", "inputs": [], "outputs": []})
    assert [o.kind for o in editor.overrides()] == ["message"]


# -- marks (TR-R6-18, decisions OV-25 and OV-26) ------------------------------------------------

def _overridden_record():
    record = _inspected_record()
    record["overrides"] = [
        {"kind": "message", "target": "sat-1.scStateOutMsg", "by": "states.csv", "reason": "ground states"},
        {"kind": "value", "target": "sat-1.hub.r_BcB_B", "by": "[0, 0, 0.3]", "reason": "measured"},
        {"kind": "module", "target": "sat-2_ctrl", "by": "acme:pd", "reason": "PD law"}]
    return record


def test_an_overridden_module_is_marked_in_the_table_the_graph_and_the_inspector(view):
    """A module with an override has "overridden" under its tag and its
    overrides in the tag's tooltip; its graph box says Override after the
    class; the inspector lists its overrides with their reasons, and an
    output from a file says so under its connections. Others have none."""
    from spacemissionstudio.gui.pipeline_view import OVERRIDE_NOTE, TAG

    view.set_record(_overridden_record())
    rows = {view.table.cell(row, TAG): row for row in range(view.table.row_count())}
    assert view.table.cell_note(rows["sat-1"], TAG) == OVERRIDE_NOTE
    assert view.table.cell_note(rows["eclipse"], TAG) == ""
    assert "Overridden: sat-1.scStateOutMsg by message from a file states.csv (ground states)" in \
        view.table.cell_tooltip(rows["sat-1"], TAG)
    view.show_graph()
    item = view.graph.modules["sat-2_ctrl"]
    assert item.class_text.text().endswith("· FSW · Override") and "Overridden: sat-2_ctrl" in item.toolTip()
    assert not view.graph.modules["eclipse"].class_text.text().endswith("Override")
    view.inspect("sat-1")
    sheet = view.inspector.overrides_sheet
    assert not sheet.isHidden()
    assert sheet.rows == [("sat-1.scStateOutMsg", "states.csv", ""), ("sat-1.hub.r_BcB_B", "[0, 0, 0.3]", "")]
    assert sheet.sources == ["message from a file: ground states", "value: measured"]
    messages = view.inspector.messages
    assert [messages.cell_note(row, 3) for row in range(messages.row_count())] == [
        "", "", "overridden by states.csv", "", ""]
    view.inspect("eclipse")
    assert sheet.isHidden()
