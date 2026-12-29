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
"""A broadband antenna with several beams (``payloads.broadband``, decisions PAY-27 to PAY-30) against ITU-R S.1528, ITU-R
BO.1784 and the links of del Portillo et al. (2019) (``docs/models/payload-broadband.md``)."""

import dataclasses
import math

import numpy as np
import pytest

from spacemissionstudio import api
from spacemissionstudio.payloads import broadband, design, over_run
from spacemissionstudio.schema import ScenarioValidationError, load_scenario, payloads
from spacemissionstudio.schema.scenario import Scenario

RADIUS_M = 6378136.6


def _antenna(**changes):
    return dataclasses.replace(payloads.BroadbandConfig(), **changes)


def _view(altitude_km=550.0, off_nadir_deg=0.0):
    """The design case of a payload at this height, of a spherical Earth."""
    return design.View(altitude_km * 1e3, off_nadir_deg, RADIUS_M, 3.986004415e14)


# -- published numbers ----------------------------------------------------------------------------------------------

#: Del Portillo et al. (2019), the user links: GHz, km, deg, EIRP [dBW], gain of the terminal [dBi], its noise temperature
#: [K], loss in the air [dB], free-space loss [dB], C/N0 and the C/I of the neighbours, the polarisation and the amplifier
#: [dB], margin [dB], modulation and coding, and the data rate [Mbit/s].
LINKS = {
    "Telesat": (18.5, 2439.0, 20.0, 36.0, 43.5, 285.3, 2.0, 185.5, 9.6, (30.0, 25.0, 20.0), 0.85, "16APSK 28/45", 558.7),
    "OneWeb": (13.5, 1504.0, 55.0, 34.6, 38.3, 350.1, 0.41, 178.6, 10.5, (25.0, 20.0, 30.0), 0.76, "16APSK 2/3", 599.4),
    "SpaceX": (13.5, 1684.0, 40.0, 36.7, 37.7, 362.9, 0.53, 179.6, 12.0, (25.0, 22.0, 25.0), 0.82, "16APSK 3/4", 674.3)}


@pytest.mark.parametrize("name", LINKS)
def test_the_links_of_three_constellations_have_the_published_modulation_and_speed(name):
    """One beam with 250 MHz. The signal over the noise is within 1 dB, with 2.5 dB of losses and back-off."""
    ghz, km, elevation, eirp, gain, temperature, air, spreading, over_noise, others, margin, modcod, mbps = LINKS[name]
    link = _antenna(frequency_ghz=ghz, bandwidth_mhz=250.0, polarisations=1, colours=1, rings=0, margin_db=margin,
                    terminal_g_t_db_k=gain - 10.0 * math.log10(temperature),
                    air_loss_db=air * math.sin(math.radians(elevation)))
    together = -10.0 * math.log10(10.0 ** (-over_noise / 10.0) + sum(10.0 ** (-other / 10.0) for other in others))
    assert broadband.modcod_of(link, together) == modcod
    assert broadband.speed_of(link, together) / 1e6 == pytest.approx(mbps, rel=0.002)
    found = broadband.ratios_db(link, eirp - 10.0 * math.log10(link.power_w), -300.0, km * 1e3, elevation)[0]
    assert found == pytest.approx(over_noise, abs=1.0)
    near = broadband.ratios_db(link, 0.0, -300.0, 1.0, 90.0)[0] - broadband.ratios_db(link, 0.0, -300.0, km * 1e3, 90.0)[0]
    one_metre = 20.0 * math.log10(4.0 * math.pi * ghz * 1e9 / 299792458.0)
    assert near + one_metre == pytest.approx(spreading, abs=0.06)


def test_the_beam_has_the_reference_pattern():
    """ITU-R S.1528: 3 dB down at half the beam width, 12.4 dB before the first side lobe, -25 log10 after it, 0 dBi."""
    antenna = _antenna(beam_deg=2.0)
    peak = broadband.peak_gain_dbi(antenna)
    below = broadband.gain_dbi(antenna, np.array([0.0, 1.0, 2.58, 2.6, 6.3, 63.2, 89.0, 91.0])) - peak
    assert below[:3] == pytest.approx([0.0, -3.0, -3.0 * 2.58 ** 1.5], abs=1e-6)
    assert below[3:5] == pytest.approx([-20.0, -20.0]) and below[5] == pytest.approx(max(-45.0, -peak))
    assert below[6] == pytest.approx(-peak)  # 0 dBi
    assert below[7] == pytest.approx(max(15.0 - 20.0 + 0.25 * peak, 0.0) - peak)


