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
"""The payloads of a scenario (``schema.payloads``, ``payloads.*``, decisions
PAY-1 to PAY-6) against published cameras, a numeric check of the MTF, and
simple geometry."""

import copy
import json
import math

import numpy as np
import pytest

from spacemissionstudio import api
from spacemissionstudio.payloads import design, geometry, optical, outline, over_run
from spacemissionstudio.schema import ScenarioValidationError, load_scenario, payloads
from spacemissionstudio.schema.scenario import Scenario

RADIUS_M, MU = 6378136.6, 3.986004415e14


def _view(altitude_km, off_nadir_deg=0.0):
    return geometry.View(altitude_km * 1e3, off_nadir_deg, RADIUS_M, MU)


def _sentinel_2():
    """Sentinel-2 MSI, 10 m bands: eoPortal (pupil 150 mm, pitch 7.5 um, 12 bit, swath 290 km from 786 km) and the
    Lref of SentiWiki's radiometric table (S2A). The focal length is from the pixel and the 10 m; the transmission and
    the quantum efficiency are assumptions."""
    band = payloads.OpticalBandConfig
    return payloads.OpticalConfig(
        aperture_mm=150.0, focal_length_mm=589.5, transmission=0.6, pixel_pitch_um=7.5, pixels_across=28600,
        read_noise_e=30.0, full_well_e=1e5,
        bands=[band("B2", 492.7, 65.0, 128.0), band("B3", 559.9, 35.0, 128.0), band("B4", 664.6, 31.0, 108.0),
               band("B8", 832.8, 118.0, 103.0, 0.5)])


# -- geometry -------------------------------------------------------------------------------------------------------


def test_the_view_straight_down_is_the_altitude_and_a_known_ground_speed():
    """Straight down, the slant range is the altitude and the ground speed is the one of a circular orbit."""
    view = _view(786.0)
    assert view.slant_range_m == pytest.approx(786e3)
    assert view.incidence_deg == 0.0
    assert view.period_s / 60.0 == pytest.approx(100.5, abs=0.2)  # Sentinel-2: 100.6 min
    assert view.ground_speed_m_s == pytest.approx(2 * math.pi * RADIUS_M / view.period_s)


def test_a_view_to_the_side_closes_the_triangle_with_the_centre():
    """The sum of the angles, and the sine rule, of centre, spacecraft and place."""
    view = _view(700.0, 30.0)
    centre = view.earth_angle_rad(30.0)
    assert view.incidence_deg == pytest.approx(30.0 + math.degrees(centre))
    assert view.slant_range_m == pytest.approx(RADIUS_M * math.sin(centre) / math.sin(math.radians(30.0)))
    assert _view(700.0, -30.0).slant_range_m == view.slant_range_m


def test_a_view_past_the_horizon_says_where_the_horizon_is():
    """The message gives the angle of the horizon, so the user knows what fits."""
    with pytest.raises(geometry.PayloadError, match=r"65 deg off nadir is past the horizon, which is at 64\.\d+ deg"):
        _view(700.0, 65.0)


# -- a camera -------------------------------------------------------------------------------------------------------


def test_sentinel_2_has_its_published_resolution_swath_and_noise():
    """10 m, 290 km and 20.6 deg of Sentinel-2 MSI, and its signal-to-noise ratios (docs/models/payload-camera.md)."""
    camera, view = _sentinel_2(), _view(786.0)
    bands = {band.name: optical.band_result(camera, band, view) for band in camera.bands}
    assert bands["B4"].gsd_along_m == pytest.approx(10.0, rel=0.005)
    assert view.swath_m(optical.half_angle_deg(camera)) / 1e3 == pytest.approx(290.0, rel=0.02)
    assert 2 * optical.half_angle_deg(camera) == pytest.approx(20.6, rel=0.01)
    # In orbit: 154, 168, 142 and 174 (SentiWiki). The transmission and the quantum efficiency are typical values.
    for name, published in (("B2", 154.0), ("B3", 168.0), ("B4", 142.0)):
        assert bands[name].snr == pytest.approx(published, rel=0.25), name
    assert 174.0 < bands["B8"].snr < 1.5 * 174.0  # the wide band: the real one collects less light than the model


def test_sentinel_2_has_its_published_data_rate():
    """1.3 Gbit/s before the compression (eoPortal): four bands of 10 m and six of 20 m, which have pixels of 15 um.
    The three of 60 m are left out: they add under 3 %."""
    camera, view = _sentinel_2(), _view(786.0)
    camera.bands += [payloads.OpticalBandConfig(f"20 m {k}", 1610.0, 90.0, 4.0, 0.7, 15.0) for k in range(6)]
    rate = sum(optical.band_result(camera, band, view).rate_bps for band in camera.bands)
    assert rate == pytest.approx(1.3e9, rel=0.05)


