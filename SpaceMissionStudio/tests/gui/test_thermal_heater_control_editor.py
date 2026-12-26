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
"""Dissipation profiles and heater control in the thermal model editor
(thermal review R7): the Heat loads tables show and read a profile
(kind, factors, table, repeat) and a heater's control (thermostat node,
backup, failure, duty, set points by mode); blank cells keep the model as
it was; a cell that does not read is refused with its place."""

import copy
import json
from pathlib import Path

import pytest

from spacemissionstudio.schema.scenario import Scenario
from spacemissionstudio.schema.thermal import ThermalHeaterControlConfig, ThermalProfileConfig

pytestmark = pytest.mark.requires_gui

_TEMPLATE = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates" \
    / "33_microsat_thermal.json"


def _group(qtbot):
    from spacemissionstudio.gui.thermal_editor import ThermalGroup

    sc = Scenario.from_dict(json.loads(_TEMPLATE.read_text(encoding="utf-8"))).spacecraft[0]
    group = ThermalGroup(copy.deepcopy(sc.thermal), spacecraft_provider=lambda: sc)
    qtbot.addWidget(group)
    return group, sc.thermal


def test_blank_control_and_profile_cells_keep_the_model(qtbot):
    """Template 33 has no profile and no control: the new columns are
    blank and the model reads back unchanged."""
    group, thermal = _group(qtbot)
    assert set(group.tables["heaters"].column_texts("control.failure")) <= {""}
    assert set(group.tables["dissipations"].column_texts("profile.kind")) <= {""}
    assert group.to_config() == thermal


def test_profile_and_control_cells_round_trip(qtbot):
    """Typed cells become a profile and a control; the model shows them
    back as typed; the choices offer the kinds, the nodes and the
    failures."""
    group, thermal = _group(qtbot)
    dissipations, heaters = group.tables["dissipations"], group.tables["heaters"]
    assert dissipations.row_count() and heaters.row_count()
    dissipations.set_cell(0, dissipations.column("profile.kind"), "table")
    dissipations.set_cell(0, dissipations.column("profile.table"), "0:1, 300:0.5")
    dissipations.set_cell(0, dissipations.column("profile.repeat_s"), "600")
    heaters.set_cell(0, heaters.column("control.sensor_node"), thermal.nodes[0].name)
    heaters.set_cell(0, heaters.column("control.backup_c"), "40, 45")
    heaters.set_cell(0, heaters.column("control.failure"), "stuck_closed")
    heaters.set_cell(0, heaters.column("control.duty"), "0.5")
    heaters.set_cell(0, heaters.column("control.mode_c"), "target=10/15")
    config = group.to_config()
    assert config.dissipations[0].profile == ThermalProfileConfig("table", table=[[0.0, 1.0], [300.0, 0.5]],
                                                                  repeat_s=600.0)
    assert config.heaters[0].control == ThermalHeaterControlConfig(thermal.nodes[0].name, [40.0, 45.0],
                                                                   "stuck_closed", 0.5, {"target": [10.0, 15.0]})
    group.set_config(config)
    assert heaters.column_texts("control.mode_c")[0] == "target=10/15"
    assert dissipations.column_texts("profile.table")[0] == "0:1, 300:0.5"
    choices = dissipations.itemDelegateForColumn(dissipations.column("profile.kind"))._choices(0)
    assert choices == ["", "table", "eclipse", "modes", "contacts"]
    failures = heaters.itemDelegateForColumn(heaters.column("control.failure"))._choices(0)
    assert failures == ["", "stuck_closed", "stuck_open"]


def test_a_factor_without_a_kind_or_a_bad_cell_is_refused(qtbot):
    """Factors with a blank Profile, or a set point cell without on/off,
    is refused naming the cell."""
    group, _thermal = _group(qtbot)
    dissipations, heaters = group.tables["dissipations"], group.tables["heaters"]
    dissipations.set_cell(0, dissipations.column("profile.factors"), "eclipse=0")
    with pytest.raises(ValueError, match="profile.factors: choose a Profile too"):
        group.to_config()
    dissipations.set_cell(0, dissipations.column("profile.factors"), "")
    heaters.set_cell(0, heaters.column("control.mode_c"), "target=10")
    with pytest.raises(ValueError, match="control.mode_c: 'target=10' is not 'mode=on/off'"):
        group.to_config()
