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
"""Tests for gui.sensor_actuator_editor.SensorActuatorListWidget."""

import dataclasses
import html
import json

import math
from pathlib import Path

import pytest
from controls import press_ok  # OK through its button (audit CQ-10)

pytestmark = pytest.mark.requires_gui


def test_from_list_to_list_round_trip(qtbot):
    """The device list shows the devices it is given and gives them back with
    their parameters."""
    from spacemissionstudio.gui.sensor_actuator_editor import SensorActuatorListWidget
    from spacemissionstudio.schema.scenario import SUPPORTED_SENSOR_KINDS, SensorConfig

    widget = SensorActuatorListWidget(SensorConfig, SUPPORTED_SENSOR_KINDS)
    qtbot.addWidget(widget)
    sensors = [
        SensorConfig(kind="star_tracker", name="st-1", params={"noise_arcsec": 5.0}),
        SensorConfig(kind="imu", name="imu-1", params={}),
    ]
    widget.from_list(sensors)
    assert widget.list_widget.count() == 2
    assert [s.name for s in widget.to_list()] == ["st-1", "imu-1"]
    assert widget.to_list()[0].params == {"noise_arcsec": 5.0}


def test_add_via_dialog(qtbot, monkeypatch):
    """Add opens the editor (its form under the list, M4b); the wheel set
    there is listed with its spin axis: the Add, then the form's edit."""
    from PySide6.QtCore import Qt

    from spacemissionstudio.gui.sensor_actuator_editor import SensorActuatorListWidget
    from spacemissionstudio.schema.scenario import SUPPORTED_ACTUATOR_KINDS, ActuatorConfig

    widget = SensorActuatorListWidget(ActuatorConfig, SUPPORTED_ACTUATOR_KINDS)
    qtbot.addWidget(widget)
    changed_count = []
    widget.changed.connect(lambda: changed_count.append(1))

    qtbot.mouseClick(widget.add_button, Qt.MouseButton.LeftButton)
    form = widget.inline.form
    form.name_edit.setText("rw-1")
    form.kind_combo.setCurrentIndex(form.kind_combo.findData("reaction_wheel"))
    x, y, z = form._vector_boxes["gsHat_B"]  # spin-box row, not the JSON params box -- see module docstring
    x.setValue(1.0)
    y.setValue(0.0)
    z.setValue(0.0)
    widget.inline.flush()

    assert widget.list_widget.count() == 1
    added = widget.to_list()[0]
    assert added.name == "rw-1"
    assert added.kind == "reaction_wheel"
    assert added.params["gsHat_B"] == [1.0, 0.0, 0.0]
    assert changed_count == [1, 1]


def test_edit_and_remove(qtbot, monkeypatch):
    """Edit applies the editor's changes to the selected device; Remove deletes
    it."""
    from spacemissionstudio.gui.sensor_actuator_editor import SensorActuatorListWidget
    from spacemissionstudio.schema.scenario import SUPPORTED_SENSOR_KINDS, SensorConfig

    widget = SensorActuatorListWidget(SensorConfig, SUPPORTED_SENSOR_KINDS)
    qtbot.addWidget(widget)
    widget.from_list([SensorConfig(kind="imu", name="orig", params={})])
    widget.list_widget.setCurrentRow(0)

    widget.inline.form.name_edit.setText("renamed")  # the selected device's form, under the list (M4b)
    widget.inline.flush()
    assert widget.to_list()[0].name == "renamed"

    widget.list_widget.setCurrentRow(0)
    widget.remove_button.click()
    assert widget.to_list() == []


def test_rejects_duplicate_name_on_add(qtbot, monkeypatch, reported):
    """A device given a name already listed is not saved: the form says so
    above its fields (M4b: no dialog, so no toast after it), no box."""
    from spacemissionstudio.gui.sensor_actuator_editor import SensorActuatorListWidget
    from spacemissionstudio.schema.scenario import SUPPORTED_SENSOR_KINDS, SensorConfig

    widget = SensorActuatorListWidget(SensorConfig, SUPPORTED_SENSOR_KINDS)
    qtbot.addWidget(widget)
    widget.from_list([SensorConfig(kind="imu", name="dup", params={})])

    widget.add_button.click()
    widget.inline.form.name_edit.setText("dup")
    widget.inline.flush()
    assert [item.name for item in widget.to_list()] == ["dup", "star_tracker-1"]  # the new one keeps its name
    assert widget.inline.banner.label.text() == "Not applied: a device named 'dup' already exists"
    assert [kind for _message, kind in reported if kind != "success"] == []  # no warning, no box (the Add's own toast aside)


