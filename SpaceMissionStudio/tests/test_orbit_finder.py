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
"""The orbit design helper (engine.orbit_finder, the command
``orbit-design``), GMAT review GM-01: known missions' orbits, the search,
the start state, and a run whose ground track closes."""

import math

import numpy as np
import pytest

from spacemissionstudio.engine import orbit_finder as finder
from spacemissionstudio.engine.orbit_design import raan_for_ltan_deg
from spacemissionstudio.schema.scenario import OrbitIC, Scenario, SimSettings, SpacecraftConfig

EPOCH = "2030-01-01T00:00:00"


def _scenario(days: float = 1.0) -> Scenario:
    orbit = OrbitIC(type="classical_elements", semi_major_axis_km=6878.0, eccentricity=0.0, inclination_deg=51.6,
                    raan_deg=0.0, arg_periapsis_deg=0.0, true_anomaly_deg=0.0)
    return Scenario(name="design", epoch_utc=EPOCH, spacecraft=[SpacecraftConfig(name="sat", orbit=orbit)],
                    sim_settings=SimSettings(duration_days=days))


# -- the mean orbit ------------------------------------------------------------------------------


@pytest.mark.parametrize("revolutions, days, inclination, a_km, i_deg, e", [
    (127, 10, 66.04, 7714.43, 66.04, 0.000095),  # TOPEX/Poseidon and Jason (AVISO)
    (369, 26, None, 7200.5, 98.72, 0.00114),  # SPOT (Capderou, Handbook of Satellite Orbits)
    (143, 10, None, 7164.3, 98.57, 0.00115),  # Sentinel-2: 786 km, 98.57 deg (ESA)
    (233, 16, None, 7077.7, 98.21, 0.00117),  # Landsat 8: 705 km at the equator, 98.2 deg (USGS)
])
def test_known_missions_come_out_of_their_cycle(revolutions, days, inclination, a_km, i_deg, e):
    """The frozen, repeating orbits of four missions follow from their
    cycle: the semi-major axis to 100 m, the inclination to 0.01 deg."""
    found = finder.repeat_orbit(revolutions, days, inclination, hold=True)
    assert found.semi_major_axis_km == pytest.approx(a_km, abs=0.1)  # [km]
    assert found.inclination_deg == pytest.approx(i_deg, abs=0.01)  # [deg]
    assert found.eccentricity == pytest.approx(e, abs=3e-5) and found.arg_periapsis_deg == pytest.approx(90.0)


def test_a_search_lists_each_cycle_once_in_the_altitudes_asked_for():
    """No cycle that is a multiple of a shorter one, all between the two
    altitudes, the shortest first; and the cycle closes: revolutions times
    the period is days times the Earth's turn under the node."""
    found = finder.repeat_orbits(1, 5, 450.0, 800.0)
    cycles = [(d.revolutions, d.days) for d in found]
    assert cycles[0] == (15, 1) and len(set(cycles)) == len(cycles) == 11
    assert all(math.gcd(r, d) == 1 for r, d in cycles) and [d for _r, d in cycles] == sorted(d for _r, d in cycles)
    for design in found:
        assert 450.0 <= design.altitude_km <= 800.0 and design.sun_synchronous
        assert design.node_rate_deg_day == pytest.approx(360.0 / 365.2422, rel=1e-6)
        assert design.revolutions * design.period_s == pytest.approx(design.days * 86400.0, abs=0.1)  # solar days
        assert design.track_spacing_km == pytest.approx(40075.0 / design.revolutions, rel=1e-4)


def test_the_dwell_orbits_and_the_geostationary_orbit():
    """Molniya: two revolutions a nodal day, 63.43 deg, the perigee where
    asked and in the south; Tundra over the south turns it round; the
    geostationary radius holds the Earth's rate with J2."""
    molniya, tundra, geo = finder.dwell(2, 600.0), finder.dwell(1, 24000.0, south=True), finder.geostationary()
    assert molniya.perigee_altitude_km == pytest.approx(600.0) and molniya.inclination_deg == pytest.approx(63.4349, abs=1e-3)
    assert molniya.arg_periapsis_deg == pytest.approx(270.0) and molniya.apogee_altitude_km == pytest.approx(39750.0, abs=20.0)
    assert tundra.arg_periapsis_deg == pytest.approx(90.0) and tundra.period_s == pytest.approx(86164.0, abs=5.0)
    assert geo.semi_major_axis_km == pytest.approx(42164.69, abs=0.05)


