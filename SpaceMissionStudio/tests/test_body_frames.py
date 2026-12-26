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

"""Orbit elements on the central body's equator (audit 2026-12 SIM-07,
decision EF-1): frame E, the element frame option, its conversions, runs
and Monte Carlo draws."""

from __future__ import annotations

import copy
import math
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.engine import body_frames
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.base import ScenarioValidationError
from spacemissionstudio.schema.scenario import BODY_EQUATOR_CENTRAL_BODIES, ELEMENT_FRAMES, OrbitIC, Scenario

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"
_EPOCH = "2030-01-01T00:00:00"


def _mars_polar(element_frame: str = "body_equator") -> Scenario:
    """Template 01 around Mars: a 500 km circular orbit, inclination 90 deg
    and node 30 deg, for an hour, recorded once a minute."""
    scenario = load_scenario(_TEMPLATES / "01_two_body_circular_orbit.json")
    scenario.gravity.central_body = "mars barycenter"
    scenario.epoch_utc = _EPOCH
    orbit = scenario.spacecraft[0].orbit
    orbit.semi_major_axis_km, orbit.eccentricity = 3890.0, 0.0  # [km], [-]
    orbit.inclination_deg, orbit.raan_deg, orbit.arg_periapsis_deg = 90.0, 30.0, 0.0  # [deg]
    orbit.anomaly_type, orbit.true_anomaly_deg = "true", 10.0  # [deg]
    orbit.element_frame = element_frame
    scenario.sim_settings.duration_days = 1.0 / 24.0  # [day]
    scenario.sim_settings.record_interval_s = 60.0  # [s]
    scenario.validate()
    return scenario


def test_each_body_with_an_equator_frame_has_a_pole_frame():
    """The schema's list of bodies that offer "body_equator" is the list of
    bodies whose pole engine.body_frames reads; the Earth is in neither."""
    assert set(BODY_EQUATOR_CENTRAL_BODIES) == set(body_frames.POLE_FRAMES)
    assert "earth" not in BODY_EQUATOR_CENTRAL_BODIES
    assert ELEMENT_FRAMES == ("eme2000", "body_equator")


def test_frame_e_has_its_z_on_the_pole_and_its_x_on_the_node():
    """E is right-handed and orthonormal, z on the pole, x on the EME2000
    equator (the node), and a pole on N's z axis has no node."""
    pole = body_frames.pole_from_angles(317.68143, 52.88650)  # Mars, pck00010 at J2000
    dcm = body_frames.frame_from_pole(pole)
    np.testing.assert_allclose(dcm.T @ dcm, np.eye(3), atol=1e-14)
    assert np.linalg.det(dcm) == pytest.approx(1.0)
    np.testing.assert_allclose(dcm[:, 2], pole, atol=1e-14)
    assert dcm[2, 0] == pytest.approx(0.0, abs=1e-14)  # x has no EME2000 z part
    assert math.degrees(math.atan2(dcm[1, 0], dcm[0, 0])) == pytest.approx(317.68143 + 90.0 - 360.0)
    with pytest.raises(body_frames.BodyFrameError):
        body_frames.frame_from_pole([0.0, 0.0, 1.0])


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("body, right_ascension_deg, declination_deg", [
    ("mars barycenter", 317.68143, 52.88650),  # pck00010 BODY499_POLE_RA/DEC at J2000
    ("eros", 11.35, 17.22),  # BODY2000433, constant
    ("moon", 266.857733, 65.641103),  # with the model's periodic terms at J2000
])
def test_the_pole_is_the_iau_pole_at_the_epoch(body, right_ascension_deg, declination_deg):
    """At J2000 (2000-01-01T11:58:55.816 UTC = 12:00 TDB) the pole read
    through SPICE is pck00010's, to 1e-6 deg; the Moon's moves by degrees
    over its 18.6-year cycle, so the epoch matters."""
    dcm = body_frames.dcm_NE(body, "2000-01-01T11:58:55.816")
    pole = dcm[:, 2]
    assert math.degrees(math.atan2(pole[1], pole[0])) % 360.0 == pytest.approx(right_ascension_deg, abs=1e-5)
    assert math.degrees(math.asin(pole[2])) == pytest.approx(declination_deg, abs=1e-5)
    if body == "moon":
        later = body_frames.dcm_NE(body, "2009-06-01T00:00:00")[:, 2]
        assert math.degrees(math.acos(float(np.clip(pole @ later, -1.0, 1.0)))) > 1.0


def test_body_equator_elements_are_checked():
    """The frame is one of the two, only for elements, and never around the
    Earth; EME2000 is the default and is not written to the file."""
    with pytest.raises(ScenarioValidationError, match="element_frame"):
        OrbitIC(type="classical_elements", semi_major_axis_km=7000.0, eccentricity=0.0, inclination_deg=0.0,
                raan_deg=0.0, arg_periapsis_deg=0.0, true_anomaly_deg=0.0, element_frame="ecliptic").validate()
    with pytest.raises(ScenarioValidationError, match="classical_elements only"):
        OrbitIC(type="cartesian", position_km=[7000.0, 0.0, 0.0], velocity_km_s=[0.0, 7.5, 0.0],
                element_frame="body_equator").validate()
    earth = load_scenario(_TEMPLATES / "01_two_body_circular_orbit.json")
    assert "element_frame" not in earth.to_dict()["spacecraft"][0]["orbit"]
    earth.spacecraft[0].orbit.element_frame = "body_equator"
    with pytest.raises(ScenarioValidationError, match="other than the Earth"):
        earth.validate()
    mars = _mars_polar()
    saved = mars.to_dict()
    assert saved["spacecraft"][0]["orbit"]["element_frame"] == "body_equator"
    assert Scenario.from_dict(copy.deepcopy(saved)).spacecraft[0].orbit.element_frame == "body_equator"


