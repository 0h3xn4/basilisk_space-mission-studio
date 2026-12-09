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
TR-R1a-20 to TR-R1a-22, design section 5.4, and TR-R2-20): the field's unit,
default, allowed values, help and docs page, its source and the module
attributes that use it."""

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


def _editor_on_spacecraft(qtbot):
    """A Scenario editor with template 01, its first spacecraft's page built."""
    import glob
    from pathlib import Path

    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget
    from spacemissionstudio.schema.scenario import load_scenario

    templates = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
    editor = ScenarioEditorWidget()
    qtbot.addWidget(editor)
    editor.from_scenario(load_scenario(glob.glob(str(templates / "01_*.json"))[0]))
    editor.show_spacecraft(0)
    form = editor._spacecraft_nodes[0].form
    form.build_sections()
    return editor, form


def test_an_edited_field_names_its_history_entry(qtbot):
    """The Inspector's Source names the newest change-history entry of the
    field: when, who, the old and the new value and the reason."""
    from spacemissionstudio.gui.workspace_panels import InspectorWidget

    editor, form = _editor_on_spacecraft(qtbot)
    name = editor.draft_scenario().spacecraft[0].name
    entry = {"kind": "edit", "path": f"spacecraft[{name}].dry_mass_kg", "old": 10.0, "new": 12.0,
             "time_utc": "2026-12-07T09:00:00Z", "author": "a tester", "reason": "new battery"}
    other = dict(entry, path=f"spacecraft[{name}].drag_coeff", author="someone else")
    inspector = InspectorWidget()
    qtbot.addWidget(inspector)
    inspector.source_provider = lambda: (editor.draft_scenario(), [entry, other])
    inspector.inspect(form.dry_mass_kg)
    assert inspector.path == "spacecraft[0].dry_mass_kg"
    qtbot.waitUntil(lambda: inspector.source_sheet.isVisibleTo(inspector))  # read after the focus change
    edited = inspector.source_sheet.value("Edited")
    assert "a tester" in edited and "2026-12-07T09:00:00Z" in edited and "new battery" in edited
    assert inspector.source_sheet.value("Origin") == "the scenario file"
    assert inspector.source_sheet.value("Part of") == f"spacecraft {name}"


def test_a_computed_sso_inclination_names_its_value_mark(qtbot):
    """Compute the Sun-synchronous inclination: the Inspector's Source on
    the inclination says it was computed, and by what."""
    from PySide6.QtWidgets import QPushButton

    from spacemissionstudio.gui.workspace_panels import InspectorWidget

    editor, form = _editor_on_spacecraft(qtbot)
    button = next(b for b in form.orbit_widget.findChildren(QPushButton)
                  if b.text().startswith("Compute Sun-sync inclination"))
    button.click()
    inspector = InspectorWidget()
    qtbot.addWidget(inspector)
    inspector.source_provider = lambda: (editor.draft_scenario(), [])
    inspector.inspect(form.orbit_widget.inc_deg)
    assert inspector.path == "spacecraft[0].orbit.inclination_deg"
    qtbot.waitUntil(lambda: inspector.source_sheet.isVisibleTo(inspector))
    computed = inspector.source_sheet.value("Computed")
    assert "Sun-synchronous inclination" in computed
    assert "Edited" not in [name for name, _value, _unit in inspector.source_sheet.rows]


def test_a_focused_card_shows_its_trace(qtbot):
    """Select an Overview card: the Inspector shows its trace in short (the
    quantity, value and unit, the equation and the inputs) and names the
    key of the full trace; a field selected after it shows the field."""
    import sys
    from pathlib import Path

    from PySide6.QtWidgets import QLineEdit

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_results_overview import _result

    from spacemissionstudio.gui.calculation_panel import quantity_row
    from spacemissionstudio.gui.results_overview import ResultsOverview
    from spacemissionstudio.gui.workspace_panels import InspectorWidget

    overview = ResultsOverview()
    inspector = InspectorWidget()
    qtbot.addWidget(overview)
    qtbot.addWidget(inspector)
    with qtbot.waitSignal(overview.summarized, timeout=10000):
        overview.set_run(_result(), "Run 1")
    card = next(c for c in overview.cards if c.figure.key == "sat-1.lowest_link_margin")
    trace = card.figure.trace
    inspector.inspect(card)
    assert inspector.trace is trace and inspector.trace_sheet.isVisibleTo(inspector)
    assert inspector.trace_sheet.title_label.text() == trace.quantity
    assert inspector.trace_sheet.rows[0][0] == "Value" and inspector.trace_sheet.rows[0][2] == trace.unit
    assert inspector.trace_sheet.value("Equation") == trace.equation
    assert inspector.trace_sheet.rows[2:] == [quantity_row(q) for q in trace.inputs] and trace.inputs
    assert "Ctrl+Shift+I" in inspector.trace_sheet.text()
    assert not inspector.form.isVisibleTo(inspector) and not inspector.empty_label.isVisibleTo(inspector)
    field = QLineEdit("a value")
    qtbot.addWidget(field)
    inspector.inspect(field)
    assert inspector.trace is None and not inspector.trace_sheet.isVisibleTo(inspector)
    assert inspector.form.isVisibleTo(inspector)
    overview.wait_for_worker()


