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
"""The values of the 3D View's card during a run (decision VAL-12), without
Basilisk: how the samples of the probe become the readings of a spacecraft
(``engine.live_view``), and those the rows and the body rate of the card
(``gui.mission_view_payload``). ``cpp/tests/test_native_live_view.py``
compares them with the results of real runs."""

from __future__ import annotations

import copy

import numpy as np
import pytest

from spacemissionstudio import api
from spacemissionstudio.engine import live_readings
from spacemissionstudio.engine.live_view import LiveFeed
from spacemissionstudio.gui import mission_view_payload

_RADIUS_M = 7.0e6


class _Samples:
    """The samples of the probe in C++: rows of numbers, each with its time first."""

    def __init__(self):
        self.rows: list[list[float]] = []

    def take(self, limit: int) -> list[float]:
        taken, self.rows = self.rows[:limit], self.rows[limit:]
        return [number for row in taken for number in row]

    def count(self) -> int:
        return len(self.rows)

    def waitedS(self) -> float:  # noqa: N802 -- as in C++
        return 0.0


def _flying():
    """Template 26, with a feed as the probe in C++ starts it: a body rate, a battery, a memory, and a
    delta-V and a propellant that are sums of two numbers each. Returns also a function that adds a sample."""
    scenario = api.load(api.template("26_earth_observation_data_downlink"))
    name = scenario.spacecraft[0].name
    feed = LiveFeed(duration_s=100.0)  # [s]
    feed.start([name], [True], _RADIUS_M)
    number = (np.zeros(1), "", 0)
    parts = {"omega_x": 1, "omega_y": 1, "omega_z": 1, "battery": 1, "stored_data": 1, "propellant": 2, "delta_v": 2}
    feed.read({(name, key): [number] * count for key, count in parts.items()})
    feed._native = _Samples()

    def sample(n: int) -> None:
        state = [_RADIUS_M, 7.5e4 * n, 0.0, 0.0, 7.5e3, 0.0, 0.0, 0.0, 0.0]
        charge_ws = 3600.0 * scenario.spacecraft[0].power.battery_capacity_wh * (1.0 - 0.1 * n)
        feed._native.rows.append([10.0 * n, *state, 1.0, 0.01 * n, 0.02, 0.03, charge_ws, 1e9 * n, 5.0, 2.0 - 0.5 * n, 3.0, n])

    return scenario, feed, sample


def test_the_card_grows_with_the_samples_of_a_run():
    """Each new sample adds one number to each row and to the body rate; the scene before keeps its own."""
    scenario, feed, sample = _flying()
    for n in range(2):
        sample(n)
    scene = mission_view_payload.live_scene(scenario, feed, feed.drain())
    before = copy.copy(scene.crafts[0])
    for n in range(2, 4):
        sample(n)
    grown = mission_view_payload.live_frames(scene, feed, feed.drain()).crafts[0]
    rows = {row.name: row for row in grown.value_rows}
    assert list(rows) == ["Battery", "Battery energy", "Stored data", "Delta-V used", "Propellant left"]
    np.testing.assert_allclose(rows["Battery"].values, [100.0, 90.0, 80.0, 70.0])  # [%]
    np.testing.assert_allclose(rows["Stored data"].values, [0.0, 1.0, 2.0, 3.0])  # [Gbit]
    np.testing.assert_allclose(rows["Delta-V used"].values, [3.0, 4.0, 5.0, 6.0])  # [m/s] both numbers of it
    np.testing.assert_allclose(rows["Propellant left"].values, [7.0, 6.5, 6.0, 5.5])  # [kg]
    np.testing.assert_allclose(grown.omega_BN_B_rad_s, [[0.01 * n, 0.02, 0.03] for n in range(4)])
    assert len(before.omega_BN_B_rad_s) == 2 and [len(row.values) for row in before.value_rows] == [2] * 5
    frames = mission_view_payload.frames_payload(scene, 2, 4)["crafts"][0]
    assert frames["rows"][0] == pytest.approx([80.0, 70.0]) and np.shape(frames["rate"]) == (2, 3)


def test_the_card_says_that_a_finished_run_has_more_when_the_probe_left_the_readings_out():
    """An installation without the modules in C++: its samples have no readings, and the card says when they come."""
    scenario = api.load(api.template("18_leo_station_keeping"))
    said = []
    for left_out in (False, True):
        feed = LiveFeed(duration_s=100.0)  # [s]
        feed.start([scenario.spacecraft[0].name], [False], _RADIUS_M)
        feed.readings_left_out = left_out
        feed.push(0.0, [(_RADIUS_M, 0.0, 0.0)], [(0.0, 7.5e3, 0.0)], [(np.nan,) * 3])
        scene = mission_view_payload.live_scene(scenario, feed, feed.drain())
        assert not scene.crafts[0].value_rows
        said.append(scene.crafts[0].value_hints["more_later"])
    assert said == [False, True]


def test_the_delta_v_of_a_run_is_carried_over_and_burns_add_to_it():
    """The next segment starts at what the controllers of the one before counted, and its own burns."""
    class Controller:
        cumulativeDeltaV = 1.5  # noqa: N815 -- [m/s] as in C++

    feed = LiveFeed()
    first = feed.spent("sat")
    assert first.tolist() == [0.0]
    feed.read({("sat", "delta_v"): [(first, "", 0), (Controller(), "cumulativeDeltaV", 0)], ("sat", "battery"): []})
    feed.burned("sat", 2.0)
    feed.burned("another", 7.0)  # it has no delta-V on the card
    assert feed.spent("sat").tolist() == [3.5] and feed.spent("another").tolist() == [0.0]
    assert live_readings.address(first, "") == first.ctypes.data
