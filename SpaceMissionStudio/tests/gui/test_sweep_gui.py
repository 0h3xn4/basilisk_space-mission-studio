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

"""Parameter sweeps in the app (UXR-S4 part 2, decisions PS-9 to PS-12):
Scenario › Sweep edits the section, Run in Sweep mode flies it, and
Results › Sweep shows, draws, exports and flies again its points."""

import csv
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from test_sweep import _scenario, _variable  # noqa: E402

from spacemissionstudio.schema import load_scenario  # noqa: E402
from spacemissionstudio.schema.scenario import MonteCarloRequirementConfig  # noqa: E402


def _saved(tmp_path, variables, **settings) -> Path:
    scenario = _scenario(variables, **settings)
    scenario.mission_sequence = []
    scenario.monte_carlo.requirements = [MonteCarloRequirementConfig("R-ALT", "sat-1", "lowest_altitude",
                                                                     at_least=450.0, confidence=0.9)]
    path = tmp_path / "sweep.json"
    scenario.save(path)
    return path


@pytest.fixture
def window(qtbot, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    return w


def test_the_sweep_page_edits_the_section_and_counts_the_points(qtbot):
    """Off, the scenario has no sweep; on, Add gives the first spacecraft's
    altitude from 400 to 800 km in 5 values; a second variable makes a grid
    of 15 points, which the page counts; the form edits the selected one."""
    from spacemissionstudio.gui.sweep_editor import SweepGroupWidget

    group = SweepGroupWidget()
    qtbot.addWidget(group)
    group.set_targets(["sat-1"], ["gs"], [("burn", "maneuver")])
    assert group.to_dataclass() is None
    group.enabled_check.click()
    group.variable_list.add_button.click()
    config = group.to_dataclass()
    assert [(v.value, v.target, v.start, v.stop, v.count) for v in config.variables] == [
        ("orbit.altitude_km", "sat-1", 400.0, 800.0, 5)]
    group.variable_list.add_button.click()
    form = group.variable_list.inline.form
    form.value_combo.setCurrentIndex(form.value_combo.findData("maneuver.delta_v_x_m_s"))
    assert [form.target_combo.itemText(i) for i in range(form.target_combo.count())] == ["burn"]
    form.mode_combo.setCurrentIndex(form.mode_combo.findData("list"))
    form.values_edit.setText("1, 2, 3")
    group.variable_list.inline.flush()
    config = group.to_dataclass()
    assert config.variables[1] == _variable("maneuver.delta_v_x_m_s", target="burn", values=[1.0, 2.0, 3.0])
    assert group.points_label.text() == "15 point(s), each a whole run"
    form.values_edit.setText("1, two")
    group.variable_list.inline.flush()
    assert group.to_dataclass().variables[1].values == [1.0, 2.0, 3.0]  # not applied: the banner says why


def test_the_editor_keeps_a_sweep_as_loaded_and_results_offers_its_page(window, tmp_path):
    """A scenario's sweep reads back from the editor unchanged, Scenario ›
    Sweep shows it, and Results has its Sweep page while the scenario has
    a sweep."""
    path = _saved(tmp_path, [_variable("orbit.altitude_km", values=[400.0, 600.0])])
    assert window.open_path(path)
    editor = window.scenario_editor
    assert editor.to_scenario().sweep == load_scenario(path).sweep
    editor.page_tree.tree.setCurrentItem(editor.sweep_item)
    assert editor.sweep_group.enabled_check.isChecked() and editor.sweep_group.variable_list.list_widget.count() == 1
    assert window.results_views.indexOf(window.sweep_results_widget) >= 0  # the scenario has a sweep


@pytest.mark.requires_basilisk
def test_run_in_sweep_mode_shows_the_points_draws_them_exports_and_flies_one_again(window, qtbot, tmp_path,
                                                                                   monkeypatch):
    """Run in Sweep mode flies a 2 x 2 grid on two processes into the folder
    on Run › Run; Results › Sweep opens on it with a row per point, a heat
    map of the requirement's outcome, a line once Up is None, Export CSV
    writes the table and its provenance, and Fly this point flies the
    point picked as an ordinary run with its values."""
    from PySide6.QtWidgets import QFileDialog

    path = _saved(tmp_path, [_variable("orbit.altitude_km", values=[400.0, 600.0]),
                             _variable("spacecraft.dry_mass_kg", values=[90.0, 110.0])], thread_count=2)
    assert window.open_path(path)
    window.sweep_run_action.trigger()
    window.run_page.set_sweep_dir(str(tmp_path / "out"))
    window.run_action.trigger()
    page = window.sweep_results_widget
    qtbot.waitUntil(lambda: page.sweep is not None, timeout=300000)
    assert page.sweep is not None and window.current_view() is page
    assert page.table.row_count() == 4
    assert page.summary_label.text().endswith("2 of 4 meet every requirement.")
    assert page.outcome_combo.currentData() == "sat-1.lowest_altitude"
    assert page.chart.kind() == "heat" and len(page.chart.heat_cells()) == 4
    page.y_combo.setCurrentIndex(page.y_combo.findData(None))
    line = page.chart.line_points()
    assert [(x, meets) for x, _y, meets in line] == [(400.0, False), (600.0, True)]

    out = tmp_path / "points.csv"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(out), "CSV (*.csv)"))
    page.export_button.click()
    rows = list(csv.reader(out.open(encoding="utf-8")))
    assert len(rows) == 5 and rows[0][0] == "point"
    assert out.with_name("points.csv.provenance.json").exists()

    page.table.view.selectRow(3)
    assert page.picked_index() == 3 and page.fly_button.isEnabled()
    page.fly_button.click()
    qtbot.waitUntil(lambda: not window._run_going(), timeout=120000)
    flown = window._last_run_scenario
    assert flown.spacecraft[0].orbit.semi_major_axis_km == pytest.approx(6978.1366)
    assert flown.spacecraft[0].dry_mass_kg == 110.0 and flown.sweep is None


def test_open_sweep_reads_a_folder_and_says_why_when_it_holds_none(window, tmp_path, monkeypatch, reported):
    """Open sweep... with a folder that holds no sweep says so and shows
    nothing."""
    from PySide6.QtWidgets import QFileDialog

    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a, **k: str(tmp_path))
    window.sweep_results_widget.open_button.click()
    assert window.sweep_results_widget.sweep is None
    assert any("No sweep in" in message for message, _kind in reported)