# -- the honeycomb --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("colours", payloads.BROADBAND_COLOURS)
def test_beams_of_one_colour_are_as_far_apart_as_the_colours_allow(colours):
    """The square of their distance over that of neighbours is the number of colours, and each colour is used."""
    antenna = _antenna(rings=4, colours=colours)
    angles, colour = broadband.honeycomb(antenna)
    assert len(angles) == 61 and angles[0] == pytest.approx([0.0, 0.0]) and set(colour) == set(range(colours))
    apart = np.hypot(*(angles[:, None, :] - angles[None, :, :]).transpose(2, 0, 1)) / (antenna.spacing * antenna.beam_deg)
    same = (colour[:, None] == colour[None, :]) & (apart > 0.0)
    assert apart[same].min() ** 2 == pytest.approx(colours)


def test_the_cells_of_the_beams_cover_the_ground_once():
    """The area of 19 cells is that of 19 hexagons, seen from 550 km."""
    antenna = _antenna(beam_deg=1.0)
    found = broadband.broadband_result(antenna, _view())
    side = 550.0 * math.radians(antenna.spacing * antenna.beam_deg)
    assert found.area_km2 == pytest.approx(19 * math.sqrt(3.0) / 2.0 * side ** 2, rel=0.01)
    assert found.middle_width_km == pytest.approx(550.0 * math.radians(1.0), rel=0.001)


def test_to_the_side_the_beams_are_larger_and_the_link_is_weaker():
    """30 deg off nadir: the elevation is that of the round Earth."""
    down, aside = (broadband.broadband_result(_antenna(rings=0), _view(off_nadir_deg=angle)) for angle in (0.0, 30.0))
    elevation = math.degrees(math.acos(math.sin(math.radians(30.0)) * (RADIUS_M + 550e3) / RADIUS_M))
    assert aside.beams[0].elevation_deg == pytest.approx(elevation) and down.beams[0].elevation_deg == pytest.approx(90.0)
    assert aside.area_km2 > 1.3 * down.area_km2 and aside.beams[0].over_noise_db < down.beams[0].over_noise_db - 1.0
    assert np.mean(aside.beams[0].edge_km[:, 0]) == pytest.approx(550.0 * math.tan(math.radians(30.0)), rel=0.05)


# -- the capacity ---------------------------------------------------------------------------------------------------

def test_only_beams_of_the_same_colour_disturb_each_other():
    """One beam has only the other causes. More colours give a cleaner signal, and less band."""
    alone = broadband.broadband_result(_antenna(rings=0, other_disturbance_db=17.0), _view()).beams[0]
    assert alone.over_others_db == pytest.approx(17.0)
    found = {colours: broadband.broadband_result(_antenna(colours=colours), _view()) for colours in payloads.BROADBAND_COLOURS}
    clean = [found[colours].beams[0].over_others_db for colours in payloads.BROADBAND_COLOURS]
    assert clean == sorted(clean) and broadband.beam_band_hz(_antenna(colours=4)) == 500e6
    assert found[4].speed_bps > found[1].speed_bps and found[4].speed_bps > found[7].speed_bps
    assert any("have no link" in note for note in found[1].notes) and not found[4].notes


def test_the_middle_of_a_beam_is_faster_than_its_edge():
    """So the mean of the cell is less than the speed in the middle."""
    antenna = _antenna(rings=0, other_disturbance_db=100.0, power_w=0.3)
    beam = broadband.broadband_result(antenna, _view()).beams[0]
    assert beam.speed_bps < broadband.speed_of(antenna, beam.over_noise_db)


def test_an_antenna_without_a_link_is_an_error():
    """Too weak, or too low over the horizon."""
    for antenna, view in ((_antenna(power_w=1e-4), _view()), (_antenna(rings=0), _view(off_nadir_deg=62.0))):
        with pytest.raises(broadband.PayloadError, match="no beam has a link"):
            broadband.broadband_result(antenna, view)


# -- in a scenario and along a run ----------------------------------------------------------------------------------

