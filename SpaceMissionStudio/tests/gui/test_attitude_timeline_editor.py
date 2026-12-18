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
"""Tests for gui.attitude_timeline_editor and its place in the spacecraft
editor's Attitude control section (decisions AT-1 to AT-8)."""

import pytest

pytestmark = pytest.mark.requires_gui


def _timeline():
    from spacemissionstudio.schema.scenario import AttitudeEntryConfig, AttitudeTargetConfig

    return [
        AttitudeEntryConfig(name="nadir", start="time", time_s=0.0, primary_axis_b=[-1.0, 0.0, 0.0],
                            primary_target=AttitudeTargetConfig(kind="nadir"), secondary_axis_b=[0.0, 0.0, 1.0],
                            secondary_target=AttitudeTargetConfig(kind="orbit_normal")),
        AttitudeEntryConfig(name="downlink", start="pass_start", ground_station="Svalbard",
                            primary_axis_b=[0.0, 0.0, 1.0],
                            primary_target=AttitudeTargetConfig(kind="ground_station", name="Svalbard"),
                            secondary_axis_b=[0.0, 1.0, 0.0], secondary_target=AttitudeTargetConfig(kind="sun")),
    ]


def test_picking_the_mode_shows_the_timeline_with_a_working_first_entry(qtbot):
    """The mode hides the pointing parameters, turns the timeline on and gives
    it a nadir entry at 0 s; the saved spacecraft validates and flies it."""
    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog

    dialog = SpacecraftEditorDialog()
    qtbot.addWidget(dialog)
    assert not dialog.timeline_editor.isEnabled()
    dialog.fsw_mode_combo.setCurrentIndex(dialog.fsw_mode_combo.findData("attitudeTimeline"))
    assert dialog.timeline_editor.isEnabled() and dialog.fsw_params_group.isHidden()
    sc = dialog.to_dataclass()
    assert sc.fsw_mode == "attitudeTimeline"
    assert [(e.name, e.start, e.time_s, e.primary_target.kind) for e in sc.attitude_timeline] == [
        ("nadir", "time", 0.0, "nadir")]


def test_a_timeline_is_kept_on_a_re_edit_and_dropped_with_another_mode(qtbot):
    """Opening and saving a spacecraft keeps its entries as they were; a
    different mode saves none (the schema refuses entries without the mode)."""
    import dataclasses

    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog

    blank = SpacecraftEditorDialog()
    qtbot.addWidget(blank)
    config = dataclasses.replace(blank.to_dataclass(), fsw_mode="attitudeTimeline", attitude_timeline=_timeline())
    dialog = SpacecraftEditorDialog(config, ground_station_names=["Svalbard"])
    qtbot.addWidget(dialog)
    assert dialog.timeline_editor.table.rowCount() == 2
    assert dialog.to_dataclass().attitude_timeline == _timeline()
    dialog.fsw_mode_combo.setCurrentIndex(dialog.fsw_mode_combo.findData("hillPoint"))
    assert dialog.to_dataclass().attitude_timeline == []


def test_the_form_edits_the_selected_entry_and_the_buttons_order_them(qtbot):
    """Editing the form changes the selected entry and its row; Add, Move
    and Remove change the list."""
    from spacemissionstudio.gui.attitude_timeline_editor import AttitudeTimelineEditor

    editor = AttitudeTimelineEditor()
    qtbot.addWidget(editor)
    editor.set_ground_station_names(["Svalbard"])
    editor.set_entries(_timeline())
    editor.table.selectRow(1)
    assert editor.station_combo.isEnabled() and not editor.time_box.isEnabled()
    editor.start_combo.setCurrentIndex(editor.start_combo.findData("time"))
    editor.time_box.setValue(600.0)  # [s]
    entry = editor.entries()[1]
    assert (entry.start, entry.time_s, entry.ground_station) == ("time", 600.0, None)
    assert "600 s" in editor.table.item(1, 1).text()

    editor.add_button.click()
    assert [e.name for e in editor.entries()] == ["nadir", "downlink", "entry 3"]
    editor.up_button.click()
    assert [e.name for e in editor.entries()] == ["nadir", "entry 3", "downlink"]
    editor.remove_button.click()
    assert [e.name for e in editor.entries()] == ["nadir", "downlink"]
    editor.remove_button.click()
    assert not editor.remove_button.isEnabled()  # a timeline keeps at least one entry


def test_a_target_kind_shows_only_the_parts_it_needs(qtbot):
    """A station target shows its name list, a fixed direction its vector,
    and the Sun neither."""
    from spacemissionstudio.gui.attitude_timeline_editor import AttitudeTimelineEditor

    editor = AttitudeTimelineEditor()
    qtbot.addWidget(editor)
    editor.set_ground_station_names(["Svalbard"])
    editor.set_entries(_timeline())
    row = editor.primary_target
    row.kind_combo.setCurrentIndex(row.kind_combo.findData("ground_station"))
    assert not row.name_combo.isHidden() and row.vector_row.isHidden()
    assert editor.entries()[0].primary_target.name == "Svalbard"
    row.kind_combo.setCurrentIndex(row.kind_combo.findData("inertial"))
    assert row.name_combo.isHidden() and not row.vector_row.isHidden()
    assert editor.entries()[0].primary_target.vector_n == [1.0, 0.0, 0.0]
    row.kind_combo.setCurrentIndex(row.kind_combo.findData("sun"))
    assert row.name_combo.isHidden() and row.vector_row.isHidden()
    assert row.kind_combo.findData("spacecraft") < 0  # no other spacecraft to point at
    editor.set_spacecraft_names(["sat-2"])
    assert row.kind_combo.findData("spacecraft") >= 0
