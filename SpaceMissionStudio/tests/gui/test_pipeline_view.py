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
