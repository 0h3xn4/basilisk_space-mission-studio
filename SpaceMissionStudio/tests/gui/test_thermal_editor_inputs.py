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
"""The thermal model editor shows what the solver uses and takes
structured inputs (thermal review 2026-12, slice R4): the computed C, G,
α and ε columns (TH-06); a form per conductor kind, range pickers, the
cp(T) and k(T) table editor and the case override editor (TH-07)."""

import copy
import json
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QStyleOptionViewItem

from spacemissionstudio.gui.thermal_editor import ThermalGroup
from spacemissionstudio.gui.widgets import out_of_range_boxes
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.thermal import ThermalConductorConfig, ThermalNodeConfig
from spacemissionstudio.thermal import geometry, network

_TEMPLATE = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates" \
    / "32_smallsat_design_checks.json"


@pytest.fixture
def model():
    """Template 32's spacecraft and the thermal model of test_thermal_pages (every kind of record)."""
    from test_thermal_pages import _thermal

    sc = load_scenario(_TEMPLATE).spacecraft[0]
    return sc, _thermal(sc)


def _group(qtbot, sc, thermal) -> ThermalGroup:
    group = ThermalGroup(copy.deepcopy(thermal), lambda: sc, lambda: _TEMPLATE.parent)
    qtbot.addWidget(group)
    group.refresh_computed()
    return group


def _computed(table, name: str) -> list[tuple[str, str]]:
    column = table.column(name)
    return [table.model_.computed[(row, column)] for row in range(table.row_count())]


def test_the_computed_columns_are_the_values_the_solver_uses(qtbot, model):
    """TH-06: C, G, α and ε used are the network's own values (the same
    code builds both), shown with their source on hover. The cells are
    read-only, and the section still round-trips exactly."""
    sc, thermal = model
    group = _group(qtbot, sc, thermal)
    net = network.build(sc, thermal, geometry.build(sc.model, _TEMPLATE.parent, arrays=sc.solar_arrays))
    nodes = group.tables["nodes"]
    shown = _computed(nodes, "=capacitance")
    for (text, source), value, how in zip(shown, net.capacitance_j_k, net.capacitance_how, strict=True):
        assert float(text) == pytest.approx(value, rel=5e-4) and source.endswith(how)
    conductors = group.tables["conductors"]
    for (text, source), link in zip(_computed(conductors, "=conductance"), net.conductors, strict=True):
        assert float(text) == pytest.approx(link.value, rel=5e-4) and link.how in source
    faces = group.tables["faces"]
    alphas, emissivities = _computed(faces, "=absorptance"), _computed(faces, "=emissivity")
    used = {}
    for optics in net.facets:
        facet = net_facet = geometry.build(sc.model, _TEMPLATE.parent, arrays=sc.solar_arrays).facets[optics.facet]
        entry = network._face_entry({e.name: e for e in thermal.faces}, facet.part, net_facet.face, facet.group)
        used.setdefault(entry.name, set()).add((round(optics.absorptance, 4), round(optics.emissivity, 4)))
    for row, entry in enumerate(thermal.faces):
        if entry.name not in used:  # an inner part (the battery): no outer face, and the cell says so
            assert alphas[row][0] == "—" and "No outer face" in alphas[row][1]
            continue
        (alpha, eps), = used[entry.name]
        assert float(alphas[row][0]) == pytest.approx(alpha, abs=5e-4)
        assert float(emissivities[row][0]) == pytest.approx(eps, abs=5e-4)
        assert alphas[row][1].startswith("From coating ")
    mli = next(row for row, e in enumerate(thermal.faces) if e.mli_effective_emittance)
    assert "MLI e* 0.03" in alphas[mli][1]
    index = nodes.model_.index(0, nodes.column("=capacitance"))
    assert not nodes.model_.flags(index) & Qt.ItemFlag.ItemIsEditable
    assert not nodes.model_.setData(index, "1")
    assert nodes.model_.data(index, Qt.ItemDataRole.ToolTipRole) == shown[0][1]
    assert group.to_config() == thermal


def test_a_computed_cell_says_why_it_has_no_value(qtbot, model):
    """A row that does not read, a node without mass, a material conductor
    without a sourced conductivity: the cell shows "—" and the reason."""
    sc, thermal = model
    thermal.nodes.append(ThermalNodeConfig("loose", parts=["no such part"]))
    thermal.conductors.append(ThermalConductorConfig("rod", "bus", "dish", "material", material="kapton",
                                                     length_m=0.1, section_m2=1e-4))
    group = _group(qtbot, sc, thermal)
    nodes = group.tables["nodes"]
    text, why = _computed(nodes, "=capacitance")[-1]
    assert text == "—" and "has no mass" in why
    nodes.set_cell(0, nodes.column("mass_kg"), "heavy")
    group.refresh_computed()
    text, why = _computed(nodes, "=capacitance")[0]
    assert text == "—" and why.startswith("This row does not read yet: thermal.nodes[0].mass_kg")
    text, why = _computed(group.tables["conductors"], "=conductance")[-1]
    assert text == "—" and "no sourced conductivity" in why


