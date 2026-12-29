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
"""The imaging radar (``payloads.radar``, decisions PAY-10 to PAY-12) against
TerraSAR-X, Sentinel-1 and textbook values (``docs/models/payload-radar.md``)."""

import math

import numpy as np
import pytest

from spacemissionstudio import api
from spacemissionstudio.payloads import design, geometry, over_run, pass_on, radar
from spacemissionstudio.schema import ScenarioValidationError, load_scenario, payloads
from spacemissionstudio.schema.scenario import Scenario

RADIUS_M, MU = 6378136.6, 3.986004415e14


def _view(altitude_km, off_nadir_deg):
    return geometry.View(altitude_km * 1e3, off_nadir_deg, RADIUS_M, MU)


def _terrasar_x(**changes):
    """TerraSAR-X (DLR, Basic Product Specification): 9.65 GHz, 4.8 x 0.7 m, 2 kW, 150 MHz, 2765 Hz of Doppler, a
    Hamming window of 0.6. The duty of the pulses, the noise figure and the losses are assumptions."""
    values = {"processed_doppler_hz": 2765.0, "pulse_duty": 0.15, "noise_figure_db": 4.0, "losses_db": 3.0, **changes}
    return payloads.RadarConfig(frequency_ghz=9.65, antenna_length_m=4.8, antenna_height_m=0.7, peak_power_w=2000.0,
                                bandwidth_mhz=150.0, weighting=0.6, **values)


def _sentinel_1():
    """Sentinel-1 in its strip mode (SentiWiki and eoPortal): 5.405 GHz, 12.3 x 0.821 m, 4368 W, a duty of 8.5 %, a noise
    figure of 3.2 dB. The bandwidth and the losses are assumptions, and there is no window."""
    return payloads.RadarConfig(
        frequency_ghz=5.405, antenna_length_m=12.3, antenna_height_m=0.821, peak_power_w=4368.0, pulse_duty=0.085,
        bandwidth_mhz=50.0, weighting=1.0, noise_figure_db=3.2, losses_db=3.0)


# -- published radars -----------------------------------------------------------------------------------------------


def test_terrasar_x_has_its_published_strip():
    """Strip mode: 3.3 m along, 1.2 m in slant range, 1.70 to 3.49 m on the ground, 30 km wide, noise of -19 to -26 dB."""
    camera, view = _terrasar_x(), _view(514.0, 30.0)
    found = radar.radar_result(camera, view)
    assert found.along_m == pytest.approx(3.3, rel=0.11)
    assert view.swath_m(radar.half_elevation_deg(camera)) / 1e3 == pytest.approx(30.0, rel=0.1)
    speed = (RADIUS_M + 514e3) * 2.0 * math.pi / view.period_s
    for incidence, published in ((90.0, 1.2), (45.0, 1.70), (20.0, 3.49)):
        across = radar.resolution_m(camera, view.slant_range_m, incidence, view.ground_speed_m_s, speed)[1]
        assert across == pytest.approx(published, rel=0.04), incidence
    assert -26.0 < found.nesz_middle_db < -19.0
    assert max(found.azimuth_ambiguity_db, found.range_ambiguity_db) < -17.0  # its specification
    assert 2000.0 < found.prf_hz < 6500.0 and found.clear


@pytest.mark.parametrize("length_km, published, rel", [(5.0, 1.1, 0.1), (10.0, 1.7, 0.25)])
def test_terrasar_x_has_its_published_spotlight(length_km, published, rel):
    """1.1 m for a scene of 5 km and 1.7 m for one of 10 km, with a beam that turns by 0.75 deg to each side."""
    found = radar.radar_result(_terrasar_x(mode="spotlight", scene_length_km=length_km), _view(514.0, 30.0))
    assert found.along_m == pytest.approx(published, rel=rel)
    assert found.scene_s > length_km * 1e3 / 7100.0  # longer than the flight over the scene


def test_sentinel_1_has_its_published_strip():
    """5 m along the flight, 80 km wide at the far beams, and noise of -22 dB or better in the whole strip."""
    camera, view = _sentinel_1(), _view(693.0, 38.0)
    found = radar.radar_result(camera, view)
    assert found.along_m == pytest.approx(5.0, rel=0.12)
    assert view.swath_m(radar.half_elevation_deg(camera)) / 1e3 == pytest.approx(80.0, rel=0.08)
    assert found.nesz_worst_db == pytest.approx(-22.0, abs=1.0)
    assert found.nesz_middle_db < -22.0
    assert 1000.0 < found.prf_hz < 3000.0


