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
"""Scenario › Docking (gui.docking_editor.DockingListWidget, schema 41,
decision MB-13): every field of a docking is a form row, and the list
follows the scenario's spacecraft."""

from dataclasses import fields
from pathlib import Path

import pytest

from spacemissionstudio.schema.docking import ApproachConfig

pytestmark = pytest.mark.requires_gui

_TEMPLATE = (Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
             / "21_disturbance_torques.json")


@pytest.fixture
def editor(qtbot):
    """The editor with template 21, two satellites with attitude: rods-off and rods-on."""
    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget
    from spacemissionstudio.schema import load_scenario

    widget = ScenarioEditorWidget()
    qtbot.addWidget(widget)
    widget.from_scenario(load_scenario(_TEMPLATE))
    return widget


def test_every_docking_field_has_a_widget():
    """Each DockingConfig field is edited by a widget of the form (a vector's
    components by one widget each, ``field[i]``)."""
    from spacemissionstudio.gui.docking_editor import FIELD_WIDGETS
    from spacemissionstudio.schema.docking import DockingConfig

    named = {path.split("[")[0] for path in FIELD_WIDGETS.values()}
    assert {field.name for field in fields(DockingConfig)} == {path for path in named if "." not in path}
    assert {f"approach.{field.name}" for field in fields(ApproachConfig)} == {path for path in named if "." in path}


def test_a_docking_is_added_edited_and_removed(editor):
    """Add joins the first two spacecraft in a valid scenario, the form's
    values reach the scenario, and Remove takes the docking away."""
    dockings = editor.docking_list
    dockings.add_button.click()
    added = editor.to_scenario()
    added.validate()
    docking = added.dockings[0]
    assert (docking.name, docking.spacecraft_1, docking.spacecraft_2) == ("docking-1", "rods-off", "rods-on")
    assert docking.starts_docked and docking.release_at_s is None

    form = dockings.inline.form
    assert not form.capture_distance_m.isEnabled()  # joined from the start: nothing to capture
    form.starts_docked_check.setChecked(False)
    assert form.capture_distance_m.isEnabled() and not form.release_at_s.isEnabled()
    form.release_check.setChecked(True)
    form.release_at_s.setValue(600.0)
    form.separation_speed_m_s.setValue(0.25)
    form.port_1_z.setValue(0.75)
    dockings.flush()
    docking = editor.to_scenario().dockings[0]
    assert (docking.starts_docked, docking.release_at_s, docking.separation_speed_m_s) == (False, 600.0, 0.25)
    assert docking.port_1_b_m == [1.0, 0.0, 0.75]
    assert dockings.list_widget.item(0).text() == (
        "docking-1: rods-off and rods-on, joins during the run, separates at 600 s")

    form.release_check.setChecked(False)  # no separation: its speed goes too
    dockings.flush()
    docking = editor.to_scenario().dockings[0]
    assert (docking.release_at_s, docking.separation_speed_m_s) == (None, 0.0)

    dockings.remove_button.click()
    assert editor.to_scenario().dockings == []


def test_an_approach_is_turned_on_and_off_in_the_form(editor):
    """The group gives the docking its approach with the values shown, the
    list says who flies, and turned off the docking has none."""
    dockings = editor.docking_list
    dockings.add_button.click()
    form = dockings.inline.form
    assert not form.approach_group.isChecked()
    form.starts_docked_check.setChecked(False)
    form.approach_group.setChecked(True)
    form.approach_standoff_m.setValue(12.5)
    dockings.flush()
    scenario = editor.to_scenario()
    scenario.validate()
    assert scenario.dockings[0].approach == ApproachConfig(standoff_m=12.5)
    assert dockings.list_widget.item(0).text() == "docking-1: rods-off and rods-on, rods-on flies to the port"
    form.approach_group.setChecked(False)
    dockings.flush()
    assert editor.to_scenario().dockings[0].approach is None


def test_the_port_can_be_on_a_segment_of_the_arm_and_follows_its_new_name(editor):
    """The form offers the segments of spacecraft 1 alone, the list names
    the one that is chosen, and a new name of it goes into the docking."""
    from spacemissionstudio.schema.arms import HingedSegmentConfig

    editor.docking_list.add_button.click()
    editor.docking_list.flush()
    scenario = editor.to_scenario()
    one, two = scenario.spacecraft[:2]
    one.hinged_segments = [HingedSegmentConfig("upper"), HingedSegmentConfig("fore", attached_to="upper")]
    two.hinged_segments = [HingedSegmentConfig("boom")]
    editor.from_scenario(scenario)
    for row in (-1, 0):
        editor.docking_list.list_widget.setCurrentRow(row)
    form = editor.docking_list.inline.form
    combo = form.port_1_segment_combo
    assert [combo.itemData(k) for k in range(combo.count())] == ["", "upper", "fore"]
    combo.setCurrentIndex(2)
    editor.docking_list.flush()
    assert editor.to_scenario().dockings[0].port_1_segment == "fore"
    assert editor.docking_list.list_widget.item(0).text() == "docking-1: rods-off (fore) and rods-on, joined from the start"

    form = editor.docking_list.inline.form
    form.spacecraft_1_combo.setCurrentIndex(form.spacecraft_1_combo.findData("rods-on"))
    combo = form.port_1_segment_combo
    assert [combo.itemData(k) for k in range(combo.count())] == ["", "boom", "fore"]
    assert "not found" in combo.currentText()
    form.spacecraft_1_combo.setCurrentIndex(form.spacecraft_1_combo.findData("rods-off"))

    new = scenario.spacecraft[0]
    old = type(new)(**vars(new))
    new.hinged_segments = [new.hinged_segments[0], HingedSegmentConfig("hand", attached_to="upper")]
    editor._rename_docking_segment(old, new)
    assert editor.docking_list.to_list()[0].port_1_segment == "hand"


def test_the_docking_follows_a_new_name_of_its_spacecraft(editor, qtbot):
    """A spacecraft renamed in its form keeps its docking, and the form of
    the docking offers the new name."""
    editor.docking_list.add_button.click()
    editor.show_spacecraft(1)
    form = editor._spacecraft_nodes[1].form
    form.name_edit.setText("client")
    editor.flush_forms()
    assert editor.to_scenario().dockings[0].spacecraft_2 == "client"
    docking_form = editor.docking_list.inline.form
    names = [] if docking_form is None else [docking_form.spacecraft_2_combo.itemText(i) for i in range(2)]
    assert names in ([], ["rods-off", "client"])


def test_one_spacecraft_cannot_dock(editor, monkeypatch):
    """With one spacecraft, Add says what is missing and adds nothing."""
    from spacemissionstudio.gui import docking_editor

    told = []
    monkeypatch.setattr(docking_editor, "report", lambda _widget, text, **_more: told.append(text))
    editor.docking_list.set_spacecraft(["alone"])
    editor.docking_list.add_button.click()
    assert editor.docking_list.to_list() == [] and "second" in told[0]
