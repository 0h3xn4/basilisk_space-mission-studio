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

"""The 3D model editor's forms and its undo (model editor review 2026-12,
slices S1 and S2): the part form keeps its own label column while another
tab is open (ME-03), every part's form has its units in the fields
(ME-04), the x/y/z boxes say which is which (ME-07), Duplicate and Delete
need a part (ME-14), and undo/redo, Delete with an undo toast and the
editor's shortcuts (ME-02)."""

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel

pytestmark = pytest.mark.requires_gui


def _editor(qtbot, model=None, shown=False):
    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog

    dialog = ModelEditorDialog(model, spacecraft_name="sat-1")
    qtbot.addWidget(dialog)
    if shown:
        dialog.resize(1280, 820)
        with qtbot.waitActive(dialog):  # the window's shortcuts need it active
            dialog.show()
            dialog.activateWindow()
    return dialog


def _settle(qtbot) -> None:
    """Let the form grids line up (they do it on the next turn of the event loop)."""
    for _ in range(3):
        QApplication.processEvents()
        qtbot.wait(10)


def _field_x(dialog, key: str) -> int:
    """[px] where the part form's field ``key`` starts, in the form's coordinates."""
    box = dialog.part_widgets[key]
    return box.mapTo(dialog._form_area.widget(), box.rect().topLeft()).x()


def test_the_part_form_keeps_its_columns_while_the_equipment_tab_is_open(qtbot, app_look):
    """ME-03: with the Equipment tab shown, the part form's fields start
    where they start with any other tab, and the form needs no sideways
    scrolling (its label column was lined up with the Equipment form's).
    In the app's own look (``app_look``): without it the widths were those
    of the style and font earlier tests in the worker left (Windows CI, a
    sideways scroll bar after the shards moved, PR #515)."""
    dialog = _editor(qtbot, shown=True)
    dialog.add_part("box")
    dialog.equipment_tab.add_item("camera")
    tabs = dialog.bottom_tabs
    tabs.setCurrentIndex(0)
    _settle(qtbot)
    x_mass_tab = _field_x(dialog, "mass_kg")
    tabs.setCurrentIndex([tabs.tabText(i) for i in range(tabs.count())].index("Equipment"))
    _settle(qtbot)
    assert _field_x(dialog, "mass_kg") == x_mass_tab
    assert not dialog._form_area.horizontalScrollBar().isVisible()


def test_every_parts_form_has_its_units_in_the_fields(qtbot):
    """ME-04: the second part's form, like the first's, has "m" in the
    position boxes and "°" in the rotation boxes, right-aligned, and
    the row labels without the bracketed unit."""
    dialog = _editor(qtbot, shown=True)
    dialog.add_part("box")
    dialog.add_part("cylinder")
    for row in (0, 1):
        dialog.parts_list.setCurrentRow(row)
        boxes = dialog.part_widgets["position_b_m"]
        assert [box.suffix() for box in boxes] == [" m"] * 3
        assert all(box.alignment() & Qt.AlignmentFlag.AlignRight for box in boxes)
        assert [box.suffix() for box in dialog.part_widgets["rotation_deg"]] == ["°"] * 3
        labels = [label.text() for label in dialog._form_area.widget().findChildren(QLabel)]
        assert "Position" in labels and "Position [m]" not in labels


def test_vector_boxes_say_which_component_they_hold(qtbot):
    """ME-07: each position box is captioned x, y or z and each rotation
    box roll, pitch or yaw, and screen readers read the same name."""
    dialog = _editor(qtbot)
    dialog.add_part("box")
    for key, names in (("position_b_m", ("x", "y", "z")), ("rotation_deg", ("roll", "pitch", "yaw"))):
        boxes = dialog.part_widgets[key]
        holder = boxes[0].parentWidget()
        captions = [label.text() for label in holder.findChildren(QLabel)]
        assert captions == list(names)
        assert all(name in box.accessibleName() for box, name in zip(boxes, names, strict=True))


def test_duplicate_and_delete_need_a_part(qtbot):
    """ME-14: an empty model has nothing to duplicate or delete, so the
    buttons are off and say why; a part turns them on."""
    dialog = _editor(qtbot)
    assert not dialog.duplicate_button.isEnabled() and not dialog.delete_button.isEnabled()
    assert "Add a part" in dialog.delete_button.toolTip()
    dialog.add_part("box")
    assert dialog.duplicate_button.isEnabled() and dialog.delete_button.isEnabled()
    dialog.delete_part()
    assert not dialog.delete_button.isEnabled()


