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
"""Coverage and revisit (analyses.coverage), GMAT review GM-02: against a
search each second, the area seen from a sphere, and constellations and
satellites whose coverage is published; with a cone, a camera of the model
and the payloads of a scenario."""

import copy
import csv
import math
from datetime import datetime
from types import SimpleNamespace

import numpy as np
import pytest

from spacemissionstudio import api
from spacemissionstudio.analyses import coverage
from spacemissionstudio.cli import main
from spacemissionstudio.engine import run_store
from spacemissionstudio.engine.attitude import dcm_to_mrp
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.engine.trajectory_difference import hermite_states
from spacemissionstudio.operations import geometry
from spacemissionstudio.payloads import over_run, receiver, sight
from spacemissionstudio.payloads.design import half_angles_deg
from spacemissionstudio.schema import payloads as schema

GM, EARTH_M, DAY_S = 3.986004418e14, 6378137.0, 86400.0
EPOCH = "2027-03-01T00:00:00Z"


def _circular(orbits: dict, days: float, node_rate: float = 0.0, revolutions_a_day: float | None = None):
    """A run of circular orbits, ``name -> (radius [m], inclination, node,
    argument of latitude [deg])``, each minute, and its scenario."""
    t, result = np.arange(0.0, days * DAY_S + 1.0, 60.0), ResultSet("run")
    for name, (radius, *angles) in orbits.items():
        rate = math.sqrt(GM / radius ** 3) if revolutions_a_day is None else 2.0 * math.pi * revolutions_a_day / DAY_S
        tilt, node, start = np.radians(angles)
        node, u = node + node_rate * t, start + rate * t
        ahead = np.column_stack([np.cos(node), np.sin(node), 0.0 * t])
        aside = np.column_stack([-np.sin(node) * math.cos(tilt), np.cos(node) * math.cos(tilt),
                                 math.sin(tilt) + 0.0 * t])
        r = radius * (np.cos(u)[:, None] * ahead + np.sin(u)[:, None] * aside)
        v = radius * rate * (np.cos(u)[:, None] * aside - np.sin(u)[:, None] * ahead)
        v += node_rate * np.column_stack([-r[:, 1], r[:, 0], 0.0 * t])
        result.add(TimeSeries(f"{name}.position_N", t, ("x", "y", "z"), r, "m"))
        result.add(TimeSeries(f"{name}.velocity_N", t, ("x", "y", "z"), v, "m/s"))
    return result, SimpleNamespace(epoch_utc=EPOCH, gravity=SimpleNamespace(central_body="earth"),
                                   spacecraft=[SimpleNamespace(name=name) for name in orbits])


def _planes(planes: int, each: int, radius: float, tilt: float, apart: float, shift) -> dict:
    """``planes`` planes ``apart`` [deg] with ``each`` spacecraft; ``shift(p)`` [deg]: the phase of plane p."""
    return {f"s{p}_{k}": (radius, tilt, apart * p, 360.0 * k / each + shift(p)) for p in range(planes)
            for k in range(each)}


def _each_second(result, scenario, look, places) -> np.ndarray:
    """Whether each place is seen, (cells, seconds), straight from the definition."""
    sites, up = coverage._sites(places)
    t = np.arange(0.0, DAY_S + 0.5, 1.0)
    dcm = geometry.earth_dcm(scenario.epoch_utc, t, DAY_S)
    sun = np.einsum("nij,nj->ni", dcm, geometry.erfa_sun(scenario.epoch_utc, t))
    depth = 0
    for spacecraft in scenario.spacecraft:
        r, v = (result.series[f"{spacecraft.name}.{part}"] for part in ("position_N", "velocity_N"))
        place = np.einsum("nij,nj->ni", dcm, hermite_states(t, r.time_s, r.data, v.data)[0])
        line = place[None] - sites[:, None]
        distance = np.linalg.norm(line, axis=2)
        inside = np.einsum("pkj,pj->pk", line, up) / distance >= math.sin(math.radians(look.elevation_deg))
        if look.cone_deg is not None:
            down = np.einsum("pkj,kj->pk", line, place) / distance / np.linalg.norm(place, axis=1)
            inside &= down >= math.cos(math.radians(look.cone_deg / 2.0))
        depth = depth + inside
    seen = depth >= look.at_least
    if look.sun_elevation_deg is not None:
        seen &= up @ sun.T / np.linalg.norm(sun, axis=1) >= math.sin(math.radians(look.sun_elevation_deg))
    return seen


