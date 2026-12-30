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
"""The form of a user's own controller (decision CTL-7), its frequency
response and its spread on Control margins (CTL-8), from an empty scenario
on. The spacecraft form runs with the Python pages or the C++ ones,
whichever the build has. No run is made here."""

import copy
import json
import math

import numpy as np
import pytest

from spacemissionstudio.engine import control_gains, controller_extension
from spacemissionstudio.schema import attitude_controllers as controllers
from spacemissionstudio.schema import flight_software as fs
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.designed_controller import (DesignedControllerConfig, StateSpaceConfig,
                                                           TorqueFilterConfig)
from test_controller_choice import _TEMPLATE, _choose, _form

pytestmark = pytest.mark.requires_gui

_DESIGN = DesignedControllerConfig(kp=[0.02] * 3, kd=[0.7] * 3, ki=[1e-4] * 3, integral_limit_deg_s=[20.0] * 3,
                                   filters=[TorqueFilterConfig("low_pass", 0.05)], max_torque_n_m=[0.01] * 3)


def _own(design: DesignedControllerConfig) -> fs.FlightSoftwareConfig:
    return fs.FlightSoftwareConfig([fs.FswModuleConfig(fs.DESIGNED, design=copy.deepcopy(design))])


def _design(form) -> DesignedControllerConfig:
    return form.to_dataclass().flight_software.chain[0].design


@pytest.mark.parametrize("design", [
    _DESIGN, DesignedControllerConfig("matrix", matrix=[[0.1, 0, 0, 1, 0, 0, 0, 0, 0]] * 3, known_torque_n_m=[1e-5, 0.0, 0.0]),
    DesignedControllerConfig("states", states=StateSpaceConfig([[0.5]], [[1, 0, 0, 0, 0, 0]], [[0.1]] * 3, [], 1.0)),
], ids=["axes", "matrix", "states"])
def test_a_design_that_is_not_touched_stays_as_it_is(qtbot, design):
    """Opening the form and saving changes no number."""
    form, _sc = _form(qtbot, _own(design))
    assert _design(form) == design


def test_the_first_design_flies_as_the_controller_there_was(qtbot):
    """Choosing it starts from the gains of the standard controller, and the
    read-out shows a stable loop about each axis."""
    form, sc = _form(qtbot)
    group = _choose(form, fs.DESIGNED)
    gains = control_gains.applied_gains(sc.control_params, sc.inertia_kg_m2)
    assert _design(form).kp == pytest.approx([gains["K"] / 4.0] * 3, rel=1e-3)
    assert [row[0] for row in group.design_form.response_table.rows] == ["x", "y", "z"]
    assert form.control_design_group.isHidden()
    assert group.filter_check.isHidden()


def test_the_gains_are_filled_from_a_frequency_a_damping_and_an_integral_time(qtbot):
    """Kp = I w^2, Kd = 2 d I w, Ki = Kp / T for each axis's moment."""
    form, sc = _form(qtbot, _own(_DESIGN))
    page = form.controller_group.design_form
    page.frequency.setValue(0.01)
    page.damping.setValue(1.0)
    page.integral_time.setValue(100.0)
    page.fill_button.click()
    design, w = _design(form), 2.0 * math.pi * 0.01
    moments = [sc.inertia_kg_m2[k] for k in (0, 4, 8)]
    assert design.kp == pytest.approx([i * w * w for i in moments], rel=1e-3)
    assert design.kd == pytest.approx([2.0 * i * w for i in moments], rel=1e-3)
    assert design.ki == pytest.approx([i * w * w / 100.0 for i in moments], rel=1e-3)


def test_a_pasted_matrix_is_read_and_a_wrong_one_says_what_is_missing(qtbot):
    """A gain matrix from MATLAB; one with a row too few keeps the form from a
    result, with the reason, until it is right."""
    form, _sc = _form(qtbot, _own(_DESIGN))
    page = form.controller_group.design_form
    page.law_combo.setCurrentIndex(page.law_combo.findData("matrix"))
    assert [code for code, shown in page.pages.items() if not shown.isHidden()] == ["matrix"]
    page.matrix.text.setPlainText("[0.02 0 0 0.7 0 0; 0 0.02 0 0 0.7 0]")
    assert "matrix must have 3 rows" in " ".join(page.notes.notes)
    assert page.response_table.isHidden()
    page.matrix.text.setPlainText("[0.02 0 0 0.7 0 0; 0 0.02 0 0 0.7 0; 0 0 0.02 0 0 0.7]")
    assert not page.response_table.isHidden()
    assert _design(form).matrix[2] == [0.0, 0.0, 0.02, 0.0, 0.0, 0.7]
    page.law_combo.setCurrentIndex(page.law_combo.findData("axes"))
    assert _design(form).kp == _DESIGN.kp  # still there


def test_a_loop_that_is_not_stable_is_said_before_a_run(qtbot):
    """An integral gain far too high: the warning comes instead of margins."""
    design = copy.deepcopy(_DESIGN)
    design.ki = [0.1] * 3
    form, _sc = _form(qtbot, _own(design))
    page = form.controller_group.design_form
    assert "not stable" in " ".join(page.notes.notes)
    assert page.response_table.isHidden()


