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
"""A camera for other satellites and debris (``payloads.surveillance``, decisions PAY-24 to PAY-26) against the
Space-Based Visible sensor (``docs/models/payload-surveillance.md``)."""

import copy
import dataclasses
import math

import numpy as np
import pytest

from spacemissionstudio import api
from spacemissionstudio.analyses.brightness import lambert_sphere_magnitude
from spacemissionstudio.payloads import over_run, surveillance
from spacemissionstudio.schema import ScenarioValidationError, load_scenario, payloads
from spacemissionstudio.schema.scenario import Scenario

RADIUS_M, MU = 6378136.6, 3.986004415e14


def _sbv(**changes):
    return dataclasses.replace(payloads.SurveillanceConfig(), **changes)


# -- published numbers ----------------------------------------------------------------------------------------------

def test_the_sunlight_gives_the_published_photons_of_a_star():
    """Bessell (1979): 3640 Jy in the band V, 0.55 um and 16 % wide, are 8.8e9 photons for each m^2 and second. Bahcivan et
    al. (2022) have 5.6e10 for the whole visible light."""
    star = 10.0 ** (0.4 * surveillance.SUN_MAGNITUDE)
    assert surveillance.sunlight_photons(550.0, 88.0) * star == pytest.approx(3640.0 * 1.51e7 * 0.16, rel=0.04)
    assert surveillance.sunlight_photons(700.0, 600.0) * star == pytest.approx(5.6e10, rel=0.05)


def test_the_faintest_target_is_that_of_the_space_based_visible_sensor():
    """Harrison and Chow (1996), for a signal over noise of 6 and 100 electrons a second of dark current: 14.6 mag for a
    camera that follows a target for 1 s, and 13.3 mag for 0.4 s at 15 arcsec/s. In orbit, about 15 mag."""
    goal = _sbv(dark_current_e_s=100.0, exposure_s=1.0, tracking="follow")
    assert surveillance.limiting_magnitude(goal, 15.0) == pytest.approx(14.6, abs=0.1)
    held = _sbv(dark_current_e_s=100.0)
    assert 13.3 < surveillance.limiting_magnitude(held, 15.0) < 14.0
    in_orbit = _sbv(exposure_s=1.6, frame_time_s=2.0)
    assert surveillance.limiting_magnitude(in_orbit, 15.0) == pytest.approx(14.8, abs=0.3)


def test_the_pixel_the_picture_and_the_full_pixel_are_those_of_the_sensor():
    """Stokes et al. (1998): 60 urad, 1.4 deg, full at about 7 mag, and directions to 4 arcsec."""
    camera = _sbv()
    assert surveillance.pixel_arcsec(camera) * math.pi / 648000.0 == pytest.approx(60e-6)
    assert 2.0 * surveillance.half_angle_deg(camera, camera.pixels_across) == pytest.approx(1.4, abs=0.05)
    found = surveillance.surveillance_result(camera)
    assert 6.0 < found.full_mag < 8.0 and found.direction_arcsec == pytest.approx(4.0, abs=0.5)


# -- the model ------------------------------------------------------------------------------------------------------

def test_the_magnitude_is_that_of_the_brightness_analysis():
    """The same sphere (Hostetler and Cowardin, NTRS 20190033905)."""
    for phase in (0.0, 1.0, 3.0):
        assert surveillance.magnitude(1.5, 0.175, 1.2e6, phase) == pytest.approx(lambert_sphere_magnitude(1.5, 0.175, 1.2e6, phase))


def test_the_faintest_target_has_just_the_needed_signal_over_noise():
    """And the smallest and the farthest one of the design case too."""
    camera = _sbv(frames=4)
    limit = surveillance.limiting_magnitude(camera, 500.0)
    assert surveillance.signal_to_noise(camera, limit, 500.0) == pytest.approx(camera.snr)
    found = surveillance.surveillance_result(camera)
    for change in ({"target_size_m": found.smallest_m}, {"target_range_km": found.farthest_km}):
        assert surveillance.surveillance_result(dataclasses.replace(camera, **change)).signal_to_noise == pytest.approx(camera.snr)


def test_a_target_that_moves_faster_gives_less_light_to_a_pixel_unless_the_camera_follows():
    """Twice the motion, half the time."""
    assert surveillance.dwell_s(_sbv(), 200.0) == pytest.approx(2.0 * surveillance.dwell_s(_sbv(), 400.0))
    assert surveillance.dwell_s(_sbv(tracking="follow"), 400.0) == _sbv().exposure_s


def test_a_target_that_is_too_faint_or_too_bright_is_a_note():
    """Both are named."""
    assert any("too faint" in note for note in surveillance.surveillance_result(_sbv(target_size_m=0.1)).notes)
    assert any("shorter exposure" in note for note in surveillance.surveillance_result(_sbv(target_size_m=300.0)).notes)
    assert surveillance.surveillance_result(_sbv()).notes == ()


