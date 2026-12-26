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
"""Run › Thermal solves the thermal model the editor has (thermal review
TH-01, slice R1): after an edit of the thermal model only, Solve solves
the edited model on the last run and says so; after any other change it
is off and says to re-run first; a solve shown says when the editor's
model changed after it. The empty page leads to the thermal model and to
Run (TH-08)."""

import copy
import dataclasses
from pathlib import Path

import pytest
from PySide6.QtCore import QThread, Signal

from spacemissionstudio import output_provenance
from spacemissionstudio.schema import load_scenario

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
_TEMPLATE = _TEMPLATES / "33_microsat_thermal.json"


def _with_radiator_absorptance(scenario, absorptance: float):
    """A copy of ``scenario`` whose radiator face has ``absorptance`` (the
    review's probe: a degraded radiator coating)."""
    edited = copy.deepcopy(scenario)
    thermal = edited.spacecraft[0].thermal
    thermal.faces = [dataclasses.replace(f, absorptance=absorptance) if f.part == "radiator" else f
                     for f in thermal.faces]
    return edited


def _with_orbit_raised(scenario):
    edited = copy.deepcopy(scenario)
    edited.spacecraft[0].orbit.semi_major_axis_km += 50.0  # [km]
    return edited


def _without_thermal(scenario):
    edited = copy.deepcopy(scenario)
    edited.spacecraft[0].thermal = None
    return edited


def test_the_hash_except_thermal_changes_with_everything_but_the_thermal_models_content():
    """The helper that tells whether a thermal model can be solved on a
    run: equal after an edit of the thermal model, different after an edit
    of the orbit, and different when a thermal model is added or removed
    (the run records the ephemerides the thermal analysis needs only then)."""
    scenario = load_scenario(_TEMPLATE)
    edited = _with_radiator_absorptance(scenario, 0.9)
    before = output_provenance.scenario_sha256_except_thermal(scenario)
    assert output_provenance.scenario_sha256_except_thermal(edited) == before
    assert output_provenance.scenario_sha256(edited) != output_provenance.scenario_sha256(scenario)
    assert output_provenance.scenario_sha256_except_thermal(_with_orbit_raised(scenario)) != before
    assert output_provenance.scenario_sha256_except_thermal(_without_thermal(scenario)) != before
    assert edited.spacecraft[0].thermal != scenario.spacecraft[0].thermal  # the copy, not the template, changed


class _CapturingWorker(QThread):
    """A thermal worker that only remembers the scenario it was given."""

    progress = Signal(str)
    finished_ok = Signal(object)
    failed = Signal(str)
    scenarios: list = []

    def __init__(self, scenario, result, name, base_dir, size_heaters, parent=None):
        super().__init__(parent)
        _CapturingWorker.scenarios.append(scenario)

    def run(self) -> None:
        pass


@pytest.fixture
def page(qtbot, monkeypatch):
    """Run › Thermal on a run of template 33 (the run itself is not needed
    to decide what Solve solves), its worker replaced."""
    from spacemissionstudio.gui import thermal_widget

    monkeypatch.setattr(thermal_widget, "_ThermalWorker", _CapturingWorker)
    _CapturingWorker.scenarios = []
    widget = thermal_widget.ThermalWidget()
    qtbot.addWidget(widget)
    scenario = load_scenario(_TEMPLATE)
    widget.set_run(scenario, object(), _TEMPLATE.parent, "Run 3")
    return widget, scenario


def _solve(qtbot, widget):
    widget.solve_button.click()
    qtbot.waitUntil(lambda: widget._worker is None, timeout=10000)
    return _CapturingWorker.scenarios[-1]


def test_solve_solves_the_editors_thermal_model_after_a_thermal_edit(qtbot, page):
    """TH-01: the radiator's absorptance edited after the run; Solve stays
    on and solves the edited model (it solved the run's old one, and a
    battery at 31 °C read 22 °C, within limits)."""
    widget, scenario = page
    widget.set_scenario(copy.deepcopy(scenario))
    assert widget.solve_button.isEnabled()
    edited = _with_radiator_absorptance(scenario, 0.9)
    widget.set_scenario(edited)
    assert widget.solve_button.isEnabled()
    solved = _solve(qtbot, widget)
    assert solved is edited
    assert solved.spacecraft[0].thermal != scenario.spacecraft[0].thermal


def test_solve_is_off_with_the_reason_after_any_other_change(qtbot, page):
    """An edit outside the thermal model (the orbit) makes the run older
    than the scenario: Solve is off and says to re-run first, and so does
    the empty page; an editor that does not validate turns it off too; a
    thermal model removed after the run says that a re-run records what it
    needs. Undoing the change turns Solve on again."""
    widget, scenario = page
    widget.set_scenario(_with_orbit_raised(scenario))
    assert not widget.solve_button.isEnabled()
    assert "Re-run first" in widget.solve_button.toolTip()
    assert "Re-run first" in widget.empty_state.text()
    widget.solve()
    assert _CapturingWorker.scenarios == []
    widget.set_scenario(None)
    assert not widget.solve_button.isEnabled() and "errors" in widget.solve_button.toolTip()
    widget.set_scenario(_without_thermal(scenario))
    assert not widget.solve_button.isEnabled() and "added or removed" in widget.solve_button.toolTip()
    widget.set_scenario(copy.deepcopy(scenario))
    assert widget.solve_button.isEnabled() and widget.spacecraft_combo.currentText() == "microsat-1"
    assert "on Run 3" in widget.empty_state.text()


