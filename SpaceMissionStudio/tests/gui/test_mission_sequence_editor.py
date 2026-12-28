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
"""Tests for gui.mission_sequence_editor.MissionSequenceEditorWidget/_CommandEditorDialog."""

import pytest

pytestmark = pytest.mark.requires_gui


def _dialog(command=None, spacecraft_names=None, series_names=None, ground_station_names=None):
    from spacemissionstudio.gui.mission_sequence_editor import _CommandEditorDialog

    return _CommandEditorDialog(command=command, spacecraft_names=spacecraft_names, series_names=series_names,
                                ground_station_names=ground_station_names)


def _widget(qtbot):
    from spacemissionstudio.gui.mission_sequence_editor import MissionSequenceEditorWidget

    widget = MissionSequenceEditorWidget()
    qtbot.addWidget(widget)
    return widget


def _tick(dialog, *names):
    from PySide6.QtCore import Qt

    for i in range(dialog.report_series_list.count()):
        item = dialog.report_series_list.item(i)
        if item.data(Qt.ItemDataRole.UserRole) in names:
            item.setCheckState(Qt.CheckState.Checked)


def test_propagate_duration_round_trips(qtbot):
    """A duration propagate gives its label and duration in days."""
    dialog = _dialog(spacecraft_names=["sat-1"])
    qtbot.addWidget(dialog)
    dialog.label_edit.setText("Coast")
    dialog.duration_days_spin.setValue(2.5)

    command = dialog.to_dataclass()
    assert command.kind == "propagate"
    assert command.label == "Coast"
    assert command.params == {"stop_condition": "duration", "duration_days": 2.5}


def test_propagate_event_round_trips(qtbot):
    """An event propagate gives the chosen event (apoapsis) and spacecraft."""
    dialog = _dialog(spacecraft_names=["sat-1", "sat-2"])
    qtbot.addWidget(dialog)
    index = dialog.stop_condition_combo.findText("event")
    dialog.stop_condition_combo.setCurrentIndex(index)
    event_index = dialog.event_kind_combo.findText("apoapsis")
    dialog.event_kind_combo.setCurrentIndex(event_index)
    sc_index = dialog.propagate_event_spacecraft_combo.findText("sat-2")
    dialog.propagate_event_spacecraft_combo.setCurrentIndex(sc_index)

    command = dialog.to_dataclass()
    assert command.params == {"stop_condition": "event", "event_kind": "apoapsis", "spacecraft": "sat-2"}


def test_propagate_pass_event_picks_a_station_only_when_needed(qtbot):
    """The station list shows only for a pass event, the chosen station is
    given, and reopening the command gives the same parameters."""
    dialog = _dialog(spacecraft_names=["sat-1"], ground_station_names=["berlin-gs", "kiruna-gs"])
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.stop_condition_combo.setCurrentIndex(dialog.stop_condition_combo.findText("event"))
    assert not dialog.propagate_event_station_combo.isVisible()  # periapsis needs no station
    dialog.event_kind_combo.setCurrentIndex(dialog.event_kind_combo.findText("pass_start"))
    assert dialog.propagate_event_station_combo.isVisible()
    dialog.propagate_event_station_combo.setCurrentIndex(dialog.propagate_event_station_combo.findText("kiruna-gs"))

    command = dialog.to_dataclass()
    assert command.params == {"stop_condition": "event", "event_kind": "pass_start", "spacecraft": "sat-1",
                              "ground_station": "kiruna-gs"}
    reopened = _dialog(command=command, spacecraft_names=["sat-1"], ground_station_names=["berlin-gs", "kiruna-gs"])
    qtbot.addWidget(reopened)
    assert reopened.to_dataclass().params == command.params


def test_editor_offers_the_scenarios_ground_stations(qtbot):
    """A step's form offers the scenario's ground stations, sorted."""
    widget = _widget(qtbot)
    widget.set_ground_station_names_provider(lambda: ["kiruna-gs", "berlin-gs"])
    widget.add_step("propagate")
    combo = widget.form.propagate_event_station_combo
    assert [combo.itemText(i) for i in range(combo.count())] == ["berlin-gs", "kiruna-gs"]


def test_propagate_epoch_rejects_bad_iso8601(qtbot):
    """A stop epoch that is not ISO 8601 is refused when the dialog is read."""
    dialog = _dialog()
    qtbot.addWidget(dialog)
    index = dialog.stop_condition_combo.findText("epoch")
    dialog.stop_condition_combo.setCurrentIndex(index)
    dialog.stop_epoch_edit.setText("not a date")

    with pytest.raises(ValueError, match="not a valid ISO 8601"):
        dialog.to_dataclass()


