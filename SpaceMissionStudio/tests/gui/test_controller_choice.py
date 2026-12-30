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
"""Choosing the attitude controller in the spacecraft form (decision CTL-1)
and Attitude › Controller test (decision CTL-3). The form runs here with
the Python pages or the C++ ones, whichever the build has."""

import json
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.schema import attitude_controllers as controllers
from spacemissionstudio.schema import flight_software as fs
from spacemissionstudio.schema import load_scenario

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
_TEMPLATE = _TEMPLATES / "07_attitude_pointing_with_adcs_hardware.json"


def _form(qtbot, section=None, **changes):
    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog

    sc = load_scenario(_TEMPLATE).spacecraft[0]
    sc.flight_software = section
    for name, value in changes.items():
        setattr(sc, name, value)
    form = SpacecraftEditorDialog(config=sc)
    qtbot.addWidget(form)
    form.set_fsw_step_provider(lambda: 1.0)
    return form, sc


def _choose(form, code: str):
    group = form.controller_group
    group.combo.setCurrentIndex(group.combo.findData(code))
    return group


def test_a_form_that_is_not_touched_keeps_the_spacecraft_as_it_is(qtbot):
    """No ``flight_software``: the standard controller, its gains and its
    design show, and the spacecraft is the same."""
    form, sc = _form(qtbot)
    assert form.controller_group.combo.currentData() == controllers.STANDARD
    assert not form.control_design_group.isHidden()
    assert form.to_dataclass() == sc


def test_a_steering_law_and_a_filter_are_set_with_fields_alone(qtbot):
    """Steering law, its largest rate typed in deg/s and a filter in Hz: the
    chain has them in rad/s, and the standard gains, which nothing reads
    now, are hidden. The standard law again leaves no section."""
    form, _sc = _form(qtbot)
    group = _choose(form, "mrpSteering")
    assert form.control_design_group.isHidden()
    assert not group.response_table.isHidden()
    rows = group.param_forms["mrpSteering"]
    rows.include_box("omega_max").setChecked(True)
    rows.widget("omega_max").setValue(0.5)
    group.filter_check.setChecked(True)
    group.filter_spin.setValue(0.1)
    section = form.to_dataclass().flight_software
    assert [m.module for m in section.chain] == ["mrpSteering", "rateServoFullNonlinear", controllers.FILTER]
    assert section.chain[0].params == {"omega_max": pytest.approx(np.radians(0.5))}
    assert section.chain[2].params == {"wc": pytest.approx(2.0 * np.pi * 0.1)}
    group.filter_check.setChecked(False)
    _choose(form, controllers.STANDARD)
    assert not form.control_design_group.isHidden()
    assert form.to_dataclass().flight_software is None


def test_values_typed_for_a_controller_come_back_when_it_is_chosen_again(qtbot):
    """Steering, standard, steering: the gain typed is still there."""
    form, _sc = _form(qtbot)
    group = _choose(form, "mrpSteering")
    group.param_forms["mrpSteering"].set_value("K1", 0.04)
    _choose(form, controllers.STANDARD)
    _choose(form, "mrpSteering")
    assert form.to_dataclass().flight_software.chain[0].params == {"K1": 0.04}


def test_a_gain_without_a_tick_follows_the_inertia(qtbot):
    """The rate servo's P is the one for the inertia until it is ticked."""
    form, _sc = _form(qtbot)
    group = _choose(form, "mrpSteering")
    before = group.param_forms["rateServoFullNonlinear"].widget("P").value()
    form.ixx.setValue(form.ixx.value() * 10.0)
    assert group.param_forms["rateServoFullNonlinear"].widget("P").value() > 2.0 * before
    assert form.to_dataclass().flight_software.chain[1].params == {}