def test_without_an_editor_solve_solves_the_runs_scenario(qtbot, page):
    """A page no editor feeds (a script, the API) solves the run's own
    scenario, as before."""
    widget, scenario = page
    assert _solve(qtbot, widget) is scenario


def test_the_empty_page_leads_to_the_thermal_model_and_to_run(qtbot, page):
    """TH-08: the empty Thermal page had only the text path "Spacecraft ›
    3D model › Thermal model". Its buttons open the spacecraft's thermal
    model and run the scenario."""
    widget, _scenario = page
    opened, runs = [], []
    widget.thermal_model_requested.connect(opened.append)
    widget.run_requested.connect(lambda: runs.append(True))
    assert widget.empty_state.button.text() == "Edit thermal model"
    widget.empty_state.button.click()
    widget.empty_run_button.click()
    assert opened == ["microsat-1"] and runs == [True]
    assert "3D model ›" not in widget.empty_state.text()


@pytest.mark.requires_basilisk
def test_an_edited_radiator_changes_the_solved_temperatures(qtbot):
    """The review's reproduction (template 33): solve, set the radiator's
    absorptance to 0.9 in the editor, solve again without a re-run. The
    battery gets warmer, the status line says the model was edited after
    the run, and between the edit and the second solve it says that the
    temperatures shown are not those of the editor's model."""
    from spacemissionstudio import api
    from spacemissionstudio.gui.thermal_widget import ThermalWidget

    scenario = load_scenario(_TEMPLATE)
    scenario.sim_settings.duration_days = 0.07  # [d] about one orbit
    result = api.run(scenario)
    widget = ThermalWidget()
    qtbot.addWidget(widget)
    widget.size_check.setChecked(False)
    widget.set_run(scenario, result, _TEMPLATE.parent, "Run 1")
    widget.set_scenario(copy.deepcopy(scenario))

    def battery_max_c() -> float:
        widget.solve()
        qtbot.waitUntil(lambda: widget.analysis is not None and widget._worker is None, timeout=240000)
        return max(case.temperature_c("battery").max() for case in widget.analysis.cases)

    before = battery_max_c()
    assert widget.status_label.text().startswith("Solved") and "on Run 1." in widget.status_label.text()
    widget.set_scenario(_with_radiator_absorptance(scenario, 0.9))
    assert "changed after this solve" in widget.status_label.text()
    widget.analysis = None  # wait for the new analysis
    after = battery_max_c()
    assert after > before + 3.0  # [K] the review: 22.47 °C before, 31.08 °C after a re-run
    assert "as edited after the run" in widget.status_label.text()
    assert "changed after this solve" not in widget.status_label.text()
    faces = widget._record()["inputs"]["thermal"]["faces"]  # Save records the model solved
    assert [f["absorptance"] for f in faces if f["part"] == "radiator"] == [0.9]


@pytest.fixture
def window(qtbot, monkeypatch, tmp_path):
    """A main window with template 33 open and its runs counted; a run gets
    a worker whose thread never starts (``run_driver.unstarted_runs``)."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui import autosave
    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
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


def test_the_window_feeds_the_editors_scenario_and_the_empty_page_buttons(window):
    """In the window: after a run Solve is on and names the run; an edit
    outside the thermal model turns it off with the reason; the empty
    page's "Edit thermal model" opens the spacecraft's thermal model
    in Thermal › Model (thermal coherence TC-07: it was the Scenario
    Editor, whose editor it is), and its Run runs."""
    from test_run_state import _finish_a_run  # what a finished run leaves behind, without Basilisk

    page = window.thermal_widget
    _finish_a_run(window)
    assert page.solve_button.isEnabled() and "on Run 1" in page.empty_state.text()
    window.scenario_editor.name_edit.setText("edited")  # outside every thermal model: the run is older
    assert not page.solve_button.isEnabled() and "Re-run first" in page.solve_button.toolTip()
    window.show_view(page)
    page.empty_run_button.click()
    assert window.runs == [True, True] and len(window.workers) == 1  # _finish_a_run pressed Run first
    page.empty_state.button.click()
    editor = window.scenario_editor
    node = editor._spacecraft_nodes[0]
    assert window.current_view() is not page
    assert window.shell.current_area() == "thermal"
    assert window.thermal_workspace.model_page.isAncestorOf(node.form.thermal_group)
    assert node.form.thermal_group.isVisibleTo(window)


def test_the_spacecraft_choice_is_off_and_says_why_while_empty(qtbot):
    """Before a run and on a run without a thermal model the Spacecraft
    choice is off with a placeholder that says why, not a blank enabled
    field (visual sweep VS-05); a run with a model selects its spacecraft."""
    from spacemissionstudio.gui import thermal_widget

    widget = thermal_widget.ThermalWidget()
    qtbot.addWidget(widget)
    combo = widget.spacecraft_combo
    assert not combo.isEnabled() and combo.placeholderText() == "No run yet"
    scenario = load_scenario(_TEMPLATE)
    widget.set_run(_without_thermal(scenario), object(), _TEMPLATE.parent, "Run 1")
    assert not combo.isEnabled() and combo.count() == 0
    assert combo.placeholderText() == "No thermal model"
    widget.set_run(scenario, object(), _TEMPLATE.parent, "Run 2")
    assert combo.isEnabled() and combo.currentText() == "microsat-1"