@pytest.mark.requires_gui
def test_a_parameter_without_a_row_stays_through_the_form_and_the_json_page(qtbot):
    """What a file sets and no row shows (a wheel's harmonics) stays when
    another field is edited. The form names it and has no JSON box; the
    JSON page changes it (the owner, 2026-12-29; decision NJ-1)."""
    from PySide6.QtWidgets import QPlainTextEdit

    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget
    from spacemissionstudio.schema.scenario import load_scenario

    scenario = load_scenario(Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
                             / "12_reaction_wheel_momentum_dumping.json")
    wheels = [each for each in scenario.spacecraft[0].actuators if each.kind == "reaction_wheel"]
    wheels[0].params["U_harmonics"] = [[2.0, 1.0e-6, 3]]
    editor = ScenarioEditorWidget()
    qtbot.addWidget(editor)
    editor.from_scenario(scenario)

    def shown_form():
        editor.show_spacecraft(0)
        form = editor._spacecraft_nodes[0].form
        form.build_sections()
        form.actuator_list.list_widget.setCurrentRow(scenario.spacecraft[0].actuators.index(wheels[0]))
        return form.actuator_list

    def wheel():
        return next(each for each in editor.to_scenario().spacecraft[0].actuators if each.kind == "reaction_wheel")

    devices = shown_form()
    label = getattr(devices.inline.form, "elsewhere_label", None) or devices.inline.form.param_form.elsewhere_label
    assert "U_harmonics" in label.text() and not label.isHidden()
    assert devices.findChildren(QPlainTextEdit) == []
    devices.inline.form.name_edit.setText("renamed")
    devices.inline.flush()
    assert (wheel().name, wheel().params) == ("renamed", wheels[0].params)
    assert repr(wheel().params["U_harmonics"]) == "[[2.0, 1e-06, 3]]"  # as the file has it: 2.0 is not 2

    editor.set_json_mode(True)
    data = json.loads(editor.json_page.edit.toPlainText())
    next(each for each in data["spacecraft"][0]["actuators"] if each["name"] == "renamed")["params"]["U_harmonics"][0][0] = 3.0
    editor.json_page.edit.setPlainText(json.dumps(data, indent=2))
    editor.json_page.flush()
    editor.set_json_mode(False)
    assert wheel().params["U_harmonics"] == [[3.0, 1.0e-6, 3]]
    shown_form()
    assert wheel().params["U_harmonics"] == [[3.0, 1.0e-6, 3]]


@pytest.mark.parametrize("kind,key,value", [("reaction_wheel", "rWB_B", [0.1, 0.0, -0.2]),
                                            ("thruster", "useMinPulseTime", True)])
def test_what_only_the_json_box_could_set_has_a_row(qtbot, kind, key, value):
    """A wheel's location and the switch without which Basilisk leaves a
    thruster's minimum on-time out have a row (decision NJ-3)."""
    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.schema.scenario import SUPPORTED_ACTUATOR_KINDS, ActuatorConfig

    dialog = _ItemEditorDialog(ActuatorConfig, SUPPORTED_ACTUATOR_KINDS)
    qtbot.addWidget(dialog)
    dialog.kind_combo.setCurrentIndex(dialog.kind_combo.findData(kind))
    dialog.name_edit.setText("a-1")
    assert key not in dialog.to_dataclass().params
    dialog.param_form.set_value(key, value)
    assert dialog.to_dataclass().params[key] == value


def test_a_kind_this_version_does_not_know_keeps_its_parameters(qtbot):
    """No row, no legend and no Reset to template, which would only drop
    what the file has (decision NJ-2)."""
    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.schema.scenario import SensorConfig

    dialog = _ItemEditorDialog(SensorConfig, ("star_tracker", "lidar"),
                               item=SensorConfig(kind="lidar", name="l-1", params={"range_m": 5.0}))
    qtbot.addWidget(dialog)
    assert dialog.reset_template_button.isHidden() and dialog.params_legend.isHidden()
    assert "range_m" in dialog.param_form.elsewhere_label.text()
    assert dialog.to_dataclass().params == {"range_m": 5.0}


def test_item_editor_dialog_rejects_empty_name(qtbot):
    """An empty device name is refused when the dialog is read."""
    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.schema.scenario import SUPPORTED_SENSOR_KINDS, SensorConfig

    dialog = _ItemEditorDialog(SensorConfig, SUPPORTED_SENSOR_KINDS)
    qtbot.addWidget(dialog)
    dialog.name_edit.setText("")
    with pytest.raises(ValueError, match="name must not be empty"):
        dialog.to_dataclass()