def test_maneuver_round_trips(qtbot):
    """A maneuver gives its spacecraft, delta-V and frame."""
    dialog = _dialog(spacecraft_names=["sat-1"])
    qtbot.addWidget(dialog)
    index = dialog.kind_combo.findText("maneuver")
    dialog.kind_combo.setCurrentIndex(index)
    sc_index = dialog.maneuver_spacecraft_combo.findText("sat-1")
    dialog.maneuver_spacecraft_combo.setCurrentIndex(sc_index)
    dialog.delta_v_x_spin.setValue(1.0)
    dialog.delta_v_y_spin.setValue(2.0)
    dialog.delta_v_z_spin.setValue(3.0)
    frame_index = dialog.maneuver_frame_combo.findText("vnb")
    dialog.maneuver_frame_combo.setCurrentIndex(frame_index)

    command = dialog.to_dataclass()
    assert command.kind == "maneuver"
    assert command.params == {"spacecraft": "sat-1", "delta_v_m_s": [1.0, 2.0, 3.0], "frame": "vnb"}


def test_a_finite_burn_shows_its_rows_and_round_trips(qtbot):
    """The rows of a finite burn show only for one. A burn time of 0 is left
    out: the burn then lasts as long as the delta-V takes."""
    dialog = _dialog(spacecraft_names=["sat-1"])
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.kind_combo.setCurrentText("maneuver")
    dialog.delta_v_x_spin.setValue(20.0)
    assert dialog.maneuver_burn_combo.currentText() == "impulsive" and not dialog.maneuver_thrust_spin.isVisible()
    assert "burn" not in dialog.to_dataclass().params
    dialog.maneuver_burn_combo.setCurrentText("finite")
    assert dialog.maneuver_thrust_spin.isVisible() and dialog.maneuver_steering_combo.isVisible()
    dialog.maneuver_thrust_spin.setValue(22.0)
    dialog.maneuver_isp_spin.setValue(290.0)
    dialog.maneuver_timing_combo.setCurrentText("centered")
    dialog.maneuver_steering_combo.setCurrentText("frame")
    command = dialog.to_dataclass()
    assert command.params == {"spacecraft": "sat-1", "delta_v_m_s": [20.0, 0.0, 0.0], "frame": "inertial",
                              "burn": "finite", "thrust_n": 22.0, "isp_s": 290.0, "timing": "centered",
                              "steering": "frame"}
    dialog.maneuver_burn_time_spin.setValue(90.0)
    command = dialog.to_dataclass()
    assert command.params["burn_time_s"] == 90.0
    reopened = _dialog(command=command, spacecraft_names=["sat-1"])
    qtbot.addWidget(reopened)
    assert reopened.to_dataclass().params == command.params


@pytest.mark.parametrize("kind, spin, key, value", [
    ("true_anomaly", "event_true_anomaly_spin", "true_anomaly_deg", 135.0),
    ("altitude_rising", "event_altitude_spin", "altitude_km", 650.0),
    ("altitude_falling", "event_altitude_spin", "altitude_km", 420.0),
    ("distance_falling", "event_distance_spin", "distance_km", 7000.0),
    ("latitude_southbound", "event_latitude_spin", "latitude_deg", -20.0),
])
def test_an_event_with_a_value_shows_its_field_and_round_trips(qtbot, kind, spin, key, value):
    """Only the field that the event needs shows, and its value is saved."""
    spins = {"event_true_anomaly_spin", "event_altitude_spin", "event_distance_spin", "event_latitude_spin"}
    dialog = _dialog(spacecraft_names=["sat-1"])
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.stop_condition_combo.setCurrentText("event")
    dialog.event_kind_combo.setCurrentText("ascending_node")
    assert not any(getattr(dialog, name).isVisible() for name in spins)
    assert dialog.to_dataclass().params == {"stop_condition": "event", "event_kind": "ascending_node",
                                            "spacecraft": "sat-1"}
    dialog.event_kind_combo.setCurrentText(kind)
    assert {name for name in spins if getattr(dialog, name).isVisible()} == {spin}
    getattr(dialog, spin).setValue(value)
    command = dialog.to_dataclass()
    assert command.params == {"stop_condition": "event", "event_kind": kind, "spacecraft": "sat-1", key: value}
    reopened = _dialog(command=command, spacecraft_names=["sat-1"])
    qtbot.addWidget(reopened)
    assert reopened.to_dataclass().params == command.params


