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
"""Sun outages at ground stations (analyses.sun_outage), GMAT review GM-07:
the noise and the angle against Recommendation ITU-R S.1525-1, and the
times against a search in steps of a fraction of a second."""

import math

import numpy as np
import pytest

from spacemissionstudio.analyses import sun_outage as outages
from spacemissionstudio.constants import EARTH_GM_M3_S2
from spacemissionstudio.engine import geodesy
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.operations import geometry
from spacemissionstudio.schema.scenario import GroundStationConfig

EPOCH = "2027-02-20T00:00:00Z"
BERLIN = GroundStationConfig("berlin", 52.5, 13.4, 0.0, 5.0, rx_antenna_gain_dbi=60.0, system_noise_temp_k=150.0)


class _Scenario:
    """What :func:`of_run` reads of a scenario."""

    def __init__(self, stations, body="earth", frequency_hz=None):
        link = type("Link", (), {"frequency_hz": frequency_hz})() if frequency_hz else None
        self.epoch_utc, self.ground_stations, self.links = EPOCH, stations, []
        self.gravity = type("Gravity", (), {"central_body": body})()
        self.spacecraft = [type("Craft", (), {"name": "sat", "rf_link": link})()]


def _run(times, r_n, v_n) -> ResultSet:
    result = ResultSet("t")
    result.add(TimeSeries("sat.position_N", times, ("x", "y", "z"), r_n, "m"))
    result.add(TimeSeries("sat.velocity_N", times, ("x", "y", "z"), v_n, "m/s"))
    return result


def _leo(times) -> tuple[np.ndarray, np.ndarray]:
    """A circular orbit at 550 km, 97.6 deg."""
    a, i, node = 6.928e6, math.radians(97.6), math.radians(330.0)
    n = math.sqrt(EARTH_GM_M3_S2 / a ** 3)
    p = np.array([math.cos(node), math.sin(node), 0.0])
    q = np.array([-math.sin(node) * math.cos(i), math.cos(node) * math.cos(i), math.sin(i)])
    u = n * np.asarray(times, dtype=float)[:, None]
    return a * (np.cos(u) * p + np.sin(u) * q), a * n * (np.cos(u) * q - np.sin(u) * p)


def test_the_noise_follows_the_recommendation():
    """S.1525-1: 21000 K at 4 GHz, and a beam of 0.17 deg for 11 m at
    11 GHz. With a beam much wider than the Sun, the rise is the Sun's
    temperature times the gain times its share of the sphere."""
    assert outages.sun_temperature_k(4.0e9) == pytest.approx(21213.0, abs=1.0)
    gain = 10.0 * math.log10(outages.APERTURE_EFFICIENCY * (math.pi * 11.0 / (0.299792458 / 11.0)) ** 2)
    assert outages.beamwidth_deg(gain) == pytest.approx(0.17, abs=0.005)
    share = math.radians(outages.SUN_DIAMETER_DEG / 2.0) ** 2 / 4.0
    assert outages.noise_rise_k(0.0, 20.0, 12e9)[0] == pytest.approx(outages.sun_temperature_k(12e9) * 100.0 * share,
                                                                     rel=0.01)
    assert outages.loss_db(150.0, 150.0) == pytest.approx(3.0103, abs=1e-4)


def test_the_limit_angle_is_where_the_loss_is_what_counts():
    """The loss there is the one asked for; an antenna that never loses that
    much has no limit."""
    angle = outages.limit_angle_deg(60.0, 12e9, 150.0, 1.0)
    assert outages.loss_db(outages.noise_rise_k(angle, 60.0, 12e9), 150.0)[0] == pytest.approx(1.0, abs=1e-6)
    assert outages.limit_angle_deg(10.0, 12e9, 290.0, 1.0) is None


