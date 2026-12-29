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

"""A spacecraft's ``ground_link`` in the scenario file (schema 45, decision
GL-18): it is saved only when set, a wrong one is refused with its place,
and it decides which packets a run sends, how often, and what the numbers
of a flight software program's commands are."""

import copy
from pathlib import Path

import pytest

from spacemissionstudio.ground_link.description import describe
from spacemissionstudio.ground_link.files import command_lines, packet_lines
from spacemissionstudio.ground_link.model import GroundLinkError
from spacemissionstudio.ground_link.xtce import xtce
from spacemissionstudio.schema import ScenarioValidationError, load_scenario
from spacemissionstudio.schema.ground_link import (
    CommandArgumentConfig,
    GroundLinkConfig,
    LinkPacketConfig,
    ProgramCommandConfig,
)
from spacemissionstudio.schema.migrations import MIGRATIONS
from spacemissionstudio.schema.scenario import Scenario
from spacemissionstudio.sil.contract import CommandSpec

_TEMPLATE = Path(__file__).parents[1] / "spacemissionstudio" / "scenarios" / "templates" / (
    "07_attitude_pointing_with_adcs_hardware.json")


def _scenario(link: GroundLinkConfig | None = None) -> Scenario:
    scenario = load_scenario(_TEMPLATE)
    scenario.spacecraft[0].ground_link = link
    return scenario


def _torque(**changes) -> CommandArgumentConfig:
    return CommandArgumentConfig(**{"name": "MOTOR_TORQUE", "unit": "N*m", "minimum": -0.01, "maximum": 0.01, **changes})


def test_the_block_is_saved_only_when_set_and_reads_back():
    """An empty block is not written; a full one comes back the same, without its unset fields in the file."""
    assert "ground_link" not in _scenario().to_dict()["spacecraft"][0]
    assert "ground_link" not in _scenario(GroundLinkConfig()).to_dict()["spacecraft"][0]
    link = GroundLinkConfig(5.0, [LinkPacketConfig("WHEELS", 0.0), LinkPacketConfig("SUN", sent=False)],
                            [ProgramCommandConfig("torque", [_torque(), CommandArgumentConfig("AXIS")])])
    data = _scenario(link).to_dict()
    assert data["spacecraft"][0]["ground_link"] == {
        "interval_s": 5.0,
        "packets": [{"packet": "WHEELS", "interval_s": 0.0, "sent": True}, {"packet": "SUN", "interval_s": 1.0, "sent": False}],
        "commands": [{"command": "torque", "arguments": [
            {"name": "MOTOR_TORQUE", "unit": "N*m", "minimum": -0.01, "maximum": 0.01}, {"name": "AXIS"}]}]}
    assert Scenario.from_dict(copy.deepcopy(data)).spacecraft[0].ground_link == link
    older = {"schema_version": 44, "spacecraft": [{"name": "a"}]}
    assert MIGRATIONS[44](copy.deepcopy(older)) == {**older, "schema_version": 45}


@pytest.mark.parametrize("link, message", [
    (GroundLinkConfig(-1.0), r"sat-1: ground_link.interval_s must be in \[0, 1e\+07\] s"),
    (GroundLinkConfig(packets=[LinkPacketConfig("WHEELS", float("nan"))]), r"packets\[0\].interval_s"),
    (GroundLinkConfig(packets=[LinkPacketConfig("the wheels")]), "is no packet's name"),
    (GroundLinkConfig(packets=[LinkPacketConfig("SUN", sent=1)]), "sent must be true or false"),
    (GroundLinkConfig(packets=[LinkPacketConfig("SUN"), LinkPacketConfig("SUN")]), "SUN is there more than once"),
    (GroundLinkConfig(commands=[ProgramCommandConfig("safe")]), "must have 1 to"),
    (GroundLinkConfig(commands=[ProgramCommandConfig("a b", [_torque()])]), "command 'a b' must be letters"),
    (GroundLinkConfig(commands=[ProgramCommandConfig("a", [_torque(), _torque()])]), "MOTOR_TORQUE is there more than once"),
    (GroundLinkConfig(commands=[ProgramCommandConfig("a", [_torque(name="1st")])]), "name '1st' must be letters"),
    (GroundLinkConfig(commands=[ProgramCommandConfig("a", [_torque(unit="N\n")])]), "unit must be a text"),
    (GroundLinkConfig(commands=[ProgramCommandConfig("a", [_torque(minimum=1.0)])]), "minimum 1.0 is over maximum 0.01"),
    (GroundLinkConfig(commands=[ProgramCommandConfig("a", [_torque(maximum=float("inf"))])]), "maximum must be a finite"),
])
def test_a_wrong_block_is_refused_with_its_place(link, message):
    """Each wrong value has a message that names it."""
    with pytest.raises(ScenarioValidationError, match=message):
        _scenario(link).validate()