@pytest.mark.parametrize("look", [
    coverage.Look(), coverage.Look(5.0, at_least=2), coverage.Look(cone_deg=60.0), coverage.Look(cone_deg=20.0),
    coverage.Look(cone_deg=60.0, sun_elevation_deg=10.0)], ids=["elevation", "two", "cone", "narrow", "daylight"])
def test_a_search_each_second_finds_the_same(look):
    """The accesses of each place are the same in number, but for one or two
    that graze the edge for some seconds; where they are, the times agree
    within the seconds of the search, at both ends of each access."""
    result, scenario = _circular({"a": (EARTH_M + 500e3, 97.4, 0.0, 0.0), "b": (EARTH_M + 600e3, 60.0, 30.0, 50.0),
                                  "c": (EARTH_M + 800e3, 60.0, 33.0, 51.0)}, 1.0)
    found = coverage.of_run(result, scenario, look, coverage.Region(20.0, 60.0, 0.0, 60.0, 6.0))
    seen = _each_second(result, scenario, look, found.cells)
    accesses = (seen[:, 1:] & ~seen[:, :-1]).sum(axis=1) + seen[:, 0]
    assert accesses.sum() > 30 and np.abs(found.accesses - accesses).sum() <= 2
    same = found.accesses == accesses
    assert np.abs(found.in_view_s - seen.sum(axis=1))[same].max() < 5.0  # 16 accesses at most
    for k in np.flatnonzero(same & (accesses > 0)):
        at = np.flatnonzero(seen[k])
        longest = max(at[0], DAY_S - at[-1], np.diff(at).max(initial=0))
        assert found.longest_gap_s[k] == pytest.approx(longest, abs=2.5)
        assert found.first_s[k] == pytest.approx(at[0], abs=1.5)
        closed = np.diff(at)[np.diff(at) > 1]
        if len(closed):
            assert found.mean_gap_s[k] == pytest.approx(closed.mean(), abs=2.5)


@pytest.mark.parametrize("cone_deg, latitude_deg, cell_deg", [(None, 90.0, 1.0), (60.0, 90.0, 1.0), (6.0, 32.0, 0.6)])
def test_the_time_in_view_is_the_area_of_the_footprint(cone_deg, latitude_deg, cell_deg):
    """Averaged over the area of the Earth, a place is in view for the
    share that the footprint is of the globe: (1 - cos reach) / 2."""
    radius = EARTH_M + 500e3
    result, scenario = _circular({"a": (radius, 30.0, 0.0, 0.0)}, 1.0)  # low latitudes: the globe is as wide as assumed
    found = coverage.of_run(result, scenario, coverage.Look(cone_deg=cone_deg),
                            coverage.Region(-latitude_deg, latitude_deg, cell_deg=cell_deg))
    half = math.radians(cone_deg / 2.0) if cone_deg else None
    share = (1.0 - math.cos(float(coverage.footprint_rad(radius, 10.0, half)))) / 2.0
    region = math.sin(math.radians(latitude_deg))  # [-] of the globe
    assert found.average(found.in_view_s) / DAY_S * region == pytest.approx(share, rel=0.02)
    assert found.cells.area.sum() == pytest.approx(1.0)


