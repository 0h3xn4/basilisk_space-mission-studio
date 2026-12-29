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
"""Radio occultation (``payloads.occultation``, decisions PAY-18 to PAY-20) against a published simulation, the published
slots of the navigation systems and a ray traced through the same air (``docs/models/payload-occultation.md``)."""

import csv
import dataclasses
import io
import math

import numpy as np
import pytest

from spacemissionstudio import api
from spacemissionstudio.payloads import design, geometry, occultation, over_run
from spacemissionstudio.schema import ScenarioValidationError, load_scenario, payloads
from spacemissionstudio.schema.scenario import Scenario

RADIUS_M, MU = 6378136.6, 3.986004415e14


def _view(altitude_km, inclination_deg, node_deg=0.0):
    return geometry.View(altitude_km * 1e3, 0.0, RADIUS_M, MU, inclination_deg, node_deg)


def _gps(**changes):
    return payloads.OccultationConfig(**{"galileo": False, **changes})


def _sides_deg(found):
    """From the flight axis, ahead or behind."""
    return np.array([min(item.azimuth_deg, 180.0 - item.azimuth_deg) for item in found])


# -- published numbers ----------------------------------------------------------------------------------------------

def test_a_day_of_metop_has_as_many_profiles_as_a_published_simulation():
    """Foelsche et al. (2011): GRAS on MetOp (820 km, 98.7 deg) with 24 GPS satellites and antennas of 70 deg has 636
    profiles in a day, that take 43 to 100 s and move by 81 to 556 km, more towards the sides. Their rays end before the
    ground, so those of the model take longer."""
    found = occultation.occultation_result(_gps(azimuth_deg=70.0), _view(820.0, 98.7)).profiles
    assert len(found) == pytest.approx(636, rel=0.03)
    sides = _sides_deg(found)
    for low, high, time_s, move_km in ((0.0, 10.0, 43.3, 81.3), (60.0, 70.0, 99.6, 555.7)):
        chosen = [item for item, side in zip(found, sides) if low <= side < high]
        assert 1.0 < np.mean([item.duration_s for item in chosen]) / time_s < 1.3
        assert 1.0 < np.mean([item.drift_km for item in chosen]) / move_km < 1.45


def test_a_polar_receiver_has_over_500_profiles_in_a_day():
    """Kursinski et al. (1997): from 800 km with GPS."""
    found = occultation.occultation_result(_gps(azimuth_deg=90.0), _view(800.0, 90.0)).profiles
    assert 500 < len(found) < 750
    assert max(item.latitude_deg for item in found) > 80.0 and min(item.latitude_deg for item in found) < -80.0


def test_the_resolution_and_the_bending_are_those_of_kursinski():
    """1.4 km in height and about 270 km along the ray; 1 to 2 deg of bending at the ground and 2e-5 deg at 80 km."""
    vertical, horizontal = occultation.resolution_km(RADIUS_M + 700e3, occultation.CONSTELLATIONS["gps"].axis_m)
    assert vertical == pytest.approx(1.4, abs=0.1) and horizontal == pytest.approx(270.0, abs=10.0)
    assert 1.0 < occultation.bending_deg(0.0) < 2.0
    assert occultation.bending_deg(80.0) == pytest.approx(2e-5, rel=0.3)


def test_the_slots_are_those_of_the_published_constellations():
    """24 slots each. Galileo's A05 is at 0.153 deg, and GLONASS has 45 deg in a plane and 15 deg between planes."""
    systems = occultation.CONSTELLATIONS
    assert all(len(system.slots) == 24 for system in systems.values())
    galileo = {name: (node, angle) for name, node, angle in systems["galileo"].slots}
    assert galileo["A05"] == pytest.approx((317.632, 0.153)) and galileo["B05"] == pytest.approx((77.632, 15.153))
    assert galileo["C08"] == pytest.approx((197.632, 165.153))
    glonass = {int(name): angle for name, _node, angle in systems["glonass"].slots}
    assert (glonass[1] - glonass[2]) % 360.0 == pytest.approx(45.0) and (glonass[9] - glonass[1]) % 360.0 == pytest.approx(15.0)


