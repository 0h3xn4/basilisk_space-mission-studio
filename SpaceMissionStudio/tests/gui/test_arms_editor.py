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
"""The spacecraft editor's tables of arms and booms (schema 39, decisions
MB-1 to MB-8): segments survive opening and OK with every digit, inertia
and moves read as they are typed, a bad cell is named, and moving the
origin moves the segments."""

import pytest

pytestmark = pytest.mark.requires_gui


def _spacecraft(**changes):
    from spacemissionstudio.schema.scenario import (HingedSegmentConfig, OrbitIC, SlidingSegmentConfig,
                                                    SpacecraftConfig)

    values = dict(
        name="arm-sat",
        orbit=OrbitIC(type="cartesian", position_km=[7000, 0, 0], velocity_km_s=[0, 7.5, 0]),
        dry_mass_kg=300.0,  # [kg]
        hinged_segments=[
            HingedSegmentConfig("shoulder", mass_kg=0.0, inertia_kg_m2=[0.0] * 9, joint_position_b_m=[0.5, 0.0, 0.0],
                                joint_axis_b=[0.0, 0.0, 1.0], moves=[[10.0, 60.0], [100.0, 0.0]]),
            HingedSegmentConfig("upper", attached_to="shoulder", mass_kg=4.123456789, joint_position_b_m=[0.5, 0.0, 0.0],
                                center_of_mass_b_m=[1.0, 0.0, 0.0],
                                inertia_kg_m2=[0.02, 0.01, 0.0, 0.01, 0.4, 0.0, 0.0, 0.0, 0.4]),
        ],
        sliding_segments=[SlidingSegmentConfig("mast", mass_kg=2.0, moves=[[5.0, 0.8]], drive="spring",
                                               latch_frequency_hz=0.3123456789, latch_damping_ratio=0.01,
                                               cell_area_m2=0.8, cell_normal_b=[0.0, 1.0, 0.0],
                                               cells_covered_until_move=True)],
    )
    values.update(changes)
    return SpacecraftConfig(**values)


def _open(qtbot, spacecraft, **options):
    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog

    dialog = SpacecraftEditorDialog(spacecraft, **options)
    qtbot.addWidget(dialog)
    return dialog


def _cell(widget, row: int, header: str):
    table = widget.table
    column = next(k for k in range(table.columnCount()) if table.horizontalHeaderItem(k).text() == header)
    return table.item(row, column)


def test_segments_come_back_unchanged_and_read_as_typed(qtbot):
    """OK gives back every segment with every digit; the tables show the
    inertia as three numbers when it has no products, and the moves as
    times with their targets."""
    original = _spacecraft()
    dialog = _open(qtbot, original)
    again = dialog.to_dataclass()
    assert again.hinged_segments == original.hinged_segments
    assert again.sliding_segments == original.sliding_segments
    inertia, moves = "Inertia [kg*m^2] (Ixx, Iyy, Izz)", "Moves (s: °; ...)"
    assert _cell(dialog.hinged_segment_table, 0, inertia).text() == "0, 0, 0"
    assert _cell(dialog.hinged_segment_table, 1, inertia).text() == "0.02, 0.01, 0, 0.01, 0.4, 0, 0, 0, 0.4"
    assert _cell(dialog.hinged_segment_table, 0, moves).text() == "10: 60; 100: 0"


@pytest.mark.parametrize("header, text, problem", [
    ("Moves (s: °; ...)", "10, 60", "must be time: target"),
    ("Inertia [kg*m^2] (Ixx, Iyy, Izz)", "1, 2", "must be Ixx, Iyy, Izz"),
    ("Joint at [m] (x, y, z)", "1, 2", "must be three numbers"),
    ("Mass [kg]", "heavy", "is not a number"),
    ("Moved by", "rope", "must be motor or spring"),
    ("Cells covered until the move", "maybe", "must be yes or no"),
])
def test_a_bad_cell_is_named(qtbot, header, text, problem):
    """The form's error names the table, the row, the column and the text."""
    dialog = _open(qtbot, _spacecraft())
    _cell(dialog.hinged_segment_table, 1, header).setText(text)
    with pytest.raises(ValueError, match="Hinged segment row 2: ") as raised:
        dialog.to_dataclass()
    assert header in str(raised.value) and repr(text) in str(raised.value) and problem in str(raised.value)


