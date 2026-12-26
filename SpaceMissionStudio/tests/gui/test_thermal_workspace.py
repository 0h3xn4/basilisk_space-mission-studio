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
"""The Thermal area as one workspace (thermal coherence review S2,
TC-07/08/09/11): its list follows the work, it shows the thermal model's
one editor, its strip says where the work stands and does the next step,
and the solves of the session are kept per run."""

import copy
from pathlib import Path

import pytest
from PySide6.QtCore import QThread, Signal

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
_TEMPLATE = _TEMPLATES / "33_microsat_thermal.json"


class _Worker(QThread):
    """A thermal worker that solves nothing: it sends ``analysis`` (None:
    it only counts the scenarios it was given)."""

    progress = Signal(str)
    finished_ok = Signal(object)
    failed = Signal(str)
    analysis = None
    started_with: list = []

    def __init__(self, scenario, result, name, base_dir, size_heaters, parent=None):
        super().__init__(parent)
        _Worker.started_with.append((scenario, result))

    def run(self) -> None:
        if _Worker.analysis is not None:
            self.finished_ok.emit(_Worker.analysis)


@pytest.fixture
def window(qtbot, monkeypatch, tmp_path):
    """A main window with template 33 open, its thermal worker replaced and
    its runs counted; a run gets a worker whose thread never starts
    (``run_driver.unstarted_runs``), so no test here runs Basilisk."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui import autosave, thermal_widget
    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    monkeypatch.setattr(thermal_widget, "_ThermalWorker", _Worker)
    _Worker.analysis, _Worker.started_with = None, []
    from run_driver import unstarted_runs

    runs = []
    on_run = MainWindow.on_run

    def counted(self, *args):
        runs.append(True)
        return on_run(self, *args)

    monkeypatch.setattr(MainWindow, "on_run", counted)
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    assert w.open_path(_TEMPLATE)
    w.runs = runs
    with unstarted_runs() as w.workers:
        yield w


def _settle(qtbot, ms: int = 50) -> None:
    qtbot.wait(ms)


def _titles(item) -> list[str]:
    return [item.child(i).text(0) for i in range(item.childCount())]


# -- the list (TC-07, TC-11) -------------------------------------------------------------------------------------

def test_the_list_follows_the_work(window):
    """Overview, Model, Cases, Solve, Results, Studies, in that order;
    Model and Cases are the editor's tabs, Results the thermal page's tabs
    but Studies, which is a step of its own (TC-11)."""
    from spacemissionstudio.gui.thermal_widget import TABS
    from spacemissionstudio.gui.thermal_workspace import PAGES

    workspace = window.thermal_workspace
    tree = workspace.tree
    assert [tree.topLevelItem(i).text(0) for i in range(tree.topLevelItemCount())] == list(PAGES)
    assert _titles(workspace.model_item) == ["Nodes", "Faces", "Couplings", "Heat loads"]
    assert _titles(workspace.cases_item) == ["Cases and Monte Carlo", "Margins and solver"]
    assert _titles(workspace.analysis_item) == [tab for tab in TABS if tab != "Studies"]
    assert workspace.solve_item.childCount() == 0 and workspace.studies_item.childCount() == 0
    paths = [path for path, _item in workspace.paths()]
    assert "Cases > Margins and solver" in paths and "Studies" in paths  # Ctrl+K's Go to reaches each


def test_solve_results_and_studies_are_the_one_thermal_page(window, qtbot):
    """Solve, a Results section and Studies each bring the one thermal
    page here; a section shows its tab, Studies the Studies tab, and the
    breadcrumb names the step."""
    window.show()
    workspace, page = window.thermal_workspace, window.thermal_widget
    window.shell.show_area("thermal")
    workspace.tree.setCurrentItem(workspace.solve_item)
    assert workspace.analysis_holder.isAncestorOf(page)
    assert window.top_bar.breadcrumb_label.text() == "Thermal › Solve"
    # Never solved: Solve keeps the page's own empty state (its Solve button), not an empty monitor.
    assert page.stack.currentWidget() is not page.monitor
    workspace.tree.setCurrentItem(workspace.studies_item)
    assert page.tabs.tabText(page.tabs.currentIndex()) == "Studies"
    assert window.top_bar.breadcrumb_label.text() == "Thermal › Studies"
    assert workspace.show_section(workspace.analysis_item, "Notes")
    assert page.tabs.tabText(page.tabs.currentIndex()) == "Notes"
    page.tabs.setCurrentIndex([page.tabs.tabText(i) for i in range(page.tabs.count())].index("Studies"))
    assert workspace.tree.currentItem() is workspace.studies_item  # the page picked Studies: the list follows


# -- the one editor (TC-07) --------------------------------------------------------------------------------------

def test_edit_thermal_model_opens_the_scenarios_own_editor_here(window, qtbot):
    """Edit thermal model stays in the Thermal area: Model shows the
    Scenario Editor's own Thermal model section (the same widgets), its
    tabs as the list's nodes. Another area takes it back to its form, and
    Scenario › Spacecraft › Thermal model shows it there; back in Thermal,
    it comes back."""
    window.show()
    workspace = window.thermal_workspace
    workspace.models_page.edit_button.click()
    assert window.shell.current_area() == "thermal"
    assert window.top_bar.breadcrumb_label.text() == "Thermal › Model › Nodes"
    form = window.scenario_editor._spacecraft_nodes[0].form
    assert workspace.editor_form() is form
    group = form.thermal_group
    assert workspace.model_page.isAncestorOf(group) and group.isVisible()
    assert group.tabs.tabBar().isHidden()  # the list names its tabs
    assert workspace.show_section(workspace.cases_item, "Solver")
    assert group.tabs.tabText(group.tabs.currentIndex()) == "Solver"
    assert window.top_bar.breadcrumb_label.text() == "Thermal › Cases › Margins and solver"
    group.tabs.setCurrentIndex(0)
    assert workspace.tree.currentItem().text(0) == "Nodes"  # the editor picked a tab: the list follows
    window.scenario_editor.show_thermal_model("microsat-1")
    window.shell.show_area("scenario")
    assert not workspace.model_page.isAncestorOf(group) and form.isAncestorOf(group)
    assert not group.tabs.tabBar().isHidden()
    window.shell.show_area("thermal")
    qtbot.waitUntil(lambda: workspace.model_page.isAncestorOf(group) and group.isVisible(), timeout=5000)


def test_an_edit_here_goes_through_the_scenario_and_undo_brings_a_new_form_here(window, qtbot):
    """An edit in Thermal › Cases is the scenario's (validated, undoable);
    Undo builds the spacecraft's form again, and Model shows the new one."""
    from PySide6.QtCore import Qt

    window.show()
    workspace = window.thermal_workspace
    window.open_thermal_model("microsat-1")
    form = workspace.editor_form()
    table = form.thermal_group.solver_table
    model = table.model_
    columns = [model.headerData(c, Qt.Orientation.Horizontal) for c in range(model.columnCount())]
    model.setData(model.index(0, columns.index("Max orbits")), "37")
    qtbot.waitUntil(lambda: window.scenario_editor.to_scenario().spacecraft[0].thermal.solver.max_orbits == 37,
                    timeout=5000)
    undo = window.commands["edit.undo"].action
    qtbot.waitUntil(undo.isEnabled, timeout=5000)
    _settle(qtbot, 800)  # the edit settled into one undo step
    undo.trigger()
    qtbot.waitUntil(lambda: window.scenario_editor.to_scenario().spacecraft[0].thermal.solver.max_orbits == 50,
                    timeout=5000)
    qtbot.waitUntil(lambda: workspace.editor_form() not in (None, form), timeout=5000)
    new = workspace.editor_form()
    assert workspace.model_page.isAncestorOf(new.thermal_group) and new.thermal_group.isVisible()
    assert workspace.model_page.holder.count() == 1  # the old form's section went with it