def test_maneuver_rejects_missing_spacecraft(qtbot):
    """A maneuver without a spacecraft to choose is refused when the dialog is
    read."""
    dialog = _dialog(spacecraft_names=[])  # no spacecraft defined yet -- combo stays empty
    qtbot.addWidget(dialog)
    index = dialog.kind_combo.findText("maneuver")
    dialog.kind_combo.setCurrentIndex(index)

    with pytest.raises(ValueError, match="spacecraft"):
        dialog.to_dataclass()


def test_lambert_transfer_round_trips(qtbot):
    """A Lambert transfer gives its spacecraft, target, time of flight,
    revolutions and both limits."""
    dialog = _dialog(spacecraft_names=["sat-1"])
    qtbot.addWidget(dialog)
    index = dialog.kind_combo.findText("lambert_transfer")
    dialog.kind_combo.setCurrentIndex(index)
    sc_index = dialog.lambert_spacecraft_combo.findText("sat-1")
    dialog.lambert_spacecraft_combo.setCurrentIndex(sc_index)
    dialog.lambert_target_x_spin.setValue(-6578000.0)
    dialog.lambert_target_y_spin.setValue(0.0)
    dialog.lambert_target_z_spin.setValue(0.0)
    dialog.lambert_tof_spin.setValue(2490.0)
    dialog.lambert_num_rev_spin.setValue(1)
    dialog.lambert_max_dist_spin.setValue(500.0)
    dialog.lambert_min_radius_spin.setValue(6378000.0)

    command = dialog.to_dataclass()
    assert command.kind == "lambert_transfer"
    assert command.params == {
        "spacecraft": "sat-1",
        "target_position_m": [-6578000.0, 0.0, 0.0],
        "time_of_flight_s": 2490.0,
        "num_revolutions": 1,
        "max_distance_target_m": 500.0,
        "min_orbit_radius_m": 6378000.0,
    }


def test_lambert_transfer_rejects_missing_spacecraft(qtbot):
    """A Lambert transfer without a spacecraft to choose is refused when the
    dialog is read."""
    dialog = _dialog(spacecraft_names=[])  # no spacecraft defined yet -- combo stays empty
    qtbot.addWidget(dialog)
    index = dialog.kind_combo.findText("lambert_transfer")
    dialog.kind_combo.setCurrentIndex(index)

    with pytest.raises(ValueError, match="spacecraft"):
        dialog.to_dataclass()


def test_assignment_round_trips(qtbot):
    """An assignment built from the spacecraft, controller and parameter lists
    gives the dotted target and value."""
    dialog = _dialog(spacecraft_names=["sat-1"])
    qtbot.addWidget(dialog)
    index = dialog.kind_combo.findText("assignment")
    dialog.kind_combo.setCurrentIndex(index)
    sc_index = dialog.assignment_spacecraft_combo.findText("sat-1")
    dialog.assignment_spacecraft_combo.setCurrentIndex(sc_index)
    controller_index = dialog.assignment_controller_combo.findText("station_keeping")
    dialog.assignment_controller_combo.setCurrentIndex(controller_index)
    parameter_index = dialog.assignment_parameter_combo.findText("thrust_n")
    dialog.assignment_parameter_combo.setCurrentIndex(parameter_index)
    dialog.assignment_value_spin.setValue(0.5)

    command = dialog.to_dataclass()
    assert command.kind == "assignment"
    assert command.params == {"target": "sat-1.station_keeping.thrust_n", "value": 0.5}


def test_assignment_dialog_prefills_target_from_existing_command(qtbot):
    """Opening an assignment selects its spacecraft, controller and parameter
    and shows its value."""
    from spacemissionstudio.schema.command import Command

    existing = Command(kind="assignment", params={"target": "sat-1.phasing_keeping.isp_s", "value": 220.0})
    dialog = _dialog(command=existing, spacecraft_names=["sat-1"])
    qtbot.addWidget(dialog)

    assert dialog.assignment_spacecraft_combo.currentText() == "sat-1"
    assert dialog.assignment_controller_combo.currentText() == "phasing_keeping"
    assert dialog.assignment_parameter_combo.currentText() == "isp_s"
    assert dialog.assignment_value_spin.value() == pytest.approx(220.0)