def test_a_deleted_part_comes_back_with_undo_and_goes_again_with_redo(qtbot):
    """ME-02: Delete removes the part and says how to undo it; Undo brings
    the part, its mass and its stowed pose back; Redo deletes it again."""
    from spacemissionstudio.schema.scenario import ModelPartConfig, PartPoseConfig, SpacecraftModelConfig

    model = SpacecraftModelConfig(parts=[
        ModelPartConfig(name="bus", shape="box", dimensions_m={"x": 1.0, "y": 1.0, "z": 1.0}, mass_kg=232.0),
        ModelPartConfig(name="panel", shape="panel", dimensions_m={"width": 1.0, "length": 2.0, "thickness": 0.03},
                        mass_kg=68.0)],
        stowed=[PartPoseConfig("bus", [0.0, 0.0, 0.1], [0.0, 0.0, 0.0])])
    dialog = _editor(qtbot, model, shown=True)
    assert not dialog.undo_button.isEnabled()
    dialog.parts_list.setCurrentRow(0)
    dialog.delete_part()
    assert [p.name for p in dialog.model().parts] == ["panel"]
    assert any("Deleted bus" in toast.text() and "Ctrl+Z" in toast.text()
               for toast in dialog.findChildren(QLabel) if toast.property("role") == "toast")
    assert "Delete bus" in dialog.undo_button.toolTip()
    dialog.undo()
    dialog.recompute_now()
    assert [p.name for p in dialog.model().parts] == ["bus", "panel"]
    assert dialog.model().stowed[0].part == "bus"
    assert dialog.derived.mass_properties.mass_kg == pytest.approx(300.0)
    assert dialog.selected_part().name == "bus"
    assert dialog.redo_button.isEnabled()
    dialog.redo()
    assert [p.name for p in dialog.model().parts] == ["panel"]
    assert not dialog.redo_button.isEnabled()


def test_typing_in_a_field_is_one_undo_step(qtbot):
    """ME-02: typing "1.25" into a dimension changes the part at each key,
    but one Undo takes the whole value back; the form shows it again."""
    from PySide6.QtTest import QTest

    dialog = _editor(qtbot, shown=True)
    dialog.add_part("box")
    dialog.close_undo_group()
    box = dialog.part_widgets["dim:x"]
    box.setFocus()
    box.selectAll()
    QTest.keyClicks(box, "1.25")
    assert dialog.model().parts[0].dimensions_m["x"] == pytest.approx(1.25)
    dialog.undo()
    assert dialog.model().parts[0].dimensions_m["x"] == pytest.approx(0.5)
    assert dialog.part_widgets["dim:x"].value() == pytest.approx(0.5)
    dialog.undo()
    assert dialog.model().parts == []


def test_undo_takes_back_edits_in_the_tabs_and_the_switches(qtbot):
    """ME-02: an equipment item added in its tab, and the Use tab's apply
    switch, are undone like part edits."""
    dialog = _editor(qtbot)
    dialog.add_part("box")
    dialog.equipment_tab.add_item("camera")
    assert len(dialog.model().equipment) == 1
    dialog.undo()
    assert dialog.model().equipment == []
    before = dialog.model().apply_facets
    dialog.apply_facets_check.setChecked(not before)
    dialog.undo()
    assert dialog.model().apply_facets == before
    assert dialog.apply_facets_check.isChecked() == before


def test_the_editors_shortcuts(qtbot):
    """ME-02: Delete in the parts list, Ctrl+Z, Ctrl+Shift+Z and Ctrl+Y,
    Ctrl+D to duplicate; the buttons' tooltips name their keys."""
    from PySide6.QtTest import QTest

    dialog = _editor(qtbot, shown=True)
    dialog.add_part("sphere")
    dialog.parts_list.setFocus()
    QTest.keyClick(dialog.parts_list, Qt.Key.Key_D, Qt.KeyboardModifier.ControlModifier)
    assert [p.name for p in dialog.model().parts] == ["sphere", "sphere 2"]
    QTest.keyClick(dialog.parts_list, Qt.Key.Key_Delete)
    assert [p.name for p in dialog.model().parts] == ["sphere"]
    QTest.keyClick(dialog.parts_list, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert [p.name for p in dialog.model().parts] == ["sphere", "sphere 2"]
    QTest.keyClick(dialog.parts_list, Qt.Key.Key_Z,
                   Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    assert [p.name for p in dialog.model().parts] == ["sphere"]
    QTest.keyClick(dialog.parts_list, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    QTest.keyClick(dialog.parts_list, Qt.Key.Key_Y, Qt.KeyboardModifier.ControlModifier)
    assert [p.name for p in dialog.model().parts] == ["sphere"]
    for button, keys in ((dialog.undo_button, "Ctrl+Z"), (dialog.redo_button, "Ctrl+Y"),
                         (dialog.duplicate_button, "Ctrl+D"), (dialog.delete_button, "Delete"),
                         (dialog.add_button, "Ctrl+N")):
        assert keys in button.toolTip(), button.text()


def test_ctrl_z_in_an_untouched_field_undoes_the_model(qtbot):
    """ME-02: Ctrl+Z with the focus in a field that has nothing of its own
    to undo takes back the last model edit (the field would swallow it)."""
    from PySide6.QtTest import QTest

    dialog = _editor(qtbot, shown=True)
    dialog.add_part("box")
    dialog.add_part("cone")
    name = dialog.part_widgets["name"]
    name.setFocus()
    QTest.keyClick(name, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert [p.name for p in dialog.model().parts] == ["box"]


def test_select_part_is_the_hook_for_picking_in_the_view(qtbot):
    """The 3D view's picking (review slice S4) selects a part by its name
    through ``select_part``; an unknown name changes nothing."""
    dialog = _editor(qtbot)
    dialog.add_part("box")
    dialog.add_part("cone")
    assert dialog.select_part("box") is True
    assert dialog.selected_part().name == "box"
    assert dialog.select_part("nothing") is False
    assert dialog.selected_part().name == "box"


def test_a_closed_editor_with_its_edits_undone_has_no_changes(qtbot):
    """Undoing every edit leaves nothing to discard, so Cancel closes
    without asking."""
    dialog = _editor(qtbot)
    dialog.add_part("box")
    assert dialog.has_changes()
    dialog.undo()
    assert not dialog.has_changes()
