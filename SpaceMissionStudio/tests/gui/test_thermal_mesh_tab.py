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
"""The thermal model editor's Mesh tab and the Generate dialog's kept
choices (thermal coherence review TC-03/TC-04, decisions MW-01 to MW-05):
the tab shows each node's mesh in 3D and in numbers, edits the Nodes
table's cells, refines chosen faces, follows a pick in 3D and cuts only
while shown; Generate keeps its choices with the model and opens with
them again."""

import copy
from pathlib import Path

import pytest
from PySide6.QtWidgets import QMessageBox

from spacemissionstudio.gui.thermal_editor import TAB_TITLES, ThermalGroup
from spacemissionstudio.gui.thermal_generate_dialog import PART, TYPE, GenerateThermalDialog
from spacemissionstudio.gui.model_view_widget import plotly_figure
from spacemissionstudio.gui.thermal_mesh_workbench import workbench_spec
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.thermal import ThermalGenerationConfig, ThermalGenerationPartConfig

pytestmark = pytest.mark.requires_gui

_TEMPLATE = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates" \
    / "33_microsat_thermal.json"


@pytest.fixture
def spacecraft():
    return load_scenario(_TEMPLATE).spacecraft[0]


def _group(qtbot, sc, thermal=None) -> ThermalGroup:
    group = ThermalGroup(copy.deepcopy(thermal if thermal is not None else sc.thermal), lambda: sc,
                         lambda: _TEMPLATE.parent)
    qtbot.addWidget(group)
    return group


def _settled(qtbot, workbench):
    qtbot.waitUntil(lambda: not workbench.busy(), timeout=60000)


def _on_mesh_tab(qtbot, group):
    """Show the group on its Mesh tab: the tab cuts the model only while shown."""
    group.show()
    group.tabs.setCurrentWidget(group.pages["Mesh"])
    qtbot.waitUntil(lambda: group.mesh_workbench.view is not None, timeout=10000)
    _settled(qtbot, group.mesh_workbench)
    return group.mesh_workbench


def _row(view, name: str) -> int:
    return view.column_texts("name").index(name)


def test_the_mesh_tab_shows_each_nodes_mesh_and_quality(qtbot, spacecraft):
    """The Mesh tab (after Nodes) lists every node with its cut: template
    33's bus is 448 squares of 0.1 m, aspect 1; a lumped node has none."""
    assert TAB_TITLES[:2] == ("Nodes", "Mesh")
    group = _group(qtbot, spacecraft)
    workbench = group.mesh_workbench
    workbench.refresh()
    _settled(qtbot, workbench)
    view = workbench.nodes_view
    row = _row(view, "bus")
    assert view.cell(row, view.column("mesh.element_type")) == "quad"
    computed = {name: view.model_.computed[(row, view.column(name))][0]
                for name in ("=elements", "=smallest", "=largest", "=aspect")}
    assert computed == {"=elements": "448", "=smallest": "0.1", "=largest": "0.1", "=aspect": "1.00"}
    battery = _row(view, "battery")
    assert view.model_.computed[(battery, view.column("=elements"))] == ("", "lumped: one temperature")
    assert "elements in the meshed nodes" in workbench.summary_label.text()


def test_an_edit_on_the_mesh_tab_is_the_nodes_tables(qtbot, spacecraft):
    """Triangles picked on the Mesh tab land in the Nodes table and the
    section, and the cut follows: twice the elements."""
    group = _group(qtbot, spacecraft)
    workbench = _on_mesh_tab(qtbot, group)
    view = workbench.nodes_view
    row = _row(view, "bus")
    view.set_cell(row, view.column("mesh.element_type"), "triangle")
    nodes = group.tables["nodes"]
    assert nodes.cell(row, nodes.column("mesh.element_type")) == "triangle"
    assert group.to_config().nodes[row].mesh.element_type == "triangle"
    _settled(qtbot, workbench)
    assert view.model_.computed[(row, view.column("=elements"))][0] == "896"
    nodes.set_cell(row, nodes.column("mesh.element_size_m"), "0.2")  # and the other way round
    assert view.cell(row, view.column("mesh.element_size_m")) == "0.2"