def test_the_computed_columns_follow_an_edit(qtbot, model):
    """An edit fills the columns again a moment later (debounced), not only on a button."""
    sc, thermal = model
    group = _group(qtbot, sc, thermal)
    nodes = group.tables["nodes"]
    nodes.set_cell(0, nodes.column("capacitance_j_k"), "1234")
    qtbot.waitUntil(lambda: _computed(nodes, "=capacitance")[0][0] == "1234", timeout=5000)
    assert _computed(nodes, "=capacitance")[0][1] == "1234 J/K: given"


def test_a_conductor_shows_only_its_kinds_inputs(qtbot, model):
    """TH-07: the table shows name, nodes, kind and G used; the form under
    it shows the selected conductor's inputs for its kind only, and an
    edit there is an edit of the record."""
    sc, thermal = model
    group = _group(qtbot, sc, thermal)
    table, form = group.tables["conductors"], group.conductor_form
    shown = [name for column, (name, _label, _kind) in enumerate(table.columns) if not table.isColumnHidden(column)]
    assert shown == ["name", "a", "b", "kind", "=conductance"]
    assert form.isHidden()
    table.set_current_row(0)  # a contact
    assert not form.isHidden() and form.pages.currentWidget() is form.kind_pages["contact"]
    area = form.fields["contact_area_m2"]
    assert area.text() == str(thermal.conductors[0].contact_area_m2)
    area.setText("0.5")
    area.editingFinished.emit()
    assert group.to_config().conductors[0].contact_area_m2 == 0.5
    group.refresh_computed()
    assert _computed(table, "=conductance")[0][0] == f"{0.5 * thermal.conductors[0].contact_coefficient_w_m2_k:.4g}"
    table.set_cell(0, table.column("kind"), "value")
    assert form.pages.currentWidget() is form.kind_pages["value"]
    table.set_current_row(table.row_count() - 1)  # the strap: material with a k(T) table
    assert form.pages.currentWidget() is form.kind_pages["material"]
    assert form.fields["conductivity_table"].text() == "Edit k(T): 2 rows..."
    assert group.field_widget(f"conductors[{table.row_count() - 1}].length_m") is form.fields["length_m"]


def test_a_range_is_picked_with_two_numbers(qtbot, model):
    """TH-07: a range cell is edited with a lowest and a highest number; a
    highest below the lowest is marked as out of range; an optional range
    can be set to none."""
    sc, thermal = model
    group = _group(qtbot, sc, thermal)
    nodes = group.tables["nodes"]
    column = nodes.column("operating_c")
    index = nodes.model_.index(0, column)
    delegate = nodes.itemDelegateForColumn(column)
    editor = delegate.createEditor(nodes.viewport(), QStyleOptionViewItem(), index)
    delegate.setEditorData(editor, index)
    assert editor.text() == nodes.cell(0, column)
    editor.set_box.setChecked(True)
    editor.low.setValue(-30.5)
    editor.high.setValue(-40.0)  # below the lowest: marked, never changed silently (HF-04)
    assert out_of_range_boxes(editor) == [editor.high] and editor.high.value() == -40.0
    editor.high.setValue(50.0)
    delegate.setModelData(editor, nodes.model_, index)
    assert group.to_config().nodes[0].operating_c == [-30.5, 50.0]
    editor.set_box.setChecked(False)
    delegate.setModelData(editor, nodes.model_, index)
    assert group.to_config().nodes[0].operating_c is None
    heat_pipes = group.tables["heat_pipes"]  # a range that must be given: no box
    pipe_editor = heat_pipes.itemDelegateForColumn(heat_pipes.column("operating_c")).createEditor(
        heat_pipes.viewport(), QStyleOptionViewItem(), heat_pipes.model_.index(0, 0))
    assert pipe_editor.set_box is None


