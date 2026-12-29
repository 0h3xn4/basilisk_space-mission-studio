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
"""The thermal infrared camera (``payloads.infrared``, decisions PAY-13 and
PAY-14) against Landsat 8 TIRS, CIRC and textbook values
(``docs/models/payload-infrared.md``)."""

import dataclasses
import math

import numpy as np
import pytest

from spacemissionstudio import api
from spacemissionstudio.payloads import design, geometry, infrared, over_run, pass_on
from spacemissionstudio.schema import ScenarioValidationError, load_scenario, payloads
from spacemissionstudio.schema.scenario import Scenario

RADIUS_M, MU = 6378136.6, 3.986004415e14


def _view(altitude_km, off_nadir_deg=0.0):
    return geometry.View(altitude_km * 1e3, off_nadir_deg, RADIUS_M, MU)


def _tirs():
    """Landsat 8 TIRS: f/1.64, 178 mm, 25 um, 1850 pixels, 43 K (Reuter et al., 2010); conversion efficiency 0.8 %, optics
    49 %, 5.5 ms, 4e7 e-/s, 5e6 e- and a background of 180 K (Jhabvala et al., 2011). The read noise and the bits are
    assumptions, and matter little."""
    band = payloads.InfraredBandConfig
    return payloads.InfraredConfig(
        aperture_mm=178.0 / 1.64, focal_length_mm=178.0, transmission=0.49, pixel_pitch_um=25.0, pixels_across=1850,
        integration_ms=5.5, detector_k=43.0, dark_current_e_s=4e7, read_noise_e=500.0, full_well_e=5e6, optics_k=180.0,
        bits=12, bands=[band("B10", 10.9, 0.6, 0.008), band("B11", 12.0, 1.0, 0.008)])


def _circ(**changes):
    """JAXA's CIRC, a microbolometer: 640 x 480 pixels of 25 um, 78 mm, f/1.2, 8 to 12 um. The datasheet's 50 mK at f/1
    and the transmission are assumptions."""
    return payloads.InfraredConfig(**{
        "scan": "frame", "detector": "bolometer", "aperture_mm": 65.0, "focal_length_mm": 78.0, "pixel_pitch_um": 25.0,
        "pixels_across": 640, "pixels_along": 480, "bands": [payloads.InfraredBandConfig("LWIR", 10.0, 4.0)], **changes})


# -- published cameras ----------------------------------------------------------------------------------------------


def test_tirs_has_its_published_resolution_strip_and_noise():
    """100 m, 185 km, and 0.049 and 0.052 K measured in orbit (Montanaro et al., 2014); its makers computed 0.16 K."""
    camera, view = _tirs(), _view(705.0)
    along, _across = infrared.resolution_m(camera, view.slant_range_m, 0.0)
    assert along == pytest.approx(100.0, rel=0.02)
    assert view.swath_m(design.KINDS["infrared"].half_angles_deg(camera)[0]) / 1e3 == pytest.approx(185.0, rel=0.02)
    first, second = (infrared.band_result(camera, band, view) for band in camera.bands)
    assert 0.049 < first.nedt_k < 0.16 and 0.052 < second.nedt_k < 0.16
    assert first.nedt_k == pytest.approx(0.079, abs=0.002) and second.nedt_k == pytest.approx(0.062, abs=0.002)
    assert 1.0 / first.line_time_s == pytest.approx(70.0, rel=0.05)  # rows for each second
    assert max(first.full_well_part, second.full_well_part) < 0.5


def test_circ_has_its_published_picture_and_noise():
    """12 x 9 deg, 128 x 96 km and under 200 m from 600 km; 0.2 K at most, 0.19 K measured."""
    camera, view = _circ(), _view(600.0)
    across, along = design.KINDS["infrared"].half_angles_deg(camera)
    assert (2.0 * across, 2.0 * along) == (pytest.approx(12.0, abs=0.4), pytest.approx(9.0, abs=0.3))
    assert infrared.resolution_m(camera, view.slant_range_m, 0.0)[0] == pytest.approx(200.0, rel=0.05)
    assert view.swath_m(across) / 1e3 == pytest.approx(128.0, rel=0.05)
    band = infrared.band_result(camera, camera.bands[0], view)
    assert 0.05 < band.nedt_k < 0.2 and math.isnan(band.saturation_k)