@pytest.mark.requires_basilisk
def test_a_polar_orbit_on_mars_equator_passes_over_mars_poles():
    """Audit SIM-07: inclination 90 deg around Mars was 90 deg to the Earth's
    equator, 66 deg from Mars's pole plane. On Mars's equator the orbit
    normal is now square to Mars's pole, and the same elements in EME2000
    give the old orbit."""
    from spacemissionstudio.engine.initial_orbit import orbit_ic_to_rv
    from spacemissionstudio.engine.orbit_conversion import central_body_mu

    mu = central_body_mu("mars barycenter")
    framed, plain = _mars_polar(), _mars_polar("eme2000")
    pole = body_frames.dcm_NE("mars barycenter", _EPOCH)[:, 2]
    r, v = orbit_ic_to_rv(mu, framed.spacecraft[0].orbit, _EPOCH, "mars barycenter")
    normal = np.cross(r, v) / np.linalg.norm(np.cross(r, v))
    assert abs(float(normal @ pole)) < 1e-12
    r_old, v_old = orbit_ic_to_rv(mu, plain.spacecraft[0].orbit, _EPOCH, "mars barycenter")
    old_normal = np.cross(r_old, v_old) / np.linalg.norm(np.cross(r_old, v_old))
    assert math.degrees(math.asin(abs(float(old_normal @ pole)))) > 10.0
    with pytest.raises(Exception, match="central body"):
        orbit_ic_to_rv(mu, framed.spacecraft[0].orbit, _EPOCH)


@pytest.mark.requires_basilisk
def test_switching_the_frame_keeps_the_orbit():
    """orbit_conversion.reframe gives the same state in the other frame; to
    Cartesian and back to body-equator elements gives the elements typed."""
    from spacemissionstudio.engine import orbit_conversion

    orbit = _mars_polar().spacecraft[0].orbit
    state = orbit_conversion.state_km(orbit, "mars barycenter", _EPOCH)
    eme = orbit_conversion.reframe(orbit, "eme2000", "mars barycenter", _EPOCH)
    assert eme.element_frame == "eme2000" and abs(eme.inclination_deg - 90.0) > 10.0
    np.testing.assert_allclose(orbit_conversion.state_km(eme, "mars barycenter", _EPOCH), state, atol=1e-6)
    back = orbit_conversion.convert(orbit_conversion.to_cartesian(orbit, "mars barycenter", _EPOCH),
                                    "classical_elements", "mars barycenter", _EPOCH, element_frame="body_equator")
    assert back.element_frame == "body_equator"
    assert back.inclination_deg == pytest.approx(90.0, abs=1e-9)
    assert back.raan_deg == pytest.approx(30.0, abs=1e-9)


@pytest.mark.requires_basilisk
def test_a_run_reports_its_elements_in_the_frame_they_were_given_in():
    """The run's orbit_elements series are in E for a body-equator orbit
    (90 deg inclination, 30 deg node at the start), the provenance names
    frame E and maps the element series to it; an EME2000 run is as before."""
    from spacemissionstudio.engine.service import SimulationService

    result = SimulationService(_mars_polar()).run()
    inclination = np.degrees(np.asarray(result.series["sat-1.orbit_elements.inclination"].data, dtype=float))
    raan = np.degrees(np.asarray(result.series["sat-1.orbit_elements.raan"].data, dtype=float))
    assert inclination[0] == pytest.approx(90.0, abs=1e-6)
    assert raan[0] % 360.0 == pytest.approx(30.0, abs=1e-6)
    provenance = result.provenance
    assert "E" in provenance.frames and "N -> E" in provenance.transformations
    assert provenance.series_frames["sat-1.orbit_elements.inclination"] == "E"
    assert provenance.series_frames["sat-1.position_N"] == "N"
    plain = SimulationService(_mars_polar("eme2000")).run()
    assert "E" not in plain.provenance.frames
    assert plain.provenance.series_frames["sat-1.orbit_elements.inclination"] == "N"


@pytest.mark.requires_basilisk
def test_monte_carlo_draws_body_equator_elements_around_the_typed_ones(tmp_path):
    """An orbit_elements dispersion of a body-equator orbit spreads the
    elements on the body's equator around the typed ones (90 deg, node
    30 deg), and the drawn values the batch reports are E elements around
    90 deg (in EME2000 the nominal inclination is about 60 deg)."""
    import dataclasses

    from spacemissionstudio.engine import monte_carlo
    from spacemissionstudio.schema.scenario import DispersionConfig

    scenario = _mars_polar()
    scenario.monte_carlo = dataclasses.replace(
        scenario.monte_carlo, enabled=True, num_runs=3, seed=7,
        dispersions=[DispersionConfig(quantity="orbit_elements", spacecraft="sat-1", kind="normal",
                                      element_spread={"inclination_deg": 0.5})])
    scenario.validate()
    nominal = monte_carlo.nominal_elements(scenario, scenario.spacecraft[0])
    assert math.degrees(nominal.i) == pytest.approx(90.0, abs=1e-9)
    assert math.degrees(nominal.Omega) == pytest.approx(30.0, abs=1e-9)
    assert monte_carlo.run_monte_carlo(scenario, scenario.monte_carlo, tmp_path / "batch") == []
    from spacemissionstudio.engine import monte_carlo_results

    batch = monte_carlo_results.load(tmp_path / "batch")
    drawn = [row["sat-1 inclination [deg]"] for row in batch.drawn]
    assert all(abs(value - 90.0) < 3.0 for value in drawn) and len(set(drawn)) == 3
