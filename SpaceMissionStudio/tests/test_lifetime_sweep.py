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

"""The lifetime against altitude (engine.lifetime_sweep): the End of Life
estimate repeated with the spacecraft moved to each altitude. The engine
estimate is replaced by a stub here; tests/gui/test_lifetime_sweep_section.py
runs the real one."""

from datetime import datetime, UTC
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.engine import lifetime, lifetime_sweep
from spacemissionstudio.engine.orbit_design import sun_synchronous_inclination_deg
from spacemissionstudio.schema import load_scenario

_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"


def _template(name="22_starter_first_leo_satellite.json"):
    return load_scenario(_TEMPLATES / name)


def _stub_estimate(asked):
    """An end_of_life stub: lifetime grows with the semi-major axis; it
    records (semi-major axis [km], inclination [deg], keyword options)."""

    def end_of_life(scenario, name, *_args, **kwargs):
        orbit = next(sc for sc in scenario.spacecraft if sc.name == name).orbit
        asked.append((orbit.semi_major_axis_km, orbit.inclination_deg, kwargs))
        altitude_km = orbit.semi_major_axis_km - lifetime_sweep.EARTH_RADIUS_KM  # [km]
        years = (altitude_km - 300.0) / 50.0  # [year]
        result = lifetime.LifetimeResult(True, years * 365.25 * 86400.0, np.array([0.0]), np.array([altitude_km]),
                                         np.array([altitude_km]), datetime(2030, 1, 1, tzinfo=UTC),
                                         warnings=["the same note at every altitude"], horizon_years=30.0)
        return lifetime.EndOfLife(result, False, 100.0, traces={"lifetime": object()})

    return end_of_life


def test_altitudes_parse_from_a_comma_list():
    """Commas or semicolons, spaces ignored; words that are not positive numbers refused."""
    assert lifetime_sweep.parse_altitudes(" 400, 450;500 ,") == [400.0, 450.0, 500.0]
    assert lifetime_sweep.parse_altitudes("") == []
    for bad in ("400, abc", "-5", "0", "nan"):
        with pytest.raises(lifetime_sweep.SweepError):
            lifetime_sweep.parse_altitudes(bad)


def test_each_altitude_moves_the_orbit_and_keeps_it_sun_synchronous(monkeypatch):
    """Template 22 is Sun-synchronous: each altitude flies its own
    Sun-synchronous inclination, the altitudes come lowest first, and the
    page's options reach the estimate unchanged."""
    asked = []
    monkeypatch.setattr(lifetime, "end_of_life", _stub_estimate(asked))
    scenario = _template()
    sweep = lifetime_sweep.altitude_sweep(scenario, "my-sat", [500.0, 400.0], max_years=10.0,
                                          forecast_percentile=95.0, drag_coeff=2.2)
    assert sweep.sun_synchronous
    assert [p.altitude_km for p in sweep.points] == [400.0, 500.0]
    for point, (sma_km, inclination_deg, options) in zip(sweep.points, asked):
        assert sma_km == pytest.approx(lifetime_sweep.EARTH_RADIUS_KM + point.altitude_km)
        assert inclination_deg == pytest.approx(sun_synchronous_inclination_deg(sma_km))
        assert point.inclination_deg == inclination_deg
        assert options == {"max_years": 10.0, "should_cancel": None, "forecast_percentile": 95.0,
                           "drag_coeff": 2.2}
    assert sweep.points[0].lifetime.lifetime_years == pytest.approx(2.0)
    assert scenario.spacecraft[0].orbit.semi_major_axis_km == 6928.0  # [km] the scenario itself is not changed


def test_the_inclination_stays_when_asked_or_when_the_orbit_is_not_sun_synchronous(monkeypatch):
    """sun_synchronous False keeps the inclination; None keeps it for an
    orbit that is not Sun-synchronous now (template 22 at 51.6 deg)."""
    asked = []
    monkeypatch.setattr(lifetime, "end_of_life", _stub_estimate(asked))
    scenario = _template()
    sweep = lifetime_sweep.altitude_sweep(scenario, "my-sat", [400.0], sun_synchronous=False)
    assert not sweep.sun_synchronous and asked[-1][1] == 97.59
    scenario.spacecraft[0].orbit.inclination_deg = 51.6  # [deg]
    assert not lifetime_sweep.is_sun_synchronous(scenario.spacecraft[0].orbit)
    sweep = lifetime_sweep.altitude_sweep(scenario, "my-sat", [450.0])
    assert not sweep.sun_synchronous and asked[-1][1] == 51.6


def test_no_altitudes_means_five_around_the_spacecrafts_own(monkeypatch):
    """As the propellant budget's altitude trade: 50 km apart around 550 km."""
    monkeypatch.setattr(lifetime, "end_of_life", _stub_estimate([]))
    sweep = lifetime_sweep.altitude_sweep(_template(), "my-sat")
    assert [p.altitude_km for p in sweep.points] == [450.0, 500.0, 550.0, 600.0, 650.0]


def test_an_altitude_that_fails_keeps_its_reason_and_the_sweep_goes_on(monkeypatch):
    """An estimate error is that altitude's, not the sweep's."""
    stub = _stub_estimate([])

    def end_of_life(scenario, name, *args, **kwargs):
        if scenario.spacecraft[0].orbit.semi_major_axis_km < 6500.0:  # [km]
            raise lifetime.LifetimeError("below the re-entry altitude")
        return stub(scenario, name, *args, **kwargs)

    monkeypatch.setattr(lifetime, "end_of_life", end_of_life)
    sweep = lifetime_sweep.altitude_sweep(_template(), "my-sat", [100.0, 400.0])
    assert sweep.points[0].lifetime is None and sweep.points[0].error == "below the re-entry altitude"
    assert sweep.points[1].lifetime is not None and sweep.points[1].error is None


def test_progress_is_reported_and_cancel_stops_the_sweep(monkeypatch):
    """progress after each altitude; should_cancel stops before the next."""
    monkeypatch.setattr(lifetime, "end_of_life", _stub_estimate([]))
    seen = []
    lifetime_sweep.altitude_sweep(_template(), "my-sat", [400.0, 450.0], progress=lambda f, t: seen.append((f, t)))
    assert seen == [(0.0, "1 of 2: 400 km"), (0.5, "2 of 2: 450 km"), (1.0, "2 of 2 done")]
    calls = []
    with pytest.raises(lifetime_sweep.SweepError, match="cancelled"):
        lifetime_sweep.altitude_sweep(_template(), "my-sat", [400.0, 450.0],
                                      progress=lambda f, t: calls.append(f), should_cancel=lambda: bool(calls))


def test_a_sweep_is_refused_without_the_spacecraft_classical_elements_or_with_too_many_altitudes():
    """No such spacecraft, an orbit not given as classical elements, or
    more than MAX_ALTITUDES altitudes: SweepError before any estimate."""
    scenario = _template()
    with pytest.raises(lifetime_sweep.SweepError, match="no spacecraft"):
        lifetime_sweep.altitude_sweep(scenario, "nobody", [400.0])
    with pytest.raises(lifetime_sweep.SweepError, match="at most"):
        lifetime_sweep.altitude_sweep(scenario, "my-sat", [300.0 + k for k in range(51)])
    scenario.spacecraft[0].orbit.type = "cartesian"
    with pytest.raises(lifetime_sweep.SweepError, match="classical elements"):
        lifetime_sweep.altitude_sweep(scenario, "my-sat", [400.0])
