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
"""Solving for values in the app (UXR-S6 part 2, decisions TG-9 to TG-12):
Scenario › Solve edits the section, Run in Solve mode finds the values,
Results › Solve lists the runs, and Apply solved values writes them as
one edit that Undo takes back."""

import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from test_solve import _raise_apoapsis  # noqa: E402

from spacemissionstudio.schema import load_scenario  # noqa: E402
from spacemissionstudio.schema.solve import SolveGoalConfig, SolveVariableConfig  # noqa: E402


@pytest.fixture
def window(qtbot, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    return w


def test_the_solve_page_edits_its_variables_and_goals(qtbot):
    """Off, the scenario has no solve; on, Add gives the first burn's first
    component and a goal after the last labelled command; the forms edit
    the selected ones, an optional limit only when ticked."""
    from spacemissionstudio.gui.solve_editor import SolveGroupWidget

    group = SolveGroupWidget()
    qtbot.addWidget(group)
    group.set_targets(["sat-1"], [("burn", "maneuver"), ("coast", "propagate")])
    assert group.to_dataclass() is None
    group.enabled_check.click()
    group.variable_list.add_button.click()
    group.goal_list.add_button.click()
    config = group.to_dataclass()
    assert config.variables == [SolveVariableConfig("maneuver.delta_v_x_m_s", "burn")]
    assert (config.goals[0].command, config.goals[0].spacecraft, config.goals[0].quantity) == \
        ("coast", "sat-1", "radius_km")
    assert group.summary_label.text().startswith("1 variable(s), 1 goal(s).")

    group.variable_list.list_widget.setCurrentRow(0)
    form = group.variable_list.inline.form
    form.max_step_check.setChecked(True)
    form.max_step_spin.setValue(5.0)
    group.variable_list.inline.flush()
    assert group.to_dataclass().variables[0].max_step == 5.0
    assert group.to_dataclass().variables[0].perturbation is None

    group.goal_list.list_widget.setCurrentRow(0)
    form = group.goal_list.inline.form
    form.quantity_combo.setCurrentIndex(form.quantity_combo.findData("eccentricity"))
    form.target_spin.setValue(0.0)
    form.tolerance_spin.setValue(0.001)
    group.goal_list.inline.flush()
    assert group.to_dataclass().goals == [SolveGoalConfig("coast", "sat-1", "eccentricity", 0.0, 0.001)]


def test_the_editor_keeps_a_solve_as_loaded_and_results_offers_its_page(window, tmp_path):
    """A loaded solve comes back unchanged from the editor, and Results
    offers the Solve page."""
    path = tmp_path / "raise.json"
    _raise_apoapsis(max_step=5.0).save(path)
    assert window.open_path(path)
    editor = window.scenario_editor
    assert editor.to_scenario().solve == load_scenario(path).solve
    editor.page_tree.tree.setCurrentItem(editor.solve_item)
    assert editor.solve_group.enabled_check.isChecked()
    assert editor.solve_group.variable_list.list_widget.count() == 1
    assert editor.solve_group.goal_list.list_widget.count() == 1
    assert window.results_views.indexOf(window.solve_results_widget) >= 0  # the scenario has a solve


@pytest.mark.requires_basilisk
def test_run_in_solve_mode_lists_the_runs_and_apply_writes_the_values_as_one_undoable_edit(window, qtbot,
                                                                                           tmp_path):
    """Run in Solve mode raises the apoapsis by the burn; Results › Solve
    opens with the runs, the variable and the goal met; Apply solved values
    writes the burn into the editor, and Undo takes it back."""
    path = tmp_path / "raise.json"
    _raise_apoapsis().save(path)
    assert window.open_path(path)
    window.solve_run_action.trigger()
    window.run_action.trigger()
    page = window.solve_results_widget
    qtbot.waitUntil(lambda: page.result is not None, timeout=300000)
    assert page.result.status == "met" and window.current_view() is page
    assert page.runs_table.row_count() == len(page.result.tries) >= 3
    assert page.goals_table.row_count() == 1 and page.apply_button.isEnabled()
    solved = page.result.values["maneuver.delta_v_x_m_s@burn"]
    assert solved != 5.0

    page.apply_button.click()
    qtbot.wait(600)  # the undo history records an edit after its short pause
    burn = window.scenario_editor.to_scenario().mission_sequence[0]
    assert burn.params["delta_v_m_s"][0] == pytest.approx(solved)
    window.on_undo()
    assert window.scenario_editor.to_scenario().mission_sequence[0].params["delta_v_m_s"][0] == 5.0


def test_without_a_solve_apply_and_export_are_off_and_say_why(window):
    """Before any solve, Apply and Export are off and their tooltips say
    why."""
    page = window.solve_results_widget
    assert not page.apply_button.isEnabled() and not page.export_button.isEnabled()
    assert "No solve yet" in page.apply_button.toolTip()
