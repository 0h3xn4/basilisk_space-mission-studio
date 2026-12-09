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

"""Run › Pipeline (slice TR-R2-13, decision TR-100): the modules of the
last run's ``pipeline.json`` record as a sortable, filterable
``DataTable`` with an empty state, reachable in the shell, and the same
rows as the ``pipeline`` command's text table."""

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


# -- the lane graph (TR-R2-14) --------------------------------------------------------------------

def _graph_record():
    """A record made by hand with two tasks and connections: a 10 Hz
    dynamics task (eclipse, then sat-1) and a 0.5 Hz flight software task
    (a navigation module, then a controller of Basilisk's fswAlgorithms).
    The controller feeds sat-1 back, the record also lists a module linked
    to itself and an input from a module it does not have."""
    from spacemissionstudio.engine import pipeline_export

    fsw = _module("sat-1_ctrl", 3, task="fswTask", rate_hz=0.5, priority=5, class_name="MrpFeedback")
    fsw["class_module"] = "Basilisk.fswAlgorithms.mrpFeedback"
    found = {"modules": {
        "eclipse": _module("eclipse", 0, priority=30, class_name="Eclipse"),
        "sat-1": _module("sat-1", 1, priority=20, class_name="Spacecraft"),
        "sat-1_nav": _module("sat-1_nav", 2, task="fswTask", rate_hz=0.5, priority=10, class_name="SimpleNav"),
        "sat-1_ctrl": fsw,
    }, "connections": [
        {"source": ["eclipse", "eclipseOutMsgs[0]"], "target": ["sat-1_nav", "eclipseInMsg"], "payload": "EclipseMsgPayload"},
        {"source": ["sat-1", "scStateOutMsg"], "target": ["sat-1_nav", "scStateInMsg"], "payload": "SCStatesMsgPayload"},
        {"source": ["sat-1_nav", "attOutMsg"], "target": ["sat-1_ctrl", "guidInMsg"], "payload": "NavAttMsgPayload"},
        {"source": ["sat-1_ctrl", "cmdTorqueOutMsg"], "target": ["sat-1", "cmdTorqueInMsg"], "payload": "CmdTorqueBodyMsgPayload"},
        {"source": ["sat-1", "scStateOutMsg"], "target": ["sat-1", "loopInMsg"], "payload": "SCStatesMsgPayload"},
        {"source": ["gone", "outMsg"], "target": ["sat-1", "inMsg"], "payload": "XMsgPayload"},
    ], "unresolved": []}
    scenario = SimpleNamespace(name="graph", spacecraft=[SimpleNamespace(name="sat-1")])
    return pipeline_export.build(found, scenario)


def test_the_lane_layout_has_a_lane_per_task_and_the_modules_in_order():
    """One lane per task in the record's order, its heading with the rate
    and the count; each module's box in its task's lane, left to right in
    execution order, the lanes one under the other; an edge per
    connection between two other modules of the record. No record gives
    an empty layout."""
    from spacemissionstudio.gui.pipeline_view import lane_layout

    layout = lane_layout(_graph_record())
    assert [(lane.name, lane.detail) for lane in layout.lanes] == [("dynTask", "10 Hz, 2 modules"),
                                                                    ("fswTask", "0.5 Hz, 2 modules")]
    boxes = layout.boxes
    assert [boxes[key].lane for key in ("eclipse", "sat-1", "sat-1_nav", "sat-1_ctrl")] == [0, 0, 1, 1]
    assert boxes["eclipse"].x < boxes["sat-1"].x and boxes["sat-1_nav"].x < boxes["sat-1_ctrl"].x
    assert boxes["eclipse"].y == boxes["sat-1"].y < boxes["sat-1_nav"].y == boxes["sat-1_ctrl"].y
    assert layout.lanes[0].top + layout.lanes[0].height < layout.lanes[1].top  # a gap, not a line
    assert [(source, target) for source, target, _tip in layout.edges] == [
        ("eclipse", "sat-1_nav"), ("sat-1", "sat-1_nav"), ("sat-1_nav", "sat-1_ctrl"), ("sat-1_ctrl", "sat-1")]
    assert layout.edges[2][2] == "sat-1_nav.attOutMsg -> sat-1_ctrl.guidInMsg (NavAttMsgPayload)"
    assert all(box.x + box.width <= layout.width for box in boxes.values())
    assert layout.height == layout.lanes[-1].top + layout.lanes[-1].height
    assert lane_layout(None).lanes == [] and lane_layout({}).boxes == {}


