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
"""Altimeters (``payloads.altimeter``, decisions PAY-21 to PAY-23) against Jason-3 and ICESat-2
(``docs/models/payload-altimeter.md``)."""

import dataclasses
import math

import numpy as np
import pytest

from spacemissionstudio import api, constants
from spacemissionstudio.payloads import altimeter, design, geometry, over_run
from spacemissionstudio.schema import ScenarioValidationError, load_scenario, payloads
from spacemissionstudio.schema.scenario import Scenario

RADIUS_M, MU = 6378136.6, 3.986004415e14
JASON_AXIS_M = 7714.43e3


def _view(altitude_km, inclination_deg=66.04, off_nadir_deg=0.0):
    return geometry.View(altitude_km * 1e3, off_nadir_deg, RADIUS_M, MU, inclination_deg)


def _atlas(**changes):
    """A strong beam of ATLAS on ICESat-2, with one height from 40 m along the track."""
    return payloads.AltimeterConfig(**{"sensor": "laser", "prf_hz": 10000.0, "output_hz": 175.0, "pointing_arcsec": 2.7,
                                       "repeat_turns": 91, **changes})


# -- published numbers ----------------------------------------------------------------------------------------------

def test_the_track_of_jason_repeats_as_published():
    """The handbook of Jason-3: 127 orbits in 9.91564 days, and tracks 315.55 km apart at the equator."""
    found = altimeter.repeat(JASON_AXIS_M, 66.042, 10)
    assert found.orbits == 127 and found.days == pytest.approx(9.91564, abs=1e-4)
    assert found.spacing_km == pytest.approx(315.55, abs=0.05) and abs(found.change_km) < 0.05


def test_the_track_of_icesat_2_repeats_as_published():
    """1387 orbits in 91 days, from an orbit near the exact one."""
    turns = altimeter.orbits_per_turn(6378137.0 + 480e3, 92.0) * 91
    assert turns == pytest.approx(1387, abs=3)
    exact = altimeter.repeat(6378137.0 + 480e3 - (1387 - turns) / 1387 * 2.0 / 3.0 * 6858e3, 92.0, 91)
    assert exact.orbits == 1387 and exact.days == pytest.approx(91.0, abs=0.3) and abs(exact.change_km) < 0.02


def test_the_radar_has_the_beam_and_the_footprint_of_the_published_ones():
    """Poseidon-3B: 1.28 deg in Ku band. Sandwell's notes: a radius of 0.85 km for a pulse of 3 ns from 800 km on a flat
    sea, and an edge of about 8 ns with waves of 2 m."""
    radar = payloads.AltimeterConfig()
    assert altimeter.beam_deg(radar) == pytest.approx(1.28, abs=0.01)
    flat = dataclasses.replace(radar, wave_height_m=0.0, bandwidth_mhz=1000.0 / 3.0)
    assert altimeter.footprint_m(flat, 800e3, math.inf) / 2.0 == pytest.approx(850.0, rel=0.01)
    assert altimeter.edge_s(radar) == pytest.approx(8.0e-9, rel=0.07)


def test_the_noise_of_the_radar_is_that_of_the_published_estimate():
    """Sandwell's notes: about 4 cm for 1000 pulses and waves of 2 m. The echo of Poseidon-3B is far over the noise."""
    radar = payloads.AltimeterConfig(prf_hz=1000.0)
    found = altimeter.altimeter_result(radar, _view(1336.0))
    assert found.precision_m == pytest.approx(0.04, rel=0.05)
    assert altimeter.signal_to_noise_db(radar, 1336e3, RADIUS_M, 0.0) > 10.0
    twice = altimeter.altimeter_result(dataclasses.replace(radar, prf_hz=4000.0), _view(1336.0))
    assert twice.precision_m == pytest.approx(found.precision_m / 2.0)


