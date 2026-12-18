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
"""The attitude control tools in the GUI (42 review I42-02, I42-03,
I42-04): the gains read-out of the spacecraft editor, Software › Control
margins (read-out, test in a worker, "not current" after a change, Save),
and the actuator sizing of Results › Model analyses."""

import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


def _scenario(template="07_attitude_pointing_with_adcs_hardware.json"):
    from spacemissionstudio.schema import load_scenario

    return load_scenario(_TEMPLATES / template)


def test_the_spacecraft_editor_shows_what_the_gains_give(qtbot):
    """Template 07: three axes with natural frequency, damping, settling
    and overshoot; a K that makes the loop too fast for the step is a
    warning, and so is a barely damped loop."""
    from spacemissionstudio.engine import control_gains
    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog

    scenario = _scenario()
    dialog = SpacecraftEditorDialog(config=scenario.spacecraft[0])
    qtbot.addWidget(dialog)
    expected = control_gains.response_rows(control_gains.gain_response({}, scenario.spacecraft[0].inertia_kg_m2))
    assert dialog.gain_response_table.rows == expected
    assert dialog.gain_response_notes.text() == ""
    dialog.set_fsw_step_provider(lambda: 100.0)  # [s]
    dialog.control_param_form.set_value("K", 50.0, include=True)
    dialog._show_gain_response()
    text = dialog.gain_response_notes.text()
    assert "tenth of the flight software rate" in text and "damping ratio is below 0.3" in text


def test_the_control_margins_page_reads_out_tests_and_marks_a_changed_scenario(qtbot, monkeypatch, tmp_path):
    """No controller: the empty state. Template 07: the read-out and the
    predicted margins at once; Run the test runs in a worker (stubbed
    here) and shows the margins and each run; after a change of the gains
    the margins read "not current" and Save is off."""
    from spacemissionstudio.analyses import control_margins as cm
    from spacemissionstudio.gui.control_margins_page import ControlMarginsPage

    page = ControlMarginsPage()
    qtbot.addWidget(page)
    page.set_scenario(_scenario("01_two_body_circular_orbit.json"))
    assert page.empty_state.isVisibleTo(page) and not page.body.isVisibleTo(page)
    scenario = _scenario()
    page.set_scenario(scenario)
    assert page.body.isVisibleTo(page) and page.spacecraft_combo.currentText() == "sat-1"
    assert [row[0] for row in page.response_table.rows] == ["x", "y", "z"]
    assert page.prediction_table.rows[2][3] == "21.69"
    assert not page.margins_sheet.isVisibleTo(page) and not page.save_button.isEnabled()

    def stub(scenario, name, max_gain, min_gain, progress=None, cancelled=None):
        result = cm.prepare(scenario, name)
        result.max_gain, result.min_gain = max_gain, min_gain
        result.trials = [cm.Trial("baseline", 1.0, 0, 0.0, True, 0.1, 0.0, "the error dies away"),
                         cm.Trial("delay", 1.0, 22, 22.0, True, 0.2, 0.05, "the error dies away"),
                         cm.Trial("delay", 1.0, 23, 23.0, False, math.nan, math.nan, "the run stopped")]
        result.gain_margin, result.low_gain_margin = max_gain, min_gain
        result.delay_margin_steps, result.delay_unstable_steps = 22, 23
        progress("baseline: gain 1, no delay: stable", 1)
        return result

    monkeypatch.setattr(cm, "control_margins", stub)
    page.run_test()
    qtbot.waitUntil(lambda: page._worker is None, timeout=10000)
    assert page.margins_sheet.isVisibleTo(page) and page.runs_table.row_count() == 3
    assert page.status_label.text() == "3 runs for sat-1."
    assert page.save_button.isEnabled()
    written = page.save(tmp_path / "margins.json")
    record = json.loads(written.read_text(encoding="utf-8"))
    assert record["kind"] == "control_margins" and record["results"]["delay_margin_s"] == 22.0
    assert record["results"]["trials"][2]["first_window_deg"] is None
    scenario.spacecraft[0].control_params = {"K": 0.1}
    page.set_scenario(scenario)
    assert "not current" in page.status_label.text() and not page.save_button.isEnabled()


def test_the_model_analyses_page_sizes_the_wheels_and_rods(qtbot):
    """The synthetic run of the disturbance tests with a wheel and a rod:
    the sizing table has its five rows, the margin changes what the wheels
    need, and the rods' dipole shows."""
    from test_disturbance_torques import _synthetic

    from spacemissionstudio.gui.model_analyses_widget import ModelAnalysesWidget
    from spacemissionstudio.schema.scenario import ActuatorConfig

    period = 6000.0  # [s]
    result, sc = _synthetic(lambda t: np.column_stack([2e-6 + 1e-5 * np.sin(2 * np.pi * t / period), 0 * t, 0 * t]),
                            period, 2, dipole=(0.0, 0.0, 0.1))
    sc.model = None
    sc.actuators = [ActuatorConfig("reaction_wheel", "rw-x", {"gsHat_B": [1.0, 0.0, 0.0], "maxMomentum": 0.05}),
                    ActuatorConfig("magnetic_torque_rod", "mtb-x", {"gtHat_B": [1.0, 0.0, 0.0],
                                                                    "max_dipole_a_m2": 0.2})]
    page = ModelAnalysesWidget()
    qtbot.addWidget(page)
    page.set_run(SimpleNamespace(spacecraft=[sc]), result)
    assert page.sizing_group.isVisibleTo(page)
    assert [row[0] for row in page.sizing_table.rows][:2] == ["Secular torque [N·m]", "Cyclic momentum [N·m·s]"]
    assert len(page.sizing_table.rows) == 5
    needed = float(page.sizing_table.rows[2][1])
    page.wheel_margin_spin.setValue(50.0)
    assert float(page.sizing_table.rows[2][1]) == pytest.approx(1.5 * needed, rel=1e-3)
    assert page.dipole_sheet.isVisibleTo(page)
    page.set_run(None, None)
    assert not page.sizing_group.isVisibleTo(page)