def test_an_orbit_only_spacecraft_shows_why_and_switches_from_the_strip(qtbot, monkeypatch, tmp_path):
    """Template 22 is orbit only: Model shows why there is no thermal model
    and the strip's next step switches to Full attitude."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui import autosave
    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    assert window.open_path(_TEMPLATES / "22_starter_first_leo_satellite.json")
    window.show()
    window.open_thermal_model()
    form = window.thermal_workspace.editor_form()
    assert form.thermal_needs_attitude.isVisible()
    strip = window.thermal_workspace.strip
    _settle(qtbot)
    assert strip.kind("model") == "caution" and strip.next_button.text() == "Switch to Full attitude"
    strip.next_button.click()
    qtbot.waitUntil(lambda: window.scenario_editor.to_scenario().simulation_mode == "full_attitude", timeout=5000)


# -- the workflow strip (TC-08) ----------------------------------------------------------------------------------

def _state(**changes) -> dict:
    state = {"spacecraft": "microsat-1", "run": "Run 2", "result": object(), "has_run": True, "solving": False,
             "can_solve": True, "off_reason": "", "cases": 0, "stale": False, "stale_model_only": False}
    state.update(changes)
    return state


@pytest.mark.parametrize("changes, steps, next_text", [
    (dict(has_run=False, run="", can_solve=False), ("normal", "off", "off", "off"), "Run and solve"),
    (dict(), ("normal", "normal", "off", "off"), "Solve"),
    (dict(solving=True, can_solve=False), ("normal", "normal", "standby", "off"), "Show the solve"),
    (dict(cases=4), ("normal", "normal", "normal", "normal"), "Show results"),
    (dict(cases=4, stale=True, stale_model_only=True), ("normal", "normal", "caution", "normal"),
     "Solve again (model changed)"),
    (dict(cases=4, stale=True, off_reason="Off: the run is older", can_solve=False),
     ("normal", "caution", "caution", "normal"), "Run again and solve"),
])
def test_the_strip_says_each_step_and_the_next_one(changes, steps, next_text):
    """Each state of the work gives each step's status and one next step."""
    from spacemissionstudio.gui.thermal_workspace import workflow
    from spacemissionstudio.schema import load_scenario

    shown, next_step = workflow(load_scenario(_TEMPLATE), "microsat-1", _state(**changes))
    assert [step.key for step in shown] == ["model", "run", "solve", "results"]
    assert tuple(step.kind for step in shown) == steps
    assert next_step.text == next_text
    assert all(step.text for step in shown)  # words beside each icon, never the colour alone


