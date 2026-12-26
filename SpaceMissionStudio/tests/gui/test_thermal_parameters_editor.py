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
"""Named parameters in the thermal model editor (thermal review R12): the
Cases tab's Parameters table adds a row that validates, reads typed
cells into a parameter (name, value, unit, the fields it sets), and a
removed row leaves the model."""

import copy
import json
from pathlib import Path

import pytest

from spacemissionstudio.schema.scenario import Scenario
from spacemissionstudio.schema.thermal import ThermalParameterConfig

pytestmark = pytest.mark.requires_gui

_TEMPLATE = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates" \
    / "33_microsat_thermal.json"


def test_a_parameter_is_added_typed_and_removed(qtbot):
    """Add gives a parameter on the albedo; typed cells change its name,
    value, unit and targets; Remove takes it out of the model again."""
    from spacemissionstudio.gui.thermal_editor import ThermalGroup

    sc = Scenario.from_dict(json.loads(_TEMPLATE.read_text(encoding="utf-8"))).spacecraft[0]
    group = ThermalGroup(copy.deepcopy(sc.thermal), spacecraft_provider=lambda: sc)
    qtbot.addWidget(group)
    table = group.tables["parameters"]
    assert table.row_count() == 0
    group.add_row("parameters")
    assert group.to_config().parameters == [ThermalParameterConfig("parameter 1", 0.3, ["environment.albedo"])]
    table.set_cell(0, table.column("name"), "paint")
    table.set_cell(0, table.column("value"), "0.25")
    table.set_cell(0, table.column("unit"), "-")
    table.set_cell(0, table.column("targets"), "faces[radiator].solar_absorptance, environment.albedo")
    assert group.to_config().parameters == [ThermalParameterConfig(
        "paint", 0.25, ["faces[radiator].solar_absorptance", "environment.albedo"], "-")]
    table.set_current_row(0)
    table.remove_current()
    assert group.to_config().parameters == []