def test_the_published_constellations_cover_the_earth_without_a_gap():
    """Iridium (6 planes of 11 at 780 km, 86.4 deg) covers the whole Earth
    above 8 deg; without a plane it does not. Globalstar (48/8/1 at 1414
    km, 52 deg) covers up to 68 deg of latitude above 10 deg. Galileo
    (24/3/1 at 29600 km, 56 deg) shows at least six at once above 5 deg."""
    whole = coverage.Region(cell_deg=5.0)

    def longest_min(orbits, look):
        found = coverage.of_run(*_circular(orbits, 0.25), look, whole)
        return found.longest_gap_s / 60.0, np.abs(found.cells.latitude_deg)

    iridium = {planes: _planes(planes, 11, EARTH_M + 780e3, 86.4, 31.6, lambda p: 180.0 / 11 * (p % 2))
               for planes in (6, 5)}
    assert longest_min(iridium[6], coverage.Look(8.0))[0].max() < 0.01
    assert longest_min(iridium[5], coverage.Look(8.0))[0].max() > 30.0
    globalstar = _planes(8, 6, EARTH_M + 1414e3, 52.0, 45.0, lambda p: 7.5 * p)
    gap, latitude = longest_min(globalstar, coverage.Look(10.0))
    assert gap[latitude < 68.0].max() < 0.01 and gap[latitude > 80.0].min() == pytest.approx(360.0)
    galileo = _planes(3, 8, 29600e3, 56.0, 120.0, lambda p: 15.0 * p)
    assert longest_min(galileo, coverage.Look(5.0, at_least=6))[0].max() < 0.01


@pytest.mark.parametrize("satellites, days", [(1, 10.0), (2, 5.0)])
def test_sentinel_2_sees_the_equator_again_after_its_published_revisit(satellites, days):
    """143 revolutions in 10 days with a swath of 290 km: one satellite
    comes back by day after 10 days, two after 5."""
    radius = EARTH_M + 789.2e3
    reach = 145e3 / EARTH_M
    cone = 2.0 * math.degrees(math.atan2(math.sin(reach), radius / EARTH_M - math.cos(reach)))
    result, scenario = _circular({f"s{k}": (radius, 98.56, 0.0, 180.0 * k) for k in range(satellites)}, 25.0,
                                 2.0 * math.pi / (365.2422 * DAY_S), 14.3)
    found = coverage.of_run(result, scenario, coverage.Look(5.0, cone, sun_elevation_deg=0.0),
                            coverage.Region(-1.0, 1.0, 0.0, 60.0, 0.5))
    assert found.seen_share() == pytest.approx(1.0)
    assert found.longest_gap_s.max() / DAY_S == pytest.approx(days, abs=0.02)


def test_an_item_looks_where_the_attitude_points_it():
    """The camera of template 43, with the run's attitude replaced by one
    that points it straight down, sees what a cone straight down sees. A
    run without an attitude says so."""
    scenario = api.load(api.template("43_3d_model_cylinders_spheres_and_mesh"))
    name = scenario.spacecraft[0].name
    (item,) = coverage.looking_items(scenario.spacecraft[0])
    result, _scenario = _circular({name: (EARTH_M + 600e3, 60.0, 0.0, 0.0)}, 0.2)
    region = coverage.Region(-60.0, 60.0, cell_deg=2.0)
    look = coverage.Look(5.0, item=item.name)
    with pytest.raises(coverage.CoverageError, match="no attitude"):
        coverage.of_run(result, scenario, look, region)
    r = result.series[f"{name}.position_N"]
    down = -r.data / np.linalg.norm(r.data, axis=1)[:, None]
    axis = np.asarray(item.boresight_b) / np.linalg.norm(item.boresight_b)
    turn = np.cross(np.broadcast_to(axis, down.shape), down)  # the shortest turn from the axis to down, as an MRP
    angle = np.arctan2(np.linalg.norm(turn, axis=1), down @ axis)
    sigma = np.tan(angle / 4.0)[:, None] * turn / np.linalg.norm(turn, axis=1)[:, None]
    result.add(TimeSeries(f"{name}.attitude_sigma_BN", r.time_s, ("1", "2", "3"), sigma, "-"))
    seen = coverage.of_run(result, scenario, look, region)
    same = coverage.of_run(result, scenario, coverage.Look(5.0, item.field_of_view_deg), region)
    assert seen.accesses.sum() > 100 and seen.accesses.sum() == pytest.approx(same.accesses.sum(), rel=0.01)
    assert seen.average(seen.in_view_s) == pytest.approx(same.average(same.in_view_s), rel=0.01)