def test_item_editor_dialog_name_field_shows_inline_error_on_duplicate(qtbot):
    """A name another device has marks the field as an error; a free name
    clears it."""
    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.schema.scenario import SUPPORTED_SENSOR_KINDS, SensorConfig

    dialog = _ItemEditorDialog(SensorConfig, SUPPORTED_SENSOR_KINDS, other_names=["st-1"])
    qtbot.addWidget(dialog)

    dialog.name_edit.setText("st-1")
    assert dialog.name_edit.property("state") == "error"

    dialog.name_edit.setText("st-2")
    assert dialog.name_edit.property("state") != "error"


def test_item_editor_dialog_accept_blocks_and_keeps_dialog_open_on_duplicate_name(qtbot):
    """Regression guard for the same data-loss UX bug fixed in
    SpacecraftEditorDialog -- see that dialog's own test of the same
    name for the full explanation.
    """
    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.schema.scenario import SUPPORTED_SENSOR_KINDS, SensorConfig

    dialog = _ItemEditorDialog(SensorConfig, SUPPORTED_SENSOR_KINDS, other_names=["st-1"])
    qtbot.addWidget(dialog)
    dialog.name_edit.setText("st-1")

    press_ok(dialog)

    assert dialog.result() == 0
    assert dialog.name_edit.property("state") == "error"


def test_add_via_dialog_shows_a_toast_and_selects_the_row(qtbot, monkeypatch):
    """An added device is selected and shown in a toast."""
    from spacemissionstudio.gui.sensor_actuator_editor import SensorActuatorListWidget
    from spacemissionstudio.schema.scenario import SUPPORTED_SENSOR_KINDS, SensorConfig

    widget = SensorActuatorListWidget(SensorConfig, SUPPORTED_SENSOR_KINDS)
    qtbot.addWidget(widget)
    widget.add_button.click()  # named before it is added (M4b): "star_tracker-1"

    assert widget.list_widget.currentRow() == 0
    toasts = getattr(widget.window(), "_spacemissionstudio_active_toasts", [])
    assert any("star_tracker-1" in t.text() for t in toasts)


def test_new_item_dialog_prefills_params_with_kind_template(qtbot):
    """Regression test: a brand-new sensor/actuator used to start with an
    empty ``{}`` params box no matter the kind, forcing a beginner to
    already know (from reading engine/fsw.py's source) which keys that
    kind needs. It now opens with one form row per parameter of the
    selected kind ("star_tracker" by default), the required ones filled
    with a working example and the optional ones left at their defaults.
    """
    from spacemissionstudio.gui.sensor_actuator_editor import _KIND_PARAM_SPECS, _ItemEditorDialog
    from spacemissionstudio.schema.scenario import SUPPORTED_SENSOR_KINDS, SensorConfig

    for kind in ("star_tracker", "coarse_sun_sensor"):
        dialog = _ItemEditorDialog(SensorConfig, SUPPORTED_SENSOR_KINDS)
        qtbot.addWidget(dialog)
        dialog.kind_combo.setCurrentIndex(dialog.kind_combo.findData(kind))
        dialog.name_edit.setText("s-1")
        specs = _KIND_PARAM_SPECS[kind]
        assert set(dialog.param_form.fields) == {spec.key for spec in specs}
        config = dialog.to_dataclass()
        assert config.params == {spec.key: spec.example for spec in specs if spec.required}


def test_switching_kind_does_not_clobber_params_until_reset_clicked(qtbot):
    """Switching Kind must not silently overwrite whatever the user has
    already typed into params (or set in the vector spin boxes), nor drop
    what the file has and no row shows -- only
    the explicit 'Reset to template' button does that (see this dialog's
    module docstring).
    """
    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.schema.scenario import SUPPORTED_SENSOR_KINDS, SensorConfig

    dialog = _ItemEditorDialog(SensorConfig, SUPPORTED_SENSOR_KINDS,
                               item=SensorConfig(kind="star_tracker", name="st-1", params={"hand_typed": True}))
    qtbot.addWidget(dialog)
    dialog.param_form.set_value("noise_arcsec", 7.5)

    dialog.kind_combo.setCurrentIndex(dialog.kind_combo.findData("coarse_sun_sensor"))
    dialog.kind_combo.setCurrentIndex(dialog.kind_combo.findData("star_tracker"))
    assert dialog.param_form.params() == {"noise_arcsec": 7.5, "hand_typed": True}

    dialog.reset_template_button.click()
    assert dialog.param_form.params() == {}
    assert not dialog.param_form.include_box("noise_arcsec").isChecked()


