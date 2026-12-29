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
"""Scenario › Contact (gui.contact_editor.ContactListWidget and
gui.contact_result.ContactResultSection, schema 42, decisions MB-19 to
MB-24): every field of a study is a form row, the studies follow renamed
dockings and spacecraft, and a study runs and shows its numbers."""

from dataclasses import fields
from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATE = (Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
             / "21_disturbance_torques.json")


@pytest.fixture
def editor(qtbot):
    """The editor with template 21 (rods-off and rods-on), its result
    section fed with the scenario as the main window does."""
    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget
    from spacemissionstudio.schema import load_scenario

    widget = ScenarioEditorWidget()
    qtbot.addWidget(widget)
    widget.from_scenario(load_scenario(_TEMPLATE))
    return widget


def _run(editor, qtbot):
    section = editor.contact_result
    section.set_scenario(editor.to_scenario())
    section.run_button.click()
    qtbot.waitUntil(lambda: section._worker is None, timeout=60000)  # [ms]
    return section


def test_every_field_of_a_study_has_a_widget():
    """Each ContactStudyConfig field is edited by a widget of the form (a
    vector's components by one widget each, ``field[i]``)."""
    from spacemissionstudio.gui.contact_editor import FIELD_WIDGETS
    from spacemissionstudio.schema.contact import ContactStudyConfig

    assert {field.name for field in fields(ContactStudyConfig)} == {
        path.split("[")[0] for path in FIELD_WIDGETS.values()}


def test_a_study_is_added_edited_and_removed(editor):
    """Without a docking, Add makes a study over ground. The fields of the
    other kind are off, and an edit reaches the scenario."""
    studies = editor.contact_list
    assert editor.contact_result.isHidden()
    studies.add_button.click()
    study = editor.to_scenario().contact_studies[0]
    assert (study.name, study.docking, study.spacecraft) == ("contact-1", "", "rods-off")
    assert not editor.contact_result.isHidden()

    form = studies.inline.form
    assert form.gravity_m_s2.isEnabled() and not form.latch_check.isEnabled() and not form.parts_2_edit.isEnabled()
    form.down_b_0.setValue(0.5)
    form.friction.setValue(0.7)
    form.slope_deg.setValue(12.0)
    studies.flush()
    study = editor.to_scenario().contact_studies[0]
    assert (study.down_b, study.friction, study.slope_deg) == ([0.5, 0.0, -1.0], 0.7, 12.0)
    assert studies.list_widget.item(0).text() == "contact-1: rods-off on ground, 0.05 m/s"

    studies.remove_button.click()
    assert editor.to_scenario().contact_studies == [] and editor.contact_result.isHidden()


def test_a_study_follows_its_renamed_docking_and_spacecraft(editor):
    """The docking of a study and the spacecraft of another are renamed in
    their own forms: the studies keep them."""
    from spacemissionstudio.schema.contact import ContactStudyConfig

    editor.docking_list.add_button.click()
    editor.contact_list.add_button.click()  # of the docking, now there is one
    assert editor.contact_list.to_list()[0].docking == "docking-1"
    editor.contact_list.from_list([*editor.contact_list.to_list(), ContactStudyConfig("landing", spacecraft="rods-on")])
    editor.docking_list.inline.form.name_edit.setText("front port")
    editor.docking_list.flush()
    editor.show_spacecraft(1)
    editor._spacecraft_nodes[1].form.name_edit.setText("client")
    editor.flush_forms()
    first, second = editor.to_scenario().contact_studies
    assert (first.docking, second.spacecraft) == ("front port", "client")


def test_a_study_runs_and_shows_its_numbers(editor, qtbot, tmp_path):
    """Run study gives the numbers of the engine, the drawing shows the
    quantity and the time that are picked, and an edit of the scenario
    makes the numbers not current."""
    from spacemissionstudio.analyses import contact_study
    from spacemissionstudio.schema.contact import ContactStudyConfig

    editor.contact_list.from_list([ContactStudyConfig("drop", spacecraft="rods-off", distance_m=0.02,
                                                      duration_s=1.0)])
    editor.contact_list.list_widget.setCurrentRow(0)
    section = _run(editor, qtbot)
    result = section.result
    assert result is not None and result.touches >= 1, section.status_label.text()
    assert dict((label, value) for label, value, _unit in section.sheet.rows)["Touches"] == str(result.touches)
    assert contact_study.LIMITS == editor.contact_list.limits_label.text()

    t_s, force_n = section.chart.course()
    assert len(t_s) == len(result.t_s) and force_n.max() == pytest.approx(result.peak_force_n)
    drawn_t_s, drawn_n = section.chart._drawn(20)  # fewer pixels than steps: the peak stays
    assert len(drawn_t_s) <= 40 and drawn_n.max() == force_n.max()
    section.span_combo.setCurrentIndex(1)
    t_s, force_n = section.chart.course()
    assert t_s[0] < result.first_touch_s <= t_s[-1] and len(t_s) < len(result.t_s) and force_n.max() > 0.0
    section.channel_combo.setCurrentIndex(1)
    assert section.chart.course()[1].max() < 0.1
    assert not section.chart.grab().isNull()

    text = section.save(tmp_path / "drop.csv").read_text(encoding="utf-8")
    assert text.startswith("time [s],rods-off position x [m]") and text.count("\n") == len(result.t_s) + 1
    assert "contact_study.contact_study(scenario, name='drop')" in section.script_text().replace('"', "'")

    editor.contact_list.inline.form.friction.setValue(0.9)
    section.set_scenario(editor.to_scenario())
    assert not section.stale_banner.isHidden() and not section.csv_button.isEnabled()
    assert {value for _label, value, _unit in section.sheet.rows} == {"not current"}


def test_a_study_that_cannot_run_says_why(editor, qtbot):
    """A part that the 3D model does not have, a scenario with a problem
    and a cancelled study each say so."""
    from spacemissionstudio.schema.contact import ContactStudyConfig

    editor.contact_list.from_list([ContactStudyConfig("drop", spacecraft="rods-off", parts_1=["no such part"])])
    editor.contact_list.list_widget.setCurrentRow(0)
    section = _run(editor, qtbot)
    assert section.result is None and "no such part" in section.status_label.text()
    section.set_scenario(None)
    assert not section.run_button.isEnabled() and "problem" in section.run_button.toolTip()

    editor.contact_list.from_list([ContactStudyConfig("long", spacecraft="rods-off", distance_m=0.02, duration_s=300.0)])
    editor.contact_list.list_widget.setCurrentRow(0)
    section.set_scenario(editor.to_scenario())
    section.run_button.click()
    assert section.run_button.text() == "Cancel"
    section.run_button.click()
    qtbot.waitUntil(lambda: section._worker is None, timeout=60000)  # [ms]
    assert section.status_label.text() == "Study cancelled."