def test_pleiades_has_its_published_resolution_and_an_mtf_above_the_measured_one():
    """HiRI (eoPortal; deLussy et al., ISPRS 2005): f = 12.905 m, 650 mm, 30 % obstruction, 13 um, 0.7 m from 694 km,
    MTF 0.07 at Nyquist with the real optics. The model has perfect optics, so it is above and of the same size."""
    camera = payloads.OpticalConfig(
        aperture_mm=650.0, focal_length_mm=12905.0, obscuration=0.3, pixel_pitch_um=13.0, pixels_across=30000,
        bands=[payloads.OpticalBandConfig("PAN", 650.0, 340.0, 100.0, 0.5, tdi_stages=13)])
    view = _view(694.0)
    band = optical.band_result(camera, camera.bands[0], view)
    assert band.gsd_along_m == pytest.approx(0.7, rel=0.01)
    assert optical.f_number(camera) == pytest.approx(20.0, rel=0.01)
    assert view.swath_m(optical.half_angle_deg(camera)) / 1e3 == pytest.approx(20.0, rel=0.06)
    assert 0.07 < band.mtf_along < 0.2


def _numeric_mtf(frequency, obscuration, count=2001):
    """The overlap of two rings, counted on a grid."""
    x = np.linspace(-1.5, 1.5, count)
    xx, yy = np.meshgrid(x, x)
    ring = lambda shift: ((np.hypot(xx - shift, yy) <= 1.0) & (np.hypot(xx - shift, yy) >= obscuration))  # noqa: E731
    return np.sum(ring(-frequency) & ring(frequency)) / np.sum(ring(0.0))


@pytest.mark.parametrize("obscuration", [0.0, 0.3, 0.6])
def test_the_diffraction_mtf_is_the_overlap_of_two_pupils(obscuration):
    """O'Neill's formula against the overlap of two rings that is counted on a grid."""
    for frequency in (0.05, 0.25, 0.4, 0.496):  # the grid holds shifts up to half the diameter
        assert optical.diffraction_mtf(frequency, obscuration) == pytest.approx(
            _numeric_mtf(frequency, obscuration), abs=0.003), frequency
    assert optical.diffraction_mtf(0.0, obscuration) == pytest.approx(1.0)
    assert optical.diffraction_mtf(1.0, obscuration) == 0.0


def test_a_camera_that_is_limited_by_light_gains_with_the_root_of_the_stages():
    """Four times the stages: four times the signal and, with little other noise, twice the signal-to-noise ratio."""
    camera, view = _sentinel_2(), _view(786.0)
    camera.read_noise_e = 0.0
    camera.bits = 16
    band = camera.bands[2]
    one = optical.band_result(camera, band, view)
    band.tdi_stages = 4
    four = optical.band_result(camera, band, view)
    assert four.signal_e == pytest.approx(4.0 * one.signal_e)
    assert four.snr == pytest.approx(2.0 * one.snr, rel=1e-3)


def test_the_motion_and_a_rate_error_lower_the_sharpness():
    """The motion lowers the MTF along the flight only, a rate error in both directions."""
    camera, view = _sentinel_2(), _view(786.0)
    still = optical.band_result(camera, camera.bands[2], view)
    assert still.motion_px == pytest.approx(1.0)
    assert still.mtf_along / still.mtf_across == pytest.approx(2.0 / math.pi)  # sinc(1/2)
    camera.rate_error_deg_s = 0.01
    drift = optical.band_result(camera, camera.bands[2], view)
    assert drift.drift_px == pytest.approx(math.radians(0.01) * still.line_time_s * 589.5 / 7.5e-3)
    assert drift.mtf_across < still.mtf_across


def test_the_camera_says_when_it_saturates_and_when_it_loses_lines():
    """A note names each band that gets too much light or loses lines."""
    camera, view = _sentinel_2(), _view(786.0)
    camera.full_well_e, camera.integration_ms = 5000.0, 3.0
    found = optical.notes(camera, [optical.band_result(camera, camera.bands[0], view)])
    assert any("full well" in note for note in found)
    assert any("longer than the line time" in note for note in found)


# -- the section of the scenario ------------------------------------------------------------------------------------