def test_the_strip_leads_to_the_model_first():
    """Errors, no spacecraft, no thermal model: the next step fixes the model."""
    from spacemissionstudio.gui.thermal_workspace import workflow
    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(_TEMPLATE)
    assert workflow(None, "microsat-1", None, problems=True)[1].key == "problems"
    assert workflow(None, "", None)[1].key == "none"
    without = copy.deepcopy(scenario)
    without.spacecraft[0].thermal = None
    steps, next_step = workflow(without, "microsat-1", _state())
    assert steps[0].text == "No thermal model" and next_step.text == "Add a thermal model"
    assert workflow(scenario, "nobody", None)[1].key == "add_spacecraft"
    assert workflow(scenario, "microsat-1", _state(has_run=False), can_run=False, run_reason="Off: busy")[1].enabled \
        is False


def test_run_and_solve_runs_then_solves_on_that_run(window, qtbot):
    """Before a run, the strip's next step is Run and solve: it runs, and
    once Run 1 is on the thermal page it solves there, in Thermal › Solve."""
    from test_run_state import _finish_a_run, _result  # what a finished run leaves behind, without Basilisk

    window.show()
    strip = window.thermal_workspace.strip
    _settle(qtbot)
    assert strip.next_button.text() == "Run and solve" and strip.next_button.isEnabled()
    strip.next_button.click()
    assert window.runs == [True] and len(window.workers) == 1
    window.workers[0].finished_ok.emit(_result(window._last_run_scenario.name, (), 3), None)
    window.finish_run_end()
    qtbot.waitUntil(lambda: len(_Worker.started_with) == 1, timeout=5000)
    assert window.shell.current_area() == "thermal"
    assert window.thermal_workspace.tree.currentItem() is window.thermal_workspace.solve_item
    _finish_a_run(window)  # a later run: no second solve
    _settle(qtbot, 100)
    assert len(_Worker.started_with) == 1


def test_the_strip_follows_the_run_and_the_edits(window, qtbot):
    """After a run the next step is Solve; an edit outside the thermal
    model makes the run older than the scenario: Run again and solve."""
    from test_run_state import _finish_a_run

    strip = window.thermal_workspace.strip
    _finish_a_run(window)
    _settle(qtbot)
    assert strip.kind("run") == "normal" and strip.next_button.text() == "Solve"
    window.scenario_editor.name_edit.setText("edited")
    qtbot.waitUntil(lambda: strip.next_button.text() == "Run again and solve", timeout=5000)
    assert strip.kind("run") == "caution"
    strip.step_buttons["model"].click()
    assert window.thermal_workspace.current_page() is window.thermal_workspace.model_page


# -- the solves kept for the session (TC-09) ---------------------------------------------------------------------

def test_the_store_keeps_one_solve_per_run_and_spacecraft():
    """A new solve of the same run and spacecraft replaces the old one; at
    most the limit, the oldest dropped; another scenario's are not offered."""
    from spacemissionstudio.gui.thermal_solves import SolveSnapshot, SolveStore

    store = SolveStore(limit=3)
    runs = [object() for _ in range(4)]

    def snap(run, name="sat", cases=2):
        return SolveSnapshot(f"Run {runs.index(run) + 1}", name, None, run, None, type("A", (), {"cases": [0] * cases})(),
                             None, False)

    store.keep(snap(runs[0]), serial=1)
    store.keep(snap(runs[0], cases=3), serial=1)
    assert len(store) == 1 and store.find(runs[0], "sat").case_count == 3
    for run in runs[1:]:
        store.keep(snap(run), serial=1)
    assert store.find(runs[0], "sat") is None and [s.run_name for s in store.kept()] == ["Run 4", "Run 3", "Run 2"]
    assert store.kept(serial=2) == [] and store.find(runs[3], "sat", serial=2) is None
    assert store.kept()[0].label().startswith("Run 4 · sat · 2 cases · solved ")