def test_a_face_size_refines_the_face(qtbot, spacecraft):
    """Add face size gives a face of the selected node half its size;
    the section holds it and the cut has more elements."""
    group = _group(qtbot, spacecraft)
    workbench = _on_mesh_tab(qtbot, group)
    workbench.select_node("bus")
    assert workbench.selected == "bus" and workbench.add_face_button.isEnabled()
    workbench.add_face_size()
    assert workbench.faces_view.column_texts("face") == ["bus:+x"]
    row = _row(workbench.nodes_view, "bus")
    assert group.to_config().nodes[row].mesh.face_sizes_m == {"bus:+x": 0.05}
    _settled(qtbot, workbench)
    assert int(workbench.nodes_view.model_.computed[(row, workbench.nodes_view.column("=elements"))][0]) > 448
    workbench.faces_view.set_current_row(0)
    workbench.remove_face_button.click()
    assert group.to_config().nodes[row].mesh.face_sizes_m == {}
    workbench.select_node("battery")  # lumped: no face sizes to give
    assert not workbench.add_face_button.isEnabled() and "is lumped" in workbench.faces_note.text()


def test_a_pick_in_3d_selects_the_node(qtbot, spacecraft):
    """The view sends a node's name on a click (each node a trace with
    meta.part): its row is selected and the other nodes fade."""
    group = _group(qtbot, spacecraft)
    workbench = _on_mesh_tab(qtbot, group)
    workbench.view.part_picked.emit("radiator")
    assert workbench.selected == "radiator"
    assert workbench.nodes_view.current_row() == _row(workbench.nodes_view, "radiator")
    _settled(qtbot, workbench)
    traces = {t.name: t for t in workbench.view.figure.data if t.type == "mesh3d"}
    assert traces["radiator"].opacity == 1.0 and traces["bus"].opacity < 1.0
    assert traces["radiator"].meta == {"part": "radiator"}


def test_a_hidden_mesh_tab_cuts_nothing(qtbot, spacecraft):
    """Edits while the Mesh tab is hidden only mark its cut out of date;
    the tab cuts once it is shown, and makes its 3D view then."""
    group = _group(qtbot, spacecraft)
    group.show()
    workbench = group.mesh_workbench
    nodes = group.tables["nodes"]
    nodes.set_cell(0, nodes.column("mesh.element_type"), "triangle")
    assert not workbench.busy() and workbench.built is None and workbench.view is None
    _on_mesh_tab(qtbot, group)
    assert workbench.built is not None and workbench.view is not None
    assert len(workbench.built.mesh.of_part("bus")) == 896


def test_the_figure_gives_each_node_a_trace(spacecraft):
    """Without a selection every node is drawn in full, one trace each."""
    from spacemissionstudio.gui.thermal_mesh_workbench import cut

    built = cut(spacecraft, spacecraft.thermal, _TEMPLATE.parent)
    figure = plotly_figure(workbench_spec(built.mesh, built.owner))
    names = [t.name for t in figure.data if t.type == "mesh3d"]
    assert names[:6] == [n.name for n in spacecraft.thermal.nodes] and all(
        t.opacity == 1.0 for t in figure.data if t.type == "mesh3d")


def test_generate_keeps_its_choices_and_opens_with_them(qtbot, spacecraft, monkeypatch):
    """Generate with triangles on the bus keeps the choices as the
    section's generation; the next Generate opens with them."""
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes))
    group = _group(qtbot, spacecraft)
    group.generate_button.click()
    dialog = group.generate_dialog
    assert dialog.keep_check.isChecked()
    table = dialog.parts_table
    bus = next(r for r in range(table.rowCount()) if table.item(r, PART).text() == "bus")
    table.cellWidget(bus, TYPE).setCurrentText("triangle")
    qtbot.waitUntil(lambda: not dialog.busy() and dialog.generate_button.isEnabled(), timeout=60000)
    dialog.accept()
    config = group.to_config()
    assert config.generation is not None and config.generation.parts == [
        ThermalGenerationPartConfig(part="bus", element_type="triangle")]
    assert next(n for n in config.nodes if n.name == "bus").mesh.element_type == "triangle"
    group.generate_button.click()
    again = group.generate_dialog
    assert again.parts_table.cellWidget(bus, TYPE).currentText() == "triangle"
    qtbot.waitUntil(lambda: not again.busy(), timeout=60000)
    again.reject()