def _described(link: GroundLinkConfig | None, program=None):
    from spacemissionstudio.engine.service import SimulationService

    scenario = _scenario(link)
    service = SimulationService(scenario, model_base_dir=str(_TEMPLATE.parent))
    service.build(initialize=False)
    return describe(service, scenario.spacecraft[0].name, program)


def test_the_block_decides_which_packets_go_out_and_how_often():
    """The interval of the block is that of each packet without its own; a packet that is not sent is not in the
    file; the others keep their APIDs; an event has no interval."""
    plain = _described(None).description
    assert {packet.interval_s for packet in plain.packets} == {1.0, None}
    found = _described(GroundLinkConfig(5.0, [LinkPacketConfig("WHEELS", 0.0), LinkPacketConfig("SUN", sent=False),
                                              LinkPacketConfig("LINK_STATUS", 60.0)]))
    intervals = {packet.name: packet.interval_s for packet in found.description.packets}
    assert "SUN" not in intervals and "SUN" not in xtce(found.description)
    assert (intervals["WHEELS"], intervals["ORBIT_AND_ATTITUDE"], intervals["LINK_STATUS"], intervals["EVENT"]) == (
        0.0, 5.0, 60.0, None)
    assert {p.name: p.apid for p in plain.packets if p.name != "SUN"} == {p.name: p.apid for p in found.description.packets}
    assert found.watches  # an eclipse is still an event, also when the packet SUN does not go out
    words = [packet_lines(packet)[0] for packet in found.description.packets]
    assert any("WHEELS, in each step: " in line for line in words) and any("EVENT, when there is one: " in line for line in words)
    for name in ("GYROS", "EVENT"):
        with pytest.raises(GroundLinkError, match=f"ground_link.packets names {name}, which this run does not have"):
            _described(GroundLinkConfig(packets=[LinkPacketConfig(name)]))


def test_the_command_table_names_a_programs_numbers():
    """The ground tool shows the names, the units and the ranges; a table that does not fit the program is refused, and
    a run without the program does not look at it."""
    program = (CommandSpec("torque", 1, ""), CommandSpec("safe", 0, ""))
    link = GroundLinkConfig(commands=[ProgramCommandConfig("torque", [_torque()])])
    description = _described(link, program).description
    torque = next(command for command in description.commands if command.name == "torque")
    assert [(a.name, a.unit, a.bounds) for a in torque.arguments] == [("MOTOR_TORQUE", "N*m", (-0.01, 0.01))]
    assert "  MOTOR_TORQUE  A number (64-bit float, -0.01 to 0.01 [N*m])" in command_lines(description)
    assert description.identifier != _described(None, program).description.identifier
    assert _described(link).description == _described(None).description
    for wrong, message in ((ProgramCommandConfig("spin", [_torque()]), "spin, which the flight software program does not take. "
                                                                       "It takes torque, safe"),
                           (ProgramCommandConfig("torque", [_torque(), CommandArgumentConfig("AXIS")]),
                            r"torque with 2 argument\(s\), but the program takes 1")):
        with pytest.raises(GroundLinkError, match=message):
            _described(GroundLinkConfig(commands=[wrong]), program)