def test_modules_and_modes_of_the_software_page_stay(qtbot):
    """A reference module and a safe mode stay when the controller changes;
    a chain that is not in the list shows as the user's own, unchanged."""
    reference = fs.FswModuleConfig("eulerRotation", {"angleSet": [0.1, 0.0, 0.0]})
    mode = fs.FswModeConfig("safe", "sunSafePoint", {"sHatBdyCmd": [1.0, 0.0, 0.0]})
    change = fs.ModeTransitionConfig("nominal", "safe", "body_rate_deg_s", "above", 2.0, 30.0)
    form, _sc = _form(qtbot, fs.FlightSoftwareConfig(chain=[reference, fs.FswModuleConfig("mrpPD")], modes=[mode],
                                                     transitions=[change]),
                      fsw_mode="inertial3D", fsw_params={"sigma_R0N": [0.0, 0.0, 0.0]})
    assert form.controller_group.combo.currentData() == "mrpPD"
    _choose(form, "prvSteering")
    section = form.to_dataclass().flight_software
    assert section.chain[0] == reference and section.modes == [mode] and section.transitions == [change]
    assert section.chain[1].module == "prvSteering"
    low_pass = fs.FswModuleConfig(controllers.FILTER, {"wc": 2.0})
    own = fs.FlightSoftwareConfig(chain=[fs.FswModuleConfig("mrpPD", {"K": 1.0}), low_pass, low_pass])
    form, sc = _form(qtbot, own)
    assert form.controller_group.combo.currentData() == controllers.OWN
    assert "Modules and modes" in form.controller_group.summary.text()
    assert form.to_dataclass() == sc


def test_a_mode_with_its_own_controller_says_that_none_can_be_chosen(qtbot):
    """Momentum bias has a law of its own: the group is off and its tip says why."""
    form, _sc = _form(qtbot)
    form.controller_group.set_mode("momentumBias")
    assert not form.controller_group.isEnabled() and "has its own controller" in form.controller_group.toolTip()
    form.controller_group.set_mode("hillPoint")
    assert form.controller_group.isEnabled()


def _stub(ct):
    def flown(scenario, name, progress=None, cancelled=None, codes=None, **options):
        time_s = np.arange(0.0, 100.0)
        runs = [ct.ControllerRun(c.label, c.code, c.current, time_s, 30.0 * np.exp(-time_s / 10.0), 30.0, 34.0, 0.1,
                                 0.01, 0.2, 0.3, 400.0, 19.0) for c in ct.candidates(scenario, name, codes)]
        progress(runs[0].label, 1, len(runs) + 1)
        return ct.ControllerTest(name, options["turn_deg"], options["axis"], options["band_deg"], 100.0, 1.0, runs,
                                 ["a note"])
    return flown


def test_the_page_tests_shows_saves_and_hands_on_a_controller(qtbot, monkeypatch, tmp_path):
    """No controller: the empty state. Template 07: the test (stubbed) in a
    worker, a row and a line per controller; the row picked is handed on.
    After a change the rows read "not current" and Save is off."""
    from spacemissionstudio.analyses import controller_test as ct
    from spacemissionstudio.gui.controller_test_page import ControllerTestPage

    page = ControllerTestPage()
    qtbot.addWidget(page)
    page.set_scenario(load_scenario(_TEMPLATES / "01_two_body_circular_orbit.json"))
    assert page.empty_state.isVisibleTo(page) and not page.body.isVisibleTo(page)
    scenario = load_scenario(_TEMPLATE)
    page.set_scenario(scenario)
    assert page.body.isVisibleTo(page) and not page.table.isVisibleTo(page) and not page.save_button.isEnabled()
    monkeypatch.setattr(ct, "controller_test", _stub(ct))
    page.run_test()
    qtbot.waitUntil(lambda: page._worker is None, timeout=10000)
    assert [row.cells[0] for row in page.table.model.rows] == ["MRP feedback (yours)", "Steering law"]
    assert [name for name, _values in page.chart.lines] == ["MRP feedback (yours)", "Steering law", "Settled below 1°"]
    assert page.status_label.text() == "A turn of 30° for sat-1, 2 runs of 100 s."
    record = json.loads(page.save(tmp_path / "test.json").read_text(encoding="utf-8"))
    assert record["kind"] == "controller_test" and record["results"]["runs"][1]["settling_s"] == 34.0

    got = []
    page.section_changed.connect(lambda name, section: got.append((name, section)))
    page.table.view.selectRow(0)
    assert not page.use_button.isEnabled()  # it is the spacecraft's own
    page.table.view.selectRow(1)
    page.use_button.click()
    (name, section), = got
    assert name == "sat-1" and [m.module for m in section.chain] == ["mrpSteering", "rateServoFullNonlinear"]
    scenario.spacecraft[0].flight_software = section
    page.set_scenario(scenario)
    assert "not current" in page.status_label.text() and page.table.model.rows[1].cells[1] == "not current"
    assert not page.save_button.isEnabled() and not page.use_button.isEnabled()
    assert page.compare_checks["mrpFeedback"].isVisibleTo(page)
    assert not page.compare_checks["mrpSteering"].isVisibleTo(page)  # it is now the spacecraft's own