def test_the_cooler_of_tirs_draws_80_watts_for_each_watt():
    """80 W for each watt from the cold stage at 43 K (Otero et al., 2013) is 7.5 % of Carnot's limit from 300 K, inside the
    3 to 15 % that Radebaugh gives."""
    camera = _tirs()
    camera.cold_load_w, camera.cooler_efficiency = 1.0, 0.075
    assert infrared.cooler_power_w(camera) == pytest.approx(80.0, rel=0.01)
    camera.detector = "bolometer"
    assert infrared.cooler_power_w(camera) == 0.0


# -- the parts of the model -----------------------------------------------------------------------------------------


def test_the_photons_of_a_black_body_are_those_of_the_textbooks():
    """All photons: 1.5205e15 T^3 / pi for each m^2 and sr. The derivative is the one of the sum."""
    whole = sum(infrared.photon_radiance(300.0, low, 1.25 * low) for low in 0.8 * 1.25 ** np.arange(38))
    assert whole * math.pi == pytest.approx(1.5205e15 * 300.0 ** 3, rel=0.002)
    slope = (infrared.photon_radiance(300.5, 10.0, 12.0) - infrared.photon_radiance(299.5, 10.0, 12.0))
    assert infrared._slope(300.0, 10.0, 12.0, True) == pytest.approx(slope, rel=1e-4)


def test_a_warmer_detector_has_more_dark_current_and_more_noise():
    """Rule 07 at 77 K for 10 um is some 1e-5 A/cm^2, and grows by more than ten times in 10 K."""
    assert 3e-6 < infrared.rule_07_a_cm2(77.0, 10.0) < 1e-4
    assert infrared.rule_07_a_cm2(87.0, 10.0) > 10.0 * infrared.rule_07_a_cm2(77.0, 10.0)
    assert infrared.rule_07_a_cm2(140.0, 4.635) == pytest.approx(infrared.rule_07_a_cm2(140.0, 4.636), rel=0.02)
    camera, view = payloads.InfraredConfig(), _view(550.0)
    cold = infrared.band_result(camera, camera.bands[0], view)
    camera.detector_k = 90.0
    warm = infrared.band_result(camera, camera.bands[0], view)
    assert warm.nedt_k > 1.3 * cold.nedt_k and warm.integration_s < cold.integration_s


def test_averaging_reads_lowers_the_noise_by_their_root():
    """Four reads: half the noise."""
    for camera in (_tirs(), _circ()):
        band = camera.bands[0]
        one = infrared.band_result(camera, band, _view(600.0)).nedt_k
        assert infrared.band_result(camera, dataclasses.replace(band, reads=4), _view(600.0)).nedt_k == pytest.approx(one / 2.0)


def test_the_integration_time_fills_half_of_the_well_and_fits_in_a_line():
    """Without a given one, the app chooses it: half a full well, or the line time where that is shorter."""
    camera, view = payloads.InfraredConfig(), _view(550.0)
    band = infrared.band_result(camera, camera.bands[0], view)
    assert band.full_well_part == pytest.approx(0.5) and band.integration_s < band.line_time_s
    camera.full_well_e = 1e12
    band = infrared.band_result(camera, camera.bands[0], view)
    assert band.integration_s == pytest.approx(band.line_time_s)
    camera.full_well_e, camera.integration_ms = 5e6, 50.0
    found = infrared.notes(camera, [infrared.band_result(camera, camera.bands[0], view)])
    assert any("full well" in note for note in found) and any("longer than the line time" in note for note in found)


