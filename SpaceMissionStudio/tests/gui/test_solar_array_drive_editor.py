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
"""The spacecraft editor's solar array drive columns (schema 11, decision
SAD-1): a drive survives opening and OK, reads in words, and a bad drive
cell is named."""

import pytest

pytestmark = pytest.mark.requires_gui


def _spacecraft():
    from spacemissionstudio.schema.scenario import OrbitIC, SolarArrayConfig, SpacecraftConfig

    return SpacecraftConfig(
        name="drive-sat",
        orbit=OrbitIC(type="cartesian", position_km=[7000, 0, 0], velocity_km_s=[0, 7.5, 0]),
        dry_mass_kg=300.0,  # [kg]
        solar_arrays=[
            SolarArrayConfig("wing+y", 8.0, 2.4, 1.0, [0.0, 0.6, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0],
                             0.2, 0.005, drive="sun_tracking", drive_max_rate_deg_s=0.25),
            SolarArrayConfig("wing-y", 8.0, 2.4, 1.0, [0.0, -0.6, 0.0], [0.0, -1.0, 0.0], [0.0, 0.0, 1.0],
                             0.2, 0.005, drive_initial_angle_deg=-30.0),
        ],
    )


def _column(header: str) -> int:
    from spacemissionstudio.gui import solar_array_editor

    return [h for h, _, _ in solar_array_editor._COLUMNS].index(header)


def test_the_drive_comes_back_unchanged_and_reads_in_words(qtbot):
    """Both arrays keep their drive, rate and angle; the table says
    "Sun tracking" and "fixed", not the file's identifiers."""
    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog

    original = _spacecraft()
    dialog = SpacecraftEditorDialog(original)
    qtbot.addWidget(dialog)
    assert dialog.to_dataclass().solar_arrays == original.solar_arrays
    table = dialog.solar_array_table.table
    assert table.item(0, _column("Drive")).text() == "Sun tracking"
    assert table.item(1, _column("Drive")).text() == "fixed"
    assert table.item(1, _column("Drive initial angle [deg]")).text() == "-30"


def test_a_bad_drive_is_named_and_the_identifier_is_accepted(qtbot):
    """A drive that is neither is refused with its row; "sun_tracking" as
    the file writes it is taken too; a new row is fixed at angle 0."""
    from PySide6.QtWidgets import QTableWidgetItem

    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog

    dialog = SpacecraftEditorDialog(_spacecraft())
    qtbot.addWidget(dialog)
    table = dialog.solar_array_table.table
    table.setItem(1, _column("Drive"), QTableWidgetItem("spinning"))
    with pytest.raises(ValueError, match="Solar array row 2: Drive 'spinning' must be fixed or Sun tracking"):
        dialog.to_dataclass()
    table.setItem(1, _column("Drive"), QTableWidgetItem("sun_tracking"))
    assert dialog.to_dataclass().solar_arrays[1].drive == "sun_tracking"
    dialog.solar_array_table.add_button.click()
    added = dialog.to_dataclass().solar_arrays[-1]
    assert not added.has_drive and added.drive_max_rate_deg_s == 0.5


def test_the_words_cover_every_drive():
    """Each drive the schema knows has its words in the table."""
    from spacemissionstudio.gui import solar_array_editor
    from spacemissionstudio.schema.scenario import SOLAR_ARRAY_DRIVES

    assert set(solar_array_editor._DRIVE_TEXT) == set(SOLAR_ARRAY_DRIVES)


def test_end_stops_the_second_axis_and_the_drive_power_come_back_unchanged(qtbot):
    """Each stop has its own column (empty for none), the two-axis drive
    reads in words, and its limit, tip and power round-trip; a stop that is
    not a number is named with its row."""
    from PySide6.QtWidgets import QTableWidgetItem

    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog

    original = _spacecraft()
    original.solar_arrays[0].drive_min_angle_deg, original.solar_arrays[0].drive_max_angle_deg = -90.0, 135.0
    original.solar_arrays[0].drive_power_w = 4.5
    original.solar_arrays[1].drive = "sun_tracking_two_axis"
    original.solar_arrays[1].drive_elevation_limit_deg = 45.0
    original.solar_arrays[1].drive_initial_elevation_deg = 10.0
    dialog = SpacecraftEditorDialog(original)
    qtbot.addWidget(dialog)
    assert dialog.to_dataclass().solar_arrays == original.solar_arrays
    table = dialog.solar_array_table.table
    assert table.item(0, _column("Min stop [deg]")).text() == "-90"
    assert table.item(0, _column("Max stop [deg]")).text() == "135"
    assert table.item(1, _column("Min stop [deg]")).text() == ""
    assert table.item(1, _column("Drive")).text() == "Sun tracking (two axes)"
    assert table.item(0, _column("Drive power [W]")).text() == "4.5"
    table.setItem(0, _column("Max stop [deg]"), QTableWidgetItem("135 deg"))
    with pytest.raises(ValueError, match="Solar array row 1: Max stop \\[deg\\] '135 deg' is not a number"):
        dialog.to_dataclass()