def test_the_cells_of_a_region_across_the_date_line():
    """The cells have about one area, and a place finds its own cell, also
    across the date line; a place beside the region finds none."""
    places = coverage.cells(coverage.Region(-20.0, 70.0, 150.0, 210.0, 3.0))
    assert (places.index_at(places.latitude_deg, places.longitude_deg) == np.arange(len(places.area))).all()
    assert places.area.max() / places.area.min() < 1.2 and places.area.sum() == pytest.approx(1.0)
    assert places.index_at([0.0, 0.0, 80.0], [140.0, -170.0, 180.0]).tolist()[::2] == [-1, -1]
    assert places.index_at(0.0, -170.0) >= 0


@pytest.mark.parametrize("look, region, reason", [
    (coverage.Look(at_least=2), coverage.Region(), "2 spacecraft at once"),
    (coverage.Look(elevation_deg=95.0), coverage.Region(), "elevation"),
    (coverage.Look(spacecraft=("nobody",)), coverage.Region(), "nobody"),
    (coverage.Look(), coverage.Region(50.0, 40.0), "south to north"),
    (coverage.Look(), coverage.Region(cell_deg=0.1), "larger cells"),
    (coverage.Look(), coverage.Region(west_deg=10.0, east_deg=10.0), "west to east")])
def test_what_cannot_be_answered_says_why(look, region, reason):
    """A choice that makes no sense is refused with the reason, before any work."""
    result, scenario = _circular({"a": (EARTH_M + 500e3, 97.4, 0.0, 0.0)}, 0.1)
    with pytest.raises(coverage.CoverageError, match=reason):
        coverage.of_run(result, scenario, look, region)


def test_a_look_that_is_not_wanted_any_more_stops():
    """The caller can stop a long look."""
    with pytest.raises(coverage.CoverageCancelled):
        coverage.of_run(*_circular({"a": (EARTH_M + 500e3, 97.4, 0.0, 0.0)}, 0.1), cancelled=lambda: True)


def test_the_command_reads_a_saved_run(tmp_path, capsys):
    """``coverage --run`` prints the region and the latitudes and writes a
    row a place; a run that is not saved is an error."""
    path = api.template("22_starter_first_leo_satellite")
    scenario = api.load(path)
    result, _scenario = _circular({scenario.spacecraft[0].name: (EARTH_M + 500e3, 97.4, 0.0, 0.0)}, 1.0)
    store = tmp_path / "runs"
    run_store.save(store, 1, scenario.to_dict(), result, scenario.epoch_utc, datetime(2026, 12, 27, 9, 0))
    args = ["coverage", str(path), "--store", str(store), "--cell-deg", "10"]
    out = tmp_path / "places.csv"
    assert main([*args, "--run", "1", "--csv", str(out)]) == 0
    printed = capsys.readouterr().out
    assert "Seen at least once" in printed and coverage.HEADERS[0] in printed and coverage.LIMITS in printed
    with open(out, encoding="utf-8", newline="") as file:
        table = list(csv.DictReader(file))
    assert len(table) == len(coverage.cells(coverage.Region(cell_deg=10.0)).area)
    assert max(int(row["accesses"]) for row in table) >= 10
    assert main([*args, "--run", "7"]) == 1 and "no saved run 7" in capsys.readouterr().err
    assert main([*args, "--run", "1", "--at-least", "2"]) == 1 and "at once" in capsys.readouterr().err


# -- the payloads of the scenario (payloads.sight, decisions CV-8 to CV-12) ----------------------------------------


def _with(scenario, *payloads):
    scenario.payloads = schema.PayloadsConfig(items=list(payloads))
    return scenario


def _camera(name="camera", across=8000, along=600, **changes):
    """A thermal camera, which sees by day and night; ``along`` 1: it takes lines."""
    return schema.PayloadConfig(name, "infrared", infrared=schema.InfraredConfig(
        scan="line" if along == 1 else "frame", integration_ms=1.0, pixels_across=across, pixels_along=along,
        pixel_pitch_um=7.0, focal_length_mm=100.0), **changes)