@pytest.mark.parametrize("ask, words", [
    (lambda: finder.repeat_orbit(30, 2), "repeat sooner"),
    (lambda: finder.repeat_orbits(1, 5, 800.0, 450.0), "below the lowest"),
    (lambda: finder.repeat_orbits(5, 1, 450.0, 800.0), "longest not below"),
    (lambda: finder.repeat_orbits(1, 60, 200.0, 2000.0), "narrow"),
    (lambda: finder.repeat_orbits(1, 5, 450.0, 800.0, 0.0), "inclination"),
    (lambda: finder.sun_synchronous(9000.0), "Sun-synchronous"),
    (lambda: finder.sun_synchronous(50.0), "at least"),
    (lambda: finder.frozen(800.0, 63.4), "critical inclination"),
    (lambda: finder.dwell(2, 21000.0), "below"),
    (lambda: finder.dwell(5, 600.0), "Tundra"),
])
def test_what_no_orbit_can_do_is_said(ask, words):
    """Each refusal names its reason."""
    with pytest.raises(finder.OrbitDesignError, match=words):
        ask()


@pytest.mark.requires_basilisk
def test_the_zonals_are_the_runs_gravity_field():
    """J2 to J20 are those of GGM03S, the file a run around the Earth loads."""
    from Basilisk.utilities.supportDataTools.dataFetcher import DataFile, get_path

    path = get_path(DataFile.LocalGravData.GGM03S)
    found = {}
    with open(path, encoding="utf-8") as lines:
        for line in lines:
            parts = line.replace(",", " ").split()
            if len(parts) >= 4 and parts[1] == "0" and parts[0].isdigit() and int(parts[0]) in finder.ZONALS:
                found[int(parts[0])] = -float(parts[2]) * math.sqrt(2 * int(parts[0]) + 1)
    assert found == pytest.approx(finder.ZONALS, rel=1e-9)


# -- the start of a run ----------------------------------------------------------------------------


def test_the_start_is_at_the_ascending_node_where_asked():
    """The local time of the node agrees with ``orbit_design``'s to 0.02 deg;
    a longitude puts the start over it; a Molniya orbit's track reaches its
    apogee over the longitude asked for."""
    design = finder.sun_synchronous(700.0)
    node = math.degrees(finder.node_right_ascension_rad(design, EPOCH, finder.Placement(ltan_hour=10.5))) % 360.0
    # orbit_design counts from the equinox of J2000; the equinox of date moves 0.0128 deg/yr of right ascension.
    assert node == pytest.approx(raan_for_ltan_deg(EPOCH, 10.5) + 30.0 * 0.0128, abs=0.02)
    track = finder.ground_track(finder.repeat_orbit(15, 1), EPOCH, finder.Placement(longitude_deg=20.0), 86400.0)
    assert track[0] == pytest.approx([0.0, 20.0], abs=1e-6) and track[1, 0] > 0.0
    tundra = finder.ground_track(finder.dwell(1, 24000.0, south=True), EPOCH, finder.Placement(longitude_deg=25.0),
                                 86400.0)
    assert tundra[np.argmin(tundra[:, 0])] == pytest.approx([-63.43, 25.0], abs=0.6)
    molniya = finder.ground_track(finder.dwell(2, 600.0), EPOCH, finder.Placement(longitude_deg=-90.0), 25000.0)
    north = molniya[np.argmax(molniya[:, 0])]
    assert north == pytest.approx([63.43, -90.0], abs=0.6)


def test_a_repeating_track_closes_on_the_map():
    """After its cycle the mean track is back where it began."""
    design = finder.repeat_orbit(46, 3, 51.6, hold=True)
    seconds = design.revolutions * design.period_s
    track = finder.ground_track(design, EPOCH, finder.Placement(longitude_deg=-30.0), seconds, step_s=seconds / 600.0)
    assert track[-1] == pytest.approx(track[0], abs=1e-3)  # [deg]


def test_the_corrected_state_has_the_designs_period_between_its_nodes():
    """Its nodes, flown in the zonal field, are the design's period apart to
    a millisecond, and move by its node rate."""
    design = finder.repeat_orbit(15, 1, hold=True)
    state = finder._sized(design, finder._short_period(design, 1.0))
    nodes = finder.node_crossings(state, 16)
    assert (nodes[15][0] - nodes[0][0]) / 15 == pytest.approx(design.period_s, abs=1e-3)  # [s]
    moved = math.degrees(nodes[15][1] - nodes[0][1])
    assert moved == pytest.approx(design.node_rate_deg_day, abs=2e-3)  # [deg] in a day