def test_a_geostationary_satellite_has_two_seasons_a_year():
    """S.1525-1, Annex 2, with an angle of 2 deg: 4 / 0.4 = 10 days a season
    and at most 4 / 0.25 = 16 minutes a day. Berlin sees 19.2 deg E toward
    the south, so the seasons are before the March and after the September
    equinox."""
    found = outages.of_geostationary([BERLIN], 19.2, "2027-01-01T00:00:00Z", 365.0, angle_deg=2.0)
    starts = [row[2] for row in outages.rows(found)]
    spring, autumn = [s for s in starts if s < "2027-07"], [s for s in starts if s > "2027-07"]
    assert 10 <= len(spring) <= 11 and 10 <= len(autumn) <= 11
    assert spring[-1] < "2027-03-20" and autumn[0] > "2027-09-23"
    assert max(outage.duration_s for outage in found.outages) == pytest.approx(16.0 * 60.0, abs=30.0)


def test_the_times_match_a_search_second_by_second():
    """One day of the season: the start, the end and the nearest moment
    from the directions at each second."""
    found = outages.of_geostationary([BERLIN], 19.2, "2027-03-02T00:00:00Z", 1.0)
    (outage,), limit = found.outages, found.limits[0].angle_deg
    t = np.arange(outage.start_s - 60.0, outage.end_s + 60.0, 1.0)
    site = geodesy.geodetic_to_pcpf(math.radians(52.5), math.radians(13.4), 0.0)
    longitude = math.radians(19.2)
    line = outages.GEO_RADIUS_M * np.array([math.cos(longitude), math.sin(longitude), 0.0]) - site
    sun = np.einsum("nij,nj->ni", geometry.itrs_dcm("2027-03-02T00:00:00Z", t),
                    geometry.erfa_sun("2027-03-02T00:00:00Z", t)) - site
    cosine = sun @ line / np.linalg.norm(sun, axis=1) / np.linalg.norm(line)
    angle = np.degrees(np.arccos(cosine))
    inside = t[angle < limit]
    assert outage.start_s == pytest.approx(inside[0], abs=1.0) and outage.end_s == pytest.approx(inside[-1], abs=1.0)
    assert outage.closest_s == pytest.approx(t[np.argmin(angle)], abs=1.0)
    assert outage.angle_deg == pytest.approx(angle.min(), abs=1e-3)


def test_a_low_orbit_crosses_the_sun_in_seconds_and_none_is_missed():
    """Four days recorded each minute, 5 deg: the crossings of a search
    every 0.25 s, with their times."""
    station = GroundStationConfig("meridian", 52.5, 0.0, 0.0, 5.0)
    span_s = 4 * 86400.0  # [s]
    times = np.arange(0.0, span_s + 1.0, 60.0)
    found = outages.of_run(_run(times, *_leo(times)), _Scenario([station]), angle_deg=5.0)
    fine = np.arange(0.0, span_s, 0.25)
    dcm = geometry.earth_dcm(EPOCH, np.append(times, span_s))
    lat = math.radians(52.5)
    up_p = np.array([math.cos(lat), 0.0, math.sin(lat)])

    def inertial(fixed):
        """An Earth-fixed vector at the fine times (a minute turns it 0.25 deg)."""
        turned = np.einsum("nji,j->ni", dcm, fixed)
        return np.column_stack([np.interp(fine, np.append(times, span_s), turned[:, k]) for k in range(3)])

    site, up = inertial(geodesy.geodetic_to_pcpf(lat, 0.0, 0.0)), inertial(up_p)
    line, sun = _leo(fine)[0] - site, geometry.erfa_sun(EPOCH, fine) - site
    line, sun = (v / np.linalg.norm(v, axis=1)[:, None] for v in (line, sun))
    on = (np.einsum("ni,ni->n", line, sun) > math.cos(math.radians(5.0))) & (
        np.einsum("ni,ni->n", line, up) > math.sin(math.radians(5.0)))
    edges = np.flatnonzero(np.diff(np.concatenate([[False], on, [False]]).astype(int)))
    expected = [(fine[a], fine[b - 1]) for a, b in zip(edges[::2], edges[1::2])]
    assert len(expected) >= 2 and len(found.outages) == len(expected)
    for outage, (start, end) in zip(found.outages, expected):
        assert outage.start_s == pytest.approx(start, abs=0.5) and outage.end_s == pytest.approx(end, abs=0.5)
        assert outage.duration_s < 60.0