def test_switching_kind_away_and_back_preserves_vector_edit(qtbot):
    """Regression test: _rebuild_vector_rows() used to only re-use the
    ORIGINAL item's saved vector value when Kind was switched back to the
    exact kind this dialog opened on, and used the kind's static template
    example for every other kind -- even one the user had already typed
    a value into earlier in this same dialog session. So editing
    reaction_wheel's gsHat_B, switching to star_tracker and back to
    reaction_wheel silently reverted gsHat_B to whatever the item
    originally had, discarding the edit with no warning. Only 'Reset to
    template' is supposed to be able to throw away a typed value (see
    this module's docstring and
    test_switching_kind_does_not_clobber_params_until_reset_clicked above,
    which covers the non-vector JSON params box's side of this same rule).
    """
    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.schema.scenario import SUPPORTED_ACTUATOR_KINDS, ActuatorConfig

    item = ActuatorConfig(kind="reaction_wheel", name="rw-1", params={"gsHat_B": [0.0, 0.0, 1.0]})
    dialog = _ItemEditorDialog(ActuatorConfig, SUPPORTED_ACTUATOR_KINDS, item=item)
    qtbot.addWidget(dialog)

    x, y, z = dialog._vector_boxes["gsHat_B"]
    x.setValue(1.0)
    y.setValue(0.0)
    z.setValue(0.0)

    other_index = dialog.kind_combo.findData("star_tracker")
    dialog.kind_combo.setCurrentIndex(other_index)
    original_index = dialog.kind_combo.findData("reaction_wheel")
    dialog.kind_combo.setCurrentIndex(original_index)

    x, y, z = dialog._vector_boxes["gsHat_B"]
    assert [x.value(), y.value(), z.value()] == [1.0, 0.0, 0.0]

    # The item passed in must never be mutated by this dialog -- not even
    # by the cache write-back that fixes the above -- since the dialog
    # may yet be cancelled.
    assert item.params["gsHat_B"] == [0.0, 0.0, 1.0]


def test_missing_required_vector_key_is_caught_defensively():
    """The dialog's own spin-box rows make it structurally impossible to
    submit a required vector key (e.g. coarse_sun_sensor's nHat_B) with no
    value -- there's always a row, defaulting to the kind's template
    example. _missing_required_keys() is exercised directly here as
    defense in depth (e.g. against a future non-vector required key, or
    programmatic construction that bypasses the dialog).
    """
    from spacemissionstudio.gui.sensor_actuator_editor import _missing_required_keys

    assert _missing_required_keys("coarse_sun_sensor", {}) == ["nHat_B"]
    assert _missing_required_keys("coarse_sun_sensor", {"nHat_B": [1.0, 0.0, 0.0]}) == []
    assert _missing_required_keys("reaction_wheel", {}) == ["gsHat_B"]


def test_reset_to_template_button_overwrites_params(qtbot):
    """Reset to template replaces a wheel's parameters with the template's."""
    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.schema.scenario import SUPPORTED_ACTUATOR_KINDS, ActuatorConfig

    dialog = _ItemEditorDialog(ActuatorConfig, SUPPORTED_ACTUATOR_KINDS,
                                item=ActuatorConfig(kind="reaction_wheel", name="rw-1", params={"stale": True}))
    qtbot.addWidget(dialog)
    assert dialog.param_form.extra_params() == {"stale": True}

    dialog.reset_template_button.click()
    config = dialog.to_dataclass()
    assert "gsHat_B" in config.params
    assert "stale" not in config.params


def test_magnetic_torque_rod_shows_a_conditional_requirement_note(qtbot):
    """Regression guard: "magnetic_torque_rod" used to be in
    _UNIMPLEMENTED_ACTUATOR_KINDS (engine.service rejected it outright).
    It's wired up now, but ONLY for magnetic momentum management -- this
    checks the hint explains that extra requirement rather than either
    claiming it's unsimulated (false now) or saying nothing about the
    requirement at all (which would silently surprise a user at Run
    Simulation time).
    """
    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.schema.scenario import SUPPORTED_ACTUATOR_KINDS, ActuatorConfig

    dialog = _ItemEditorDialog(ActuatorConfig, SUPPORTED_ACTUATOR_KINDS)
    qtbot.addWidget(dialog)
    index = dialog.kind_combo.findData("magnetic_torque_rod")
    dialog.kind_combo.setCurrentIndex(index)
    assert "not simulated yet" not in dialog.hint_label.text()
    assert "Magnetic momentum management" in dialog.hint_label.text()


