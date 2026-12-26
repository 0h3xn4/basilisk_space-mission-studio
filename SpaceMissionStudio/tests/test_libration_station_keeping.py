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
"""Station keeping on a libration-point orbit (follow-up FU-LP, decisions
LP-19 to LP-22): the scenario block, the unstable mode's time scale, the
ephemeris prediction and its planned burn, and real Basilisk runs that
stay on their orbit with it and leave it without."""

import json
import math
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.schema.scenario import LibrationStationKeepingConfig, Scenario, ScenarioValidationError

_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"
_KEEPING = {"thrust_n": 1.0, "isp_s": 220.0, "propellant_kg": 20.0}


def _earth_moon(days=1.0, keeping=True, **orbit) -> Scenario:
    data = json.loads((_TEMPLATES / "01_two_body_circular_orbit.json").read_text(encoding="utf-8"))
    data["gravity"]["third_body_perturbers"] = ["sun", "moon"]
    data["sim_settings"].update(duration_days=days, dynamics_task_rate_s=60.0, record_interval_s=3600.0)
    data["spacecraft"][0]["orbit"] = {"type": "libration_point", "libration_system": "earth_moon",
                                      "libration_point": "L2", "libration_family": "halo",
                                      "libration_branch": "north", "libration_amplitude_km": 15000.0,
                                      "libration_phase_deg": 0.0, **orbit}
    if keeping:
        data["spacecraft"][0]["libration_station_keeping"] = dict(_KEEPING)
    return Scenario.from_dict(data)


def _sun_earth_l2(days: float, keeping=True) -> Scenario:
    data = json.loads((_TEMPLATES / "50_sun_earth_l2_halo_orbit.json").read_text(encoding="utf-8"))
    data["sim_settings"]["duration_days"] = days
    if keeping:
        data["spacecraft"][0]["libration_station_keeping"] = dict(_KEEPING)
    return Scenario.from_dict(data)


def test_the_block_validates_round_trips_and_is_saved_only_when_set():
    """Station keeping validates, comes back the same through JSON and is saved only when set."""
    scenario = _earth_moon()
    scenario.validate()
    sc = scenario.spacecraft[0]
    assert sc.libration_station_keeping == LibrationStationKeepingConfig(**_KEEPING)
    again = Scenario.from_dict(json.loads(json.dumps(scenario.to_dict())))
    assert again.spacecraft[0].libration_station_keeping == sc.libration_station_keeping
    assert "libration_station_keeping" not in _earth_moon(keeping=False).to_dict()["spacecraft"][0]


@pytest.mark.parametrize("change, message", [
    (lambda d: d["spacecraft"][0]["libration_station_keeping"].update(thrust_n=0.0), "thrust_n must be > 0"),
    (lambda d: d["spacecraft"][0]["libration_station_keeping"].update(maneuver_interval_days=0.0),
     "maneuver_interval_days must be empty"),
    (lambda d: d["spacecraft"][0]["orbit"].update(libration_point="L4", libration_family="short_period",
                                                  libration_amplitude_km=10000.0), "are stable and need none"),
    (lambda d: d["gravity"].update(third_body_perturbers=["moon"]), "needs 'sun' in gravity.third_body_perturbers"),
    (lambda d: d["spacecraft"][0].update(orbit={"type": "classical_elements", "semi_major_axis_km": 7000.0,
                                                "eccentricity": 0.0, "inclination_deg": 0.0, "raan_deg": 0.0,
                                                "arg_periapsis_deg": 0.0, "true_anomaly_deg": 0.0}),
     "needs a libration_point orbit"),
])
def test_a_block_that_cannot_work_is_refused(change, message):
    """Station keeping that cannot work is refused, naming the field."""
    data = _earth_moon().to_dict()
    change(data)
    with pytest.raises(ScenarioValidationError, match=message):
        Scenario.from_dict(data).validate()


def test_the_e_folding_times_match_the_orbits_instability():
    """A Sun-Earth L2 halo's error grows by e in about 25 days, an Earth-Moon one's in about 2 days (LP-20);
    a Lissajous orbit takes its point's linear rate, the same order as its halo."""
    from spacemissionstudio.engine import libration
    from spacemissionstudio.engine.libration_station_keeping import growth_rate

    def e_folding_days(orbit):
        return orbit.time_unit_s() / growth_rate(orbit) / 86400.0

    sun_earth = libration.periodic_orbit("sun_earth", "L2", "halo", 300000.0)
    earth_moon = libration.periodic_orbit("earth_moon", "L2", "halo", 15000.0)
    lissajous = libration.lissajous_orbit("earth_moon", "L2", 15000.0, 8000.0, 0.0, 90.0)
    assert 20.0 < e_folding_days(sun_earth) < 30.0
    assert 1.5 < e_folding_days(earth_moon) < 3.0
    assert 0.5 * e_folding_days(earth_moon) < e_folding_days(lissajous) < 2.0 * e_folding_days(earth_moon)


