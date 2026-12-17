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

"""The 3D model editor's header strip (review slice S9, ME-12), Mass
report tab (S7, ME-09 and ME-13) and Measure and check tab (S6)."""

import json

import pytest

from spacemissionstudio.schema.scenario import ModelPartConfig, SpacecraftModelConfig

pytestmark = pytest.mark.requires_gui


def _model() -> SpacecraftModelConfig:
    return SpacecraftModelConfig(parts=[
        ModelPartConfig(name="bus", shape="box", dimensions_m={"x": 1.0, "y": 1.0, "z": 1.0}, mass_kg=100.0),
        ModelPartConfig(name="mast", shape="box", dimensions_m={"x": 0.1, "y": 0.1, "z": 1.0},
                        position_b_m=[0.0, 0.0, 1.5], mass_kg=0.0, material="aluminium")])


def _editor(qtbot, model=None, simulation_mode=None):
    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog

    dialog = ModelEditorDialog(model if model is not None else _model(), spacecraft_name="sat-1",
                               simulation_mode=simulation_mode)
    qtbot.addWidget(dialog)
    return dialog


def _show_tab(dialog, title: str) -> None:
    tabs = dialog.bottom_tabs
    tabs.setCurrentIndex([tabs.tabText(i) for i in range(tabs.count())].index(title))


def test_the_header_says_what_ok_applies(qtbot):
    """ME-12: the totals and what OK changes are in view, with the two
    switches beside them, not in the last tab."""
    dialog = _editor(qtbot)
    assert dialog.header_values["mass"].text() == "100 kg"
    assert dialog.header_values["facets"].text() == "12"
    assert dialog.applies_label.text() == "OK applies to sat-1: mass, centre of mass, inertia; 12 facets"
    dialog.apply_mass_check.setChecked(False)
    assert not dialog.model().apply_mass_properties
    assert dialog.applies_label.text() == "OK applies to sat-1: 12 facets"
    dialog.apply_facets_check.setChecked(False)
    assert "applies nothing" in dialog.applies_label.text()
    dialog.undo()
    assert dialog.apply_facets_check.isChecked()


def test_the_header_says_facets_are_unused_in_an_orbit_only_scenario(qtbot):
    """In an orbit-only scenario the top row says the facets are not used."""
    dialog = _editor(qtbot, simulation_mode="orbit_only")
    assert "not used: this scenario runs orbit only" in dialog.applies_label.text()


def test_the_mass_report_lists_every_part_and_the_zero_mass_ones(qtbot):
    """ME-13 and ME-09: a row per part, and a note naming the counted part
    with 0 kg (before, nothing said so once any part had a mass)."""
    dialog = _editor(qtbot)
    _show_tab(dialog, "Mass report")
    tab = dialog.mass_report_tab
    assert tab.report is not None and [row.name for row in tab.report.rows] == ["bus", "mast"]
    assert tab.table.model.rowCount() == 2
    assert "mast" in tab.zero_notes.text() and "0 kg" in tab.zero_notes.text()
    tab.reference.setCurrentIndex(tab.reference.findData("custom"))
    tab.point[2].setValue(1.0)
    assert tab.inertia_table.text()  # the inertia about z = 1 m is shown


def test_spreading_a_mass_by_volume_is_one_undo_step(qtbot):
    """ME-09: spreading 10.1 kg over two parts by volume sets both masses in
    one undo step."""
    dialog = _editor(qtbot)
    _show_tab(dialog, "Mass report")
    masses = dialog.mass_report_tab.spread(10.1, ["bus", "mast"])  # volumes 1 and 0.01 m^3
    assert masses["bus"] == pytest.approx(10.0) and masses["mast"] == pytest.approx(0.1)
    assert [p.mass_kg for p in dialog.model().parts] == pytest.approx([10.0, 0.1])
    assert dialog.header_values["mass"].text() == "10.1 kg"
    dialog.undo()
    assert [p.mass_kg for p in dialog.model().parts] == pytest.approx([100.0, 0.0])


def test_mass_from_the_materials_density(qtbot):
    """From density gives a part its material's density times its volume; a
    part with no material is told why not."""
    dialog = _editor(qtbot)
    dialog.select_part("mast")
    assert dialog.mass_from_density()
    assert dialog.model().parts[1].mass_kg == pytest.approx(2700.0 * 0.01, rel=0.05)  # aluminium, 0.01 m^3
    dialog.select_part("bus")
    assert not dialog.mass_from_density()  # no material
    assert "no material" in dialog.messages.text()


def test_the_report_exports_a_file_the_import_reads(qtbot, tmp_path):
    """ME-13: the Mass report's JSON export is read back by the editor's own
    mass import."""
    dialog = _editor(qtbot)
    _show_tab(dialog, "Mass report")
    path = tmp_path / "sat-1-mass.json"
    dialog.mass_report_tab.export(path)
    data = json.loads(path.read_text())
    assert data["mass_kg"] == 100.0 and [p["name"] for p in data["parts"]] == ["bus", "mast"]
    dialog.import_mass_properties(path)
    assert dialog.model().mass_properties.mass_kg == pytest.approx(100.0)


def test_measuring_between_two_parts_draws_the_distance(qtbot):
    """S6: measuring between two parts gives their distance and draws it in
    the view until the tab is left."""
    dialog = _editor(qtbot)
    _show_tab(dialog, "Measure and check")
    tab = dialog.check_tab
    tab.part_a.setCurrentIndex(tab.part_a.findData("bus"))
    tab.part_b.setCurrentIndex(tab.part_b.findData("mast"))
    assert tab.measurement.distance_m == pytest.approx(0.5)
    assert "measurement" in [trace.name for trace in dialog.view.figure.data]
    _show_tab(dialog, "Surfaces")  # the line goes with the tab
    assert "measurement" not in [trace.name for trace in dialog.view.figure.data]


def test_the_check_tab_reports_an_overlap(qtbot):
    """S6: a mast reaching into the bus is reported as an overlap, and the
    box is the selected part's."""
    model = _model()
    model.parts[1].position_b_m = [0.0, 0.0, 0.6]  # the mast reaches into the bus
    dialog = _editor(qtbot, model)
    _show_tab(dialog, "Measure and check")
    assert dialog.check_tab.warnings == ["parts 'bus' and 'mast' overlap: their surfaces cross"]
    assert "Bounding box of part bus" in dialog.check_tab.box_sheet.title_label.text()