def test_thruster_kind_is_implemented_and_round_trips(qtbot):
    """Regression guard: "thruster" used to be in _UNIMPLEMENTED_ACTUATOR_KINDS
    (engine.service rejected it at run time). Now that engine.fsw/
    engine.service build a real thrusterDynamicEffector control path for
    it, this kind must no longer show the "not simulated yet" warning, and
    its vector params (r_B, tHat_B) must round-trip through to_dataclass().
    """
    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.schema.scenario import SUPPORTED_ACTUATOR_KINDS, ActuatorConfig

    dialog = _ItemEditorDialog(ActuatorConfig, SUPPORTED_ACTUATOR_KINDS)
    qtbot.addWidget(dialog)
    index = dialog.kind_combo.findData("thruster")
    dialog.kind_combo.setCurrentIndex(index)
    assert "not simulated yet" not in dialog.hint_label.text()

    dialog.name_edit.setText("thr-1")
    dialog.reset_template_button.click()
    config = dialog.to_dataclass()
    assert config.params["r_B"] == [1.0, 0.0, 0.0]
    assert config.params["tHat_B"] == [1.0, 0.0, 0.0]
    assert config.params["MaxThrust"] == 1.0


def test_thruster_position_vector_row_has_no_normalize_button(qtbot):
    """Regression guard for a real bug caught while adding "thruster":
    every 3-element vector param used to get a "Normalize" button
    unconditionally, which is correct for a direction (tHat_B) but would
    silently corrupt a thruster's actual body-frame location (r_B, in
    meters) if clicked. Also protects magnetometer's noise_std_tesla,
    which had the same latent bug.
    """
    from PySide6.QtWidgets import QPushButton

    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.schema.scenario import SUPPORTED_ACTUATOR_KINDS, ActuatorConfig

    dialog = _ItemEditorDialog(ActuatorConfig, SUPPORTED_ACTUATOR_KINDS)
    qtbot.addWidget(dialog)
    index = dialog.kind_combo.findData("thruster")
    dialog.kind_combo.setCurrentIndex(index)

    r_b_row_widget = dialog.param_form.widget("r_B")
    t_hat_row_widget = dialog.param_form.widget("tHat_B")
    assert not r_b_row_widget.findChildren(QPushButton), "r_B (a position, not a direction) must have no Normalize button"
    assert len(t_hat_row_widget.findChildren(QPushButton)) == 1, "tHat_B (a direction) must keep its Normalize button"


def test_item_editor_dialog_opens_at_least_at_its_size_hint(app_look, qtbot):
    """See test_constellation_dialog.py's sizeHint test for why. This
    dialog opens a little larger than its hint, so the parameter form and
    the device card are readable without scrolling."""
    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.schema.scenario import SUPPORTED_SENSOR_KINDS, SensorConfig

    dialog = _ItemEditorDialog(SensorConfig, SUPPORTED_SENSOR_KINDS)
    qtbot.addWidget(dialog)

    assert dialog.width() >= dialog.sizeHint().width()
    assert dialog.height() >= dialog.sizeHint().height()


def test_device_card_is_structured_rich_text(qtbot):
    """Real user feedback: the device information was raw text that looked
    "unclear, confusing, all over the place and not professional". It is
    now a card: name, summary and a labelled facts table."""
    from spacemissionstudio.engine.device_catalog import catalog_entries_for_kind
    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.schema.scenario import SUPPORTED_SENSOR_KINDS, SensorConfig

    dialog = _ItemEditorDialog(SensorConfig, SUPPORTED_SENSOR_KINDS)
    qtbot.addWidget(dialog)
    dialog.kind_combo.setCurrentIndex(dialog.kind_combo.findData("imu"))
    dialog.catalog_combo.setCurrentIndex(1)
    entry = catalog_entries_for_kind("imu")[0]
    card = dialog.catalog_info_label.text()
    assert "<table" in card
    for label in ("Heritage", "Procurement", "Export control", "Source"):
        assert label in card
    assert entry.product_name in card


def test_parameter_rows_show_units_and_optional_checkboxes(qtbot):
    """Each parameter is its own labelled row: the unit is in the field,
    and an optional parameter's checkbox leaves the key out (Basilisk's
    default) until it is ticked."""
    from PySide6.QtWidgets import QAbstractSpinBox

    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.schema.scenario import SUPPORTED_SENSOR_KINDS, SensorConfig

    dialog = _ItemEditorDialog(SensorConfig, SUPPORTED_SENSOR_KINDS)
    qtbot.addWidget(dialog)
    dialog.kind_combo.setCurrentIndex(dialog.kind_combo.findData("imu"))
    box = dialog.param_form.widget("gyro_noise_rad_s")
    assert isinstance(box, QAbstractSpinBox) and "°/s" in box.suffix()  # a rate in deg/s (audit 2026-12 HF-14)
    include = dialog.param_form.include_box("gyro_noise_rad_s")
    assert not include.isChecked() and not box.isEnabled()
    include.setChecked(True)
    box.setValue(0.01)  # [deg/s]
    dialog.name_edit.setText("imu-1")
    assert dialog.to_dataclass().params["gyro_noise_rad_s"] == pytest.approx(math.radians(0.01))  # the file: rad/s


