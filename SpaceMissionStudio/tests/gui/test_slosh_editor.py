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
"""The spacecraft editor's Propellant slosh table (schema 19, decisions
SL-1 to SL-6): modes survive opening and OK, the model reads in words, a
bad cell is named, and moving the origin moves the modes."""

import pytest

pytestmark = pytest.mark.requires_gui


def _spacecraft():
    from spacemissionstudio.schema.scenario import OrbitIC, SloshConfig, SpacecraftConfig

    return SpacecraftConfig(
        name="slosh-sat",
        orbit=OrbitIC(type="cartesian", position_km=[7000, 0, 0], velocity_km_s=[0, 7.5, 0]),
        dry_mass_kg=300.0,  # [kg]
        slosh=[
            SloshConfig("fuel", mass_kg=12.0, position_b_m=[0.0, 0.0, 0.3], axis_b=[1.0, 0.0, 0.0],
                        frequency_hz=0.15, damping_ratio=0.002, initial_displacement_m=0.01),
            SloshConfig("ox", model="pendulum", mass_kg=8.0, position_b_m=[0.0, 0.0, -0.3],
                        axis_b=[0.0, 0.0, -1.0], length_m=0.12, damping_n_s_m=0.3),
        ],
    )


def _column(header: str) -> int:
    from spacemissionstudio.gui import slosh_editor

    return [h for h, _, _ in slosh_editor._COLUMNS].index(header)


def test_slosh_modes_come_back_unchanged_and_read_in_words(qtbot):
    """The spacecraft form's slosh table gives back the modes unchanged and shows each model in
    words."""
    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog

    original = _spacecraft()
    dialog = SpacecraftEditorDialog(original)
    qtbot.addWidget(dialog)
    assert dialog.to_dataclass().slosh == original.slosh
    table = dialog.slosh_table.table
    assert table.item(0, _column("Model")).text() == "spring-mass"
    assert table.item(1, _column("Model")).text() == "pendulum"


def test_a_bad_slosh_cell_is_named_and_a_new_row_is_valid(qtbot):
    """A bad cell in the slosh table is named in the form's error, and a new row starts valid."""
    from PySide6.QtWidgets import QTableWidgetItem

    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog

    dialog = SpacecraftEditorDialog(_spacecraft())
    qtbot.addWidget(dialog)
    table = dialog.slosh_table.table
    table.setItem(1, _column("Model"), QTableWidgetItem("wave"))
    with pytest.raises(ValueError, match="Slosh row 2: Model 'wave' must be spring-mass or pendulum"):
        dialog.to_dataclass()
    table.setItem(1, _column("Model"), QTableWidgetItem("pendulum"))
    table.setItem(0, _column("Axis (x, y, z)"), QTableWidgetItem("1, 0"))
    with pytest.raises(ValueError, match="Slosh row 1: Axis"):
        dialog.to_dataclass()
    table.setItem(0, _column("Axis (x, y, z)"), QTableWidgetItem("1, 0, 0"))
    dialog.slosh_table.add_button.click()
    added = dialog.to_dataclass().slosh[-1]
    assert added.name == "tank-3" and added.model == "spring_mass"


def test_the_words_cover_every_model_and_the_origin_moves_the_modes():
    """Every slosh model has words, and moving the spacecraft origin moves the slosh positions."""
    from spacemissionstudio.gui import slosh_editor
    from spacemissionstudio.model3d.origin import move_spacecraft_origin
    from spacemissionstudio.schema.scenario import SLOSH_MODELS

    assert set(slosh_editor.MODEL_TEXT) == set(SLOSH_MODELS)
    sc = _spacecraft()
    moved = move_spacecraft_origin(sc, [0.0, 0.0, 0.1])
    assert "2 slosh mode(s)" in moved
    assert sc.slosh[0].position_b_m == [0.0, 0.0, 0.2]
