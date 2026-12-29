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
"""The receiver for ships, aircraft and devices (``payloads.receiver``, decisions PAY-15 to PAY-17) against Reports ITU-R
M.2084 and M.2413 and closed formulas (``docs/models/payload-receiver.md``)."""

import dataclasses
import math

import numpy as np
import pytest

from spacemissionstudio import api
from spacemissionstudio.payloads import design, geometry, over_run, receiver
from spacemissionstudio.schema import ScenarioValidationError, load_scenario, payloads
from spacemissionstudio.schema.scenario import Scenario

RADIUS_M, MU = 6378136.6, 3.986004415e14
SHIPS = payloads.ReceiverConfig()  # the values of Report ITU-R M.2084


def _view(altitude_km, off_nadir_deg=0.0):
    return geometry.View(altitude_km * 1e3, off_nadir_deg, RADIUS_M, MU)


def _aircraft(gain_dbi):
    """The receiver of Table A2-1 of Report ITU-R M.2413: 400 K, 2.6 MHz (its noise is -108.4 dBm), 0.5 dB of losses,
    and a transmitter with an e.i.r.p. of 51 dBm."""
    return payloads.ReceiverConfig(
        frequency_mhz=1090.0, tx_power_w=10.0 ** 2.1, message_ms=0.12, interval_s=1.0 / 6.2, channels=1, overlap=2.0,
        rx_gain_dbi=gain_dbi, noise_k=400.0, bandwidth_khz=2600.0, snr_db=0.0, losses_db=0.5)


# -- published numbers ----------------------------------------------------------------------------------------------

def test_the_collisions_of_ships_are_those_of_report_m_2084():
    """1000 ships in reach: 4.8 % of the messages arrive, and of 100 messages at least one with 99.3 %."""
    assert receiver.message_arrives(SHIPS, 1000) == pytest.approx(0.048, abs=0.001)
    assert receiver.noticed(SHIPS, 1000, 100 * 7.0) == pytest.approx(0.993, abs=0.001)


def test_the_most_ships_are_those_of_report_m_2084():
    """In reach for 818 s: 1420 ships for 80 % of them, and 738 ships for all of them with 99.9 %."""
    assert receiver.most_in_view(SHIPS, 818.0, 0.8) == pytest.approx(1420.0, rel=0.01)
    assert receiver.most_in_view(SHIPS, 818.0, 0.999 ** (1.0 / 738.0)) == pytest.approx(738.0, rel=0.02)


def test_the_reach_and_the_pass_from_950_km_are_those_of_report_m_2084():
    """A radius of 3281 km on the ground, and 16.8 minutes from horizon to horizon."""
    found = receiver.receiver_result(SHIPS, _view(950.0))
    assert found.width_km / 2.0 == pytest.approx(3281.0, rel=0.002)
    assert found.pass_s / 60.0 == pytest.approx(16.8, rel=0.02)
    assert found.area_km2 == pytest.approx(2.0 * math.pi * RADIUS_M ** 2 / 1e6 * 950.0e3 / (RADIUS_M + 950.0e3), rel=1e-3)


@pytest.mark.parametrize("gain_dbi, distance_km, ratio_db", [
    (14.0, 500.0, 25.7), (14.0, 800.0, 21.6), (14.0, 1500.0, 16.2), (11.0, 2500.0, 8.8), (11.0, 3200.0, 6.6), (11.0, 4600.0, 3.5)])
def test_the_link_of_aircraft_is_that_of_report_m_2413(gain_dbi, distance_km, ratio_db):
    """Each column of Table A2-1: the signal over the noise."""
    design_ = _aircraft(gain_dbi)
    assert receiver.sensitivity_dbm(design_) == pytest.approx(-108.4, abs=0.1)
    ratio = receiver.received_dbm(design_, distance_km * 1e3) - receiver.sensitivity_dbm(design_)
    assert ratio == pytest.approx(ratio_db, abs=0.15)


# -- closed formulas ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("beam_deg", [2.0, 33.0, 90.0, 120.0])
def test_a_round_beam_sees_the_cap_that_the_formula_gives(beam_deg):
    """The area of a cone straight down is that of a cap of the sphere."""
    found = receiver.receiver_result(dataclasses.replace(SHIPS, beam_deg=beam_deg, tx_power_w=1e5), _view(550.0))
    angle = _view(550.0).earth_angle_rad(beam_deg / 2.0)
    assert found.area_km2 == pytest.approx(2.0 * math.pi * RADIUS_M ** 2 * (1.0 - math.cos(angle)) / 1e6, rel=0.01)
    assert found.width_km == pytest.approx(2.0 * RADIUS_M * angle / 1e3, rel=0.01)


def test_a_beam_to_the_side_sees_as_wide_as_the_shared_geometry_says():
    """From its near edge to its far edge."""
    found = receiver.receiver_result(dataclasses.replace(SHIPS, beam_deg=20.0), _view(550.0, 40.0))
    assert found.width_km == pytest.approx(_view(550.0, 40.0).swath_m(10.0) / 1e3, rel=0.01)


def test_messages_at_any_time_are_lost_as_in_aloha():
    """Pure ALOHA: exp(-2 G) of the messages arrive. With slots it is exp(-G). A receiver that tells two apart also reads
    those that one other message overlaps."""
    any_time = dataclasses.replace(SHIPS, overlap=2.0, channels=1, message_ms=100.0, interval_s=100.0)
    load = 0.1 * 500.0 / 100.0  # 500 others
    assert receiver.message_arrives(any_time, 501) == pytest.approx(math.exp(-2.0 * load))
    assert receiver.message_arrives(dataclasses.replace(any_time, overlap=1.0), 501) == pytest.approx(math.exp(-load))
    assert receiver.message_arrives(dataclasses.replace(any_time, separable=2), 501) == pytest.approx(
        math.exp(-2.0 * load) * (1.0 + 2.0 * load))
    assert receiver.message_arrives(any_time, 0) == 1.0