# -- the parts of the model -----------------------------------------------------------------------------------------


def test_a_window_widens_a_point_as_in_the_textbooks():
    """The 3 dB width of a Hamming window is 1.30 bins, and of a Hann window 1.44 (Harris, 1978). None has 0.89."""
    assert radar.broadening(1.0) * 0.886 == pytest.approx(0.886, abs=0.002)
    assert radar.broadening(0.54) * 0.886 == pytest.approx(1.30, abs=0.01)
    assert radar.broadening(0.5) * 0.886 == pytest.approx(1.44, abs=0.01)


def test_the_noise_follows_the_radar_equation():
    """Half the power costs 3 dB, twice the area of the antenna gains 6 dB, and twice the bandwidth costs 3 dB."""
    view, speed = _view(514.0, 30.0), 7600.0

    def noise(**changes):
        record = _terrasar_x()
        for name, value in changes.items():
            setattr(record, name, value)
        return radar.nesz_db(record, view, speed, 0.0)

    three = 10.0 * math.log10(2.0)
    assert noise(peak_power_w=1000.0) - noise() == pytest.approx(three)
    assert noise(antenna_length_m=9.6) - noise() == pytest.approx(-2.0 * three)
    assert noise(bandwidth_mhz=300.0) - noise() == pytest.approx(three)


@pytest.mark.parametrize("off_nadir_deg", [20.0, 22.0, 25.0, 30.0])
def test_with_the_pulse_repetition_it_chooses_no_echo_meets_a_pulse(off_nadir_deg):
    """Each echo of the strip, timed one by one, arrives while the radar does not send."""
    record, view = _terrasar_x(), _view(514.0, off_nadir_deg)
    near, far = radar.edges(record, view)
    found = radar.radar_result(record, view)
    assert found.clear
    step, pulse = 1.0 / found.prf_hz, record.pulse_duty / found.prf_hz
    sent = np.arange(200) * step
    for slant in np.linspace(near.slant_range_m, far.slant_range_m, 25):
        start = 2.0 * slant / 299792458.0
        gap = start - sent
        assert not np.any((gap > -pulse) & (gap < pulse)), slant  # [start, start + pulse] and [sent, sent + pulse]


def test_too_slow_or_unclear_pulses_are_named():
    """A pulse repetition under the Doppler bandwidth, and one at which the echoes meet a pulse, each give a note."""
    slow = radar.radar_result(_terrasar_x(prf_hz=2000.0), _view(514.0, 30.0))
    assert any("folds onto itself" in note for note in slow.notes)
    assert slow.azimuth_ambiguity_db > -10.0
    near = 2.0 * radar.edges(_terrasar_x(), _view(514.0, 30.0))[0].slant_range_m / 299792458.0
    unclear = radar.radar_result(_terrasar_x(prf_hz=round(15.0 / near, 3)), _view(514.0, 30.0))
    assert not unclear.clear and "while the radar sends" in unclear.notes[0]


def test_a_radar_that_looks_down_is_refused_with_the_reason():
    """Left and right would fall together, so a radar needs an angle larger than half its beam."""
    with pytest.raises(geometry.PayloadError, match="looks to the side"):
        radar.radar_result(_terrasar_x(), _view(514.0, 0.5))
    with pytest.raises(geometry.PayloadError, match="horizon"):
        radar.radar_result(_terrasar_x(), _view(514.0, 67.0))


# -- in a scenario --------------------------------------------------------------------------------------------------


@pytest.fixture
def scenario():
    found = load_scenario(api.template("26_earth_observation_data_downlink.json"))
    found.payloads = payloads.PayloadsConfig(items=[payloads.PayloadConfig(
        "radar", "radar", off_nadir_deg=30.0, altitude_km=514.0, power_w=1500.0, duty_cycle=0.1, radar=_terrasar_x())])
    return found


def test_a_file_has_the_lowest_version_that_its_kinds_need(scenario):
    """A radar needs version 2 of the section. A file with cameras only stays readable for an earlier app (PAY-10)."""
    data = scenario.to_dict()
    assert data["payloads"]["version"] == 2 and "optical" not in data["payloads"]["items"][0]
    assert Scenario.from_dict(data).payloads == scenario.payloads
    scenario.payloads.items = [payloads.PayloadConfig("camera", optical=payloads.OpticalConfig())]
    data = scenario.to_dict()
    assert data["payloads"]["version"] == 1
    assert Scenario.from_dict(data).payloads == scenario.payloads