@pytest.fixture
def scenario():
    found = load_scenario(api.template("26_earth_observation_data_downlink.json"))
    found.payloads = payloads.PayloadsConfig(items=[payloads.PayloadConfig("camera", optical=_sentinel_2())])
    return found


def test_the_section_is_saved_and_read_back_the_same(scenario):
    """A round trip through the file keeps every value, and a scenario without payloads has no section."""
    scenario.validate()
    data = json.loads(json.dumps(scenario.to_dict()))
    assert "altitude_km" not in data["payloads"]["items"][0]
    assert Scenario.from_dict(data).payloads == scenario.payloads
    scenario.payloads = None
    assert "payloads" not in scenario.to_dict()


def test_a_file_of_a_newer_section_is_refused_with_what_to_do(scenario):
    """A section of a later version is refused, and the message says to update the app (decision PAY-1)."""
    data = scenario.to_dict()
    data["payloads"]["version"] = payloads.PAYLOADS_VERSION + 1
    with pytest.raises(ValueError, match="update SpaceMissionStudio"):
        Scenario.from_dict(data)


@pytest.mark.parametrize("change, message", [
    (lambda p: setattr(p, "kind", "sonar"), "must be one of"),
    (lambda p: setattr(p, "spacecraft", ["nobody"]), "must be names of this scenario's spacecraft"),
    (lambda p: setattr(p, "optical", None), "needs the object 'optical'"),
    (lambda p: setattr(p, "duty_cycle", 1.5), "duty_cycle"),
    (lambda p: setattr(p, "along_b", [0.0, 0.0, 2.0]), "must not point along"),
    (lambda p: setattr(p, "equipment", "nothing"), "is not a camera or an antenna"),
    (lambda p: setattr(p.optical, "scan", "frame"), "integration_ms is needed"),
    (lambda p: setattr(p.optical, "bands", []), "1 to 50 bands"),
    (lambda p: p.optical.bands.append(copy.copy(p.optical.bands[0])), "must be unique"),
])
def test_a_payload_that_makes_no_sense_is_refused(scenario, change, message):
    """Each check of the values names the field that is wrong."""
    change(scenario.payloads.items[0])
    with pytest.raises(ScenarioValidationError, match=message):
        scenario.validate()


def test_a_payload_follows_its_renamed_spacecraft(scenario):
    """A new name of a spacecraft goes into the list of the carriers."""
    from spacemissionstudio.schema import references

    name = scenario.spacecraft[0].name
    scenario.payloads.items[0].spacecraft = [name]
    assert any("payloads" in ref.path for ref in references.find_spacecraft_references(scenario, name))
    references.rename_spacecraft(scenario, name, "other")
    assert scenario.payloads.items[0].spacecraft == ["other"]


# -- the design case and a run --------------------------------------------------------------------------------------


def test_the_design_case_takes_the_altitude_of_the_carriers_orbit(scenario):
    """Without an altitude, the design case is at the mean altitude of the first carrier's orbit."""
    pytest.importorskip("Basilisk")
    case = design.design_case(scenario, "camera")
    assert case.carrier == scenario.spacecraft[0].name
    payload = scenario.payloads.items[0]
    payload.altitude_km, payload.duty_cycle, payload.power_w, payload.standby_power_w = 786.0, 0.25, 200.0, 40.0
    case = design.design_case(scenario, "camera")
    assert case.carrier == ""
    assert case.value("Mean power") == pytest.approx(80.0)
    assert case.value("Data in an orbit") == pytest.approx(case.rate_bps * 0.25 * case.view.period_s / 1e9)
    assert case.value("Swath") * case.value("Ground speed") == pytest.approx(case.value("Area rate"))


def test_an_outline_is_closed_goes_round_the_look_direction_and_has_the_camera_angles(scenario):
    """The edge of the field of view, as the views of the Earth draw it."""
    payload = scenario.payloads.items[0]
    loop = outline.directions_b(payload, scenario.spacecraft[0])
    along, right, look = outline.axes(payload, scenario.spacecraft[0])
    assert np.allclose(np.cross(along, right), look)
    assert np.allclose(right, [0.0, 1.0, 0.0])  # z down, x forward: y is to the right
    assert np.degrees(np.max(np.arctan2(loop @ right, loop @ look))) == pytest.approx(
        optical.half_angle_deg(payload.optical))
    turns = np.einsum("ni,i->n", np.cross(loop, np.roll(loop, -1, axis=0)), look)
    assert (turns > 0.0).all()
    assert len(loop) <= 200