def _nodes_deg(scenario, result) -> np.ndarray:
    """The east longitudes [deg] of the ascending nodes of a run."""
    import erfa

    series = result.series["sat.position_N"]
    midnight, day = finder._epoch_parts(scenario.epoch_utc)
    r = series.data @ erfa.pmat06(midnight, day).T
    longitudes = []
    for k in np.flatnonzero((r[:-1, 2] < 0.0) & (r[1:, 2] >= 0.0)):
        part = -r[k, 2] / (r[k + 1, 2] - r[k, 2])  # z is close to a line over 20 s at the node
        at = day + (series.time_s[k] + part * (series.time_s[k + 1] - series.time_s[k])) / 86400.0
        x, y = (1.0 - part) * r[k, :2] + part * r[k + 1, :2]
        longitudes.append(math.degrees(math.atan2(y, x) - erfa.gmst06(midnight, at, midnight, at)) % 360.0)
    return np.array(longitudes)


@pytest.mark.requires_basilisk
def test_a_run_of_the_design_closes_its_ground_track():
    """The design flown by Basilisk in a degree 20 field with the Sun and
    the Moon: after 46 revolutions in 3 days its nodes are back within
    2 km, and the first is where it was asked for."""
    from spacemissionstudio.engine.service import SimulationService

    scenario = _scenario(days=3.1)
    design = finder.repeat_orbit(46, 3, 51.6, hold=True)
    scenario.spacecraft[0].orbit = finder.place(design, EPOCH, finder.Placement(longitude_deg=20.0))
    scenario.spacecraft[0].enable_drag = False
    scenario.gravity.central_body_degree = 20
    scenario.gravity.third_body_perturbers = ["sun", "moon"]
    scenario.sim_settings.record_interval_s = 20.0  # [s]
    nodes = _nodes_deg(scenario, SimulationService(scenario).run())
    first = nodes[0] if abs(nodes[0] - 20.0) < 1.0 else nodes[0] + 360.0 * 3.0 / 46.0  # the start is on a node
    assert first == pytest.approx(20.0, abs=0.5)
    offset_km = (nodes[46:] - nodes[:len(nodes) - 46] + 180.0) % 360.0 - 180.0
    assert len(offset_km) and np.abs(offset_km * 111.32).max() < 2.0  # [km] on the equator


# -- the command -----------------------------------------------------------------------------------


def _run(args) -> int:
    from spacemissionstudio.cli import main

    return main(["orbit-design", *args])


def test_the_command_lists_orbits_and_writes_a_scenario(tmp_path, capsys):
    """The list, then the second orbit given to a spacecraft at a local
    time; the file opens with the orbit."""
    from spacemissionstudio.schema import load_scenario

    source, out = tmp_path / "in.json", tmp_path / "out.json"
    _scenario().save(source)
    assert _run(["repeat", "--altitude-km", "450", "800", "--cycle-days", "1", "2", "--pick", "2", "--ltan", "22.5",
                 "--scenario", str(source), "--out", str(out)]) == 0
    printed = capsys.readouterr().out
    assert "Track spacing [km]" in printed and "719.96" in printed and "at 22.5 h local time" in printed
    assert "orbit control holds it" in printed
    orbit = load_scenario(out).spacecraft[0].orbit
    assert orbit.semi_major_axis_km == pytest.approx(7098.1, abs=15.0)  # osculating
    assert orbit.inclination_deg == pytest.approx(98.3, abs=0.3)


@pytest.mark.parametrize("kind, extra", [("sun-synchronous", ["--altitude-km", "600", "--frozen"]), ("molniya", []),
                                         ("frozen", ["--altitude-km", "800", "--inclination-deg", "98"]),
                                         ("tundra", ["--south", "--perigee-km", "25000"]), ("geostationary", [])])
def test_the_command_does_each_kind(kind, extra, capsys):
    """Every kind prints its one orbit and what the numbers leave out."""
    assert _run([kind, *extra]) == 0
    printed = capsys.readouterr().out.splitlines()
    assert len(printed) == 3 and printed[-1].startswith("NOTE: The Sun, the Moon and drag")


def test_the_command_says_what_is_wrong(tmp_path, capsys):
    """A missing option, a file to write without one to read, an unknown
    spacecraft, a pick past the list, another central body, no orbit found."""
    scenario = _scenario()
    source, mars, out = tmp_path / "in.json", tmp_path / "mars.json", tmp_path / "out.json"
    scenario.save(source)
    scenario.gravity.central_body = "mars barycenter"
    scenario.save(mars)
    geo = ["geostationary", "--out", str(out)]
    for args, words in ((["repeat"], "--altitude-km"), (geo, "go together"),
                        ([*geo, "--scenario", str(source), "--spacecraft", "x"], "no spacecraft named"),
                        ([*geo, "--scenario", str(source), "--pick", "2"], "--pick"),
                        ([*geo, "--scenario", str(mars)], "around the Earth"),
                        (["repeat", "--altitude-km", "600", "601", "--cycle-days", "1"], "no ground track closes")):
        assert _run(args) == 1
        assert words in capsys.readouterr().err
    assert not out.exists()