def test_the_table_has_a_word_for_every_drive():
    """Each drive of the schema can be chosen in the Moved by column."""
    from spacemissionstudio.gui import arms_editor
    from spacemissionstudio.schema.arms import DRIVES

    assert tuple(arms_editor._DRIVE_TEXT) == DRIVES


def test_a_typed_cell_and_a_new_row_go_into_the_spacecraft(qtbot):
    """Typed moves, inertia and the name of the segment that carries it are
    read in both tables, and an added row is a valid segment."""
    dialog = _open(qtbot, _spacecraft())
    _cell(dialog.sliding_segment_table, 0, "Moves (s: m; ...)").setText("5: 0.8; 60: 0.2")
    _cell(dialog.sliding_segment_table, 0, "Moved by").setText("motor")
    _cell(dialog.sliding_segment_table, 0, "Latch [Hz]").setText("0")
    _cell(dialog.sliding_segment_table, 0, "Inertia [kg*m^2] (Ixx, Iyy, Izz)").setText("0.1, 0.2, 0.25")
    dialog.sliding_segment_table.add_button.click()
    _cell(dialog.sliding_segment_table, 1, "Attached to").setText("mast")
    _cell(dialog.hinged_segment_table, 0, "Mass [kg]").setText("1.5")  # on its own, it needs a mass and an inertia
    _cell(dialog.hinged_segment_table, 0, "Inertia [kg*m^2] (Ixx, Iyy, Izz)").setText("0.1, 0.1, 0.1")
    _cell(dialog.hinged_segment_table, 1, "Attached to").setText("")
    _cell(dialog.hinged_segment_table, 1, "Moves (s: °; ...)").setText("20: -30")
    _cell(dialog.hinged_segment_table, 1, "Inertia [kg*m^2] (Ixx, Iyy, Izz)").setText("0.1, 0.2, 0.25")
    sc = dialog.to_dataclass()
    mast, added = sc.sliding_segments
    assert mast.moves == [[5.0, 0.8], [60.0, 0.2]]
    assert mast.inertia_kg_m2 == [0.1, 0.0, 0.0, 0.0, 0.2, 0.0, 0.0, 0.0, 0.25]
    assert added.name == "mast-2" and added.moves == [] and added.attached_to == "mast"
    upper = sc.hinged_segments[1]
    assert upper.attached_to == "" and upper.moves == [[20.0, -30.0]]
    assert upper.inertia_kg_m2 == [0.1, 0.0, 0.0, 0.0, 0.2, 0.0, 0.0, 0.0, 0.25]


def test_an_orbit_only_spacecraft_has_no_segments(qtbot):
    """The group is hidden in an orbit-only scenario, and OK drops the segments."""
    dialog = _open(qtbot, _spacecraft(), simulation_mode="orbit_only")
    dialog.build_sections()
    assert dialog.arms_group.isHidden()
    sc = dialog.to_dataclass()
    assert sc.hinged_segments == [] and sc.sliding_segments == []


def test_moving_the_origin_moves_the_segments():
    """Joints and centers of mass keep their place in space."""
    from spacemissionstudio.model3d.origin import move_spacecraft_origin

    sc = _spacecraft()
    assert "3 arm or boom segment(s)" in move_spacecraft_origin(sc, [0.0, 0.0, 0.1])
    assert sc.hinged_segments[1].joint_position_b_m == [0.5, 0.0, -0.1]
    assert sc.hinged_segments[1].center_of_mass_b_m == [1.0, 0.0, -0.1]
    assert sc.sliding_segments[0].center_of_mass_b_m == [0.0, 0.0, -0.1]