@pytest.fixture(scope="module")
def solved():
    """Template 33 run for 0.07 days and solved without heater sizing."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio import api

    path = api.template("33_microsat_thermal")
    scenario = api.load(path)
    scenario.sim_settings.duration_days = 0.07
    result = api.run(scenario)
    return scenario, result, path.parent, api.thermal(scenario, result, base_dir=path.parent, size_heaters=False)


@pytest.mark.requires_basilisk
def test_a_new_run_keeps_the_solve_and_kept_solves_shows_it_again(window, qtbot, solved):
    """A solve on Run 1 is kept: Run 2 clears the page, but Kept solves
    shows Run 1's solve again, with its run; a page cleared on a run with a
    kept solve shows it again by itself."""
    scenario, result, base_dir, analysis = solved
    page, strip = window.thermal_widget, window.thermal_workspace.strip
    page.set_run(scenario, result, base_dir, "Run 1")
    page.show_analysis(analysis)  # as a solve ends (the editor's scenario is not this run's: Solve is off)
    _settle(qtbot)
    assert strip.kind("solve") == "normal" and strip.kept_button.text() == "Kept solves (1)"
    page.set_run(scenario, copy.copy(result), base_dir, "Run 2")  # a new run
    _settle(qtbot)
    assert page.analysis is None and strip.kept_button.isVisibleTo(strip)
    action = strip.kept_menu.actions()[0]
    assert action.text().startswith("Run 1 · microsat-1 · 4 cases")
    action.trigger()
    assert page.analysis is analysis and page.page_state()["run"] == "Run 1"
    assert window.shell.current_area() == "thermal"
    assert window.thermal_workspace.tree.currentItem().parent() is window.thermal_workspace.analysis_item
    page.set_run(scenario, result, base_dir, "Run 1")  # cleared on Run 1 again: its solve comes back by itself
    qtbot.waitUntil(lambda: page.analysis is analysis, timeout=5000)


# -- the solves stored with saved runs (S6, KS-01 to KS-07) ------------------------------------------------------

@pytest.mark.requires_basilisk
def test_a_solve_on_a_saved_run_is_stored_and_shown_again_in_a_later_session(window, qtbot, solved, monkeypatch):
    """A solve on a saved run is stored in the run's folder. With the
    session's kept solves gone (a later session), Kept solves lists it as
    stored with the run and shows it again from disk: the same summaries,
    said to be stored. Read by another version it is shown as out of date."""
    from spacemissionstudio.engine import run_store
    from spacemissionstudio.thermal import saved_solves

    scenario, result, base_dir, analysis = solved
    page, strip, history = window.thermal_widget, window.thermal_workspace.strip, window.run_history
    assert not strip.kept_button.isVisibleTo(strip)  # no solve, none stored: as before
    record = history.add(scenario.to_dict(), result, scenario.epoch_utc)
    window._runs_since_open.add(record.number)
    page.set_run(scenario, result, base_dir, f"Run {record.number}")
    page.show_analysis(analysis)  # as a solve ends
    history.wait_for_saves()
    qtbot.waitUntil(lambda: record.saved is not None and run_store.load_thermal(
        history.store_root, record.saved.run_id, "microsat-1") is not None, timeout=20000)
    window.thermal_solves.clear()  # a later session: nothing kept in memory
    window._thermal_stored.clear()
    page.set_run(scenario, copy.copy(result), base_dir, "Run 9")
    _settle(qtbot)
    (action,) = strip.kept_menu.actions()
    assert action.text() == f"{record.name} · microsat-1 · stored with the run" and action.isEnabled()
    action.trigger()
    qtbot.waitUntil(lambda: page.analysis is not None, timeout=60000)
    assert [c.summary for c in page.analysis.cases] == [c.summary for c in analysis.cases]
    text = page.status_label.text()
    assert "Stored with the run, solved " in text and "Out of date" not in text, text
    assert page.page_state()["run"] == f"Run {record.number}"
    page.set_run(scenario, copy.copy(result), base_dir, "Run 10")
    window.thermal_solves.clear()
    monkeypatch.setattr(saved_solves, "__version__", "9.9.9")
    _settle(qtbot)
    strip.kept_menu.actions()[0].trigger()
    qtbot.waitUntil(lambda: page.analysis is not None, timeout=60000)
    assert "Out of date: it was solved by SpaceMissionStudio " in page.status_label.text()