def test_template_ranges_join_consecutive_numbers():
    """The Used by table's template column gives runs of numbers, not a
    list of each."""
    from spacemissionstudio.gui.workspace_panels import template_ranges

    assert template_ranges(["01", "02", "03", "05", "07", "08"]) == "01-03, 05, 07-08"
    assert template_ranges(["24"]) == "24"
    assert template_ranges([]) == "-"


def test_a_spacecraft_field_names_the_module_attributes_that_use_it(qtbot):
    """Focus a spacecraft's dry mass in the Scenario editor: the Inspector's
    Used by table names each module and attribute that the field sets
    (``schema.fields.used_by``), with the unit, the field it is set from and
    the templates; the same rows in the spacecraft dialog, whose path starts
    at the spacecraft."""
    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog
    from spacemissionstudio.gui.workspace_panels import USED_BY_HEADERS, InspectorWidget, used_by_rows
    from spacemissionstudio.schema.fields import used_by

    _editor, form = _editor_on_spacecraft(qtbot)
    inspector = InspectorWidget()
    qtbot.addWidget(inspector)
    inspector.inspect(form.dry_mass_kg)
    table = inspector.used_by_table
    assert table.isVisibleTo(inspector)
    assert table.title_label.text() == "Used by" and table.headers == USED_BY_HEADERS
    expected = used_by("spacecraft[0].dry_mass_kg")
    assert expected and len(table.rows) == len(expected)
    modules = {(row[0], row[1]) for row in table.rows}
    assert modules == {(entry["module"], entry["attribute"]) for entry in expected}
    assert ("GeoStationKeepingController", "dryMass") in modules
    geo = next(row for row in table.rows if row[0] == "GeoStationKeepingController")
    assert geo[2] == "kg" and geo[3] == "spacecraft[].dry_mass_kg" and geo[4] == "03"
    assert not table.note_label.isVisibleTo(inspector)
    assert "GeoStationKeepingController\tdryMass" in table.text()  # copyable

    dialog = SpacecraftEditorDialog()
    qtbot.addWidget(dialog)
    inspector.inspect(dialog.dry_mass_kg)
    assert inspector.path == "dry_mass_kg" and table.rows == used_by_rows("spacecraft[0].dry_mass_kg")


def test_an_orbit_element_is_used_through_its_orbit(qtbot):
    """An orbit element sets the initial position and velocity through the
    whole orbit: the Set from column names ``spacecraft[].orbit`` and the
    other field set with it."""
    from spacemissionstudio.gui.workspace_panels import InspectorWidget

    _editor, form = _editor_on_spacecraft(qtbot)
    inspector = InspectorWidget()
    qtbot.addWidget(inspector)
    inspector.inspect(form.orbit_widget.inc_deg)
    rows = {(row[0], row[1]): row for row in inspector.used_by_table.rows}
    position = rows[("Spacecraft", "hub.r_CN_NInit")]
    assert position[2] == "m" and position[3].startswith("spacecraft[].orbit")
    assert "gravity.central_body" in position[3]
    assert position[4].startswith("01-")


def test_a_field_no_build_uses_says_so_and_an_untagged_widget_hides_the_table(qtbot):
    """A field that no template's build sets shows an empty Used by table
    with a note; a widget without a scenario field shows no table."""
    from PySide6.QtWidgets import QDoubleSpinBox

    from spacemissionstudio.gui.workspace_panels import NOT_USED, InspectorWidget
    from spacemissionstudio.schema.fields import used_by

    _editor, form = _editor_on_spacecraft(qtbot)
    inspector = InspectorWidget()
    qtbot.addWidget(inspector)
    inspector.inspect(form.name_edit)
    assert inspector.path == "spacecraft[0].name" and not used_by(inspector.path)
    table = inspector.used_by_table
    assert table.isVisibleTo(inspector) and table.rows == []
    assert table.note_label.text() == NOT_USED and table.note_label.isVisibleTo(inspector)
    loose = QDoubleSpinBox()
    qtbot.addWidget(loose)
    inspector.inspect(loose)
    assert not table.isVisibleTo(inspector)