class _Series:
    def __init__(self, time_s, data):
        self.time_s, self.data = np.asarray(time_s, float), np.asarray(data, float)


class _Run:
    """A circular orbit over a body that does not turn, on the equator, eastwards, with the Sun over 0 deg."""

    def __init__(self, name, altitude_m=786e3, attitude=None):
        a = RADIUS_M + altitude_m
        rate = math.sqrt(MU / a ** 3)
        t = np.arange(0.0, 2 * math.pi / rate, 10.0)
        c, s = np.cos(rate * t), np.sin(rate * t)
        zero = np.zeros(len(t))
        self.series = {f"{name}.position_N": _Series(t, a * np.column_stack([c, s, zero])),
                       f"{name}.velocity_N": _Series(t, a * rate * np.column_stack([-s, c, zero])),
                       "ephemeris.sun.position_N": _Series(t, np.tile([1.496e11, 0.0, 0.0], (len(t), 1))),
                       "ephemeris.earth.dcm_PN": _Series(t, np.tile(np.eye(3).ravel(), (len(t), 1)))}
        if attitude is not None:
            self.series[f"{name}.attitude_sigma_BN"] = _Series(t, attitude(t, rate))


def test_over_a_run_without_attitude_the_payload_does_what_its_design_says(scenario):
    """Looking down on a sphere without rotation, the run gives the numbers of the design case."""
    pytest.importorskip("Basilisk")
    payload, name = scenario.payloads.items[0], scenario.spacecraft[0].name
    payload.altitude_km = 786.0
    case = design.design_case(scenario, "camera")
    found = over_run.payload_over_run(_Run(name), scenario, "camera", name)
    assert np.nanmax(np.abs(found.latitude_deg)) < 1e-9
    assert np.nanmedian(found.resolution_along_m) == pytest.approx(10.0, rel=0.005)
    assert np.nanmedian(found.swath_km) == pytest.approx(case.value("Swath"), rel=0.002)
    assert np.nanmedian(found.area_rate_km2_s) == pytest.approx(case.value("Area rate"), rel=0.003)
    assert found.usable_part == pytest.approx((180.0 - 20.0) / 360.0, abs=0.005)  # the Sun above 10 deg
    assert found.work_part == payload.duty_cycle


def test_to_the_right_of_an_eastward_flight_is_south(scenario):
    """The sign of the angle off nadir: positive is to the right of the flight."""
    pytest.importorskip("Basilisk")
    payload, name = scenario.payloads.items[0], scenario.spacecraft[0].name
    payload.off_nadir_deg = 20.0
    found = over_run.payload_over_run(_Run(name), scenario, "camera", name)
    assert np.allclose(found.off_nadir_deg, 20.0)
    assert (found.latitude_deg < -2.0).all()


def test_with_the_attitude_of_the_run_a_payload_that_looks_up_sees_nothing(scenario):
    """With the attitude fixed in space, the camera sees the ground on one side of the orbit only."""
    pytest.importorskip("Basilisk")
    payload, name = scenario.payloads.items[0], scenario.spacecraft[0].name

    def fixed_in_space(t, _rate):
        return np.zeros((len(t), 3))  # the body axes are the inertial ones

    payload.boresight_b, payload.along_b = [-1.0, 0.0, 0.0], [0.0, 1.0, 0.0]
    found = over_run.payload_over_run(_Run(name, attitude=fixed_in_space), scenario, "camera", name)
    assert found.off_nadir_deg[0] == pytest.approx(0.0, abs=1e-6)  # over 0 deg it looks down
    middle = len(found.time_s) // 2
    assert found.off_nadir_deg[middle] == pytest.approx(180.0, abs=0.5)
    assert np.isnan(found.swath_km[middle]) and not found.usable[middle]
    text = over_run.csv_text(found).splitlines()
    assert text[0].startswith("time [s],Angle off nadir [deg]") and text[middle + 1].endswith(",no")
    labels = [value.label for value in over_run.summary(found)]
    assert "Area in a day" in labels


def test_the_command_prints_the_design_case_and_refuses_what_is_not_there(capsys):
    """``payloads FILE`` prints the design case, and an unknown payload ends with status 1."""
    from spacemissionstudio.cli import main

    path = api.template("55_earth_observation_payloads")
    assert main(["payloads", str(path)]) == 0
    text = capsys.readouterr().out
    assert "Swath" in text and "panchromatic" in text and "Along" not in text
    assert main(["payloads", str(path), "--payload", "sonar"]) == 1
    assert "no payload 'sonar', only camera, radar" in capsys.readouterr().err