def _with_program(scenario, folder: Path):
    """``scenario`` with a firmware project for sat-1's control law, in ``folder``."""
    from spacemissionstudio.fil import starter

    choice = next(c for c in starter.choices(scenario) if c.is_control_law)
    scenario.firmware, project = starter.new_project(scenario, None, choice, folder, name="My law")
    return project


def test_a_program_of_the_user_is_ticked_flown_and_not_put_into_the_spacecraft(qtbot, monkeypatch, tmp_path):
    """A firmware project for the control law has a tick box; ticked, the
    test gets its id and the scenario's file. Its row cannot be used as a
    controller, and the reason names the SIL run. A folder that counts
    from the file needs a saved scenario."""
    from spacemissionstudio.analyses import controller_test as ct
    from spacemissionstudio.gui.controller_test_page import ControllerTestPage

    scenario = load_scenario(_TEMPLATE)
    page = ControllerTestPage()
    qtbot.addWidget(page)
    page.set_scenario(scenario)
    assert page.program_checks == {} and page.law_button.isVisibleTo(page)
    asked = []
    page.law_requested.connect(asked.append)
    page.law_button.click()
    assert asked == ["sat-1"]
    project = _with_program(scenario, tmp_path / "law")
    project.source.folder = "law"
    page.set_scenario(scenario)
    assert [check.text() for check in page.program_checks.values()] == ["My law"]
    assert "programs" not in page.options()
    page.tick_program(project.id)
    page.run_test()
    assert page._worker is None
    assert page.status_label.text() == "Save the scenario first: the folder of My law counts from its file."

    given = []

    def flown(scenario, name, progress=None, cancelled=None, programs=(), **options):
        given.append((programs, options["scenario_path"]))
        time_s = np.arange(0.0, 100.0)
        runs = [ct.ControllerRun("My law", project.id, False, time_s, 30.0 * np.exp(-time_s / 10.0), 30.0, program=True)]
        return ct.ControllerTest(name, 30.0, "all", 1.0, 100.0, 1.0, runs)

    monkeypatch.setattr(ct, "controller_test", flown)
    page.set_path_provider(lambda: tmp_path / "s.json")
    page.run_test()
    qtbot.waitUntil(lambda: page._worker is None, timeout=10000)
    assert given == [([project.id], str(tmp_path / "s.json"))]
    page.table.view.selectRow(0)
    assert not page.use_button.isEnabled() and "SIL run" in page.use_button.toolTip()
    page.set_scenario(scenario)
    assert page.program_checks[project.id].isChecked()  # kept while the project is there


def test_a_test_that_fails_says_why_and_cancel_ends_it(qtbot, monkeypatch):
    """The reason is the status; Cancel gives "Test cancelled."."""
    from spacemissionstudio.analyses import controller_test as ct
    from spacemissionstudio.gui.controller_test_page import ControllerTestPage

    page = ControllerTestPage()
    qtbot.addWidget(page)
    page.set_scenario(load_scenario(_TEMPLATE))

    def fails(*_args, **_kwargs):
        raise ct.ControllerTestError("no reference")

    monkeypatch.setattr(ct, "controller_test", fails)
    page.run_test()
    qtbot.waitUntil(lambda: page._worker is None, timeout=10000)
    assert page.status_label.text() == "Could not test: no reference" and page.run_button.text() == "Run the test"

    def waits(*_args, cancelled, **_kwargs):
        while not cancelled():
            pass
        raise ct.Cancelled()

    monkeypatch.setattr(ct, "controller_test", waits)
    page.run_test()
    assert page.run_button.text() == "Cancel"
    page.run_button.click()
    qtbot.waitUntil(lambda: page._worker is None, timeout=10000)
    assert page.status_label.text() == "Test cancelled."


def test_use_this_controller_changes_the_scenario_and_undo_takes_it_back(qtbot, monkeypatch):
    """In the window: the scenario has the controller, the Attitude page
    shows it, and Undo takes it back."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    assert window.open_path(_TEMPLATE)

    def section():
        return window.scenario_editor.to_scenario().spacecraft[0].flight_software

    chosen = controllers.with_controller(None, controllers.new("mrpSteering"))
    window.attitude_workspace.controller_test_page.section_changed.emit("sat-1", chosen)
    assert section() == chosen
    window.on_undo()
    qtbot.waitUntil(lambda: section() is None, timeout=5000)
