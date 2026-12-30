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

"""A spacecraft's block ``cfs`` in the scenario file (schema 47, decision
CFS-19): it is saved only when set, only with what differs from the sample
mission of cFS, and a wrong one is refused with its place."""

import copy

import pytest

from spacemissionstudio import api
from spacemissionstudio.schema import ScenarioValidationError
from spacemissionstudio.schema.cfs import CfsConfig, CfsMessageConfig, CfsMissionConfig
from spacemissionstudio.schema.migrations import MIGRATIONS
from spacemissionstudio.schema.scenario import Scenario


def _scenario(config: CfsConfig | None = None) -> Scenario:
    scenario = api.load(api.template("07_attitude_pointing_with_adcs_hardware"))
    scenario.spacecraft[0].cfs = config
    return scenario


def test_the_block_is_saved_only_when_set_and_reads_back():
    """An empty block is not written; a full one comes back the same, without its unset fields in the file."""
    assert "cfs" not in _scenario().to_dict()["spacecraft"][0]
    assert "cfs" not in _scenario(CfsConfig()).to_dict()["spacecraft"][0]
    config = CfsConfig(0.5, "0x0B00", "0x1B00", CfsMissionConfig("2000-01-01T00:00:00", "UTC"),
                       [CfsMessageConfig("wheels", "0x0C01", 0.0), CfsMessageConfig("sun", sent=False)])
    data = _scenario(config).to_dict()
    assert data["spacecraft"][0]["cfs"] == {
        "interval_s": 0.5, "telemetry_base": "0x0B00", "command_base": "0x1B00",
        "mission": {"epoch": "2000-01-01T00:00:00", "time_scale": "UTC"},
        "messages": [{"message": "wheels", "id": "0x0C01", "interval_s": 0.0}, {"message": "sun", "sent": False}]}
    assert Scenario.from_dict(copy.deepcopy(data)).spacecraft[0].cfs == config
    older = {"schema_version": 46, "spacecraft": [{"name": "a"}]}
    assert MIGRATIONS[46](copy.deepcopy(older)) == {**older, "schema_version": 47}


@pytest.mark.parametrize("config, message", [
    (CfsConfig(-1.0), r"sat-1: cfs.interval_s must be in \[0, 1e\+07\] s"),
    (CfsConfig(telemetry_base="0x1A00"), "cfs.telemetry_base '0x1A00' must be a message ID of cFS for telemetry, from 0x0800"),
    (CfsConfig(telemetry_base="2560"), "must be a message ID"),
    (CfsConfig(command_base="0x1A05"), "command_base must end with 00, for example 0x1A00"),
    (CfsConfig(mission=CfsMissionConfig("yesterday")), "mission.epoch 'yesterday' must be a date and time"),
    (CfsConfig(mission=CfsMissionConfig(epoch="1980-01-01T00:00:00Z")), "must be a date and time such as"),
    (CfsConfig(mission=CfsMissionConfig(time_scale="GPS")), "time_scale must be one of TAI, UTC"),
    (CfsConfig(mission=CfsMissionConfig(leap_seconds=-1)), "leap_seconds must be a whole number"),
    (CfsConfig(messages=[CfsMessageConfig("a wheel")]), r"messages\[0\].message 'a wheel' is no port"),
    (CfsConfig(messages=[CfsMessageConfig("a", "0x1B00")]), r"messages\[0\].id '0x1B00' must be a message ID"),
    (CfsConfig(messages=[CfsMessageConfig("a", interval_s=float("nan"))]), r"messages\[0\].interval_s"),
    (CfsConfig(messages=[CfsMessageConfig("a", sent=1)]), "sent must be true or false"),
    (CfsConfig(messages=[CfsMessageConfig("a"), CfsMessageConfig("a")]), "a is there more than once"),
    (CfsConfig(messages=[CfsMessageConfig("a", "0x0b01"), CfsMessageConfig("b", "0x0B01")]), "0x0b01 is there more than once"),
])
def test_a_wrong_block_is_refused_with_its_place(config, message):
    """Each check names the field in the words of the scenario."""
    with pytest.raises(ScenarioValidationError, match=message):
        _scenario(config).validate()


def test_an_unknown_field_is_refused():
    """A file of a later version, or a typing error."""
    data = _scenario(CfsConfig(2.0)).to_dict()
    data["spacecraft"][0]["cfs"]["port"] = 1234
    with pytest.raises(ValueError, match="unexpected field .port."):
        Scenario.from_dict(data)
