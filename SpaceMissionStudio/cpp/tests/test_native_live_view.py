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
"""The live 3D View in C++ and in Python (``engine/live_view.py``, decision NP-1): the same samples of a run, bit for bit,
and the pace of the C++ one.

The workflow "SpaceMissionStudio C++" runs this with the extension built, on
Linux and on Windows, and names it in SMS_STEP_MODULES_LIBRARY."""

from __future__ import annotations

import os
import threading
import time

import numpy as np
import pytest

if not os.environ.get("SMS_STEP_MODULES_LIBRARY"):
    pytest.skip("SMS_STEP_MODULES_LIBRARY names no build of cpp/step_modules", allow_module_level=True)

import ground_link_runs  # noqa: E402

from spacemissionstudio import api  # noqa: E402
from spacemissionstudio.engine import step_modules  # noqa: E402
from spacemissionstudio.engine.live_view import LiveFeed  # noqa: E402
from spacemissionstudio.engine.service import SimulationService  # noqa: E402

_FIELDS = ("times_s", "position_m", "velocity_m_s", "sigma_BN", "drive_rad", "sunlight", "joints")


def _fly(template: str, feed: LiveFeed, days: float):
    scenario = api.load(api.template(template))
    scenario.sim_settings.duration_days = days  # [day]
    service = SimulationService(scenario)
    service.live_feed = feed
    return service.run()


@pytest.mark.parametrize("template, days, interval_s", [
    ("22_starter_first_leo_satellite", 0.07, None),  # sunlight and no attitude control
    ("51_sun_tracking_solar_arrays", 0.005, None),  # drives
    ("53_robotic_arm_catches_a_satellite", 0.0005, 1.0),  # joints, and more than one spacecraft
])
def test_the_samples_in_cpp_are_those_in_python(monkeypatch, template, days, interval_s):
    feeds = LiveFeed(interval_s=interval_s), LiveFeed(interval_s=interval_s)
    results = [_fly(template, feeds[0], days)]
    monkeypatch.setattr(step_modules, "extension", lambda: None)
    results.append(_fly(template, feeds[1], days))
    assert feeds[0]._native is not None and feeds[1]._native is None
    ours, python = (feed.drain() for feed in feeds)
    for name in _FIELDS:
        np.testing.assert_array_equal(getattr(ours, name), getattr(python, name), err_msg=name)
    for name in ("names", "attitude", "drives", "joints", "extent_m", "interval_used_s", "mu_m3_s2", "count"):
        assert getattr(feeds[0], name) == getattr(feeds[1], name), name
    assert len(ours.times_s) > 10
    assert results[0].provenance.rng_seeds == results[1].provenance.rng_seeds


def test_no_python_runs_in_the_steps_for_the_view():
    """The view has 145 samples of this run; none of them calls a function of ``live_view.py``."""
    feed = LiveFeed(interval_s=30.0)  # [s]
    calls = ground_link_runs.python_in_the_steps(lambda: _fly("22_starter_first_leo_satellite", feed, 0.05), 20)
    assert feed.pending() == 145
    assert not [function for function in calls if function[0] == "live_view.py"]


class _Paced:
    """A task with nothing but the probe, a sample every simulated second."""

    def __init__(self, pacing: float, seconds: int):
        from Basilisk.utilities import SimulationBaseClass, macros

        module = step_modules.extension()
        self.samples, self.probe = module.LiveSamples(), module.LiveProbe()
        self.samples.setPacing(pacing)
        self.probe.setSamples(self.samples)
        self.probe.setTimes(0, macros.sec2nano(1.0), 0.0)
        self.sim = SimulationBaseClass.SimBaseClass()
        self.sim.CreateNewProcess("process").addTask(self.sim.CreateNewTask("task", macros.sec2nano(1.0)))
        self.sim.AddModelToTask("task", self.probe)
        self.sim.InitializeSimulation()
        self.sim.ConfigureStopTime(macros.sec2nano(float(seconds)))

    def run_s(self) -> float:
        start = time.perf_counter()
        self.sim.ExecuteSimulation()
        return time.perf_counter() - start


def _after(delay_s: float, what) -> threading.Timer:
    timer = threading.Timer(delay_s, what)
    timer.start()
    return timer


# A step never runs early; how late one runs is up to a computer that others use too, so the limits above are wide.
def test_the_run_keeps_its_pace():
    paced = _Paced(100.0, 50)  # 50 simulated seconds at x100
    took_s = paced.run_s()
    assert 0.5 <= took_s < 3.0
    assert paced.samples.waitedS() == pytest.approx(took_s, abs=0.3)
    numbers = np.array(paced.samples.take(1000))
    np.testing.assert_allclose(numbers, np.arange(51.0), rtol=1e-15)  # a sample without messages is its time


def test_cancel_and_another_pace_end_a_wait():
    """Each wait would take 100 s."""
    paced = _Paced(0.01, 1)
    _after(0.2, paced.samples.hurry)
    assert 0.2 <= paced.run_s() < 10.0

    paced = _Paced(0.01, 1)
    _after(0.2, lambda: paced.samples.setPacing(0.0))
    assert 0.2 <= paced.run_s() < 10.0


def test_other_python_code_runs_during_a_wait():
    """The window stays alive: a wait frees Python's lock."""
    paced = _Paced(1.0, 1)
    turns = []

    def count():
        while not turns or turns[-1] < end_s:
            turns.append(time.perf_counter())
            time.sleep(0.01)

    end_s = time.perf_counter() + 0.8
    other = threading.Thread(target=count)
    other.start()
    assert paced.run_s() >= 1.0
    other.join()
    assert len(turns) > 10


def test_the_oldest_samples_go_first():
    paced = _Paced(0.0, 9)
    paced.run_s()
    assert list(paced.samples.take(4)) == [0.0, 1.0, 2.0, 3.0]
    assert paced.samples.pending() == 6 and paced.samples.count() == 10
    assert list(paced.samples.take(100)) == [4.0, 5.0, 6.0, 7.0, 8.0, 9.0]
    assert not paced.samples.take(100)