def _in_view_each_second(result, scenario, payload, places) -> np.ndarray:
    """Whether each place is seen (cells, seconds) by ``payload``, which looks down, straight from the definition: angles
    from the look direction for a rectangle, and the payload's own code for a receiver."""
    sites, up = coverage._sites(places)
    r, v = (result.series[f"a.{part}"] for part in ("position_N", "velocity_N"))
    t = np.arange(0.0, r.time_s[-1] + 0.5, 1.0)
    dcm = geometry.earth_dcm(scenario.epoch_utc, t, t[-1])
    at, speed = hermite_states(t, r.time_s, r.data, v.data)
    along, right, look = (np.einsum("nij,nj->ni", dcm, axis)
                          for axis in sight.looking_down(at, speed, payload.off_nadir_deg))
    at = np.einsum("nij,nj->ni", dcm, at)
    line = sites[:, None] - at[None]
    high = -np.einsum("pkj,pj->pk", line, up) / np.linalg.norm(line, axis=2)
    if payload.kind == "receiver":
        return receiver.in_reach(payload.receiver, at, look, np.broadcast_to(sites, (len(t), *sites.shape))).T
    ahead, aside, before = (np.einsum("pkj,kj->pk", line, axis) for axis in (look, right, along))
    half_across, half_along = half_angles_deg(payload)
    seen = (np.abs(np.degrees(np.arctan2(aside, ahead))) <= half_across) & (high >= 0.0)
    return seen & (np.abs(np.degrees(np.arctan2(before, ahead))) <= half_along)


@pytest.mark.parametrize("payload", [
    _camera(), _camera(across=2500, along=900, off_nadir_deg=-25.0), _camera(across=30000, off_nadir_deg=20.0),
    schema.PayloadConfig("camera", "receiver", off_nadir_deg=15.0, receiver=schema.ReceiverConfig(beam_deg=80.0)),
    schema.PayloadConfig("camera", "receiver", receiver=schema.ReceiverConfig(tx_power_w=0.2, rx_gain_dbi=0.0))],
    ids=["down", "narrow", "wide", "receiver", "weak"])
def test_a_payload_sees_what_a_search_each_second_finds(payload):
    """The same accesses, and the time in view to the seconds of the search.
    The weak receiver has places above the horizon that are too far away."""
    result, scenario = _circular({"a": (EARTH_M + 550e3, 60.0, 0.0, 0.0)}, 1.0)
    _with(scenario, payload)
    found = coverage.of_run(result, scenario, coverage.Look(0.0, payload="camera"), coverage.Region(20.0, 60.0, 0.0, 60.0, 5.0))
    seen = _in_view_each_second(result, scenario, payload, found.cells)
    accesses = (seen[:, 1:] & ~seen[:, :-1]).sum(axis=1) + seen[:, 0]
    assert accesses.sum() >= 8 and np.abs(found.accesses - accesses).sum() <= 1
    same = found.accesses == accesses
    assert np.abs(found.in_view_s - seen.sum(axis=1))[same].max() <= 2.0 * max(accesses.max(), 1)
    if payload.name == "camera" and payload.kind == "receiver" and payload.receiver.tx_power_w < 1.0:
        everywhere = coverage.of_run(result, scenario, coverage.Look(0.0), coverage.Region(20.0, 60.0, 0.0, 60.0, 5.0))
        assert found.in_view_s.sum() < 0.9 * everywhere.in_view_s.sum()


def test_a_camera_that_takes_lines_finds_the_places_of_one_that_takes_pictures():
    """A picture is 2 km long on the ground, and a line 40 m, which passes a place in 6 ms: no place
    is lost between two samples, and the time in view is the time of the line."""
    result, scenario = _circular({"a": (EARTH_M + 550e3, 97.6, 0.0, 0.0)}, 2.0)
    _with(scenario, _camera("pictures", along=60), _camera("lines", along=1))
    pictures, lines = (coverage.of_run(result, scenario, coverage.Look(payload=name), coverage.Region(-50.0, 50.0, cell_deg=2.0))
                       for name in ("pictures", "lines"))
    assert pictures.accesses.sum() > 2000
    assert lines.accesses.sum() == pytest.approx(pictures.accesses.sum(), rel=0.003)  # those at the run's ends
    both = pictures.accesses == lines.accesses
    assert both.mean() > 0.99
    each = lines.in_view_s.sum() / lines.accesses.sum()
    assert any("narrower than a cell" in note for note in coverage.of_run(
        result, scenario, coverage.Look(payload="lines"), coverage.Region(0.0, 40.0, 0.0, 40.0, 4.0)).notes)
    assert not any("narrower" in note for note in lines.notes)
    assert each == pytest.approx(550e3 * 7.0e-6 / 0.1 / 6990.0, rel=0.05)  # [s] the line over the ground speed, 7.6 km/s R/(R+h)


