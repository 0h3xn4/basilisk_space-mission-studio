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

"""The 3D model editor's Place row (model editor review slice S5, ME-06):
quarter turns, place against a face, point an axis and mirrored copies,
each one undo step."""

import pytest

from spacemissionstudio.schema.scenario import FacePropertyConfig, ModelPartConfig, SpacecraftModelConfig

pytestmark = pytest.mark.requires_gui


def _model() -> SpacecraftModelConfig:
    return SpacecraftModelConfig(parts=[
        ModelPartConfig(name="bus", shape="prism", dimensions_m={"width_across_flats": 1.2, "height": 1.4},
                        mass_kg=100.0),
        ModelPartConfig(name="panel +y", shape="panel", dimensions_m={"width": 1.0, "length": 2.0, "thickness": 0.03},
                        mass_kg=6.0, distribution="shell", position_b_m=[2.0, 2.0, 2.0])],
        face_properties=[FacePropertyConfig(part="panel +y", face="+z", material="aluminium")])


def _editor(qtbot):
    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog

    dialog = ModelEditorDialog(_model(), spacecraft_name="sat-1")
    qtbot.addWidget(dialog)
    dialog.select_part("panel +y")
    return dialog


def test_place_against_puts_the_panel_on_the_bus_flat(qtbot):
    """ME-06: the template 28 panel position (y = 1.7 m) without working it
    out by hand; the form shows it and undo takes it back."""
    dialog = _editor(qtbot)
    assert dialog.place_against("bus", "+y", "-y", 0.1)
    part = dialog.model().parts[1]
    assert part.position_b_m == pytest.approx([0.0, 1.7, 0.0])
    assert [box.value() for box in dialog.part_widgets["position_b_m"]] == pytest.approx([0.0, 1.7, 0.0])
    dialog.undo()
    assert dialog.model().parts[1].position_b_m == pytest.approx([2.0, 2.0, 2.0])


def test_the_place_dialog_reads_its_fields(qtbot, monkeypatch):
    """The Place against dialog's choices reach place_against."""
    from PySide6.QtWidgets import QDialog

    from spacemissionstudio.gui import model_editor_dialog as module

    dialog = _editor(qtbot)
    real = module.place_against_dialog

    def filled(part_name, targets, parent=None):
        window, fields = real(part_name, targets, parent)
        assert targets == ["bus"]
        fields.target_face.setCurrentIndex(fields.target_face.findData("+z"))
        fields.own_face.setCurrentIndex(fields.own_face.findData("-z"))
        fields.offset.setValue(0.05)
        monkeypatch.setattr(window, "exec", lambda: QDialog.DialogCode.Accepted)
        return window, fields

    monkeypatch.setattr(module, "place_against_dialog", filled)
    dialog.part_widgets["place"].place_button.click()
    assert dialog.model().parts[1].position_b_m == pytest.approx([0.0, 0.0, 0.7 + 0.05 + 0.015])


def test_quarter_turns_from_the_buttons(qtbot):
    """The -90 and +90 buttons turn the selected part about the chosen axis,
    which stays chosen."""
    dialog = _editor(qtbot)
    row = dialog.part_widgets["place"]
    row.turn_axis.setCurrentIndex(row.turn_axis.findData("z"))
    row.turn_plus.click()
    assert dialog.model().parts[1].rotation_deg == [0.0, 0.0, 90.0]
    assert dialog.part_widgets["place"].turn_axis.currentData() == "z"  # the choice stays for the next turn
    dialog.part_widgets["place"].turn_minus.click()
    assert dialog.model().parts[1].rotation_deg == [0.0, 0.0, 0.0]


def test_point_an_axis(qtbot):
    """Point an axis turns the selected part so its +z points along body -y."""
    dialog = _editor(qtbot)
    assert dialog.point_axis("+z", "-y")
    assert dialog.model().parts[1].rotation_deg == [90.0, 0.0, 0.0]


def test_a_mirror_copy_is_added_after_the_part_with_its_face_properties(qtbot):
    """A mirror copy goes right after its part, at the mirrored place, with
    its face properties, and is selected."""
    dialog = _editor(qtbot)
    dialog.place_against("bus", "+y", "-y", 0.1)
    twin = dialog.mirror_part("y")
    model = dialog.model()
    assert [p.name for p in model.parts] == ["bus", "panel +y", "panel -y"]
    assert twin.position_b_m == pytest.approx([0.0, -1.7, 0.0])
    assert dialog.selected_part().name == "panel -y"
    assert [(f.part, f.face) for f in model.face_properties] == [("panel +y", "+z"), ("panel -y", "+z")]
    assert dialog.derived.mass_properties.center_of_mass_m[1] == pytest.approx(0.0, abs=1e-12)
    dialog.undo()
    assert [p.name for p in dialog.model().parts] == ["bus", "panel +y"]


def test_place_against_is_off_with_one_part(qtbot):
    """With one part there is nothing to place against: the button is off."""
    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog

    dialog = ModelEditorDialog(SpacecraftModelConfig(parts=[]), spacecraft_name="sat-1")
    qtbot.addWidget(dialog)
    dialog.add_part("box")
    assert not dialog.part_widgets["place"].place_button.isEnabled()
