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
"""The model editor's per-face table for imported meshes and its optics
column (model editor review 2026-12, slice S14, decisions OP-1 to OP-5)."""

import pytest

pytestmark = pytest.mark.requires_gui


def _template_43_editor(qtbot):
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog
    from spacemissionstudio.schema.scenario import load_scenario

    path = sorted(TEMPLATES_DIR.glob("43_*.json"))[0]
    sc = load_scenario(path).spacecraft[0]
    dialog = ModelEditorDialog(sc.model, spacecraft_name=sc.name, base_dir=lambda: path.parent)
    qtbot.addWidget(dialog)
    return dialog


def test_a_mesh_part_has_a_row_and_a_tick_box_per_direction(qtbot):
    """A mesh part's form lists its faces by the axis they face, "+x" to
    "-z", in the Faces tick boxes and the per-face table; a material
    picked for "+z" becomes a face property of that part."""
    from spacemissionstudio.schema.scenario import MaterialConfig

    dialog = _template_43_editor(qtbot)
    dialog.materials_tab.add_material()
    dialog.select_part("camera body")
    table = dialog.part_widgets["face_properties"]
    assert [table.item(row, 0).text() for row in range(table.rowCount())] == ["+x", "-x", "+y", "-y", "+z", "-z"]
    assert all(f"face:{face}" in dialog.part_widgets for face in ("+x", "-z"))
    combo = table.cellWidget(4, 1)
    name = dialog.model().materials[0].name
    combo.setCurrentIndex(combo.findData(name))
    entry = next(f for f in dialog.model().face_properties if f.part == "camera body")
    assert (entry.face, entry.material) == ("+z", name)
    assert isinstance(dialog.model().materials[0], MaterialConfig)


def test_the_optics_column_shows_the_beginning_and_end_of_life(qtbot):
    """The optics column shows the absorptance and emissivity thermal takes
    from the face's material (else the part's): a material with end-of-life
    optics shows both ends and its years; a library material shows its
    values; no material shows nothing."""
    from spacemissionstudio.gui.model_property_tabs import face_optics
    from spacemissionstudio.schema.scenario import MaterialConfig, SpacecraftModelConfig

    model = SpacecraftModelConfig(materials=[MaterialConfig("white paint", solar_absorptance=0.2, emissivity=0.85,
                                                            solar_absorptance_eol=0.45, emissivity_eol=0.8,
                                                            eol_years=15.0, source="probe")])
    assert face_optics(model, "white paint") == "α 0.2→0.45 ε 0.85→0.8 (15 y)"
    assert face_optics(model, "") == ""
    assert face_optics(model, "nowhere") == "α ? ε ?"
    dialog = _template_43_editor(qtbot)
    dialog._model.materials.append(model.materials[0])
    dialog.select_part("camera hood")
    table = dialog.part_widgets["face_properties"]
    combo = table.cellWidget(0, 1)
    combo.setCurrentIndex(combo.findData("white paint"))
    assert table.optics_text("+x") == "α 0.2→0.45 ε 0.85→0.8 (15 y)"
    combo.setCurrentIndex(0)
    part = next(p for p in dialog.model().parts if p.name == "camera hood")
    assert table.optics_text("+x") == face_optics(dialog.model(), part.material)