def test_assignment_rejects_missing_spacecraft(qtbot):
    """Regression guard: Command.validate() alone doesn't reject a blank
    spacecraft segment in assignment.target (only that the string contains
    a '.'), unlike maneuver/propagate's explicit spacecraft checks -- so
    to_dataclass() must reject it itself before it ever reaches
    Command.validate().
    """
    dialog = _dialog(spacecraft_names=[])  # no spacecraft defined yet -- combo stays empty
    qtbot.addWidget(dialog)
    index = dialog.kind_combo.findText("assignment")
    dialog.kind_combo.setCurrentIndex(index)

    with pytest.raises(ValueError, match="spacecraft"):
        dialog.to_dataclass()


def test_report_series_are_picked_from_the_scenario_list(qtbot):
    """Real user feedback: series names had to be typed from memory, and
    one typo failed the run. They are now ticked in a list of the series
    this scenario produces."""
    names = ["sat-1.mass_kg", "sat-1.position_N", "sat-1.velocity_N"]
    dialog = _dialog(series_names=names)
    qtbot.addWidget(dialog)
    dialog.kind_combo.setCurrentIndex(dialog.kind_combo.findText("report"))
    assert dialog.report_series_list.count() == 3
    assert "every series" in dialog.report_summary_label.text()
    _tick(dialog, "sat-1.position_N", "sat-1.mass_kg")
    assert "2 series" in dialog.report_summary_label.text()

    command = dialog.to_dataclass()
    assert command.params == {"series": ["sat-1.mass_kg", "sat-1.position_N"]}

    dialog.report_filter_edit.setText("veloc")
    hidden = [dialog.report_series_list.item(i).isHidden() for i in range(3)]
    assert hidden == [True, True, False]
    dialog.report_clear_button.click()
    assert dialog.to_dataclass().params == {"series": []}


def test_report_keeps_and_flags_a_series_the_scenario_does_not_produce(qtbot):
    """A reported series the scenario no longer produces is kept, marked as not
    produced, and OK changes nothing."""
    from spacemissionstudio.schema.command import Command

    command = Command(kind="report", params={"series": ["sat-1.position_N", "old-sat.position_N"]})
    dialog = _dialog(command=command, series_names=["sat-1.position_N", "sat-1.velocity_N"])
    qtbot.addWidget(dialog)
    texts = [dialog.report_series_list.item(i).text() for i in range(dialog.report_series_list.count())]
    assert any("old-sat.position_N" in t and "not produced" in t for t in texts)
    assert dialog.to_dataclass().params == command.params  # open + OK changes nothing


def test_report_empty_series_means_snapshot_everything(qtbot):
    """A report with no series chosen gives an empty list, meaning every
    series."""
    dialog = _dialog()
    qtbot.addWidget(dialog)
    index = dialog.kind_combo.findText("report")
    dialog.kind_combo.setCurrentIndex(index)

    command = dialog.to_dataclass()
    assert command.params == {"series": []}


def test_if_condition_round_trips(qtbot):
    """An if gives its condition."""
    dialog = _dialog()
    qtbot.addWidget(dialog)
    index = dialog.kind_combo.findText("if")
    dialog.kind_combo.setCurrentIndex(index)
    dialog.condition_edit.setText("t_s > 3600")

    command = dialog.to_dataclass()
    assert command.kind == "if"
    assert command.params == {"condition": "t_s > 3600"}


def test_if_rejects_empty_condition(qtbot):
    """A while without a condition is refused when the dialog is read."""
    dialog = _dialog()
    qtbot.addWidget(dialog)
    index = dialog.kind_combo.findText("while")
    dialog.kind_combo.setCurrentIndex(index)

    with pytest.raises(ValueError, match="condition"):
        dialog.to_dataclass()


def test_script_block_round_trips(qtbot):
    """A script block gives its code."""
    dialog = _dialog()
    qtbot.addWidget(dialog)
    index = dialog.kind_combo.findText("script_block")
    dialog.kind_combo.setCurrentIndex(index)
    dialog.script_code_edit.setPlainText("summary.commands_executed += 1")

    command = dialog.to_dataclass()
    assert command.kind == "script_block"
    assert command.params == {"code": "summary.commands_executed += 1"}