def test_the_graph_is_drawn_only_while_it_shows(qtbot):
    """A hidden graph keeps the record and draws nothing (no work on the
    GUI thread for a page not shown); shown, it draws a lane background
    per task, a box per module and a line per connection."""
    from spacemissionstudio.gui.pipeline_view import LaneGraph

    graph = LaneGraph()
    qtbot.addWidget(graph)
    graph.set_record(_graph_record())
    assert graph.stale and graph.scene().items() == []
    graph.resize(900, 300)  # [px]
    graph.show()
    qtbot.waitExposed(graph)
    assert not graph.stale
    assert len(graph.lane_items) == 2 and len(graph.edge_items) == 4
    assert set(graph.box_items) == {"eclipse", "sat-1", "sat-1_nav", "sat-1_ctrl"}
    graph.set_record(None)  # shown: drawn again at once
    assert graph.box_items == {} and graph.scene().items() == []


def test_the_graph_takes_its_colours_from_the_theme_and_marks_flight_software(qtbot, restored_theme):
    """Lanes on the surface, boxes raised with a subtle border, the lines
    in the secondary text colour, text in the text colours; flight software
    has rounded corners and FSW before its class (never colour alone).
    A theme switch draws the graph again in the new tokens."""
    from PySide6.QtWidgets import QGraphicsSimpleTextItem

    from spacemissionstudio.gui.pipeline_view import LaneGraph
    from spacemissionstudio.gui.theme import TOKENS, apply_theme

    graph = LaneGraph()
    qtbot.addWidget(graph)
    graph.set_record(_graph_record())
    graph.show()
    qtbot.waitExposed(graph)

    def colours():
        lane = graph.lane_items[0].brush().color().name()
        box = graph.box_items["sat-1"]
        line = graph.edge_items[0].pen().color().name()
        return lane, box.brush().color().name(), box.pen().color().name(), line

    assert colours() == tuple(TOKENS[k].lower() for k in ("bg.surface", "bg.raised", "border.subtle",
                                                           "text.secondary"))
    texts = {item.text() for item in graph.scene().items() if isinstance(item, QGraphicsSimpleTextItem)}
    assert {"dynTask", "10 Hz, 2 modules", "sat-1_ctrl", "FSW · MrpFeedback", "Spacecraft"} <= texts
    assert "Flight software" in graph.box_items["sat-1_ctrl"].toolTip()
    plain, rounded = graph.box_items["sat-1"].path(), graph.box_items["sat-1_ctrl"].path()
    assert plain.elementCount() == 5 and rounded.elementCount() > 5  # a rectangle; corners with curves
    light = colours()
    apply_theme(restored_theme, "dark")
    assert colours() == tuple(TOKENS[k].lower() for k in ("bg.surface", "bg.raised", "border.subtle",
                                                           "text.secondary")) != light


def test_the_page_shows_the_graph_above_the_table(view, qtbot):
    """With a record, Run › Pipeline shows the lane graph above the table,
    both from the one record; before a run neither shows."""
    assert not view.graph.isVisible()
    view.set_record(_graph_record())
    qtbot.waitExposed(view.graph)
    assert view.splitter.widget(0) is view.graph and view.splitter.widget(1) is view.table
    assert set(view.graph.box_items) == {view.table.cell(row, 3) for row in range(view.table.row_count())}
    # The graph opens as tall as its two lanes, so both show without a scroll.
    assert view.splitter.sizes()[0] >= view.graph.content_height()
    qtbot.waitUntil(lambda: not view.graph.verticalScrollBar().isVisible(), timeout=2000)
    view.set_record(None)
    assert not view.graph.isVisible() and not view.empty.isHidden()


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


def test_a_finished_run_fills_the_page_and_opening_a_scenario_clears_it(window, qtbot):
    """The run's record (``ResultSet.pipeline``, made in the run worker)
    fills Run › Pipeline when the run ends; a cancelled run's too; opening
    a scenario clears it."""
    from spacemissionstudio.engine.results import ResultSet

    window._last_run_scenario = window.scenario_editor.to_scenario()
    window._start_busy("Running")
    window._on_run_finished(ResultSet(scenario_name="test", series={}, pipeline=_record()))
    qtbot.waitUntil(lambda: not window.run_end_pending, timeout=10000)
    assert window.pipeline_view.table.row_count() == 4 and window.pipeline_view.empty.isHidden()
    qtbot.waitUntil(lambda: not window.run_history.saving, timeout=10000)

    window._clear_run_views()
    assert window.pipeline_view.table.row_count() == 0 and not window.pipeline_view.empty.isHidden()

    window._start_busy("Running")
    window._on_run_cancelled(ResultSet(scenario_name="test", series={}, pipeline=_record()))
    qtbot.waitUntil(lambda: not window.run_end_pending, timeout=10000)
    assert window.pipeline_view.table.row_count() == 4
    qtbot.waitUntil(lambda: not window.run_history.saving, timeout=10000)
