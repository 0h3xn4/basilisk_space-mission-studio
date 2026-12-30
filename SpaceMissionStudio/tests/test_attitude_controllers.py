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
"""The attitude controllers of a chain (``schema.attitude_controllers``,
decision CTL-1): which one a section holds, and a section with another one
in its place. The rest of the section stays as it is."""

import pytest

from spacemissionstudio.schema import attitude_controllers as controllers
from spacemissionstudio.schema import flight_software as fs

_REFERENCE = fs.FswModuleConfig("eulerRotation", {"angleSet": [0.1, 0.0, 0.0]})
_FILTER = fs.FswModuleConfig(controllers.FILTER, {"wc": 2.0})
_MODE = fs.FswModeConfig("safe", "sunSafePoint", {"sHatBdyCmd": [1.0, 0.0, 0.0]})


@pytest.mark.parametrize("code", [c.code for c in controllers.CONTROLLERS])
def test_a_controller_put_into_a_section_is_the_one_read_back(code):
    """Each controller of the list, with a filter: the section's reference
    module and its modes stay, and the section given does not change."""
    section = fs.FlightSoftwareConfig(chain=[_REFERENCE, fs.FswModuleConfig("mrpPD", {"K": 2.0})], modes=[_MODE])
    new = controllers.new(code)
    new.filter = _FILTER
    result = controllers.with_controller(section, new)
    assert result.chain[0] == _REFERENCE and result.modes == [_MODE]
    assert [m.module for m in result.chain[1:]] == [*controllers.BY_CODE[code].modules, controllers.FILTER]
    read = controllers.chosen(result)
    assert (read.code, read.filter) == (code, _FILTER)
    assert [m.module for m in section.chain] == ["eulerRotation", "mrpPD"]


def test_the_standard_controller_without_a_filter_leaves_no_section():
    """A scenario without ``flight_software`` keeps none: its file does not
    change when the choice is made and taken back."""
    assert controllers.chosen(None).code == controllers.STANDARD
    assert controllers.with_controller(None, controllers.new(controllers.STANDARD)) is None
    steering = controllers.with_controller(None, controllers.new("mrpSteering"))
    assert controllers.with_controller(steering, controllers.new(controllers.STANDARD)) is None


def test_a_chain_that_is_not_in_the_list_is_the_users_own():
    """A servo behind a filter behind a servo is no controller of the list:
    it reads as an own chain and is kept as it is."""
    section = fs.FlightSoftwareConfig(chain=[fs.FswModuleConfig("mrpPD"), _FILTER, _FILTER])
    found = controllers.chosen(section)
    assert found.code == controllers.OWN and "mrpPD" in found.title
    assert controllers.with_controller(section, found) == section


def test_the_gains_control_the_spacecraft_only_without_a_controller_in_the_chain():
    """No section and a filter alone: the gains of ``control_params`` act.
    With another controller they do not."""
    only_filter = fs.FlightSoftwareConfig(chain=[_FILTER])
    assert controllers.uses_control_gains(None) and controllers.uses_control_gains(only_filter)
    assert not controllers.uses_control_gains(fs.FlightSoftwareConfig(chain=[fs.FswModuleConfig("mrpPD")]))