def test_a_run_of_a_geostationary_satellite_gives_the_same_day():
    """The two ways agree: a run whose states stand over 19.2 deg E."""
    times = np.arange(0.0, 86400.0 + 1.0, 300.0)
    longitude = math.radians(19.2)
    fixed = outages.GEO_RADIUS_M * np.array([math.cos(longitude), math.sin(longitude), 0.0])

    def place(t):
        return np.einsum("nji,j->ni", geometry.earth_dcm(EPOCH.replace("02-20", "03-01"), t), fixed)

    scenario = _Scenario([BERLIN], frequency_hz=12e9)
    scenario.epoch_utc = EPOCH.replace("02-20", "03-01")
    run = _run(times, place(times), (place(times + 0.5) - place(times - 0.5)))
    (one,) = outages.of_run(run, scenario).outages
    (other,) = outages.of_geostationary([BERLIN], 19.2, scenario.epoch_utc, 1.0).outages
    # The run's Earth is IAU_EARTH here, 0.09 deg from the ITRS: 21 s of the Sun's motion.
    assert one.start_s == pytest.approx(other.start_s, abs=25.0)
    assert one.duration_s == pytest.approx(other.duration_s, abs=2.0)
    assert one.loss_db == pytest.approx(other.loss_db, abs=0.1)


def test_what_cannot_be_answered_says_why():
    """Another central body, no station, a satellite below the horizon, and
    a station whose antenna is too wide to lose the link."""
    with pytest.raises(outages.SunOutageError, match="central body"):
        outages.of_run(ResultSet("t"), _Scenario([BERLIN], body="moon"))
    with pytest.raises(outages.SunOutageError, match="no ground station"):
        outages.of_geostationary([], 0.0, EPOCH, 1.0)
    with pytest.raises(outages.SunOutageError, match="is not a date"):
        outages.of_geostationary([BERLIN], 0.0, "tomorrow", 1.0)
    found = outages.of_geostationary([BERLIN], 180.0, EPOCH, 1.0)
    assert not found.outages and "does not see the satellite" in found.notes[0]
    wide = GroundStationConfig("wide", 52.5, 13.4)
    found = outages.of_geostationary([wide], 19.2, EPOCH, 1.0)
    assert not found.outages and "no outage" in outages.limit_lines(found)[0]


def test_the_table_the_events_and_the_file_say_the_same():
    """A row, an event and a CSV line per outage."""
    found = outages.of_geostationary([BERLIN], 19.2, "2027-03-01T00:00:00Z", 1.0)
    (row,), (event,) = outages.rows(found), outages.events(found)
    header, line = outages.csv_text(found).splitlines()
    assert row[2] == "2027-03-01 10:51:28" and "2027-03-01T10:51:28Z" in line and "noise_rise_K" in header
    assert event.kind == "Sun outage" and event.other == "berlin" and event.start_s == found.outages[0].start_s


def test_the_command_lists_and_writes_them(tmp_path, capsys):
    """``sun-outages FILE --longitude-deg 19.2 --days 3 --csv OUT``; a run's
    options that do not fit are refused."""
    from spacemissionstudio import api
    from spacemissionstudio.cli import main

    scenario = str(api.template("19_sun_pointing_comms_link"))
    out = tmp_path / "outages.csv"
    args = ["sun-outages", scenario, "--angle-deg", "3", "--from", "2027-03-01", "--csv", str(out)]
    assert main([*args, "--longitude-deg", "19.2", "--days", "3"]) == 0
    printed = capsys.readouterr().out
    lines = out.read_text(encoding="utf-8").splitlines()
    assert len(lines) >= 4 and "GEO 19.2 deg E" in lines[1] and "C/N loss [dB]" in printed
    assert outages.LIMITS in printed
    assert main(args) == 1 and "--from goes with --longitude-deg" in capsys.readouterr().err


@pytest.mark.requires_basilisk
def test_the_command_flies_the_scenarios_own_spacecraft(capsys):
    """Without a longitude the scenario's orbit is flown, orbit only."""
    from spacemissionstudio import api
    from spacemissionstudio.cli import main

    scenario = str(api.template("19_sun_pointing_comms_link"))
    assert main(["sun-outages", scenario, "--angle-deg", "60"]) == 0
    assert "Smallest angle [deg]" in capsys.readouterr().out
