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
    """A record by hand (no Basilisk) for the lane graph: three modules in
    a 10 Hz dynamics task, one flight software module in a 0.5 Hz task;
    two connections from sat-1 to sat-1_nav (one line), one across the
    tasks, one arc over a module, one to itself and one from an unknown
    module (both left out)."""
    record = _record()
    for module in record["modules"]:
        module["flight_software"] = module["key"] == "sat-2_ctrl"
    record["connections"] = [
        {"source": ["sat-1", "scStateOutMsg"], "target": ["sat-1_nav", "scStateInMsg"], "payload": "SCStatesMsg"},
        {"source": ["sat-1", "scMassOutMsg"], "target": ["sat-1_nav", "massInMsg"], "payload": "SCMassPropsMsg"},
        {"source": ["sat-1_nav", "attOutMsg"], "target": ["sat-2_ctrl", "attInMsg"], "payload": "NavAttMsg"},
        {"source": ["eclipse", "eclipseOutMsg"], "target": ["sat-1_nav", "eclipseInMsg"], "payload": "EclipseMsg"},
        {"source": ["sat-1", "loopOutMsg"], "target": ["sat-1", "loopInMsg"], "payload": "X"},
        {"source": ["gone", "outMsg"], "target": ["sat-1", "inMsg"], "payload": "X"}]
    return record


def test_lane_layout_has_a_lane_per_task_and_the_modules_in_order():
    """One lane per task in execution order, each lane's modules from left
    to right in execution order; one link per pair of connected modules
    with each of its messages; a link to the module itself or from an
    unknown module is left out. Nothing for no record."""
    from spacemissionstudio.gui.pipeline_view import BOX_GAP, BOX_WIDTH, LANE_HEIGHT, lane_layout

    layout = lane_layout(_graph_record())
    assert [(lane.name, lane.rate_hz, lane.keys) for lane in layout.lanes] == [
        ("dynTask", 10.0, ("eclipse", "sat-1", "sat-1_nav")), ("fswTask", 0.5, ("sat-2_ctrl",))]
    assert [(box.lane, box.slot) for box in layout.boxes.values()] == [(0, 0), (0, 1), (0, 2), (1, 0)]
    xs = [layout.boxes[key].rect[0] for key in ("eclipse", "sat-1", "sat-1_nav")]
    assert xs[1] - xs[0] == xs[2] - xs[1] == BOX_WIDTH + BOX_GAP  # [px]
    assert layout.boxes["sat-2_ctrl"].rect[1] > layout.boxes["eclipse"].rect[1]  # the second lane is lower
    assert layout.lanes[0].height > LANE_HEIGHT  # room for the arc from eclipse over sat-1
    assert layout.lanes[1].height == LANE_HEIGHT
    assert [(link.source, link.target, len(link.messages)) for link in layout.links] == [
        ("sat-1", "sat-1_nav", 2), ("sat-1_nav", "sat-2_ctrl", 1), ("eclipse", "sat-1_nav", 1)]
    assert layout.links[0].messages[1] == ("scMassOutMsg", "massInMsg", "SCMassPropsMsg")
    assert layout.width >= layout.boxes["sat-1_nav"].rect[0] + BOX_WIDTH
    empty = lane_layout(None)
    assert empty.lanes == () and empty.boxes == {} and empty.links == () and empty.height == 0


def test_lane_layout_keep_is_the_hook_for_one_spacecraft():
    """``keep`` (the hook for TR-R2-15) leaves out the other modules, the
    lanes left empty and the links to them."""
    from spacemissionstudio.gui.pipeline_view import lane_layout

    layout = lane_layout(_graph_record(), keep=lambda module: module["spacecraft"] == "sat-1")
    assert [lane.keys for lane in layout.lanes] == [("sat-1", "sat-1_nav")]
    assert [(link.source, link.target) for link in layout.links] == [("sat-1", "sat-1_nav")]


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
    start, tip = ends("eclipse", "sat-1_nav")  # over sat-1: top to top
    assert start.y == tip.y == boxes["eclipse"].rect[1]
    start, tip = ends("sat-1_nav", "sat-2_ctrl")  # to the next lane
    target = boxes["sat-2_ctrl"].rect
    assert (tip.x, tip.y) == (target[0], target[1] + target[3] / 2)


def test_graph_shows_the_lane_graph_in_place_of_the_table(view, qtbot):
    """Table at first; Graph shows the lane graph (one item per module,
    a lane per task, a line per link), built only when it shows; the
    filter and Copy are off in the graph and say why; Table comes back."""
    from spacemissionstudio.gui.pipeline_view import GRAPH_ONLY_TABLE

    view.set_record(_graph_record())
    assert view.table_action.isChecked() and view.table.isVisible() and not view.graph.isVisible()
    assert view.graph.dirty and view.graph.modules == {}  # not built while hidden
    view.show_graph()
    assert view.graph.isVisible() and not view.table.isVisible() and not view.empty.isVisible()
    assert not view.graph.dirty
    assert list(view.graph.modules) == ["eclipse", "sat-1", "sat-1_nav", "sat-2_ctrl"]
    assert len(view.graph.lane_items) == 2 and len(view.graph.links) == 3
    ctrl = view.graph.modules["sat-2_ctrl"]
    assert ctrl.tag_text.text() == "sat-2_ctrl" and ctrl.class_text.text() == "MrpFeedback · FSW"
    assert view.graph.modules["sat-1_nav"].class_text.text() == "-"
    assert "Rate: 0.5 Hz" in ctrl.toolTip() and "Flight software" in ctrl.toolTip()
    assert view.graph.links[0].toolTip().splitlines() == [
        "sat-1.scStateOutMsg -> sat-1_nav.scStateInMsg (SCStatesMsg)",
        "sat-1.scMassOutMsg -> sat-1_nav.massInMsg (SCMassPropsMsg)"]
    assert view.graph.lane_items[1][2].text() == "0.5 Hz · 1 module"
    assert not view.filter_edit.isEnabled() and not view.copy_button.isEnabled()
    assert view.filter_edit.toolTip().startswith(GRAPH_ONLY_TABLE)
    view.set_record({})  # no record: the empty state, whatever the mode
    assert view.empty.isVisible() and not view.graph.isVisible()
    view.set_record(_graph_record())
    assert view.graph.isVisible() and len(view.graph.modules) == 4  # shown: built at once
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
    assert [link.pen().color().name() for link in graph.links] == [muted, accent, muted]
    assert graph.links[1].zValue() > graph.links[0].zValue()
    graph.select(None)
    assert [link.pen().color().name() for link in graph.links] == [muted] * 3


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