def test_an_installation_without_the_module_is_told_in_the_form(qtbot, monkeypatch, tmp_path):
    """The user reads it while choosing, not after a run."""
    monkeypatch.setenv("SMS_CONTROLLER_LIBRARY", str(tmp_path))
    form, _sc = _form(qtbot)
    group = _choose(form, fs.DESIGNED)
    assert group.notes.notes == [controller_extension.MISSING]


def test_the_software_page_keeps_the_table(qtbot):
    """Software › Modules and modes shows the module and leaves its table to
    the Attitude page."""
    from spacemissionstudio.gui.flight_software_editor import FlightSoftwareEditor

    scenario = load_scenario(_TEMPLATE)
    scenario.spacecraft[0].flight_software = _own(_DESIGN)
    editor = FlightSoftwareEditor()
    qtbot.addWidget(editor)
    editor.set_scenario(scenario)
    section = editor.edited_section()
    assert section.chain[0].design == _DESIGN


def test_a_new_scenario_gets_every_field_of_a_design_from_the_form(qtbot):
    """Burki's rule of 2026-12-30: what a file can hold, a user can make from
    scratch. A new spacecraft gets each value of each law by its fields."""
    from spacemissionstudio.gui.controller_design import FILTER_COLUMNS
    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog

    wanted = {
        "axes": DesignedControllerConfig(
            kp=[0.1, 0.2, 0.3], kd=[1.0, 2.0, 3.0], ki=[1e-3, 2e-3, 3e-3], integral_limit_deg_s=[5.0, 6.0, 7.0],
            filters=[TorqueFilterConfig("lead_lag", 0.05, "xz", 0.6, 0.2, 0.2)], deadband_deg=[0.1, 0.2, 0.3],
            deadband_rate_deg_s=[0.01, 0.02, 0.03], max_torque_n_m=[0.1, 0.2, 0.3], gyroscopic=False,
            reference_acceleration=False, known_torque_n_m=[1e-3, -2e-3, 3e-3]),
        "matrix": DesignedControllerConfig("matrix", matrix=np.arange(27.0).reshape(3, 9).tolist(),
                                           integral_limit_deg_s=[4.0] * 3),
        "states": DesignedControllerConfig("states", states=StateSpaceConfig(
            [[-0.5, 0.0], [0.1, -0.2]], [[1.0] * 6, [0.0] * 6], [[0.1, 0.2]] * 3, [[0.5] * 6] * 3, 1.0))}
    for law, design in wanted.items():
        form = SpacecraftEditorDialog()
        qtbot.addWidget(form)
        form.set_fsw_step_provider(lambda: 1.0)
        form.fsw_mode_combo.setCurrentIndex(form.fsw_mode_combo.findData("hillPoint"))
        page = _choose(form, fs.DESIGNED).design_form
        page.law_combo.setCurrentIndex(page.law_combo.findData(law))
        for rows in (page.gains, page.matrix_limits, page.limits):
            for key in rows.fields:
                rows.set_value(key, getattr(design, key), include=True)
        for item in design.filters:
            page.filters.add_button.click()
            row = page.filters.table.model_.rowCount() - 1
            for column, (name, _title, _kind) in enumerate(FILTER_COLUMNS):
                page.filters.table.model_.setData(page.filters.table.model_.index(row, column), str(getattr(item, name)))
        page.gyroscopic.setChecked(design.gyroscopic)
        page.reference_acceleration.setChecked(design.reference_acceleration)
        if design.matrix:
            page.matrix.text.setPlainText(json.dumps(design.matrix))
        if design.states is not None:
            for name, field in page.state_fields.items():
                field.text.setPlainText(json.dumps(getattr(design.states, name)))
            page.sample_time.setValue(design.states.sample_time_s)
        made = page.config()
        made.validate("the design")
        if law != "axes":
            made.kp, made.kd = design.kp, design.kd  # what the other law had stays in the form
        assert made == design


def test_control_margins_draws_the_loop_and_its_spread(qtbot):
    """The charts have the open loop of each axis for a standard controller
    and for a design; the spread comes from a worker and goes when the
    percentage changes."""
    from spacemissionstudio.gui.control_margins_page import ControlMarginsPage

    scenario = load_scenario(_TEMPLATE)
    page = ControlMarginsPage()
    qtbot.addWidget(page)
    page.resize(900, 900)
    page.set_scenario(scenario)
    page.show()
    lines = dict(page.gain_chart.lines)
    assert list(lines) == ["Body x, y", "Body z"]  # the moments about x and y differ by 0.2 %
    scenario = copy.deepcopy(scenario)
    scenario.spacecraft[0].flight_software = _own(_DESIGN)
    page.set_scenario(scenario)
    after = dict(page.gain_chart.lines)
    assert not np.allclose(after["Body x, y"][-20:], lines["Body x, y"][-20:])
    assert not page.phase_chart.grab().isNull()
    page.spread_button.click()
    qtbot.waitUntil(lambda: not page.spread_sheet.isHidden(), timeout=60000)
    assert page.spread_sheet.value("Inertias tried") == "100"
    page.spread_spin.setValue(30.0)
    assert page.spread_sheet.isHidden()
    page.wait_for_worker()


def test_the_test_page_compares_a_design_with_the_controllers_of_the_app(qtbot):
    """The list of controllers to compare leaves the design out until the
    spacecraft has one: only then there is a table to fly."""
    assert fs.DESIGNED not in {c.code for c in controllers.COMPARED}
