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

"""The Inspector of a form widget tagged with its scenario field (slices
TR-R1a-20 to TR-R1a-22, design section 5.4): the field's unit, default,
allowed values, help and docs page."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.requires_gui


def _sheet(inspector) -> dict:
    return {name: (value, unit) for name, value, unit in inspector.field_sheet.rows}


def test_field_at_names_the_record_the_unit_and_a_dict_key():
    """``schema.fields.field_at`` reads a path down to the record that
    holds the field; a key of ``params`` and a vector's component too."""
    from spacemissionstudio.schema.fields import field_at, parse_path

    assert parse_path("spacecraft[0].sensors[1].params.noise_std") == ("spacecraft", 0, "sensors", 1, "params",
                                                                       "noise_std")
    mass = field_at("spacecraft[0].dry_mass_kg")
    assert (mass.record, mass.name, mass.unit, mass.info.default) == ("SpacecraftConfig", "dry_mass_kg", "kg", "100.0")
    com = field_at("spacecraft[1].center_of_mass_b_m[2]")
    assert (com.name, com.index, com.unit) == ("center_of_mass_b_m", 2, "m")
    noise = field_at("spacecraft[0].sensors[0].params.noise_std")
    assert (noise.record, noise.name, noise.key) == ("SensorConfig", "params.noise_std", "noise_std")
    assert field_at("sim_settings.duration_days").unit == "day"
    assert field_at("spacecraft[0].no_such_field") is None
    assert mass.docs == "compliance/docs/ICD_scenario_fields.md#spacecraftconfig"


def test_a_spacecrafts_dry_mass_shows_its_unit_default_and_help(qtbot):
    """Focus a spacecraft's dry mass: the Inspector's sheet names the field,
    shows its value and default in kg, its allowed range and the help of
    ``field_help.json``, and the page that lists the record's fields."""
    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog
    from spacemissionstudio.gui.workspace_panels import InspectorWidget
    from spacemissionstudio.schema.fields import field, record

    dialog = SpacecraftEditorDialog()
    inspector = InspectorWidget()
    qtbot.addWidget(dialog)
    qtbot.addWidget(inspector)
    dialog.dry_mass_kg.setValue(42.5)  # [kg]
    inspector.inspect(dialog.dry_mass_kg)
    assert inspector.path == "dry_mass_kg"
    assert inspector.field_sheet.isVisibleTo(inspector)
    rows = _sheet(inspector)
    assert rows["Field"][0] == "SpacecraftConfig.dry_mass_kg"
    assert rows["Value"][1] == "kg" and float(rows["Value"][0]) == 42.5  # as the box shows it, without its unit
    assert rows["Default"] == ("100.0", "kg")
    assert rows["Allowed"][1] == "kg" and " to " in rows["Allowed"][0]
    assert rows["Help"][0] == field(record("SpacecraftConfig"), "dry_mass_kg").help != ""
    assert rows["Docs"][0].endswith("ICD_scenario_fields.md#spacecraftconfig")
    assert not inspector.value_label.isVisibleTo(inspector)  # the sheet shows the value, with its unit


def test_a_choice_shows_its_allowed_values_and_an_untagged_field_the_old_rows(qtbot):
    """A choice field lists its allowed values; a widget without a tag
    shows the label, value, range and help rows, and no sheet."""
    from PySide6.QtWidgets import QDoubleSpinBox

    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog
    from spacemissionstudio.gui.workspace_panels import InspectorWidget

    dialog = SpacecraftEditorDialog()
    inspector = InspectorWidget()
    qtbot.addWidget(dialog)
    qtbot.addWidget(inspector)
    inspector.inspect(dialog.orbit_widget.anomaly_type_combo)
    rows = _sheet(inspector)
    assert rows["Field"][0] == "OrbitIC.anomaly_type"
    assert "true" in rows["Allowed"][0] and "mean" in rows["Allowed"][0]
    loose = QDoubleSpinBox()
    qtbot.addWidget(loose)
    inspector.inspect(loose)
    assert inspector.path == "" and not inspector.field_sheet.isVisibleTo(inspector)
    assert inspector.value_label.isVisibleTo(inspector)