# -- Device catalog picker: direct user feedback -- "the user should be
# able to either create their own sensor/actuator or select from a range
# of commonly used devices from the space industry" --------------------

def test_catalog_row_is_visible_for_a_kind_with_entries(qtbot):
    """For star trackers the device catalog row shows, listing every entry
    after the custom placeholder."""
    from spacemissionstudio.engine.device_catalog import catalog_entries_for_kind
    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.schema.scenario import SUPPORTED_SENSOR_KINDS, SensorConfig

    dialog = _ItemEditorDialog(SensorConfig, SUPPORTED_SENSOR_KINDS)
    qtbot.addWidget(dialog)
    index = dialog.kind_combo.findData("star_tracker")
    dialog.kind_combo.setCurrentIndex(index)

    assert not dialog._catalog_container.isHidden()
    entries = catalog_entries_for_kind("star_tracker")
    assert len(entries) >= 1
    # First entry is the "custom (no preset)" placeholder.
    assert dialog.catalog_combo.count() == len(entries) + 1
    assert dialog.catalog_combo.itemText(1) == entries[0].display_name


def test_catalog_row_is_hidden_for_a_kind_with_no_entries(qtbot):
    """Every SUPPORTED_SENSOR_KINDS/SUPPORTED_ACTUATOR_KINDS value
    currently has a catalog entry, but the picker must degrade silently
    (no crash, section hidden) for a kind that doesn't -- confirmed
    directly rather than assumed, since a future kind could be added to
    the schema without a matching catalog entry yet.
    """
    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.schema.scenario import SensorConfig

    dialog = _ItemEditorDialog(SensorConfig, ["star_tracker", "no_such_kind"])
    qtbot.addWidget(dialog)
    index = dialog.kind_combo.findData("no_such_kind")
    dialog.kind_combo.setCurrentIndex(index)

    assert dialog._catalog_container.isHidden()
    assert dialog.catalog_combo.count() == 1  # only the placeholder
    assert not dialog.apply_catalog_button.isEnabled()


def test_selecting_a_catalog_entry_previews_its_info_without_changing_fields(qtbot):
    """Choosing a catalog entry shows its source and enables Apply, without
    changing the parameters."""
    from spacemissionstudio.engine.device_catalog import catalog_entries_for_kind
    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.schema.scenario import SUPPORTED_SENSOR_KINDS, SensorConfig

    dialog = _ItemEditorDialog(SensorConfig, SUPPORTED_SENSOR_KINDS)
    qtbot.addWidget(dialog)
    index = dialog.kind_combo.findData("star_tracker")
    dialog.kind_combo.setCurrentIndex(index)
    original_params = dialog.param_form.params()

    entry = catalog_entries_for_kind("star_tracker")[0]
    dialog.catalog_combo.setCurrentIndex(1)  # the first real entry, index 0 is the placeholder

    assert entry.source_url in dialog.catalog_info_label.text()
    assert dialog.apply_catalog_button.isEnabled()
    # Merely selecting/previewing must not touch the actual params yet --
    # only the explicit "Apply device preset" click does (same
    # never-clobber-until-an-explicit-action rule "Reset to template"
    # already follows elsewhere in this dialog).
    assert dialog.param_form.params() == original_params


def test_applying_a_catalog_entry_fills_real_device_params(qtbot):
    """Applying a catalog entry fills in its parameters."""
    from spacemissionstudio.engine.device_catalog import catalog_entries_for_kind
    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.schema.scenario import SUPPORTED_SENSOR_KINDS, SensorConfig

    dialog = _ItemEditorDialog(SensorConfig, SUPPORTED_SENSOR_KINDS)
    qtbot.addWidget(dialog)
    index = dialog.kind_combo.findData("coarse_sun_sensor")
    dialog.kind_combo.setCurrentIndex(index)
    entry = catalog_entries_for_kind("coarse_sun_sensor")[0]
    dialog.catalog_combo.setCurrentIndex(1)

    dialog.apply_catalog_button.click()

    dialog.name_edit.setText("css-1")
    config = dialog.to_dataclass()
    for key, value in entry.params.items():
        assert config.params[key] == value