def test_the_laser_has_the_photons_and_the_spot_of_icesat_2():
    """Neumann et al. (2019) and Martino: a spot under 17.4 m, 0.7 m from pulse to pulse, 7 photons measured over ice and
    12 designed for one pulse of a strong beam, 800 ps for one photon, and a place known to 6.5 m."""
    found = altimeter.altimeter_result(_atlas(), _view(496.0, 92.0))
    assert found.footprint_m == pytest.approx(17.4, abs=0.1)
    assert 7.0 < altimeter.photons(_atlas(), 496e3) < 12.0
    assert altimeter.photon_m(_atlas(slope_deg=0.0), 496e3) == pytest.approx(800e-12 * 299792458.0 / 2.0, rel=0.01)
    assert found.place_m == pytest.approx(6.5, abs=0.05)
    assert altimeter.altimeter_result(_atlas(output_hz=10000.0), _view(496.0, 92.0)).spacing_m == pytest.approx(0.7, abs=0.02)


# -- the model ------------------------------------------------------------------------------------------------------

def test_the_mean_axis_is_that_of_brouwers_map():
    """The first-order map of Basilisk, for places all around an orbit: within 50 m. The swing itself is 9 km."""
    pytest.importorskip("Basilisk")
    from Basilisk.utilities import orbitalMotion

    from spacemissionstudio.engine.mean_elements import cl_mean_osc_map

    scenario = load_scenario(api.template("55_earth_observation_payloads.json"))
    carrier = scenario.spacecraft[0]
    for eccentricity, anomaly in ((0.001, 0.0), (0.001, 45.0), (0.02, 90.0), (0.02, 200.0)):
        carrier.orbit = dataclasses.replace(carrier.orbit, semi_major_axis_km=6928.0, eccentricity=eccentricity,
                                            inclination_deg=97.6, arg_periapsis_deg=30.0, true_anomaly_deg=anomaly)
        source, mean = orbitalMotion.ClassicElements(), orbitalMotion.ClassicElements()
        source.a, source.e, source.i, source.Omega = 6928.0e3, eccentricity, math.radians(97.6), 0.0
        source.omega, source.f = math.radians(30.0), math.radians(anomaly)
        cl_mean_osc_map(constants.CENTRAL_BODY_EQUATORIAL_RADIUS_KM["earth"] * 1e3, constants.EARTH_J2, source, mean, -1)
        assert design._mean_axis_m(scenario, carrier) == pytest.approx(mean.a, abs=50.0)


def test_the_error_of_the_place_is_an_error_of_the_height_on_a_slope():
    """All parts add as squares. A radar altimeter hears the nearest place, so its pointing moves nothing."""
    flat = altimeter.altimeter_result(_atlas(slope_deg=0.0), _view(500.0))
    steep = altimeter.altimeter_result(_atlas(slope_deg=10.0), _view(500.0))
    assert flat.pointing_m == 0.0 and steep.pointing_m == pytest.approx(steep.place_m * math.tan(math.radians(10.0)))
    radar = altimeter.altimeter_result(payloads.AltimeterConfig(orbit_error_cm=3.0, other_error_cm=4.0), _view(500.0))
    assert radar.place_m == 0.0 and radar.height_m == pytest.approx(math.hypot(radar.precision_m, 0.05))


def test_what_does_not_work_is_a_note():
    """A radar that looks outside its beam, an echo under the noise, and too few photons."""
    radar = payloads.AltimeterConfig()
    assert any("must look down" in note for note in altimeter.altimeter_result(radar, _view(500.0, off_nadir_deg=2.0)).notes)
    weak = dataclasses.replace(radar, peak_power_w=0.001)
    assert any("weaker than the noise" in note for note in altimeter.altimeter_result(weak, _view(500.0)).notes)
    assert any("3 photons" in note for note in
               altimeter.altimeter_result(_atlas(output_hz=10000.0, pulse_energy_uj=1.0), _view(500.0)).notes)
    assert altimeter.altimeter_result(radar, _view(500.0)).notes == ()


