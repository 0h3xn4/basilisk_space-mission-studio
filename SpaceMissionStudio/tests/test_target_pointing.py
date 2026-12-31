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
"""The recorded pointing error of target pointing (engine.target_pointing,
decision VAL-11): the angle between the pointing axis and the true
direction to a body or a ground station."""

import numpy as np
import pytest

from spacemissionstudio import api
from spacemissionstudio.engine import scene3d, scene_values, target_pointing
from spacemissionstudio.engine.series_names import expected_series_names
from spacemissionstudio.schema.scenario import GroundStationConfig


def test_the_angle_is_from_the_axis_to_the_target_at_the_attitude():
    """At no turn, z looks along z: a target there is at 0, one on x at 90,
    one between at 45 deg; a quarter turn about y brings x to the axis."""
    quarter = np.tan(np.pi / 8.0)
    sigma = [[0, 0, 0], [0, 0, 0], [0, 0, 0], [0, quarter, 0]]
    targets = [[0, 0, 9], [9, 0, 0], [5, 0, 5], [9, 0, 0]]
    error = target_pointing.error_deg(sigma, np.zeros((4, 3)), targets, [0.0, 0.0, 1.0])
    np.testing.assert_allclose(error, [0.0, 90.0, 45.0, 0.0], atol=1e-12)


def test_a_small_error_keeps_its_digits():
    """1e-7 deg off is 1e-7 deg: the arccosine would give 0 there."""
    small = np.radians(1e-7)
    error = target_pointing.error_deg([[0, 0, 0]], [[0, 0, 0]], [[np.sin(small), 0.0, np.cos(small)]], [0.0, 0.0, 1.0])
    assert error[0] == pytest.approx(1e-7, rel=1e-6)


def test_other_modes_record_no_target():
    """Only target pointing has a target."""
    assert target_pointing.recorder_message("hillPoint", {}, {}, {}) is None


def _scenario(station: bool):
    """Template 15 for 0.5 h, which looks at the Moon, or at a ground station of its own."""
    scenario = api.load(api.template("15_celestial_body_pointing"))
    scenario.sim_settings.duration_days = 0.5 / 24.0
    if station:
        scenario.ground_stations.append(GroundStationConfig(name="gs", latitude_deg=60.0, longitude_deg=20.0))
        scenario.spacecraft[0].fsw_params = {"target_ground_station": "gs", "pHat_B": [0.0, 0.0, 1.0]}
    return scenario


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("station", [False, True])
def test_a_run_records_the_error_of_its_target(station, monkeypatch):
    """The error falls from a large angle to a small one as the control
    settles. The recorder changes no other number of the run, to the last bit,
    and the 3D view's card has the error."""
    scenario = _scenario(station)
    name = scenario.spacecraft[0].name
    result = api.run(scenario)
    key = f"{name}.{target_pointing.LEAF}"
    error = result.series[key]
    assert key in expected_series_names(scenario) and error.units == "deg"
    assert np.max(error.data) > 20.0 and error.data[-1, 0] < 0.5
    np.testing.assert_array_equal(error.time_s, result.series[f"{name}.attitude_sigma_BN"].time_s)
    scene = scene3d.build_scene(scenario, result)
    row = next(row for row in scene_values.rows(result, scenario.spacecraft[0], scene.times_s,
                                                "station" if station else "target") if row.name == "Pointing error")
    assert row.values[-1] == pytest.approx(error.data[-1, 0])

    monkeypatch.setattr(target_pointing, "recorder_message", lambda *_given: None)
    before = api.run(scenario)
    assert set(result.series) - set(before.series) == {key}
    for other, series in before.series.items():
        assert np.array_equal(series.data, result.series[other].data, equal_nan=True), other