def test_applying_a_catalog_entry_leaves_the_result_freely_editable(qtbot):
    """The core of the user's request: selecting a catalog device is a
    PRESET, never a lock-in -- every field it fills stays the same
    ordinary, freely-editable spin box/JSON text the custom editor
    already exposes.
    """
    from spacemissionstudio.engine.device_catalog import catalog_entries_for_kind
    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.schema.scenario import SUPPORTED_ACTUATOR_KINDS, ActuatorConfig

    dialog = _ItemEditorDialog(ActuatorConfig, SUPPORTED_ACTUATOR_KINDS)
    qtbot.addWidget(dialog)
    index = dialog.kind_combo.findData("reaction_wheel")
    dialog.kind_combo.setCurrentIndex(index)
    entry = catalog_entries_for_kind("reaction_wheel")[0]
    dialog.catalog_combo.setCurrentIndex(1)
    dialog.apply_catalog_button.click()

    x, y, z = dialog._vector_boxes["gsHat_B"]
    assert [x.value(), y.value(), z.value()] == entry.params["gsHat_B"]
    x.setValue(0.0)
    y.setValue(1.0)
    z.setValue(0.0)
    dialog.name_edit.setText("rw-1")

    config = dialog.to_dataclass()
    assert config.params["gsHat_B"] == [0.0, 1.0, 0.0]  # the hand-edit stuck, not the preset's own value
    assert config.params["Omega_max"] == entry.params["Omega_max"]  # untouched fields keep the preset


def test_catalog_combo_resets_to_custom_placeholder_when_kind_changes(qtbot):
    """Changing the device kind sets the catalog back to its placeholder and
    clears the preview."""
    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.schema.scenario import SUPPORTED_SENSOR_KINDS, SensorConfig

    dialog = _ItemEditorDialog(SensorConfig, SUPPORTED_SENSOR_KINDS)
    qtbot.addWidget(dialog)
    index = dialog.kind_combo.findData("star_tracker")
    dialog.kind_combo.setCurrentIndex(index)
    dialog.catalog_combo.setCurrentIndex(1)
    assert dialog.catalog_combo.currentIndex() == 1

    index = dialog.kind_combo.findData("imu")
    dialog.kind_combo.setCurrentIndex(index)

    assert dialog.catalog_combo.currentIndex() == 0
    assert not dialog.catalog_info_label.text()


@pytest.mark.parametrize("entry_index", range(len(__import__(
    "spacemissionstudio.engine.device_catalog", fromlist=["CATALOG"]).CATALOG)))
def test_every_catalog_entry_applies_and_validates(qtbot, entry_index):
    """Every catalog device -- including the ones added from the user's
    supplier database -- applies through the real editor dialog and
    yields a configuration that validates, with its heritage and
    procurement status shown in the preview."""
    from spacemissionstudio.engine.device_catalog import CATALOG, catalog_entries_for_kind
    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.schema.scenario import (
        SUPPORTED_ACTUATOR_KINDS, SUPPORTED_SENSOR_KINDS, ActuatorConfig, MagneticMomentumManagementConfig,
        OrbitIC, SensorConfig, SpacecraftConfig,
    )

    entry = CATALOG[entry_index]
    is_sensor = entry.kind in SUPPORTED_SENSOR_KINDS
    dialog = _ItemEditorDialog(SensorConfig if is_sensor else ActuatorConfig,
                               SUPPORTED_SENSOR_KINDS if is_sensor else SUPPORTED_ACTUATOR_KINDS)
    qtbot.addWidget(dialog)
    dialog.kind_combo.setCurrentIndex(dialog.kind_combo.findData(entry.kind))
    dialog.catalog_combo.setCurrentIndex(catalog_entries_for_kind(entry.kind).index(entry) + 1)
    info = dialog.catalog_info_label.text()
    assert html.escape(entry.heritage) in info and html.escape(entry.procurement_status) in info

    dialog.apply_catalog_button.click()
    dialog.name_edit.setText("device-1")
    config = dialog.to_dataclass()
    for key, value in entry.params.items():
        assert config.params[key] == value, key
    orbit = OrbitIC(type="classical_elements", semi_major_axis_km=6928.0, eccentricity=0.001,
                    inclination_deg=97.6, raan_deg=0.0, arg_periapsis_deg=0.0, true_anomaly_deg=0.0)
    devices = {"sensors": [config]} if is_sensor else {"actuators": [config]}
    if entry.kind == "magnetic_torque_rod":
        # Torque rods are only simulated for momentum management, which also
        # needs a reaction wheel.
        wheel = ActuatorConfig(name="rw-1", kind="reaction_wheel",
                               params={"gsHat_B": [0.0, 0.0, 1.0], "rw_type": "Honeywell_HR16",
                                       "maxMomentum": 100.0})
        devices = {"actuators": [config, wheel],
                   "magnetic_momentum_management": MagneticMomentumManagementConfig(wheel_speed_biases_rad_s=[0.0])}
    if entry.kind == "control_moment_gyro":  # CMGs come at least in pairs (decision ATM-6)
        devices = {"actuators": [config, dataclasses.replace(config, name="device-2")], "fsw_mode": "inertial3D"}
    SpacecraftConfig(name="sat-1", orbit=orbit, **devices).validate()