@pytest.mark.parametrize("change, message", [
    (lambda p: setattr(p.radar, "mode", "scan"), "must be one of"),
    (lambda p: setattr(p.radar, "pulse_duty", 0.6), "pulse_duty"),
    (lambda p: setattr(p.radar, "channels", 1.5), "channels"),
    (lambda p: setattr(p, "optical", payloads.OpticalConfig()), "remove its 'optical'"),
])
def test_a_radar_that_makes_no_sense_is_refused(scenario, change, message):
    """Each check of the values names the field that is wrong."""
    change(scenario.payloads.items[0])
    with pytest.raises(ScenarioValidationError, match=message):
        scenario.validate()


def test_the_heat_that_is_passed_on_is_the_power_without_the_radiated_part(scenario):
    """What leaves through the antenna does not warm the spacecraft (decision PAY-12)."""
    pytest.importorskip("Basilisk")
    name = scenario.spacecraft[0].name
    case = design.design_case(scenario, "radar")
    assert case.value("Radiated power") == pytest.approx(300.0)
    assert case.mean_power_w == pytest.approx(150.0) and case.mean_heat_w == pytest.approx(150.0 - 30.0)
    node = pass_on.nodes(scenario.spacecraft[0])[0]
    changed = pass_on.pass_on(scenario, "radar", name, ["instrument", "heat"], node)
    changed.validate()
    source = changed.spacecraft[0].thermal.dissipations[-1]
    assert source.power_w == pytest.approx(120.0) and not source.source
    assert all(state.same for state in pass_on.states(changed, "radar", name) if state.part in ("instrument", "heat"))
    scenario.payloads.items[0].power_w = 200.0
    assert any("less than the 300 W" in note for note in design.design_case(scenario, "radar").notes)


def test_a_spotlight_radar_leaves_gaps_in_its_strip(scenario):
    """Between two scenes the beam turns forward again, so the area rate is a part of the one of a strip."""
    strip = design.design_case(scenario, "radar")
    scenario.payloads.items[0].radar.mode = "spotlight"
    spot = design.design_case(scenario, "radar")
    assert 0.1 < spot.value("Area rate") / strip.value("Area rate") < 0.6
    assert spot.value("Data of a scene") == pytest.approx(spot.rate_bps * spot.value("Time of a scene") / 1e9)


def test_along_a_run_the_radar_does_what_its_design_says_also_at_night(scenario):
    """Along a run on a circular orbit, the numbers are those of the design case, with the Sun up or not."""
    pytest.importorskip("Basilisk")
    from test_payloads import _Run

    name = scenario.spacecraft[0].name
    case = design.design_case(scenario, "radar")
    found = over_run.payload_over_run(_Run(name, 514e3), scenario, "radar", name)
    assert found.usable.all() and (found.sun_elevation_deg < -20.0).any()
    assert np.median(found.resolution_along_m) == pytest.approx(case.value("Resolution along the flight"), rel=0.01)
    assert case.value("Resolution across, far") < np.median(found.resolution_across_m) < case.value("Resolution across, near")
    assert np.median(found.area_rate_km2_s) == pytest.approx(case.value("Area rate"), rel=0.01)
    scenario.payloads.items[0].off_nadir_deg = 0.5
    scenario.payloads.items[0].boresight_b = [0.0, 0.0, 1.0]
    with pytest.raises(geometry.PayloadError, match="looks to the side"):
        over_run.payload_over_run(_Run(name, 514e3), scenario, "radar", name)


def test_a_radar_that_sees_the_ground_for_a_part_of_the_run_has_numbers_there(scenario):
    """With the attitude fixed in space, each time at which the radar can work has every value, also the first and the
    last one before the ground is out of sight."""
    pytest.importorskip("Basilisk")
    from test_payloads import _Run

    name, payload = scenario.spacecraft[0].name, scenario.payloads.items[0]
    payload.boresight_b, payload.along_b = [-1.0, 0.0, 0.0], [0.0, 1.0, 0.0]
    run = _Run(name, 514e3, attitude=lambda t, _rate: np.zeros((len(t), 3)))
    found = over_run.payload_over_run(run, scenario, "radar", name)
    assert 0.1 < found.usable_part < 0.5
    assert np.min(found.off_nadir_deg[found.usable]) >= radar.half_elevation_deg(payload.radar)
    assert np.isfinite(found.resolution_along_m[found.usable]).all()
    assert all(np.isfinite(value.value) for value in over_run.summary(found))