@pytest.mark.requires_basilisk
def test_the_planned_burn_makes_the_predicted_crossing_square():
    """The prediction finds a crossing of the x-z plane one e-folding time ahead of a Sun-Earth L2 halo's
    start, and the planned burn leaves no x velocity there (LP-19)."""
    from spacemissionstudio.engine import libration
    from spacemissionstudio.engine.libration_station_keeping import (EphemerisPredictor, growth_rate,
                                                                    plan_delta_v)

    epoch = "2030-01-01T00:00:00"
    orbit = libration.periodic_orbit("sun_earth", "L2", "halo", 300000.0)
    r, v = libration.initial_state("sun_earth", "L2", "halo", 300000.0, "north", 30.0, epoch)
    period_s = orbit.period * orbit.time_unit_s()
    t_min = orbit.time_unit_s() / growth_rate(orbit)
    predictor = EphemerisPredictor("sun_earth", orbit.mu, epoch, period_s / 400)
    before = predictor.crossing_vx(0.0, [np.concatenate([r, v])], t_min, t_min + 0.75 * period_s)[0]
    dv = plan_delta_v(predictor, 0.0, r, v, t_min, t_min + 0.75 * period_s)
    after = predictor.crossing_vx(0.0, [np.concatenate([r, v + dv])], t_min, t_min + 0.75 * period_s)[0]
    assert abs(after) < 1e-3 * abs(before)
    assert 0.0 < np.linalg.norm(dv) < 5.0  # [m/s] a correction, not a transfer


@pytest.mark.requires_basilisk
def test_an_earth_moon_halo_stays_with_station_keeping_and_leaves_without():
    """20 days on a 15,000 km Earth-Moon L2 halo: without station keeping the spacecraft leaves its orbit;
    with it, it stays, the station-keeping series are the predicted ones, and the propellant follows the
    rocket equation (LP-22)."""
    from spacemissionstudio.engine.series_names import expected_series_names
    from spacemissionstudio.engine.service import SimulationService

    def departed(result):
        return [w for w in result.warnings if getattr(w, "rule_id", None) == "libration.departed"]

    free = _earth_moon(days=20.0, keeping=False)
    assert departed(SimulationService(free).run())

    scenario = _earth_moon(days=20.0)
    scenario.validate()
    result = SimulationService(scenario).run()
    assert not departed(result)
    assert set(expected_series_names(scenario)) == set(result.series)
    assert not [w for w in result.warnings
                if getattr(w, "rule_id", None) == "libration.station_keeping_unplanned"]
    dv = result.series["sat-1.libration_station_keeping.delta_v"].data[-1, 0]  # [m/s]
    left = result.series["sat-1.libration_station_keeping.propellant_remaining"].data[-1, 0]  # [kg]
    assert 0.0 < dv < 20.0
    wet = scenario.spacecraft[0].dry_mass_kg + _KEEPING["propellant_kg"]
    burned = wet * (1.0 - math.exp(-dv / (_KEEPING["isp_s"] * 9.80665)))
    assert left == pytest.approx(_KEEPING["propellant_kg"] - burned, rel=1e-3)


@pytest.mark.requires_basilisk
def test_a_segmented_sun_earth_run_keeps_its_orbit_across_segments():
    """150 days on the template's Sun-Earth L2 halo run as two segments: the template leaves its orbit at
    about 130 days, with station keeping it stays, its later segment holding the first segment's orbit
    (decision LP-21), and the delta-V carries on across the segment boundary."""
    from spacemissionstudio.engine import long_run
    from spacemissionstudio.engine.service import SimulationService

    scenario = _sun_earth_l2(150.0)
    assert long_run.needs_segments(scenario)
    result = SimulationService(scenario).run()
    rules = [getattr(w, "rule_id", None) for w in result.warnings]
    assert "libration.departed" not in rules and "libration.station_keeping_unplanned" not in rules
    dv = result.series["observatory.libration_station_keeping.delta_v"]
    assert np.all(np.diff(dv.data[:, 0]) >= -1e-9)  # cumulative over the whole run
    assert dv.time_s[-1] > 140.0 * 86400.0 and 0.0 < dv.data[-1, 0] < 5.0