def test_an_orbit_over_the_equator_and_another_body_give_the_reason():
    """Their ground tracks have no spacing, or are not computed."""
    with pytest.raises(design.PayloadError, match="in the equator"):
        altimeter.altimeter_result(payloads.AltimeterConfig(), _view(500.0, 0.0))
    with pytest.raises(design.PayloadError, match="Earth only"):
        altimeter.altimeter_result(payloads.AltimeterConfig(), geometry.View(4e5, 0.0, 3396190.0, 4.2828e13))


def test_the_crossings_of_a_latitude_and_their_gaps():
    """A track that goes north at 170 and at -170 deg, over the date line, and south at 10 deg."""
    time_s = np.array([0.0, 10.0, 20.0, 30.0, 40.0])
    found = altimeter.crossings(time_s, np.array([-5.0, 5.0, -5.0, 5.0, 6.0]), np.array([160.0, 180.0, -160.0, -180.0, -170.0]), 0.0)
    assert [item.north for item in found] == [True, False, True] and [item.time_s for item in found] == [5.0, 15.0, 25.0]
    assert [item.longitude_deg for item in found] == pytest.approx([170.0, -170.0, -170.0])
    mean, widest = altimeter.gaps_km([found[0], found[2]], RADIUS_M / 1e3)
    around = 2.0 * math.pi * RADIUS_M / 1e3
    assert mean == pytest.approx(around / 2.0) and widest == pytest.approx(around * 340.0 / 360.0)


# -- in a scenario and along a run ----------------------------------------------------------------------------------

@pytest.fixture
def scenario():
    """Template 55 with its altimeter only."""
    found = load_scenario(api.template("55_earth_observation_payloads.json"))
    found.payloads.items = [item for item in found.payloads.items if item.kind == "altimeter"]
    return found


def test_the_section_is_saved_and_read_back_the_same(scenario):
    """With the section's version 6."""
    data = scenario.to_dict()
    assert data["payloads"]["version"] == 6 and Scenario.from_dict(data).payloads == scenario.payloads


@pytest.mark.parametrize("change, message", [
    ({"sensor": "sonar"}, "sensor must be one of"), ({"output_hz": 5000.0}, "output_hz must not be more"),
    ({"repeat_turns": 0}, "repeat_turns"), ({"beams": 1.5}, "beams")])
def test_an_altimeter_that_makes_no_sense_is_refused(scenario, change, message):
    """Each wrong value is named."""
    scenario.payloads.items[0].altimeter = dataclasses.replace(payloads.AltimeterConfig(), **change)
    with pytest.raises(ScenarioValidationError, match=message):
        scenario.validate()


def test_along_a_run_the_track_has_its_crossings_and_its_height(scenario):
    """Two orbits: neighbouring tracks are the turn of the Earth in one orbit apart, and the height swings with the
    ellipsoid's shape."""
    pytest.importorskip("Basilisk")
    found = over_run.payload_over_run(api.run(scenario), scenario, "altimeter", scenario.spacecraft[0].name)
    places = found.own.places
    assert places.group.count(0) == found.table.rows[2][0] == 3 and len(places.track_deg) == len(found.time_s)
    north = [longitude for longitude, group in zip(places.longitude_deg, places.group) if group == 0]
    orbits = altimeter.orbits_per_turn(design.view_of(scenario, scenario.payloads.items[0])[0].mean_axis_m, 97.59)
    assert (north[0] - north[1]) % 360.0 == pytest.approx(360.0 / orbits, abs=0.02)
    assert found.usable_part == 1.0
    assert 15.0 < found.value("Height over the ellipsoid, most") - found.value("Height over the ellipsoid, least") < 30.0


def test_a_radar_altimeter_that_looks_aside_never_works(scenario):
    """The run points it at nadir; its own look direction is 10 deg off."""
    pytest.importorskip("Basilisk")
    scenario.sim_settings.duration_days = 0.01
    scenario.payloads.items[0].boresight_b = [-math.cos(math.radians(10.0)), 0.0, math.sin(math.radians(10.0))]
    found = over_run.payload_over_run(api.run(scenario), scenario, "altimeter", scenario.spacecraft[0].name)
    assert found.usable_part == 0.0 and any("never looks down" in note for note in found.notes)