def test_the_drift_with_j2_is_close_to_the_published_one():
    """Galileo's published rates also have the Moon and the Sun: 613.7225 deg a day, and -0.0276 deg for the node. The
    axis of GLONASS follows from its period of 40 544 s."""
    system = occultation.CONSTELLATIONS["galileo"]
    node, angle = (math.degrees(rate) * 86400.0 for rate in occultation.drift_rad_s(system.axis_m, system.inclination_deg, MU))
    assert angle == pytest.approx(system.rates_deg_day[1], rel=3e-5) and node == pytest.approx(system.rates_deg_day[0], rel=0.08)
    system = occultation.CONSTELLATIONS["glonass"]
    _node, rate = occultation.drift_rad_s(system.axis_m, system.inclination_deg, MU)
    assert 2.0 * math.pi / rate == pytest.approx(40544.0, rel=2e-4)


# -- the ray and the geometry ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("height_km", [2.0, 10.0, 30.0])
def test_the_bending_is_that_of_a_ray_through_the_same_air(height_km):
    """Bouguer's integral over the exponential air, without the approximation."""
    def index(radius):
        return 1.0 + 315.0e-6 * np.exp(-(radius - RADIUS_M) / 7350.0)

    lowest = RADIUS_M + height_km * 1e3
    impact = lowest * index(lowest)
    root = np.linspace(0.0, math.sqrt(150.0e3), 200001)[1:] - math.sqrt(150.0e3) / 400000.0  # r = lowest + root^2
    radius = lowest + root ** 2
    slope = (index(radius) - 1.0) / 7350.0
    inside = slope / (index(radius) * np.sqrt((index(radius) * radius) ** 2 - impact ** 2)) * 2.0 * root
    bending = 2.0 * impact * float(np.sum(inside)) * (root[1] - root[0])
    # the approximation has no curved path: it is a little low near the ground
    assert math.radians(occultation.bending_deg(height_km)) == pytest.approx(bending, rel=0.25 if height_km < 5.0 else 0.08)


def test_two_antennas_have_the_profiles_of_the_one_ahead_and_the_one_behind():
    """Satellites rise ahead and set behind, but for a few at the sides."""
    both, fore, aft = (occultation.occultation_result(_gps(antennas=name), _view(550.0, 97.6)).profiles
                       for name in ("both", "fore", "aft"))
    assert len(both) == len(fore) + len(aft)
    assert all(item.azimuth_deg <= 55.0 for item in fore) and all(item.azimuth_deg >= 125.0 for item in aft)
    assert np.mean([item.rising for item in fore]) > 0.98 and np.mean([item.rising for item in aft]) < 0.02


def test_a_low_inclination_keeps_the_profiles_in_the_tropics():
    """COSMIC-2 at 24 deg measures between about 45 deg north and south."""
    found = occultation.occultation_result(_gps(glonass=True), _view(520.0, 24.0)).profiles
    assert 35.0 < max(abs(item.latitude_deg) for item in found) < 45.0


def test_the_place_is_at_the_limb_between_the_two_satellites():
    """The lowest point is 23 deg and half of the bending from a receiver at 550 km, and the lowest ray needs 1.3 deg
    more between the two satellites."""
    t = np.arange(0.0, 200.0, 20.0)
    low = np.tile([RADIUS_M + 550e3, 0.0, 0.0], (len(t), 1))
    high = np.tile([0.0, 26559.7e3, 0.0], (len(t), 1))
    both = occultation._Geometry(t, low, high)
    place = both.place(0.0)[0]
    limb = math.degrees(math.acos(RADIUS_M / (RADIUS_M + 550e3)))
    assert math.degrees(math.acos(place[0])) == pytest.approx(limb + occultation.bending_deg(0.0) / 2.0, abs=0.06)
    straight = math.acos(RADIUS_M / (RADIUS_M + 550e3)) + math.acos(RADIUS_M / 26559.7e3)
    assert math.degrees(math.pi / 2.0 - both.below(0.0)[0] - straight) == pytest.approx(occultation.bending_deg(0.0), abs=0.06)


