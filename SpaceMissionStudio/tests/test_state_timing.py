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
"""Audit 2026-12 SIM-06: the eclipse, the solar panels and the atmosphere
run before the spacecraft in the dynamics task, so at tick t they read the
state of t - step. Their series are stamped with the time of the state they
read."""

from pathlib import Path

import numpy as np
import pytest

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"


@pytest.mark.requires_basilisk
def test_state_sample_times_shift_one_step_and_keep_the_initial_state():
    """Every sample after the first moves one step earlier; recording every
    step, the first tick's sample (also from the initial state) is dropped;
    recording every 60 s at a 10 s step, it stays at 0."""
    from spacemissionstudio.engine.service import state_sample_times

    every_step, kept = state_sample_times(np.array([0, 10, 20, 30]) * 10 ** 9, 10 * 10 ** 9)
    assert every_step.tolist() == [0.0, 10.0, 20.0] and kept.tolist() == [False, True, True, True]
    sparse, kept = state_sample_times(np.array([0, 60, 120]) * 10 ** 9, 10 * 10 ** 9)
    assert sparse.tolist() == [0.0, 50.0, 110.0] and kept.all()


def _illumination(step_s: float):
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(_TEMPLATES / "06_attitude_pointing_basic.json")
    scenario.sim_settings.duration_days = 0.05  # [day] past the first eclipse entry and exit
    scenario.sim_settings.dynamics_task_rate_s = step_s  # [s]
    scenario.sim_settings.record_interval_s = 0.0  # every step
    result = SimulationService(scenario).run()
    name = next(n for n in result.series if n.endswith(".eclipse.illumination_factor"))
    return result.series[name], result.series[name.replace(".eclipse.illumination_factor", ".position_N")]


@pytest.mark.requires_basilisk
def test_the_recorded_sunlight_is_that_of_the_recorded_position_at_the_same_time():
    """Template 06 at a 10 s step against the same run at 1 s: in penumbra,
    where the sunlight changes fastest, the coarse run's sunlight at t equals
    the fine run's at t. Before the fix it equalled the fine run's at
    t - 10 s (0.82 against 0 in the audit's example)."""
    coarse, coarse_position = _illumination(10.0)
    fine, _fine_position = _illumination(1.0)
    assert coarse.time_s[0] == 0.0 and coarse.time_s[-1] == coarse_position.time_s[-1] - 10.0  # [s]
    fine_at = np.interp(coarse.time_s, fine.time_s, fine.data[:, 0])
    shifted = np.interp(coarse.time_s - 10.0, fine.time_s, fine.data[:, 0])
    penumbra = (coarse.data[:, 0] > 0.0) & (coarse.data[:, 0] < 1.0)
    assert penumbra.sum() >= 2
    assert np.max(np.abs(coarse.data[penumbra, 0] - fine_at[penumbra])) < 0.02
    assert np.min(np.abs(coarse.data[penumbra, 0] - shifted[penumbra])) > 0.05  # the old stamp is clearly off


def _density(step_s: float):
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.schema import load_scenario
    from spacemissionstudio.schema.model import ModelAnalysesConfig

    scenario = load_scenario(_TEMPLATES / "28_octagonal_bus_3d_model.json")
    scenario.sim_settings.duration_days = 0.02  # [day] about half an orbit
    scenario.sim_settings.dynamics_task_rate_s = step_s  # [s]
    scenario.sim_settings.record_interval_s = 0.0  # every step
    spacecraft = scenario.spacecraft[0]
    # An eccentric orbit, so that the density changes fast along it: 300 km at perigee.
    spacecraft.orbit.semi_major_axis_km = 6378.137 + 440.0
    spacecraft.orbit.eccentricity = 0.02
    spacecraft.orbit.true_anomaly_deg = 90.0
    spacecraft.model_analyses = ModelAnalysesConfig(surface_exposure=True)  # records the density
    result = SimulationService(scenario).run()
    return (result.series[f"{spacecraft.name}.atmosphere.density"],
            result.series[f"{spacecraft.name}.position_N"])


@pytest.mark.requires_basilisk
def test_the_recorded_density_is_that_of_the_recorded_position_at_the_same_time():
    """Template 28 on an eccentric orbit at a 30 s step against the same run
    at 2 s: the coarse run's density at t equals the fine run's at t. Before
    the fix it equalled the fine run's at t - 30 s (9.6 % off at the same
    time, release check 2026-12-15)."""
    coarse, coarse_position = _density(30.0)
    fine, _fine_position = _density(2.0)
    assert coarse.time_s[0] == 0.0 and coarse.time_s[-1] == coarse_position.time_s[-1] - 30.0  # [s]
    later = coarse.time_s > 0.0
    fine_at = np.interp(coarse.time_s, fine.time_s, fine.data[:, 0])
    shifted = np.interp(coarse.time_s - 30.0, fine.time_s, fine.data[:, 0])
    assert np.max(np.abs(coarse.data[later, 0] / fine_at[later] - 1.0)) < 0.01
    assert np.max(np.abs(coarse.data[later, 0] / shifted[later] - 1.0)) > 0.03  # the old stamp is clearly off