@pytest.fixture
def scenario():
    """Template 55 with its broadband antenna only."""
    found = load_scenario(api.template("55_earth_observation_payloads.json"))
    found.payloads.items = [item for item in found.payloads.items if item.kind == "broadband"]
    return found


def test_the_section_is_saved_and_read_back_the_same(scenario):
    """With the section's version 8 and its places."""
    data = scenario.to_dict()
    assert data["payloads"]["version"] == 8 and Scenario.from_dict(data).payloads == scenario.payloads
    assert [place.name for place in scenario.payloads.items[0].broadband.places] == ["Athens", "Madrid", "Berlin"]


@pytest.mark.parametrize("change, message", [
    ({"colours": 5}, "colours must be one of"), ({"polarisations": 3}, "polarisations"),
    ({"rings": 6, "beam_deg": 20.0}, "must be less than 90 deg"), ({"sidelobe_db": -40.0}, "sidelobe_db"),
    ({"places": [payloads.UserPlaceConfig("a"), payloads.UserPlaceConfig("A")]}, "names must be unique"),
    ({"places": [payloads.UserPlaceConfig("a", latitude_deg=95.0)]}, "latitude_deg")])
def test_an_antenna_that_makes_no_sense_is_refused(scenario, change, message):
    """Each wrong value is named."""
    scenario.payloads.items[0].broadband = _antenna(**change)
    with pytest.raises(ScenarioValidationError, match=message):
        scenario.validate()


def test_the_design_case_has_no_data_to_store_and_its_heat_is_what_it_does_not_send(scenario):
    """Its drawing has each beam. A payload with less power than its beams send gets a note (decision PAY-30)."""
    payload = scenario.payloads.items[0]
    case = design.design_case(scenario, payload.name)
    assert not any(value.label.startswith("Data") for value in case.values)
    assert case.mean_heat_w == pytest.approx(case.value("Mean power") - payload.duty_cycle * 37 * 2.5)
    assert len(case.pattern.outlines_km) == 37 and case.pattern.groups == [f"Colour {k}" for k in (1, 2, 3, 4)]
    payload.power_w = 80.0
    assert any("more than the power" in note for note in design.design_case(scenario, payload.name).notes)


def test_along_a_run_a_place_on_the_track_has_the_speed_of_the_design_case(scenario):
    """The middle of the first beam passes over it. A place on the other side of the Earth waits for the whole run."""
    pytest.importorskip("Basilisk")
    scenario.sim_settings.duration_days = 0.02
    result = api.run(scenario)
    payload, carrier = scenario.payloads.items[0], scenario.spacecraft[0].name
    payload.broadband.places = []
    found = over_run.payload_over_run(result, scenario, payload.name, carrier)
    assert found.table is None and any("no places" in note for note in found.notes)
    middle = len(found.own.places.track_deg) // 2
    latitude, longitude = found.own.places.track_deg[middle]
    payload.broadband.places = [payloads.UserPlaceConfig("below", float(latitude), float(longitude)),
                                payloads.UserPlaceConfig("far", -float(latitude), float((longitude + 360.0) % 360.0 - 180.0))]
    found = over_run.payload_over_run(result, scenario, payload.name, carrier)
    case = design.design_case(scenario, payload.name)
    (times, served, wait, _mean, fastest), far = found.table.rows
    width = (6 * math.sqrt(3.0) / 2.0 + 1) * payload.broadband.spacing * case.value("Width of the first beam")  # along the flight
    assert times == 1 and served * 60.0 == pytest.approx(width / case.value("Ground speed"), abs=10.0)
    assert case.table.rows[0][5] <= fastest < 1.3 * case.table.rows[0][5]
    assert far[0] == 0 and far[1] == 0.0 and far[2] == pytest.approx(0.02 * 1440.0, abs=0.2) and wait < far[2]
    assert found.value("Places served") == 1 and not any(value.label == "Data in a day" for value in over_run.summary(found))


def test_the_longest_wait_counts_the_time_before_the_first_link():
    """And after the last one."""
    t = np.arange(0.0, 100.0, 10.0)
    assert broadband.longest_wait_s(t, np.isin(t, (40.0, 50.0, 70.0))) == 40.0
    assert broadband.longest_wait_s(t, np.zeros(10, dtype=bool)) == 90.0