def test_the_same_orbit_as_a_run_has_the_same_profiles():
    """Recorded each 60 s, over the Earth that turns: the times agree with those of the design case."""
    view, day = _view(550.0, 97.6), 86400.0
    t = np.arange(0.0, day + 1.0, 60.0)
    rates = occultation.drift_rad_s(RADIUS_M + 550e3, 97.6, MU)
    low = occultation.circular_orbit(RADIUS_M + 550e3, 97.6, 0.0, 0.0, rates, t)
    speed = (occultation.circular_orbit(RADIUS_M + 550e3, 97.6, 0.0, 0.0, rates, t + 0.5)
             - occultation.circular_orbit(RADIUS_M + 550e3, 97.6, 0.0, 0.0, rates, t - 0.5))
    turn = np.array([np.column_stack([occultation.turned(when, axis) for axis in np.eye(3)]) for when in t])
    found = occultation.along_run(_gps(), occultation.CONSTELLATIONS["gps"].epoch, t, low, speed, speed, turn, MU)
    case = occultation.occultation_result(_gps(), view).profiles
    assert abs(len(found) - len(case)) <= 3
    assert np.allclose([item.time_s for item in found[:50]], [item.time_s for item in case[:50]], atol=1.0)
    assert np.allclose([item.longitude_deg for item in found[:50]], [item.longitude_deg for item in case[:50]], atol=0.1)


# -- in a scenario and along a run ----------------------------------------------------------------------------------

@pytest.fixture
def scenario():
    """Template 55 with its occultation receiver only."""
    found = load_scenario(api.template("55_earth_observation_payloads.json"))
    found.payloads.items = [item for item in found.payloads.items if item.kind == "occultation"]
    return found


def test_the_section_is_saved_and_read_back_the_same(scenario):
    """With the section's version 5."""
    data = scenario.to_dict()
    assert data["payloads"]["version"] == 5 and Scenario.from_dict(data).payloads == scenario.payloads


@pytest.mark.parametrize("change, message", [
    ({"gps": False, "galileo": False}, "choose a navigation system"), ({"bottom_km": 90.0}, "bottom_km must be less"),
    ({"antennas": "up"}, "antennas must be one of"), ({"gps": 1}, "gps must be true or false")])
def test_a_receiver_that_makes_no_sense_is_refused(scenario, change, message):
    """Each wrong value is named."""
    scenario.payloads.items[0].occultation = dataclasses.replace(payloads.OccultationConfig(), **change)
    with pytest.raises(ScenarioValidationError, match=message):
        scenario.validate()


def test_only_the_earth_has_navigation_satellites(scenario):
    """Another body gives the reason."""
    with pytest.raises(design.PayloadError, match="only the Earth"):
        occultation.occultation_result(scenario.payloads.items[0].occultation, geometry.View(4e5, 0.0, 3396190.0, 4.2828e13))


def test_the_duty_cycle_lowers_the_number_of_profiles(scenario):
    """Half the time, half the profiles and half the data."""
    full = design.design_case(scenario, "profiler")
    scenario.payloads.items[0].duty_cycle = 0.5
    half = design.design_case(scenario, "profiler")
    assert half.value("Profiles in a day") == full.value("Profiles in a day") / 2.0
    assert half.value("Data in a day") == pytest.approx(full.value("Data in a day") / 2.0)
    assert sum(row[0] for row in full.table.rows) == full.value("Profiles in a day")


def test_along_a_run_each_profile_is_a_row_of_the_file(scenario):
    """One orbit: the table by latitude, the map and the file have the same profiles."""
    pytest.importorskip("Basilisk")
    scenario.sim_settings.duration_days = 0.07  # one orbit
    found = over_run.payload_over_run(api.run(scenario), scenario, "profiler", scenario.spacecraft[0].name)
    count = found.value("Profiles")
    assert 60 < count < 110 and len(found.own.places.latitude_deg) == count
    assert sum(row[0] for row in found.table.rows) == count and found.table.of == "Latitude"
    rows = list(csv.DictReader(io.StringIO(over_run.csv_text(found))))
    assert len(rows) == count and {row["system"] for row in rows} == {"GPS", "Galileo"}
    assert [float(row["time [s]"]) for row in rows] == sorted(float(row["time [s]"]) for row in rows)
