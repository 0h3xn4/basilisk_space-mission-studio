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

"""Tests for gui.facet_editor and its place in the spacecraft editor."""

import pytest

pytestmark = pytest.mark.requires_gui


def test_table_round_trips_facets(qtbot):
    """The facet table shows the facets it is given and gives them back."""
    from spacemissionstudio.engine.facets import box_facets
    from spacemissionstudio.gui.facet_editor import FacetTableWidget

    table = FacetTableWidget()
    qtbot.addWidget(table)
    facets = box_facets((1.2, 1.2, 1.5), 2.5, (0.0, 0.0, 1.0), (0.0, 1.5, 0.75))  # [m], [m^2]
    table.from_list(facets)
    assert table.table.rowCount() == 8
    assert table.to_list() == facets


def test_table_keeps_every_digit(qtbot):
    """A facet computed from a 3D model (here a curved face's area and a
    tilted normal) reads back exactly: the table used to write 6
    significant digits, so an open-and-OK of the spacecraft editor
    rounded 1.1929350596345136 m^2 to 1.19294. The cell shows 12
    significant digits, so floating-point noise such as 0.6400000000000001
    reads 0.64 (visual sweep VS-02), and an unedited cell still saves every
    digit. Whole numbers still show without a trailing ".0"."""
    from spacemissionstudio.gui.facet_editor import FacetTableWidget
    from spacemissionstudio.schema.scenario import FacetConfig

    facet = FacetConfig(name="dish: side 1", area_m2=1.1929350596345136,  # [m^2]
                        normal_b=[0.9238795325112867, 0.3826834323650898, 0.0],
                        location_b=[0.8125, 0.0337, -0.3], drag_coeff=3.0)  # [m], [-]
    table = FacetTableWidget()
    qtbot.addWidget(table)
    table.from_list([facet])
    assert table.to_list() == [facet]
    assert table.table.item(0, 1).text() == "1.19293505963"
    assert table.table.item(0, 4).text() == "0"


def test_float_noise_is_not_shown_and_an_edit_wins(qtbot):
    """A centre of pressure of 0.8 * 0.8 m shows "0.64", right-aligned, and
    a typed value replaces the exact one (visual sweep VS-02)."""
    from PySide6.QtCore import Qt

    from spacemissionstudio.gui.facet_editor import FacetTableWidget
    from spacemissionstudio.schema.scenario import FacetConfig

    facet = FacetConfig(name="side", area_m2=0.8 * 0.8, normal_b=[1.0, 0.0, 0.0],  # [m^2], [-]
                        location_b=[0.4, 0.0, 0.0])  # [m]
    table = FacetTableWidget()
    qtbot.addWidget(table)
    table.from_list([facet])
    cell = table.table.item(0, 1)
    assert cell.text() == "0.64"
    assert cell.textAlignment() & Qt.AlignmentFlag.AlignRight
    assert table.to_list()[0].area_m2 == 0.8 * 0.8
    cell.setText("0.5")
    assert table.to_list()[0].area_m2 == 0.5


def test_add_remove_and_a_bad_number_is_named(qtbot):
    """Add appends numbered facets, a non-number is refused naming its row and
    column, and Remove without a selection removes the last row."""
    from spacemissionstudio.gui.facet_editor import FacetTableWidget

    table = FacetTableWidget()
    qtbot.addWidget(table)
    table.add_button.click()
    table.add_button.click()
    assert [f.name for f in table.to_list()] == ["facet-1", "facet-2"]
    table.table.item(1, 1).setText("lots")
    with pytest.raises(ValueError, match="Facet row 2: Area \\[m\\^2\\] 'lots' is not a number"):
        table.to_list()
    table.remove_button.click()  # no selection: removes the last row
    assert [f.name for f in table.to_list()] == ["facet-1"]


def test_box_dialog_builds_the_box_and_array(qtbot, monkeypatch):
    """The box dialog builds the six faces and the array at the offset
    typed."""
    from PySide6.QtWidgets import QDialog

    from spacemissionstudio.gui import facet_editor

    table = facet_editor.FacetTableWidget()
    qtbot.addWidget(table)

    def accept_with_offset(dialog):
        dialog.loc_y.setValue(1.5)  # [m]
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(facet_editor.BoxFacetDialog, "exec", accept_with_offset)
    table.box_button.click()
    facets = table.to_list()
    assert len(facets) == 8
    assert facets[-1].name == "array back" and facets[-1].location_b == [0.0, 1.5, 0.75]


def test_spacecraft_dialog_keeps_its_facets_on_ok(qtbot):
    """The facet list must survive opening and accepting the spacecraft
    editor unchanged, like every other optional block."""
    from spacemissionstudio.engine.spacecraft_templates import SPACECRAFT_TEMPLATES
    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog

    config = next(t for t in SPACECRAFT_TEMPLATES if "300 kg" in t.name).build()
    dialog = SpacecraftEditorDialog(config)
    qtbot.addWidget(dialog)
    assert dialog.to_dataclass().facets == config.facets