def test_cp_and_k_tables_are_edited_as_tables_with_a_plot(qtbot, model):
    """TH-07: a JSON cell opens its table editor under the table, never a
    line of JSON; each valid table is written to the cell at once, an
    invalid one is refused with the reason."""
    sc, thermal = model
    group = _group(qtbot, sc, thermal)
    nodes = group.tables["nodes"]
    column = nodes.column("specific_heat_table")
    requested = []
    nodes.dialog_requested.connect(lambda row, col: requested.append((row, col)))
    index = nodes.model_.index(1, column)
    assert not nodes.edit(index, QAbstractItemView.EditTrigger.AnyKeyPressed, None)  # no inline JSON
    assert nodes.edit(index, QAbstractItemView.EditTrigger.DoubleClicked, None) is False
    assert requested[-1] == (1, column)
    editor = group.table_editors["nodes"]
    assert not editor.isHidden() and editor.title.text() == f"cp(T) of {nodes.cell(1, 0)}"
    assert editor.rows == []
    editor.add_row()
    assert "at least two rows" in editor.status_label.text() and nodes.cell(1, column) == ""
    editor.add_row()
    assert editor.table() == [[20.0, 900.0], [70.0, 900.0]] and not editor.plot.isHidden()
    editor.rows[1][1].setValue(950.0)
    assert json.loads(nodes.cell(1, column)) == [[20.0, 900.0], [70.0, 950.0]]
    editor.rows[1][0].setValue(10.0)  # below the row before: refused, the cell keeps the last valid table
    assert "must be above the row before" in editor.status_label.text()
    assert json.loads(nodes.cell(1, column)) == [[20.0, 900.0], [70.0, 950.0]]
    editor.rows[1][0].setValue(80.0)
    assert group.to_config().nodes[1].specific_heat_table == [[20.0, 900.0], [80.0, 950.0]]
    editor.remove_row(1)
    editor.remove_row(0)
    assert nodes.cell(1, column) == "" and group.to_config().nodes[1].specific_heat_table is None
    conductors = group.tables["conductors"]
    strap = conductors.row_count() - 1
    conductors.set_current_row(strap)
    group.conductor_form.fields["conductivity_table"].click()
    k_editor = group.table_editors["conductors"]
    assert k_editor.table() == thermal.conductors[-1].conductivity_table and k_editor.value_heading.text() == \
        "k [W/(m·K)]"


def test_a_case_s_overrides_are_picked_by_parameter_and_checked(qtbot, model):
    """TH-07: the selected case's overrides as rows (parameter by its
    label, value, the model's value); a wrong value or path is refused at
    its row and the cell keeps the last valid overrides."""
    sc, thermal = model
    group = _group(qtbot, sc, thermal)
    cases, editor = group.tables["cases"], group.case_editor
    assert editor.isHidden()
    cases.set_current_row(0)
    assert not editor.isHidden() and editor.title.text() == "Overrides of case cold (preset cold)"
    (row,) = editor.rows
    assert row.parameter.currentText() == "Environment: albedo" and row.value.text() == "0.2"
    assert row.model_value.text() == "not set (computed or the preset's)"
    added = editor.add_row("dissipations[battery-loss].power_w", 15.0)
    assert added.parameter.currentText() == "Dissipation battery-loss: power [W]" and added.model_value.text() == "5"
    assert json.loads(cases.cell(0, cases.column("overrides"))) == {"environment.albedo": 0.2,
                                                                     "dissipations[battery-loss].power_w": 15.0}
    added.value.setText("fifteen")
    added.value.textEdited.emit("fifteen")
    assert editor.status_label.text().startswith("Override 2 (Dissipation battery-loss: power [W]): 'fifteen' is "
                                                 "not a number")
    assert json.loads(cases.cell(0, cases.column("overrides")))["dissipations[battery-loss].power_w"] == 15.0
    added.parameter.setCurrentIndex(added.parameter.findData(None))  # Other parameter, by its path
    editor.parameter_picked(added)
    added.path.setText("dissipations[batery-loss].power_w")
    added.value.setText("12")
    editor.write()
    assert "has no item 'batery-loss'" in editor.status_label.text()
    added.path.setText("heaters[battery-heater].enabled")
    added.value.setText("no")
    editor.write()
    assert group.to_config().cases[0].overrides == {"environment.albedo": 0.2, "heaters[battery-heater].enabled": False}
    editor.remove_row(added)
    editor.remove_row(editor.rows[0])
    assert group.to_config().cases[0].overrides == {}


def test_the_case_editor_names_parameters_as_the_studies_do():
    """One name per parameter: the case editor's label of each parameter a
    study varies is the Studies picker's; it lists those and more."""
    from spacemissionstudio.gui.thermal_case_editor import case_parameters, override_label
    from spacemissionstudio.gui.thermal_widget import parameter_text
    from spacemissionstudio.thermal.sweeps import default_parameters
    from test_thermal_pages import _thermal

    thermal = _thermal(load_scenario(_TEMPLATE).spacecraft[0])
    listed = case_parameters(thermal)
    for path in default_parameters(thermal):
        assert path in listed and override_label(path) == parameter_text(path)
    assert "heaters[battery-heater].on_c" in listed and override_label("heaters[battery-heater].on_c") == \
        "Heater battery-heater: on below [°C]"
    assert "conductors[strap].length_m" in listed and "conductors[strap].contact_area_m2" not in listed