def test_landsat_8_sees_the_equator_again_after_its_published_cycle():
    """Its imager sees 15 deg, or 185 km, from 705 km; 233 revolutions in 16
    days (USGS). Each place at the equator comes back by day after 16 days,
    and the tracks of two neighbours overlap a little."""
    imager = schema.PayloadConfig("imager", optical=schema.OpticalConfig(
        pixels_across=6916, pixel_pitch_um=36.0, focal_length_mm=6916 * 0.036 / 2.0 / math.tan(math.radians(7.5)),
        min_sun_elevation_deg=0.0))
    result, scenario = _circular({"a": (EARTH_M + 705e3, 98.2, 20.0, 0.0)}, 34.0, 2.0 * math.pi / (365.2422 * DAY_S), 233.0 / 16.0)
    found = coverage.of_run(result, _with(scenario, imager), coverage.Look(payload="imager"),
                            coverage.Region(-0.5, 0.5, 0.0, 40.0, 0.25))
    assert found.seen_share() == pytest.approx(1.0)
    assert found.longest_gap_s.max() / DAY_S == pytest.approx(16.0, abs=0.02)
    assert 1.0 < found.average(found.accesses) / (34.0 / 16.0) < 1.15


def test_the_area_seen_is_the_one_of_the_payloads_own_page():
    """Two revolutions hardly cross: the share of the globe that is seen is the
    area rate of ``payloads.over_run`` over the time, for a radar that looks to the side."""
    scenario = api.load(api.template("55_earth_observation_payloads"))
    name = scenario.spacecraft[0].name
    result, _scenario = _circular({name: (EARTH_M + 550e3, 50.0, 0.0, 0.0)}, 0.125)
    radar = scenario.payloads.payload("radar")
    radar.off_nadir_deg, scenario.epoch_utc = 30.0, EPOCH
    found = coverage.of_run(result, scenario, coverage.Look(0.0, payload="radar"), coverage.Region(cell_deg=1.0))
    along = over_run.payload_over_run(result, scenario, "radar", name)
    seen_km2 = float(np.trapezoid(along.area_rate_km2_s, along.time_s))
    globe_km2 = 4.0 * math.pi * 6371.0 ** 2
    assert found.average(found.accesses.astype(float)) * globe_km2 == pytest.approx(seen_km2, rel=0.12)  # some 200 places


def test_a_payload_looks_where_the_attitude_points_it():
    """With an attitude that points the body's z axis down and x along the
    flight, the coverage is that of the run without an attitude; the page says
    when there is none. A payload that looks up sees nothing."""
    result, scenario = _circular({"a": (EARTH_M + 550e3, 60.0, 0.0, 0.0)}, 0.5)
    scenario.spacecraft[0].model = None
    _with(scenario, _camera(), _camera("up", boresight_b=[0.0, 0.0, -1.0]))
    look, region = coverage.Look(payload="camera"), coverage.Region(-60.0, 60.0)
    without = coverage.of_run(result, scenario, look, region)
    assert any("no attitude" in note for note in without.notes)
    r, v = (result.series[f"a.{part}_N"] for part in ("position", "velocity"))
    turns = np.stack(sight.looking_down(r.data, v.data, 0.0), axis=1)
    result.add(TimeSeries("a.attitude_sigma_BN", r.time_s, ("1", "2", "3"), np.array([dcm_to_mrp(turn) for turn in turns]), "-"))
    seen = coverage.of_run(result, scenario, look, region)
    assert not any("no attitude" in note for note in seen.notes) and seen.accesses.sum() > 300
    assert np.abs(seen.accesses - without.accesses).sum() <= 2
    assert seen.in_view_s.sum() == pytest.approx(without.in_view_s.sum(), rel=0.002)
    assert not coverage.of_run(result, scenario, coverage.Look(payload="up"), region).seen.any()