@pytest.mark.parametrize("kind, key, names", [
    ("reaction_wheel", "rw_type", "RW_TYPES"),
    ("thruster", "thruster_type", "THRUSTER_TYPES"),
])
def test_the_model_field_offers_only_basilisks_own_models(qtbot, kind, key, names):
    """Audit H2: a typed model name Basilisk does not know made its factory
    exit(); the field is now a fixed list of the factory's own models."""
    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.schema import scenario
    from spacemissionstudio.schema.scenario import SUPPORTED_ACTUATOR_KINDS, ActuatorConfig

    dialog = _ItemEditorDialog(ActuatorConfig, SUPPORTED_ACTUATOR_KINDS)
    qtbot.addWidget(dialog)
    dialog.kind_combo.setCurrentIndex(dialog.kind_combo.findData(kind))
    _spec, _include, field = dialog.param_form.fields[key]
    assert not field.isEditable()
    assert [field.itemText(i) for i in range(field.count())] == list(getattr(scenario, names))


def test_normalize_goes_under_the_boxes_when_the_line_has_no_room(qtbot, monkeypatch):
    """Audit 2026-12 VC-01 (Windows CI): Normalize beside a direction's x,
    y and z boxes held the Attitude control page and this form wider than
    the room the Inspector leaves at 1280 x 720. The row's least width is
    now that of its boxes and unit; short of room Normalize goes under
    them, and back beside them with room."""
    from PySide6.QtWidgets import QApplication, QPushButton

    from spacemissionstudio.gui.sensor_actuator_editor import _ItemEditorDialog
    from spacemissionstudio.gui.theme import dialogs as theme_dialogs
    from spacemissionstudio.schema.scenario import SUPPORTED_ACTUATOR_KINDS, ActuatorConfig

    # A themed application (an earlier test's apply_theme) keeps a dialog on the screen
    # (theme.dialogs.keep_on_screen): on the 800 px offscreen screen that would cap the
    # sizes tried below, which this test does not check.
    monkeypatch.setattr(theme_dialogs, "room", lambda _widget: None)
    dialog = _ItemEditorDialog(ActuatorConfig, SUPPORTED_ACTUATOR_KINDS)
    qtbot.addWidget(dialog)
    dialog.kind_combo.setCurrentIndex(dialog.kind_combo.findData("thruster"))
    row = dialog.param_form.widget("tHat_B")
    normalize = row.findChildren(QPushButton)[0]
    x, _y, z = dialog.param_form.vector_boxes["tHat_B"]
    line = row.sizeHint().width()  # [px] boxes, unit and Normalize on one line
    assert row.minimumSizeHint().width() <= line - normalize.sizeHint().width()
    dialog.show()
    dialog.resize(dialog.width(), 1500)  # [px] tall enough for no scroll bar beside the form
    QApplication.processEvents()
    around = dialog.width() - row.width()  # [px] the dialog's width beside the row
    for width, beside in ((line + 40, True), (line - 20, False), (line + 40, True)):  # [px] the row's
        dialog.resize(width + around, dialog.height())
        QApplication.processEvents()
        assert row.width() == width
        on_line = normalize.geometry().top() < x.geometry().bottom()  # centred beside the boxes
        assert on_line is beside, width
        assert normalize.geometry().left() > z.geometry().right() if beside else normalize.geometry().top() > x.geometry().bottom()


def test_a_products_values_and_the_template_are_applied_at_once(qtbot):
    """"Apply device values" and "Reset to template" change the device in
    the list like a typed value, also where the form's rows are C++, which
    say nothing while they are filled."""
    from spacemissionstudio.engine.device_catalog import catalog_entries_for_kind
    from spacemissionstudio.gui.sensor_actuator_editor import SensorActuatorListWidget
    from spacemissionstudio.schema.scenario import SUPPORTED_ACTUATOR_KINDS, ActuatorConfig

    widget = SensorActuatorListWidget(ActuatorConfig, SUPPORTED_ACTUATOR_KINDS)
    qtbot.addWidget(widget)
    widget.add_button.click()
    template = widget.to_list()[0].params
    form = widget.inline.form
    form.catalog_combo.setCurrentIndex(1)
    widget.inline.flush()
    form.apply_catalog_button.click()
    widget.inline.flush()
    product = catalog_entries_for_kind(widget.to_list()[0].kind)[0]
    assert widget.to_list()[0].params == {**template, **product.params}
    form.reset_template_button.click()
    widget.inline.flush()
    assert widget.to_list()[0].params == template