def test_the_dialog_names_kept_parts_no_longer_in_the_model(qtbot, spacecraft):
    """A kept choice for a part that is gone is passed over and named;
    with Keep these choices off there is no recipe."""
    recipe = ThermalGenerationConfig(element_size_m=0.2, element_type="triangle", parts=[
        ThermalGenerationPartConfig(part="old boom", include=False)])
    dialog = GenerateThermalDialog(spacecraft, materials=["aluminium_6061_t6"], recipe=recipe)
    qtbot.addWidget(dialog)
    assert not dialog.auto_size_check.isChecked() and dialog.size_field.value() == pytest.approx(0.2)
    assert dialog.type_combo.currentData() == "triangle"
    qtbot.waitUntil(lambda: not dialog.busy() and dialog.generated is not None, timeout=60000)
    assert "old boom" in dialog.summary_label.text()
    meshes = [n.mesh for n in dialog.generated.thermal.nodes if n.mesh is not None]  # a group of units is lumped (SM-6)
    assert meshes and all(mesh.element_type == "triangle" for mesh in meshes)
    assert dialog.recipe.element_type == "triangle"
    dialog.keep_check.setChecked(False)
    assert dialog.recipe is None
    dialog.reject()


def test_a_mesh_field_opens_the_mesh_tab(qtbot, spacecraft):
    """A problem on a node's mesh opens the Mesh tab on that node."""
    group = _group(qtbot, spacecraft)
    widget = group.field_widget("nodes[radiator].mesh.face_sizes_m")
    assert group.tabs.currentWidget() is group.pages["Mesh"]
    assert widget is group.mesh_workbench.faces_view and group.mesh_workbench.selected == "radiator"


def test_a_split_moves_typed_elements_to_a_new_node_and_the_view_numbers_them(qtbot, spacecraft):
    """Add element move splits the selected meshed node: a new node with
    its mesh gets bus #1; typing "1-4" moves four, the cut shows them as
    "bus 2 (bus #k)", the section validates as version 11, and Take the
    current cut writes the cut's fingerprint (S5, EE-06)."""
    from spacemissionstudio.schema.thermal import compact
    import dataclasses

    group = _group(qtbot, spacecraft)
    workbench = _on_mesh_tab(qtbot, group)
    moves = group.tables["element_moves"]
    assert not group.take_cut_button.isVisibleTo(group)  # no move yet
    workbench.select_node("bus")
    group.add_row("element_moves")
    assert group.tables["nodes"].column_texts("name")[-1] == "bus 2" and moves.row_count() == 1
    moves.set_cell(0, moves.column("elements"), "1-4")
    assert moves.cell(0, moves.column("elements")) == "1-4"
    thermal = group.to_config()
    assert thermal.element_moves[0].elements == [1, 2, 3, 4]
    assert compact(dataclasses.asdict(thermal))["version"] == 11
    workbench.refresh()
    _settled(qtbot, workbench)
    built = workbench.built
    assert built.move_problems == []
    moved = [label for label in built.labels if label.startswith("bus 2 (")]
    assert moved == [f"bus 2 (bus #{k})" for k in range(1, 5)]
    moves.set_cell(0, moves.column("cut"), "0" * 12)
    moves.set_current_row(0)
    group.take_cut_button.click()
    assert moves.cell(0, moves.column("cut")) == built.fingerprints["bus"]


def test_add_element_move_needs_a_meshed_node(qtbot, spacecraft):
    """With a lumped node selected, Add element move says why it adds nothing."""
    group = _group(qtbot, spacecraft)
    workbench = _on_mesh_tab(qtbot, group)
    lumped = next(n.name for n in spacecraft.thermal.nodes if n.mesh is None)
    workbench.select_node(lumped)
    group.add_row("element_moves")
    assert group.tables["element_moves"].row_count() == 0
    assert "Select a meshed node" in group.status_label.text()