def test_kind_combo_disabled_when_editing_existing_command(qtbot):
    """The kind list is disabled when editing an existing command."""
    from spacemissionstudio.schema.command import Command

    dialog = _dialog(command=Command(kind="propagate", params={"duration_days": 1.0}))
    qtbot.addWidget(dialog)
    assert not dialog.kind_combo.isEnabled()


def test_widget_add_and_remove_show_a_toast(qtbot):
    """Adding and removing a step each say so in a toast."""
    widget = _widget(qtbot)
    widget.set_spacecraft_names_provider(lambda: ["sat-1"])
    widget.add_step("propagate")
    toasts = getattr(widget.window(), "_spacemissionstudio_active_toasts", [])
    assert any("Propagate for 1 d" in t.text() for t in toasts)

    widget.tree.setCurrentItem(widget.tree.topLevelItem(0))
    widget.remove_button.click()
    toasts = getattr(widget.window(), "_spacemissionstudio_active_toasts", [])
    assert any("Removed" in t.text() for t in toasts)


def test_widget_add_edit_remove_top_level(qtbot):
    """Add a step, edit it in its form (applied once the edit settles, or
    at once when the sequence is read), remove it."""
    widget = _widget(qtbot)
    widget.set_spacecraft_names_provider(lambda: ["sat-1"])
    changed_count = []
    widget.changed.connect(lambda: changed_count.append(1))

    widget.add_step("propagate")
    assert widget.tree.topLevelItemCount() == 1 and changed_count == [1]
    widget.form.duration_days_spin.setValue(1.5)  # [day]
    qtbot.waitUntil(lambda: len(changed_count) == 2, timeout=2000)
    commands = widget.to_command_list()
    assert len(commands) == 1 and commands[0].kind == "propagate"
    assert commands[0].params["duration_days"] == 1.5  # [day]
    assert widget.tree.topLevelItem(0).text(0) == "Propagate for 1 d 12 h"

    widget.form.label_edit.setText("renamed")
    assert widget.to_command_list()[0].label == "renamed"  # flushed, no wait

    widget.tree.setCurrentItem(widget.tree.topLevelItem(0))
    widget.remove_button.click()
    assert widget.to_command_list() == []


def test_add_child_only_enabled_for_if_while(qtbot):
    """Add inside is offered only on an if/while step, and only they
    accept a dropped step."""
    from PySide6.QtCore import Qt

    widget = _widget(qtbot)
    widget.add_step("propagate")
    assert not widget.add_child_button.isEnabled()
    assert not widget.tree.topLevelItem(0).flags() & Qt.ItemFlag.ItemIsDropEnabled
    widget.add_step("while")
    assert widget.tree.currentItem() is widget.tree.topLevelItem(1)
    assert widget.add_child_button.isEnabled()
    assert widget.tree.topLevelItem(1).flags() & Qt.ItemFlag.ItemIsDropEnabled


def test_add_child_nests_command_and_round_trips(qtbot):
    """Add inside nests the new step in the selected while."""
    widget = _widget(qtbot)
    parent_item = widget.add_step("while")
    widget.form.condition_edit.setText("t_s < 10")
    widget.add_step("report", inside=True)

    assert parent_item.childCount() == 1
    commands = widget.to_command_list()
    assert len(commands) == 1
    assert commands[0].kind == "while" and commands[0].params == {"condition": "t_s < 10"}
    assert [child.kind for child in commands[0].children] == ["report"]


def test_move_up_down_reorders_siblings(qtbot):
    """Move up / Move down swap a step with its neighbour."""
    widget = _widget(qtbot)
    for label in ("first", "second"):
        widget.add_step("propagate")
        widget.form.label_edit.setText(label)
    assert [c.label for c in widget.to_command_list()] == ["first", "second"]

    widget.tree.setCurrentItem(widget.tree.topLevelItem(1))  # "second"
    widget.move_up_button.click()
    assert [c.label for c in widget.to_command_list()] == ["second", "first"]
    widget.move_down_button.click()
    assert [c.label for c in widget.to_command_list()] == ["first", "second"]


def test_from_command_list_to_command_list_round_trip(qtbot):
    """A sequence with a nested while shows as a tree and comes back with its
    labels, kinds and child."""
    from spacemissionstudio.gui.mission_sequence_editor import MissionSequenceEditorWidget
    from spacemissionstudio.schema.command import Command

    widget = MissionSequenceEditorWidget()
    qtbot.addWidget(widget)

    commands = [
        Command(kind="propagate", label="coast", params={"stop_condition": "duration", "duration_days": 1.0}),
        Command(kind="while", params={"condition": "t_s < 100"}, children=[
            Command(kind="report", params={"series": []}),
        ]),
    ]
    widget.from_command_list(commands)

    assert widget.tree.topLevelItemCount() == 2
    assert widget.tree.topLevelItem(1).childCount() == 1

    got = widget.to_command_list()
    assert len(got) == 2
    assert got[0].label == "coast"
    assert got[1].kind == "while"
    assert len(got[1].children) == 1
    assert got[1].children[0].kind == "report"