def test_a_scene_at_the_saturation_temperature_fills_the_well():
    """The temperature that the page gives, put in as the scene, fills the pixel to 100 %."""
    camera, view = _tirs(), _view(705.0)
    hot = infrared.band_result(camera, camera.bands[1], view).saturation_k
    assert infrared.band_result(dataclasses.replace(camera, scene_k=hot), camera.bands[1], view).full_well_part == pytest.approx(1.0)


def test_a_hot_fire_is_seen_smaller_at_a_short_wave():
    """Fires shine at 4 um and the ground does not: the smallest fire is far smaller there. A noisier ground hides more."""
    camera, view = payloads.InfraredConfig(), _view(550.0)
    short, long = (infrared.band_result(camera, payloads.InfraredBandConfig("b", middle, 0.8), view)
                   for middle in (3.8, 11.0))
    assert short.fire_m2 < 0.1 * long.fire_m2
    pixel = infrared.resolution_m(camera, view.slant_range_m, 0.0)[0] ** 2
    assert 0.0 < long.fire_m2 < 0.05 * pixel
    noisy = infrared.band_result(dataclasses.replace(camera, background_k=5.0), payloads.InfraredBandConfig("b", 11.0, 0.8), view)
    assert noisy.fire_m2 > 4.0 * long.fire_m2


# -- in a scenario --------------------------------------------------------------------------------------------------


@pytest.fixture
def scenario():
    found = load_scenario(api.template("26_earth_observation_data_downlink.json"))
    found.payloads = payloads.PayloadsConfig(items=[payloads.PayloadConfig(
        "infrared", "infrared", altitude_km=705.0, power_w=120.0, standby_power_w=90.0, duty_cycle=0.5, infrared=_tirs())])
    return found


def test_the_section_is_saved_and_read_back_the_same(scenario):
    """The bands keep their type, and the section has the version of this kind (decision PAY-10)."""
    data = scenario.to_dict()
    assert data["payloads"]["version"] == 3
    assert Scenario.from_dict(data).payloads == scenario.payloads


@pytest.mark.parametrize("change, message", [
    (lambda p: setattr(p.infrared, "detector", "film"), "must be one of"),
    (lambda p: setattr(p.infrared, "fire_k", 300.0), "more than scene_k"),
    (lambda p: setattr(p.infrared.bands[0], "width_um", 30.0), "less than twice"),
    (lambda p: setattr(p.infrared, "bands", []), "1 to 50 bands"),
])
def test_a_camera_that_makes_no_sense_is_refused(scenario, change, message):
    """Each check of the values names the field that is wrong."""
    change(scenario.payloads.items[0])
    with pytest.raises(ScenarioValidationError, match=message):
        scenario.validate()


def test_the_cooler_must_fit_in_the_power_also_in_standby(scenario):
    """The cooler works all the time, so a standby power under its own is named. Its heat is passed on with the rest."""
    pytest.importorskip("Basilisk")
    case = design.design_case(scenario, "infrared")
    cooler = case.value("Cooler power")
    assert not case.notes and cooler == pytest.approx(0.5 * 257.0 / 43.0 / 0.05)
    assert case.mean_heat_w == case.mean_power_w == pytest.approx(105.0)
    scenario.payloads.items[0].standby_power_w = 10.0
    assert "in standby of 10 W is less than" in design.design_case(scenario, "infrared").notes[0]
    states = {state.part: state for state in pass_on.states(scenario, "infrared", scenario.spacecraft[0].name)}
    assert "25 µm, 178 mm" in states["detector"].gives


def test_along_a_run_it_works_by_day_and_night(scenario):
    """The heat of the ground needs no Sun, so the camera can work on the whole orbit."""
    pytest.importorskip("Basilisk")
    from test_payloads import _Run

    name = scenario.spacecraft[0].name
    found = over_run.payload_over_run(_Run(name, 705e3), scenario, "infrared", name)
    assert found.usable.all() and (found.sun_elevation_deg < -20.0).any()
    assert np.median(found.resolution_along_m) == pytest.approx(99.0, rel=0.01)
