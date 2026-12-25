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
"""The spacecraft editor's switch for facets shaded by the 3D model
(schema 21, decisions FS-1 to FS-9): it shows the spacecraft's value and
gives back what is ticked."""

import copy
from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


def _spacecraft():
    from spacemissionstudio.schema import load_scenario

    return load_scenario(next(_TEMPLATES.glob("23_*.json"))).spacecraft[0]


def test_the_shadowing_switch_shows_and_gives_back_the_value(qtbot):
    """Off for template 23 as saved; ticked, OK gives facet_shadowing true;
    a spacecraft saved with it opens ticked."""
    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog

    original = _spacecraft()
    dialog = SpacecraftEditorDialog(original)
    qtbot.addWidget(dialog)
    assert not dialog.facet_shadowing_check.isChecked()
    dialog.facet_shadowing_check.setChecked(True)
    assert dialog.to_dataclass().facet_shadowing is True

    shadowed = copy.deepcopy(original)
    shadowed.facet_shadowing = True
    again = SpacecraftEditorDialog(shadowed)
    qtbot.addWidget(again)
    assert again.facet_shadowing_check.isChecked()
    assert again.to_dataclass().facet_shadowing is True
