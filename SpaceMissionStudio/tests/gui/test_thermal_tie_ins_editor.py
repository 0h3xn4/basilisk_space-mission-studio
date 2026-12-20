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
"""The thermal tie-ins in the thermal model editor (thermal review R14):
a dissipation offers the wheel motors with a motor-thermal model beside
the power-budget loads, the Heat loads tab has a Thermal sensors list
whose Add puts a free thermal sensor on the first node (or says why it
cannot), and the section round-trips with them."""

import copy
import json
from pathlib import Path

import pytest
from PySide6.QtWidgets import QPushButton

from spacemissionstudio.schema.scenario import Scenario

pytestmark = pytest.mark.requires_gui

_TEMPLATE = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates" \
    / "33_microsat_thermal.json"
_MOTOR = {"motor_thermal_initial_temp_c": 20.0, "motor_thermal_efficiency": 0.6,
          "motor_thermal_ambient_resistance_w_c": 2.0, "motor_thermal_heat_capacity_j_c": 150.0}
_SENSOR = {"name": "therm-1", "kind": "thermal", "params": {
    "nHat_B": [0.0, 0.0, 1.0], "area_m2": 0.05, "absorptivity": 0.25, "emissivity": 0.34}}


def _spacecraft(sensor: bool = True):
    data = json.loads(_TEMPLATE.read_text(encoding="utf-8"))
    sc = data["spacecraft"][0]
    next(a for a in sc["actuators"] if a["name"] == "rw-x")["params"].update(_MOTOR)
    if sensor:
        sc["sensors"].append(copy.deepcopy(_SENSOR))
    return Scenario.from_dict(data).spacecraft[0]


def _group(qtbot, sc):
    from spacemissionstudio.gui.thermal_editor import ThermalGroup

    group = ThermalGroup(copy.deepcopy(sc.thermal), spacecraft_provider=lambda: sc)
    qtbot.addWidget(group)
    return group


def _choices(table, field: str) -> list:
    column = [name for name, _label, _kind in table.columns].index(field)
    return table.itemDelegateForColumn(column)._choices(0)


def _button(group, text: str) -> QPushButton:
    return next(b for b in group.findChildren(QPushButton) if b.text() == text)


def test_a_dissipation_offers_the_wheel_motor_and_a_sensor_reads_a_node(qtbot):
    """The source list holds wheel:rw-x (rw-x has a motor-thermal model)
    after the power-budget loads; Add sensor puts therm-1 on the first
    node; the model it gives holds the sensor; a second Add says every
    thermal sensor already reads a node."""
    sc = _spacecraft()
    group = _group(qtbot, sc)
    assert group.tables["sensors"].row_count() == 0
    assert _choices(group.tables["dissipations"], "source")[-1] == "wheel:rw-x"
    assert _choices(group.tables["sensors"], "name") == ["therm-1"]
    qtbot.mouseClick(_button(group, "Add sensor"), qtbot_button())
    assert group.tables["sensors"].column_texts("name") == ["therm-1"]
    assert group.tables["sensors"].column_texts("node") == [sc.thermal.nodes[0].name]
    config = group.to_config()
    assert [(s.name, s.node) for s in config.sensors] == [("therm-1", sc.thermal.nodes[0].name)]
    qtbot.mouseClick(_button(group, "Add sensor"), qtbot_button())
    assert "already reads a node" in group.status_label.text()


def test_add_sensor_says_why_without_a_thermal_sensor(qtbot):
    """A spacecraft without a thermal sensor: Add sensor adds nothing and
    the status line says to give it one."""
    group = _group(qtbot, _spacecraft(sensor=False))
    qtbot.mouseClick(_button(group, "Add sensor"), qtbot_button())
    assert group.tables["sensors"].row_count() == 0
    assert "give the spacecraft a thermal sensor" in group.status_label.text()


def qtbot_button():
    from PySide6.QtCore import Qt

    return Qt.MouseButton.LeftButton