def test_the_payload_keeps_its_own_limits():
    """The Sun, the elevation and the angle to the side that a payload needs
    hold beside the choices, and the notes say so; stricter choices count."""
    result, scenario = _circular({"a": (EARTH_M + 550e3, 97.6, 0.0, 0.0)}, 0.5)
    _with(scenario, schema.PayloadConfig("eye", optical=schema.OpticalConfig(min_sun_elevation_deg=30.0, focal_length_mm=100.0)),
          schema.PayloadConfig("beams", "broadband", broadband=schema.BroadbandConfig(min_elevation_deg=40.0)),
          schema.PayloadConfig("down", "radar", radar=schema.RadarConfig()),
          schema.PayloadConfig("side", "radar", off_nadir_deg=30.0, radar=schema.RadarConfig(mode="spotlight")))

    def look(**choices):
        return coverage.of_run(result, scenario, coverage.Look(**choices), coverage.Region(cell_deg=3.0))

    eye, low, high = look(payload="eye"), look(payload="eye", sun_elevation_deg=0.0), look(payload="eye", sun_elevation_deg=50.0)
    assert (eye.accesses == low.accesses).all() and high.accesses.sum() < eye.accesses.sum()
    assert any("30 deg" in note for note in low.notes) and not any("needs the Sun" in note for note in high.notes)
    beams, above = look(payload="beams"), look(elevation_deg=40.0)
    assert any("40 deg" in note for note in beams.notes) and beams.seen.any() and (above.accesses >= beams.accesses).all()
    assert not look(payload="down").seen.any(), "a radar cannot look straight down"
    side = look(payload="side")
    assert side.seen.any() and any("single scenes" in note for note in side.notes)


def test_the_payloads_that_cover_the_ground_can_be_chosen():
    """An altimeter, an occultation receiver and a surveillance camera do not
    cover the ground. What cannot be answered says why."""
    scenario = api.load(api.template("55_earth_observation_payloads"))
    assert coverage.payload_names(scenario) == ["camera", "radar", "infrared", "ships", "broadband"]
    for look, reason in ((coverage.Look(payload="altimeter"), "no payload 'altimeter' that covers the ground"),
                         (coverage.Look(payload="camera", cone_deg=10.0), "its own field of view")):
        with pytest.raises(coverage.CoverageError, match=reason):
            coverage.check(look, coverage.Region(), scenario)
    other = copy.deepcopy(scenario.spacecraft[0])
    other.name = "other"
    scenario.spacecraft.append(other)
    scenario.payloads.payload("camera").spacecraft = ["other"]
    assert [sc.name for sc in coverage.check(coverage.Look(payload="camera"), coverage.Region(), scenario)[0]] == ["other"]
    with pytest.raises(coverage.CoverageError, match=f"{scenario.spacecraft[0].name} has no payload 'camera'"):
        coverage.check(coverage.Look(payload="camera", spacecraft=(scenario.spacecraft[0].name,)), coverage.Region(), scenario)


def test_the_command_takes_a_payload(tmp_path, capsys):
    """``coverage --payload`` with a saved run; a cone beside it is an error."""
    path = api.template("55_earth_observation_payloads")
    scenario = api.load(path)
    result, _scenario = _circular({scenario.spacecraft[0].name: (EARTH_M + 550e3, 97.6, 0.0, 0.0)}, 0.5)
    run_store.save(tmp_path, 1, scenario.to_dict(), result, scenario.epoch_utc, datetime(2027, 1, 2, 9, 0))
    args = ["coverage", str(path), "--store", str(tmp_path), "--run", "1", "--cell-deg", "5", "--payload", "ships"]
    assert main(args) == 0
    assert "no attitude" in capsys.readouterr().out
    assert main([*args[:-1], "camera", "--cell-deg", "1"]) == 0
    assert "e-0" in next(line for line in capsys.readouterr().out.splitlines() if "Time in view" in line), "not a zero"
    assert main([*args, "--cone-deg", "20"]) == 1 and "its own field of view" in capsys.readouterr().err