def test_a_rare_message_is_noticed_only_when_it_is_sent_in_the_pass():
    """One message an hour and a pass of 6 minutes: a tenth of the transmitters."""
    rare = dataclasses.replace(SHIPS, interval_s=3600.0)
    assert receiver.noticed(rare, 1, 360.0) == pytest.approx(0.1)
    assert receiver.most_in_view(rare, 360.0, 0.9) == 0.0


def test_a_weak_signal_shortens_the_reach_and_says_so():
    """The longest range is where the margin is 0, and the page names it."""
    weak = dataclasses.replace(SHIPS, tx_power_w=0.05)
    found = receiver.receiver_result(weak, _view(550.0))
    assert receiver.received_dbm(weak, receiver.longest_range_m(weak)) == pytest.approx(receiver.sensitivity_dbm(weak))
    assert found.margin_db < 0.0 and "too weak" in found.notes[0]
    assert found.area_km2 < receiver.receiver_result(SHIPS, _view(550.0)).area_km2 / 5.0
    assert "No place" in receiver.receiver_result(dataclasses.replace(SHIPS, tx_power_w=1e-4), _view(550.0)).notes[0]


# -- in a scenario and along a run ----------------------------------------------------------------------------------

@pytest.fixture
def scenario():
    """Template 55 with its receiver only."""
    found = load_scenario(api.template("55_earth_observation_payloads.json"))
    found.payloads.items = [item for item in found.payloads.items if item.kind == "receiver"]
    return found


def test_the_section_is_saved_and_read_back_the_same(scenario):
    """The regions too, with the section's version 4."""
    data = scenario.to_dict()
    assert data["payloads"]["version"] == 4
    again = Scenario.from_dict(data)
    assert again.payloads == scenario.payloads and len(again.payloads.items[0].receiver.regions) == 3


@pytest.mark.parametrize("change, message", [
    ({"message_ms": 8000.0}, "interval_s must not be less than message_ms"), ({"overlap": 3.0}, "overlap"),
    ({"regions": [payloads.TrafficRegionConfig("a"), payloads.TrafficRegionConfig("A")]}, "unique"),
    ({"regions": [payloads.TrafficRegionConfig("a", latitude_deg=91.0)]}, r"regions\[a\].latitude_deg")])
def test_a_receiver_that_makes_no_sense_is_refused(scenario, change, message):
    """Each wrong value is named."""
    scenario.payloads.items[0].receiver = dataclasses.replace(SHIPS, **change)
    with pytest.raises(ScenarioValidationError, match=message):
        scenario.validate()


def test_it_has_no_values_of_an_image(scenario):
    """No swath and no square scene, and the horizon is no fault of a receiver."""
    case = design.design_case(scenario, "ships")
    labels = {value.label for value in case.values}
    assert not labels & {"Swath", "Area rate", "Area in a day", "Data of a square scene"} and not case.notes
    assert case.value("Data rate") * 1e6 == pytest.approx(
        case.value("Transmitters in reach") * case.value("Messages read") / 100.0 * 256 / 7.0)


def test_a_region_under_the_flight_is_in_reach_for_the_time_of_the_design_case():
    """A straight flight over a small region: the seconds in reach and the part that is noticed are those of the pass."""
    design_ = dataclasses.replace(SHIPS, density_per_mkm2=0.0, regions=[
        payloads.TrafficRegionConfig("spot", 0.0, 0.0, 1.0, 1400.0)])
    view = _view(550.0)
    orbit = RADIUS_M + 550.0e3
    time_s = np.arange(-600.0, 601.0, 10.0)
    angle = 2.0 * math.pi * time_s / view.period_s
    down = -np.stack([np.cos(angle), np.sin(angle), np.zeros_like(angle)], axis=1)
    found = receiver.along_run(design_, time_s + 600.0, -orbit * down, down, RADIUS_M, 1.0)
    case, region = receiver.receiver_result(design_, view), found.regions[0]
    assert region.minutes_per_day * 60.0 * 1200.0 / 86400.0 == pytest.approx(case.pass_s, abs=20.0)
    assert region.noticed_part == pytest.approx(float(receiver.noticed(design_, 1400.0, case.pass_s)), abs=0.01)
    assert found.in_view.max() == 1400.0 and found.in_view[0] == 0.0


def test_along_a_run_the_crowded_region_is_noticed_least(scenario, tmp_path):
    """The table has a row for each region, and the file has the transmitters in reach and no column of an image."""
    pytest.importorskip("Basilisk")
    scenario.sim_settings.duration_days = 0.07  # one orbit
    found = over_run.payload_over_run(api.run(scenario), scenario, "ships", scenario.spacecraft[0].name)
    assert found.table.names == ["North Sea", "Gulf of Guinea", "South Atlantic"] and found.table.of == "Region"
    noticed = [row[2] for row in found.table.rows]
    assert noticed[0] < noticed[1] and found.usable.all()
    text = over_run.csv_text(found).splitlines()[0]
    assert "Transmitters in reach" in text and "Swath" not in text
    assert {"Transmitters in reach, most", "Messages read, least"} <= {value.label for value in over_run.summary(found)}