def test_editing_child_does_not_stale_parent_children_field(qtbot):
    """Regression guard for this module's own documented invariant: a
    parent's stored Command.children is always cleared (see _new_item),
    so to_command_list() must reflect an edited child via tree structure,
    never a stale copy captured when the parent was built.
    """
    from spacemissionstudio.schema.command import Command

    widget = _widget(qtbot)
    widget.from_command_list([
        Command(kind="if", params={"condition": "t_s > 0"}, children=[
            Command(kind="report", label="before", params={"series": []}),
        ]),
    ])
    widget.tree.setCurrentItem(widget.tree.topLevelItem(0).child(0))
    widget.form.label_edit.setText("after")
    assert widget.to_command_list()[0].children[0].label == "after"


def test_command_editor_dialog_resizes_to_its_own_sizehint_on_construction(qtbot):
    """See test_constellation_dialog.py's identical test for why."""
    dialog = _dialog(spacecraft_names=["sat-1"])
    qtbot.addWidget(dialog)

    assert dialog.size() == dialog.sizeHint()


def test_a_power_mode_step_picks_a_system_mode_and_round_trips(qtbot):
    """The controller "power" offers the spacecraft's system modes in place
    of a number; an old step's own mode stays offered; without a mode the
    step is refused with the page to go to."""
    from spacemissionstudio.gui.mission_sequence_editor import _CommandEditorDialog, step_sentence

    modes = {"sat-1": ["nominal", "imaging"]}
    dialog = _CommandEditorDialog(spacecraft_names=["sat-1", "sat-2"], power_modes_of=modes)
    qtbot.addWidget(dialog)
    dialog.kind_combo.setCurrentText("assignment")
    dialog.assignment_controller_combo.setCurrentText("power")
    assert dialog.assignment_parameter_combo.currentText() == "mode"
    assert dialog._assignment_form.isRowVisible(dialog.assignment_mode_combo)
    assert not dialog._assignment_form.isRowVisible(dialog.assignment_value_spin)
    dialog.assignment_mode_combo.setCurrentText("imaging")
    command = dialog.to_dataclass()
    assert command.params == {"target": "sat-1.power.mode", "value": "imaging"}
    assert step_sentence(command) == "Put sat-1 in system mode imaging"
    dialog.assignment_spacecraft_combo.setCurrentText("sat-2")
    with pytest.raises(ValueError, match="Power › Power modes"):
        dialog.to_dataclass()
    dialog.assignment_controller_combo.setCurrentText("station_keeping")
    assert dialog._assignment_form.isRowVisible(dialog.assignment_value_spin)

    again = _CommandEditorDialog(command=command, spacecraft_names=["sat-1"], power_modes_of={"sat-1": ["nominal"]})
    qtbot.addWidget(again)
    assert again.to_dataclass().params == command.params


def test_the_form_beside_the_list_has_room_for_three_numbers(qtbot, app_look):
    """On a wide page the form got only the width of "No step selected":
    a burn's Delta-V fields covered their own digits. It has half of the
    width now, until the user moves the line between the two."""
    from spacemissionstudio.schema.scenario import Command

    widget = _widget(qtbot)
    widget.from_command_list([Command(kind="maneuver", params={"spacecraft": "sat-1", "delta_v_m_s": [50.0, 0.0, 0.0],
                                                               "frame": "vnb"})])
    widget.resize(1300, 700)
    widget.show()
    qtbot.waitExposed(widget)
    widget.tree.setCurrentItem(widget.tree.topLevelItem(0))
    qtbot.waitUntil(lambda: widget.form.delta_v_x_spin.width() >= 110, timeout=5000)
    assert widget.form_stack.width() == pytest.approx(widget.width() / 2, abs=20)

    widget.splitter.setSizes([900, 400])
    widget.splitter.splitterMoved.emit(900, 1)  # as a drag of the line does
    widget.resize(1320, 700)
    assert widget.form_stack.width() < 500
