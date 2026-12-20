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
"""Gains from bandwidth and damping in the spacecraft form (42 review
I42-02 step 2, decision GD-1): turning the design on starts it from the
gains in force and locks K and P; K and P follow the design and the
inertia; a design opened with gains that no longer match keeps them until
Apply design; turning it off frees K and P and drops the design; the
Control margins page shows the design."""

from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATE_07 = (Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
                / "07_attitude_pointing_with_adcs_hardware.json")


def _spacecraft():
    from spacemissionstudio.schema import load_scenario

    return load_scenario(_TEMPLATE_07).spacecraft[0]


def test_turning_the_design_on_starts_from_the_gains_and_k_and_p_follow_it(qtbot):
    """Template 07 (default gains, 0.004778 Hz and damping 0.5146 on the
    largest moment): on, the fields start there and K and P are locked;
    0.02 Hz and 0.8 give K 1.24633 and P 3.9672; a larger Ixx moves them;
    OK writes the design and the gains."""
    from spacemissionstudio.engine import control_gains
    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog
    from spacemissionstudio.schema.scenario import ControlDesignConfig

    dialog = SpacecraftEditorDialog(config=_spacecraft())
    qtbot.addWidget(dialog)
    group = dialog.control_design_group
    assert not group.isChecked() and dialog.to_dataclass().control_design is None
    group.setChecked(True)
    assert (dialog.gd_natural_frequency_hz.value(), dialog.gd_damping_ratio.value()) == (0.004778, 0.5146)
    assert not dialog.control_param_form.widget("K").isEnabled()
    assert not dialog.control_param_form.include_box("P").isEnabled()
    dialog.gd_natural_frequency_hz.setValue(0.02)
    dialog.gd_damping_ratio.setValue(0.8)
    assert dialog.control_param_form.form_params() == {"K": 1.24633, "P": 3.9672}
    assert "Gives K 1.24633" in group.gains_label.text()
    dialog.ixx.setValue(30.0)  # the largest moment now
    assert dialog.control_param_form.form_params() == control_gains.gains_for(0.02, 0.8, 30.0)
    config = dialog.to_dataclass()
    assert config.control_design == ControlDesignConfig(0.02, 0.8, "largest")
    assert config.control_params == control_gains.gains_for(0.02, 0.8, 30.0)
    assert not group.apply_button.isVisibleTo(group)


def test_a_design_opened_with_other_gains_keeps_them_until_applied_and_off_frees_k_and_p(qtbot):
    """The inertia changed after the design: the form keeps the stored K
    and P (OK saves them as they were) and offers Apply design; Apply puts
    in the design's gains. Off: K and P can be typed, no design is saved."""
    from spacemissionstudio.engine import control_gains
    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog
    from spacemissionstudio.schema.scenario import ControlDesignConfig

    sc = _spacecraft()
    sc.control_design = ControlDesignConfig(0.02, 0.8)
    sc.control_params = control_gains.design_gains(sc.control_design, sc.inertia_kg_m2)
    stored = dict(sc.control_params)
    sc.inertia_kg_m2[0] = 30.0
    dialog = SpacecraftEditorDialog(config=sc)
    qtbot.addWidget(dialog)
    group = dialog.control_design_group
    assert group.isChecked() and group.apply_button.isVisibleTo(group)
    assert "no longer match" in group.stale_notes.text()
    assert dialog.to_dataclass().control_params == stored
    group.apply_button.click()
    assert dialog.control_param_form.form_params() == control_gains.gains_for(0.02, 0.8, 30.0)
    assert not group.apply_button.isVisibleTo(group)
    group.setChecked(False)
    assert dialog.control_param_form.widget("K").isEnabled()
    assert dialog.to_dataclass().control_design is None


def test_the_control_margins_page_shows_the_design(qtbot):
    """A spacecraft with a design: the page's "Gains designed for" sheet;
    without one, no sheet."""
    from spacemissionstudio.engine import control_gains
    from spacemissionstudio.gui.control_margins_page import ControlMarginsPage
    from spacemissionstudio.schema import load_scenario
    from spacemissionstudio.schema.scenario import ControlDesignConfig

    page = ControlMarginsPage()
    qtbot.addWidget(page)
    page.set_scenario(load_scenario(_TEMPLATE_07))
    assert not page.design_sheet.isVisibleTo(page)
    scenario = load_scenario(_TEMPLATE_07)
    sc = scenario.spacecraft[0]
    sc.control_design = ControlDesignConfig(0.02, 0.8)
    sc.control_params = control_gains.design_gains(sc.control_design, sc.inertia_kg_m2)
    page.set_scenario(scenario)
    assert page.design_sheet.isVisibleTo(page)
    assert [row[0] for row in page.design_sheet.rows][:2] == ["Bandwidth (natural frequency)", "Damping ratio"]