def test_the_shadow_the_limb_and_the_sun_hide_a_target():
    """The Sun along +x, a camera 600 km over +y."""
    sun = np.array([[1.496e11, 0.0, 0.0]])
    behind, beside = np.array([[-7.0e6, 0.0, 0.0]]), np.array([[-7.0e6, 6.4e6, 0.0]])
    assert not surveillance.in_sunlight(behind, sun, RADIUS_M)[0] and surveillance.in_sunlight(beside, sun, RADIUS_M)[0]
    place = np.array([[0.0, RADIUS_M + 600e3, 0.0]])

    def clear(*direction, **changes):
        line = np.array([direction]) / np.linalg.norm(direction)
        return bool(surveillance.clear_of_glare(_sbv(**changes), place, line, sun, RADIUS_M)[0])

    assert clear(-1.0, 0.0, 0.0) and clear(0.0, 1.0, 0.0)
    assert not clear(1.0, 0.0, 0.0) and clear(1.0, 0.0, 0.0, min_sun_deg=0.0)  # at the Sun
    assert not clear(-1.0, -1.0, 0.0)  # at the ground: the limb is 24 deg below the horizontal
    low = math.radians(-22.0)
    assert not clear(-math.cos(low), math.sin(low), 0.0) and clear(-math.cos(low), math.sin(low), 0.0, min_limb_deg=1.0)


def test_the_way_between_two_samples_is_that_of_the_orbit():
    """Samples each 60 s: within a metre and a centimetre a second."""
    target = payloads.SpaceTargetConfig("a", 1.0, 550.0, 97.6, 30.0, 40.0)
    t, fine = np.arange(0.0, 601.0, 60.0), np.arange(0.0, 600.0, 7.0)
    place, speed = surveillance.between(t, *surveillance.orbit_of(target, t, MU), fine)
    exact, moving = surveillance.orbit_of(target, fine, MU)
    assert np.abs(place - exact).max() < 1.0 and np.abs(speed - moving).max() < 0.05


def test_the_spells_of_a_detection_are_counted():
    """Also the ones at both ends."""
    assert surveillance.spells(np.array([True, True, False, True, False, False, True])) == 3
    assert surveillance.spells(np.zeros(4, dtype=bool)) == 0


# -- in a scenario and along a run ----------------------------------------------------------------------------------

@pytest.fixture
def scenario():
    """Template 55 with its camera for debris only."""
    found = load_scenario(api.template("55_earth_observation_payloads.json"))
    found.payloads.items = [item for item in found.payloads.items if item.kind == "surveillance"]
    return found


def test_the_section_is_saved_and_read_back_the_same(scenario):
    """With the section's version 7 and its targets."""
    data = scenario.to_dict()
    assert data["payloads"]["version"] == 7 and Scenario.from_dict(data).payloads == scenario.payloads
    assert len(scenario.payloads.items[0].surveillance.targets) == 3


@pytest.mark.parametrize("change, message", [
    ({"tracking": "both"}, "tracking must be one of"), ({"exposure_s": 2.0}, "exposure_s must not be more"),
    ({"width_nm": 1300.0}, "must begin above 100 nm"),
    ({"targets": [payloads.SpaceTargetConfig("a"), payloads.SpaceTargetConfig("A")]}, "names must be unique"),
    ({"targets": [payloads.SpaceTargetConfig("a", altitude_km=10.0)]}, "altitude_km")])
def test_a_camera_that_makes_no_sense_is_refused(scenario, change, message):
    """Each wrong value is named."""
    scenario.payloads.items[0].surveillance = _sbv(**change)
    with pytest.raises(ScenarioValidationError, match=message):
        scenario.validate()


def test_along_a_run_another_spacecraft_is_a_target_too(scenario):
    """It flies 20 km higher and 8 deg ahead, so it is near the middle of the picture while the Sun is on it."""
    pytest.importorskip("Basilisk")
    other = copy.deepcopy(scenario.spacecraft[0])
    other.name = "neighbour"
    other.orbit = dataclasses.replace(other.orbit, true_anomaly_deg=(other.orbit.true_anomaly_deg or 0.0) + 8.0)
    scenario.spacecraft.append(other)
    scenario.payloads.items[0].spacecraft = [scenario.spacecraft[0].name]
    scenario.sim_settings.duration_days = 0.03
    found = over_run.payload_over_run(api.run(scenario), scenario, "watcher", scenario.spacecraft[0].name)
    assert found.table.names[0] == "neighbour" and found.value("Targets") == 4
    times, detected, reachable, brightest, closest = found.table.rows[0]
    assert times >= 1 and 0.0 < detected <= reachable < 0.03 * 1440.0
    assert closest == pytest.approx(2.0 * 6928.0 * math.sin(math.radians(4.0)), rel=0.02) and 3.0 < brightest < 10.0
    assert found.usable_part > 0.5 and not any(label == "Slant range" for label, *_rest in found.channels)
    assert any(label == "Magnitude of neighbour" for label, *_rest in found.channels)


def test_without_targets_or_a_free_view_there_is_a_note(scenario):
    """A camera that looks down, and an empty table."""
    pytest.importorskip("Basilisk")
    scenario.sim_settings.duration_days = 0.01
    result = api.run(scenario)
    payload = scenario.payloads.items[0]
    payload.boresight_b, payload.along_b = [-1.0, 0.0, 0.0], [0.0, 1.0, 0.0]
    found = over_run.payload_over_run(result, scenario, payload.name, scenario.spacecraft[0].name)
    assert found.usable_part == 0.0 and any("always looks at the Earth" in note for note in found.notes)
    payload.surveillance.targets = []
    found = over_run.payload_over_run(result, scenario, payload.name, scenario.spacecraft[0].name)
    assert found.table is None and any("no targets" in note for note in found.notes)
