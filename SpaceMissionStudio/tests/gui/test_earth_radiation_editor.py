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
"""The spacecraft editor's switch for the Earth's albedo and infrared
pressure (schema 34, decisions ERP-1 to ERP-8): it shows the spacecraft's
value and gives back what is ticked."""

import copy
from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


def _spacecraft():
    from spacemissionstudio.schema import load_scenario

    return load_scenario(next(_TEMPLATES.glob("22_*.json"))).spacecraft[0]


def test_the_earth_radiation_switch_shows_and_gives_back_the_value(qtbot):
    """Off for template 22 as saved; ticked, OK gives
    earth_radiation_pressure true; a spacecraft saved with it opens ticked."""
    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog

    original = _spacecraft()
    dialog = SpacecraftEditorDialog(original)
    qtbot.addWidget(dialog)
    assert not dialog.earth_radiation_pressure_check.isChecked()
    dialog.earth_radiation_pressure_check.setChecked(True)
    assert dialog.to_dataclass().earth_radiation_pressure is True

    pushed = copy.deepcopy(original)
    pushed.earth_radiation_pressure = True
    again = SpacecraftEditorDialog(pushed)
    qtbot.addWidget(again)
    assert again.earth_radiation_pressure_check.isChecked()
    assert again.to_dataclass().earth_radiation_pressure is True
