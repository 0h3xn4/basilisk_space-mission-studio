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
"""Tests for gui.ground_station_editor."""

import pytest
from controls import press_ok  # OK through its button (audit CQ-10)

pytestmark = pytest.mark.requires_gui


def test_dialog_default(qtbot):
    """A new ground station is gs-1 with the schema's defaults: a 10 deg
    mask, a 0 dBi antenna and 290 K noise, the same station a file without
    these fields gives (transparency audit 3.9: the GUI gave 45 dBi)."""
    from spacemissionstudio.gui.ground_station_editor import GroundStationEditorDialog
    from spacemissionstudio.schema.scenario import GroundStationConfig

    dialog = GroundStationEditorDialog()
    qtbot.addWidget(dialog)
    gs = dialog.to_dataclass()
    assert gs.name == "gs-1"
    assert gs.min_elevation_deg == 10.0
    assert gs.rx_antenna_gain_dbi == 0.0
    assert gs.system_noise_temp_k == 290.0
    assert gs == GroundStationConfig(name="gs-1", latitude_deg=0.0, longitude_deg=0.0)


def test_dialog_round_trips_rf_link_fields(qtbot):
    """A station's antenna gain and noise temperature come back from the
    dialog."""
    from spacemissionstudio.gui.ground_station_editor import GroundStationEditorDialog
    from spacemissionstudio.schema.scenario import GroundStationConfig

    existing = GroundStationConfig(name="gs-existing", latitude_deg=10.0, longitude_deg=20.0,
                                    rx_antenna_gain_dbi=50.0, system_noise_temp_k=600.0)
    dialog = GroundStationEditorDialog(config=existing)
    qtbot.addWidget(dialog)
    got = dialog.to_dataclass()
    assert got.rx_antenna_gain_dbi == 50.0
    assert got.system_noise_temp_k == 600.0


def test_dialog_rejects_out_of_range_latitude(qtbot):
    """A latitude of 999 deg is kept by the box, shown as 90 and refused when
    the dialog is read."""
    from spacemissionstudio.gui.ground_station_editor import GroundStationEditorDialog

    dialog = GroundStationEditorDialog()
    qtbot.addWidget(dialog)
    # The box keeps a value set outside its [-90, 90] range (never changed
    # silently; gui/widgets.py) and shows 90; the dataclass refuses it, so
    # an out-of-range latitude never reaches the scenario.
    dialog.lat_deg.setValue(999.0)  # [deg]
    assert dialog.lat_deg.out_of_range_value() == 999.0 and float(dialog.lat_deg.cleanText()) == 90.0  # [deg]
    with pytest.raises(ValueError, match="latitude_deg must be in"):
        dialog.to_dataclass()


def test_list_widget_round_trip(qtbot):
    """The station list shows the stations it is given and gives them back."""
    from spacemissionstudio.gui.ground_station_editor import GroundStationListWidget
    from spacemissionstudio.schema.scenario import GroundStationConfig

    lw = GroundStationListWidget()
    qtbot.addWidget(lw)
    lw.from_list([GroundStationConfig(name="svalbard", latitude_deg=78.23, longitude_deg=15.38)])
    assert lw.list_widget.count() == 1
    assert lw.to_list()[0].name == "svalbard"


def test_list_widget_add_via_dialog(qtbot, monkeypatch):
    """An added station is listed, selected and shown in a toast."""
    from PySide6.QtWidgets import QDialog

    from spacemissionstudio.gui.ground_station_editor import GroundStationEditorDialog, GroundStationListWidget

    lw = GroundStationListWidget()
    qtbot.addWidget(lw)

    def fake_exec(self):
        self.name_edit.setText("boulder")
        self.lat_deg.setValue(40.0)
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(GroundStationEditorDialog, "exec", fake_exec)
    lw.add_button.click()
    assert lw.to_list()[0].name == "boulder"
    assert lw.to_list()[0].latitude_deg == 40.0
    assert lw.list_widget.currentRow() == 0
    toasts = getattr(lw.window(), "_spacemissionstudio_active_toasts", [])
    assert any("boulder" in t.text() for t in toasts)


def test_dialog_name_field_shows_inline_error_on_duplicate(qtbot):
    """A name another station has marks the field as an error; a free name
    clears it."""
    from spacemissionstudio.gui.ground_station_editor import GroundStationEditorDialog

    dialog = GroundStationEditorDialog(other_names=["gs-1", "gs-2"])
    qtbot.addWidget(dialog)

    dialog.name_edit.setText("gs-2")
    assert dialog.name_edit.property("state") == "error"

    dialog.name_edit.setText("gs-3")
    assert dialog.name_edit.property("state") != "error"


def test_dialog_accept_blocks_and_keeps_dialog_open_on_duplicate_name(qtbot):
    """Regression guard for the same data-loss UX bug fixed in
    SpacecraftEditorDialog -- see that dialog's own test of the same
    name for the full explanation.
    """
    from spacemissionstudio.gui.ground_station_editor import GroundStationEditorDialog

    dialog = GroundStationEditorDialog(other_names=["gs-1"])
    qtbot.addWidget(dialog)
    dialog.name_edit.setText("gs-1")

    press_ok(dialog)

    assert dialog.result() == 0
    assert dialog.name_edit.property("state") == "error"


def test_list_widget_remove_shows_a_toast(qtbot):
    """Removing a station shows a toast naming it."""
    from spacemissionstudio.gui.ground_station_editor import GroundStationListWidget
    from spacemissionstudio.schema.scenario import GroundStationConfig

    lw = GroundStationListWidget()
    qtbot.addWidget(lw)
    lw.from_list([GroundStationConfig(name="svalbard", latitude_deg=78.23, longitude_deg=15.38)])
    lw.list_widget.setCurrentRow(0)

    lw.remove_button.click()

    toasts = getattr(lw.window(), "_spacemissionstudio_active_toasts", [])
    assert any("svalbard" in t.text() and "Removed" in t.text() for t in toasts)


def test_dialog_resizes_to_its_own_sizehint_on_construction(qtbot):
    """See test_constellation_dialog.py's identical test for why."""
    from spacemissionstudio.gui.ground_station_editor import GroundStationEditorDialog

    dialog = GroundStationEditorDialog()
    qtbot.addWidget(dialog)

    assert dialog.size() == dialog.sizeHint()
