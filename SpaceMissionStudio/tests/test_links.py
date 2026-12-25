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
"""Tests for links between two terminals (schema 12, engine/links.py,
decision XL-1). No Basilisk: the engine is checked on hand-built results
whose answers follow from the geometry (straight-line motion, a light-time
equation solvable in closed form), and the link margin against
engine.link_budget's own equation rather than a second copy of it.
"""

import copy
import json

import numpy as np
import pytest

from spacemissionstudio.engine import link_budget
from spacemissionstudio.engine import links as engine_links
from spacemissionstudio.engine import long_run, series_names
from spacemissionstudio.engine.link_budget import link_budget_breakdown
from spacemissionstudio.engine.results import ResultSet, ResultsError, TimeSeries
from spacemissionstudio.schema import links as schema_links
from spacemissionstudio.schema import migrations, references
from spacemissionstudio.schema.base import CURRENT_SCHEMA_VERSION, ScenarioValidationError
from spacemissionstudio.schema.links import LinkConfig
from spacemissionstudio.schema.scenario import (GravityConfig, GroundStationConfig, OrbitIC, Scenario,
                                                SpacecraftConfig, scenario_text)

C = engine_links.C_LIGHT_M_S
EARTH_RADIUS_M = 6378.1366e3


def _scenario(links=(), third_bodies=("sun", "moon")) -> Scenario:
    def craft(name, anomaly):
        return SpacecraftConfig(name=name, orbit=OrbitIC(type="classical_elements", semi_major_axis_km=7000.0,
                                                         eccentricity=0.0, inclination_deg=50.0, raan_deg=0.0,
                                                         arg_periapsis_deg=0.0, true_anomaly_deg=anomaly))
    return Scenario(name="links", epoch_utc="2030-01-01T00:00:00", gravity=GravityConfig(third_body_perturbers=list(third_bodies)),
                    spacecraft=[craft("sat-a", 0.0), craft("sat-b", 5.0)],
                    ground_stations=[GroundStationConfig(name="gs", latitude_deg=50.0, longitude_deg=10.0)],
                    links=list(links))


def _series(name, t, data, units="m"):
    data = np.asarray(data, dtype=float)
    return TimeSeries(name, t, tuple("xyz"[:data.shape[1]]) if data.ndim == 2 else (name,),
                      data if data.ndim == 2 else data.reshape(-1, 1), units=units)


def _straight(result, name, t, start, velocity):
    """``name`` moving in a straight line: position_N and velocity_N."""
    start, velocity = np.asarray(start, float), np.asarray(velocity, float)
    result.add(_series(f"{name}.position_N", t, start + np.outer(t, velocity)))
    result.add(_series(f"{name}.velocity_N", t, np.tile(velocity, (len(t), 1)), "m/s"))


def _values(series_list):
    return {series.name.rsplit(".", 1)[1]: series.data[:, 0] for series in series_list}


# --- engine: the equations ---------------------------------------------------------------------------------------

def test_the_doppler_shift_of_a_receding_receiver_is_minus_f_v_over_c():
    """A receiver moving away along the line of sight at v hears
    f (1 - v/c); a transmitter moving towards it sends f / (1 - v/c)."""
    unit = np.array([[1.0, 0.0, 0.0]])
    v = np.array([[3000.0, 0.0, 0.0]])
    still = np.zeros((1, 3))
    f = 2.0e9
    assert engine_links.doppler_shift_hz(f, unit, still, v)[0] == pytest.approx(-f * 3000.0 / C, rel=1e-9)
    assert engine_links.doppler_shift_hz(f, unit, v, still)[0] == pytest.approx(f / (1.0 - 3000.0 / C) - f,
                                                                                 rel=1e-9)
    across = np.array([[0.0, 7000.0, 0.0]])
    assert engine_links.doppler_shift_hz(f, unit, across, across)[0] == pytest.approx(0.0, abs=1e-9)


def test_the_light_time_matches_its_closed_form_for_a_receding_transmitter():
    """A transmitter at distance D moving straight away at u: the signal
    received now left it when it was D - u tau away, so tau = D / (c + u)
    exactly. The fixed-point iteration converges to it."""
    distance, speed = 4.0e7, 2.0e5  # [m], [m/s] fast, so the correction is large
    r_rx = np.zeros((1, 3))
    r_tx = np.array([[-distance, 0.0, 0.0]])
    v_tx = np.array([[-speed, 0.0, 0.0]])
    tau, r_sent, v_sent, unit = engine_links.light_time_geometry(r_rx, np.zeros((1, 3)), r_tx, v_tx,
                                                                 np.zeros((1, 3)))
    assert tau[0] == pytest.approx(distance / (C + speed), rel=1e-12)
    assert r_sent[0, 0] == pytest.approx(-distance + speed * tau[0], rel=1e-12)
    np.testing.assert_allclose(v_sent, v_tx)
    np.testing.assert_allclose(unit, [[1.0, 0.0, 0.0]])
    plain, sent, _, _ = engine_links.light_time_geometry(r_rx, np.zeros((1, 3)), r_tx, v_tx, np.zeros((1, 3)),
                                                         light_time=False)
    assert plain[0] == pytest.approx(distance / C) and np.array_equal(sent, r_tx)


def test_a_segment_is_blocked_only_where_it_passes_through_the_sphere():
    """Through the sphere: blocked; beside it: clear; and a segment that
    ends before the sphere, on a line through it, is clear (the nearest
    point is clamped to the segment)."""
    start = np.array([[-2.0, 0.5, 0.0], [-2.0, 1.5, 0.0], [-3.0, 0.0, 0.0]])
    end = np.array([[2.0, 0.5, 0.0], [2.0, 1.5, 0.0], [-2.0, 0.0, 0.0]])
    assert engine_links.segment_blocked(start, end, np.zeros(3), 1.0).tolist() == [True, False, False]


# --- engine: a link on a hand-built run --------------------------------------------------------------------------

def _crosslink_run(t, gap_m=1.0e6):
    """sat-a and sat-b side by side 7000 km from the centre, sat-b moving
    away from sat-a along the line between them at 10 m/s."""
    result = ResultSet(scenario_name="links")
    _straight(result, "sat-a", t, [7.0e6, 0.0, 0.0], [0.0, 7500.0, 0.0])
    _straight(result, "sat-b", t, [7.0e6, 0.0, gap_m], [0.0, 7500.0, 10.0])
    return result


def test_a_crosslinks_range_rate_doppler_margin_and_data_volume():
    """Range and range rate follow the straight-line motion; the margin is
    link_budget's equation at that range; the link closes and the data
    volume grows at the data rate times the elapsed time."""
    t = np.arange(0.0, 601.0, 30.0)
    link = LinkConfig(name="isl", transmitter="sat-a", receiver="sat-b", frequency_hz=2.2e9, tx_power_w=1.0,
                      tx_antenna_gain_dbi=10.0, rx_antenna_gain_dbi=10.0, data_rate_bps=1.0e5, light_time=False)
    values = _values(engine_links.link_series(_crosslink_run(t), link, ["sat-a", "sat-b"], EARTH_RADIUS_M))
    expected_range = 1.0e6 + 10.0 * t
    np.testing.assert_allclose(values["range"], expected_range, rtol=1e-12)
    np.testing.assert_allclose(values["range_rate"], 10.0, rtol=1e-9)
    np.testing.assert_allclose(values["light_time"], expected_range / C, rtol=1e-12)
    np.testing.assert_allclose(values["doppler"], -2.2e9 * 10.0 / C, rtol=1e-6)
    np.testing.assert_allclose(values["doppler_rate"], 0.0, atol=1e-9)
    transmitter, receiver = engine_links.budget_parts(link)
    expected_margin = [link_budget_breakdown(r, transmitter, receiver, 0.0).margin_db for r in expected_range]
    np.testing.assert_allclose(values["margin"], expected_margin, rtol=1e-9)
    assert values["in_view"].tolist() == [1.0] * len(t) and values["link_closed"].tolist() == [1.0] * len(t)
    np.testing.assert_allclose(values["data_volume"], 1.0e5 * t)


def test_the_central_body_blocks_a_crosslink_through_it_and_its_grazing_height():
    """Two spacecraft on opposite sides of the Earth never see each other;
    a pair whose ray passes 100 km up is clear without a grazing height and
    blocked with 200 km. A blocked link has no margin and carries nothing."""
    t = np.array([0.0, 30.0])
    result = ResultSet(scenario_name="links")
    _straight(result, "sat-a", t, [7.0e6, 0.0, 0.0], [0.0, 0.0, 0.0])
    _straight(result, "sat-b", t, [-7.0e6, 0.0, 0.0], [0.0, 0.0, 0.0])
    link = LinkConfig(name="isl", transmitter="sat-a", receiver="sat-b")
    values = _values(engine_links.link_series(result, link, ["sat-a", "sat-b"], EARTH_RADIUS_M))
    assert values["in_view"].tolist() == [0.0, 0.0] and np.isnan(values["margin"]).all()
    assert values["data_volume"].tolist() == [0.0, 0.0]

    half_chord = np.sqrt(7.0e6 ** 2 - (EARTH_RADIUS_M + 1.0e5) ** 2)  # the ray's lowest point is 100 km up
    grazing = ResultSet(scenario_name="links")
    _straight(grazing, "sat-a", t, [EARTH_RADIUS_M + 1.0e5, -half_chord, 0.0], [0.0, 0.0, 0.0])
    _straight(grazing, "sat-b", t, [EARTH_RADIUS_M + 1.0e5, half_chord, 0.0], [0.0, 0.0, 0.0])
    clear = _values(engine_links.link_series(grazing, link, ["sat-a", "sat-b"], EARTH_RADIUS_M))
    assert clear["in_view"].tolist() == [1.0, 1.0]
    link.grazing_altitude_km = 200.0
    blocked = _values(engine_links.link_series(grazing, link, ["sat-a", "sat-b"], EARTH_RADIUS_M))
    assert blocked["in_view"].tolist() == [0.0, 0.0]


def test_an_occulting_body_blocks_the_link_from_its_recorded_ephemeris():
    """The Moon placed on the line between the two ends blocks the link at
    that sample only."""
    t = np.array([0.0, 30.0])
    result = _crosslink_run(t, gap_m=4.0e8)
    result.add(_series("ephemeris.moon.position_N", t, [[7.0e6, 0.0, 2.0e8], [7.0e6, 0.0, 9.0e8]]))
    link = LinkConfig(name="isl", transmitter="sat-a", receiver="sat-b", occulting_bodies=["moon"])
    values = _values(engine_links.link_series(result, link, ["sat-a", "sat-b"], EARTH_RADIUS_M))
    assert values["in_view"].tolist() == [0.0, 1.0]


def test_a_ground_end_needs_the_stations_pass_and_its_recorded_position():
    """A downlink is in view only during its station's pass; a run without
    the station's position or its pass raises a ResultsError naming it."""
    t = np.array([0.0, 30.0, 60.0])
    result = ResultSet(scenario_name="links")
    _straight(result, "sat-a", t, [7.0e6, 0.0, 0.0], [0.0, 7500.0, 0.0])
    link = LinkConfig(name="down", transmitter="sat-a", receiver="gs")
    with pytest.raises(ResultsError, match="gs.station.position_N"):
        engine_links.link_series(result, link, ["sat-a"], EARTH_RADIUS_M)
    result.add(_series("gs.station.position_N", t, np.tile([EARTH_RADIUS_M, 0.0, 0.0], (3, 1))))
    with pytest.raises(ResultsError, match="pass"):
        engine_links.link_series(result, link, ["sat-a"], EARTH_RADIUS_M)
    result.add(_series("gs.access_to_sat-a.has_access", t, [0.0, 1.0, 1.0], "-"))
    values = _values(engine_links.link_series(result, link, ["sat-a"], EARTH_RADIUS_M))
    assert values["in_view"].tolist() == [0.0, 1.0, 1.0]
    assert np.isnan(values["margin"][0]) and not np.isnan(values["margin"][1:]).any()


def test_a_missing_spacecraft_or_ephemeris_raises():
    """A link whose spacecraft or occulting body the run did not record
    says which."""
    t = np.array([0.0, 30.0])
    result = ResultSet(scenario_name="links")
    _straight(result, "sat-a", t, [7.0e6, 0.0, 0.0], [0.0, 7500.0, 0.0])
    with pytest.raises(ResultsError, match="sat-b"):
        engine_links.link_series(result, LinkConfig(name="isl", transmitter="sat-a", receiver="sat-b"),
                                 ["sat-a", "sat-b"], EARTH_RADIUS_M)
    result = _crosslink_run(t)
    with pytest.raises(ResultsError, match="moon"):
        engine_links.link_series(result, LinkConfig(name="isl", transmitter="sat-a", receiver="sat-b",
                                                    occulting_bodies=["moon"]), ["sat-a", "sat-b"], EARTH_RADIUS_M)


def test_add_to_names_the_series_as_series_names_predicts():
    """Every link's nine series, named link.<name>.<leaf>, as
    schema.links.series_names and engine.series_names predict them."""
    t = np.arange(0.0, 91.0, 30.0)
    scenario = _scenario([LinkConfig(name="isl", transmitter="sat-a", receiver="sat-b")])
    result = _crosslink_run(t)
    engine_links.add_to(result, scenario, EARTH_RADIUS_M)
    produced = sorted(name for name in result.series if name.startswith("link."))
    assert produced == sorted(schema_links.series_names(scenario.links[0]))
    assert set(produced) <= set(series_names.expected_series_names(scenario))


def test_every_body_a_link_can_name_has_a_radius():
    """The schema lets a link name any supported third body as occulting;
    the engine finds each one's radius."""
    from spacemissionstudio.constants import CENTRAL_BODY_EQUATORIAL_RADIUS_KM
    from spacemissionstudio.schema.scenario import SUPPORTED_CENTRAL_BODIES

    assert all(body in CENTRAL_BODY_EQUATORIAL_RADIUS_KM for body in SUPPORTED_CENTRAL_BODIES)


def test_the_run_records_what_the_links_need():
    """Stations at a link's end and its occulting bodies are recorded;
    a scenario without links needs nothing."""
    scenario = _scenario([LinkConfig(name="down", transmitter="sat-a", receiver="gs", occulting_bodies=["moon"]),
                          LinkConfig(name="up", transmitter="gs", receiver="sat-b")])
    assert engine_links.needed_stations(scenario) == ["gs"]
    assert engine_links.needed_bodies(scenario) == ["moon"]
    assert engine_links.needed_stations(_scenario()) == [] and engine_links.needed_bodies(_scenario()) == []


def test_the_data_volume_continues_across_long_run_segments():
    """A long run chained in segments adds each segment's data volume to
    the total so far, as it does for the data downlinked."""
    assert long_run._is_cumulative("link.isl.data_volume")
    assert not long_run._is_cumulative("link.isl.range")


# --- schema ------------------------------------------------------------------------------------------------------

def test_a_scenario_without_links_saves_no_links_key_and_one_with_links_round_trips():
    """No links: the saved file has no "links" (old files keep their
    hashes). With links, they load back equal."""
    assert "links" not in json.loads(scenario_text(_scenario()))
    link = LinkConfig(name="isl", transmitter="sat-a", receiver="sat-b", frequency_hz=26.0e9,
                      grazing_altitude_km=100.0, occulting_bodies=["moon"], light_time=False)
    scenario = _scenario([link])
    scenario.validate()
    loaded = Scenario.from_dict(json.loads(scenario_text(scenario)))
    assert loaded.links == [link]
    assert loaded.links[0].kind(["sat-a", "sat-b"]) == "crosslink"


def test_link_kinds_follow_their_ends():
    """Spacecraft to station: downlink; station to spacecraft: uplink."""
    names = ["sat-a", "sat-b"]
    assert LinkConfig(name="d", transmitter="sat-a", receiver="gs").kind(names) == "downlink"
    assert LinkConfig(name="u", transmitter="gs", receiver="sat-a").kind(names) == "uplink"


@pytest.mark.parametrize("change, message", [
    (dict(receiver="nobody"), "is not one of this scenario's spacecraft"),
    (dict(receiver="sat-a"), "the same terminal"),
    (dict(frequency_hz=2.2), "units mixup"),
    (dict(tx_power_w=0.0), "tx_power_w"),
    (dict(rx_antenna_gain_dbi=200.0), "rx_antenna_gain_dbi"),
    (dict(system_noise_temp_k=0.0), "system_noise_temp_k"),
    (dict(data_rate_bps=-1.0), "data_rate_bps"),
    (dict(implementation_loss_db=-1.0), "implementation_loss_db"),
    (dict(grazing_altitude_km=2000.0), "grazing_altitude_km"),
    (dict(occulting_bodies=["mars"]), "third_body_perturbers"),
    (dict(occulting_bodies=["moon", "moon"]), "twice"),
    (dict(light_time="yes"), "light_time"),
])
def test_an_invalid_link_is_refused_with_its_reason(change, message):
    """Each check of LinkConfig.validate names what is wrong."""
    link = LinkConfig(name="isl", transmitter="sat-a", receiver="sat-b")
    for key, value in change.items():
        setattr(link, key, value)
    with pytest.raises(ScenarioValidationError, match=message):
        _scenario([link]).validate()


def test_links_between_stations_duplicates_and_clashing_names_are_refused():
    """A station-to-station link, two links of one name (also in other
    case) and a spacecraft named "link" are refused."""
    station_only = _scenario([LinkConfig(name="x", transmitter="gs", receiver="gs2")])
    station_only.ground_stations.append(GroundStationConfig(name="gs2", latitude_deg=0.0, longitude_deg=0.0))
    with pytest.raises(ScenarioValidationError, match="two ground stations"):
        station_only.validate()
    with pytest.raises(ScenarioValidationError, match="unique"):
        _scenario([LinkConfig(name="a", transmitter="sat-a", receiver="sat-b"),
                   LinkConfig(name="a", transmitter="sat-b", receiver="sat-a")]).validate()
    with pytest.raises(ScenarioValidationError, match="only in case"):
        _scenario([LinkConfig(name="a", transmitter="sat-a", receiver="sat-b"),
                   LinkConfig(name="A", transmitter="sat-b", receiver="sat-a")]).validate()
    clash = _scenario([LinkConfig(name="a", transmitter="link", receiver="sat-b")])
    clash.spacecraft[0].name = "link"
    with pytest.raises(ScenarioValidationError, match="clashes"):
        clash.validate()


def test_a_version_11_file_migrates_to_12_unchanged_but_its_version():
    """The step 11 to 12 only sets the version: a version 11 file has no
    links, and nothing else changes."""
    data = _scenario().to_dict()
    data["schema_version"] = 11
    before = copy.deepcopy(data)
    migrated = migrations.MIGRATIONS[11](data)
    assert migrated["schema_version"] == 12
    before["schema_version"] = 12
    assert migrated == before
    assert migrations.migrate(copy.deepcopy(before))["schema_version"] == CURRENT_SCHEMA_VERSION


def test_renaming_a_terminal_renames_its_link_ends_and_references_find_them():
    """Renaming a spacecraft or station renames each link end that named
    it; the references of the old name list the link."""
    scenario = _scenario([LinkConfig(name="down", transmitter="sat-a", receiver="gs"),
                          LinkConfig(name="isl", transmitter="sat-b", receiver="sat-a")])
    found = [ref.path for ref in references.find_spacecraft_references(scenario, "sat-a")]
    assert any("links[0]" in path for path in found) and any("links[1]" in path for path in found)
    assert any("links[0]" in ref.path for ref in references.find_ground_station_references(scenario, "gs"))
    references.rename_spacecraft(scenario, "sat-a", "alpha")
    references.rename_ground_station(scenario, "gs", "berlin")
    assert (scenario.links[0].transmitter, scenario.links[0].receiver) == ("alpha", "berlin")
    assert scenario.links[1].receiver == "alpha"


# --- schema 19: body-fixed antennas, store-and-forward, link contacts (FU-XL) ------------------------------------

def _attitude(result, name, t, sigma):
    result.add(_series(f"{name}.attitude_sigma_BN", t, np.tile(np.asarray(sigma, float), (len(t), 1)), "-"))


def test_a_body_fixed_antenna_loses_gain_with_the_angle_to_the_other_end():
    """sat-b is along +z of sat-a (the line between them). sat-a's antenna
    along its body +z, with sat-a's body axes on the inertial ones, has no
    loss; turned 90 deg about x (MRP tan(90/4) = 0.4142 along x) its
    boresight is 90 deg off and the loss is the cap (link.max_pointing_loss_db);
    a 60 deg beam turned 15 deg loses 12 (15/60)^2 = 0.75 dB. The margin
    drops by the loss, and the series is pointing_loss (XL-7)."""
    t = np.arange(0.0, 301.0, 30.0)
    base = dict(name="isl", transmitter="sat-a", receiver="sat-b", light_time=False, tx_antenna_gain_dbi=10.0)
    plain = _values(engine_links.link_series(_crosslink_run(t), LinkConfig(**base), ["sat-a", "sat-b"],
                                             EARTH_RADIUS_M))
    cap = link_budget.rule("max_pointing_loss_db")  # [dB]
    for sigma_x, beamwidth, expected in ((0.0, 30.0, 0.0), (np.tan(np.radians(90.0) / 4), 30.0, cap),
                                         (np.tan(np.radians(15.0) / 4), 60.0, 0.75)):
        run = _crosslink_run(t)
        _attitude(run, "sat-a", t, [sigma_x, 0.0, 0.0])
        link = LinkConfig(**base, tx_antenna_boresight_b=[0.0, 0.0, 1.0], tx_antenna_beamwidth_deg=beamwidth)
        series = engine_links.link_series(run, link, ["sat-a", "sat-b"], EARTH_RADIUS_M)
        values = _values(series)
        # sat-b drifts 10 m/s sideways over 1000 km: off-axis by at most 0.17 deg
        np.testing.assert_allclose(values["pointing_loss"], expected, atol=0.02)
        np.testing.assert_allclose(plain["margin"] - values["margin"], values["pointing_loss"], atol=1e-9)
        assert [s.name for s in series] == schema_links.series_names(link)
    with pytest.raises(ResultsError, match="attitude"):
        engine_links.link_series(_crosslink_run(t), LinkConfig(**base, tx_antenna_boresight_b=[0.0, 0.0, 1.0],
                                                               tx_antenna_beamwidth_deg=30.0),
                                 ["sat-a", "sat-b"], EARTH_RADIUS_M)


def test_a_relay_forwards_only_what_it_received_and_keeps_the_rest():
    """Store-and-forward (XL-8): 10 bit/s come in for the first 100 s; the
    relay sends 4 bit/s while its own link closes (always here), so it has
    sent 400 bit and holds 600 at 100 s, and empties at 250 s; a link that
    could send faster than data come in never holds more than an interval's."""
    t = np.arange(0.0, 301.0, 10.0)
    received = np.minimum(t, 100.0) * 10.0  # [bit]
    sent, stored = engine_links.forwarded(t, np.ones(t.size, bool), 4.0, received)
    assert sent[10] == pytest.approx(400.0) and stored[10] == pytest.approx(600.0)
    assert sent[25] == pytest.approx(1000.0) and stored[25] == pytest.approx(0.0) and stored[-1] == 0.0
    assert np.all(sent + stored == pytest.approx(received))
    fast, held = engine_links.forwarded(t, np.ones(t.size, bool), 100.0, received)
    np.testing.assert_allclose(fast, received)
    assert held.max() == 0.0
    closed = t < 50.0  # the relay's link opens at 50 s: what comes in after waits
    late, waiting = engine_links.forwarded(t, closed, 4.0, received)
    assert late[-1] == pytest.approx(200.0) and waiting[-1] == pytest.approx(800.0)


def test_a_forwarding_link_is_evaluated_after_its_source_and_over_the_whole_long_run():
    """add_to evaluates the source first whatever the order; the forwarding
    link sends no more than the source delivered and records what it holds;
    a run in segments makes the store again over the whole run (XL-8)."""
    t = np.arange(0.0, 601.0, 30.0)
    relay = LinkConfig(name="down", transmitter="sat-b", receiver="sat-a", light_time=False, data_rate_bps=50.0,
                       forward_from="up")
    up = LinkConfig(name="up", transmitter="sat-a", receiver="sat-b", light_time=False, data_rate_bps=100.0)
    scenario = _scenario([relay, up])
    scenario.validate()
    assert [link.name for link in engine_links.forwarding_order(scenario.links)] == ["up", "down"]
    result = _crosslink_run(t)
    engine_links.add_to(result, scenario, EARTH_RADIUS_M)
    sent = result.series["link.down.data_volume"].data[:, 0]
    came = result.series["link.up.data_volume"].data[:, 0]
    stored = result.series["link.down.stored"].data[:, 0]
    np.testing.assert_allclose(sent, 50.0 * t)  # half of what comes in
    np.testing.assert_allclose(sent + stored, came)
    assert {n for n in result.series if n.startswith("link.down.")} == set(schema_links.series_names(relay))
    # a long run: two segments, the store starting again from empty in the second ...
    half = ResultSet(scenario_name="links")
    for name, series in result.series.items():
        half.series[name] = series
    second = slice(11, None)
    half.series["link.down.stored"] = TimeSeries("link.down.stored", t, ("stored",),
                                                 np.where(np.arange(t.size)[:, None] >= 11, 0.0,
                                                          stored[:, None]), units="bit")
    engine_links.forward_again(half, scenario)  # ... carries over again
    np.testing.assert_allclose(half.series["link.down.stored"].data[second, 0], stored[second])


def test_body_fixed_antennas_and_forwarding_are_checked_and_saved_only_when_set():
    """The schema 19 fields round-trip and are written only when set;
    boresight and beamwidth go together, only at a spacecraft end, never
    in an orbit-only run; forward_from names another link whose receiver
    is this link's transmitter, and never loops (XL-7, XL-8)."""
    plain = LinkConfig(name="isl", transmitter="sat-a", receiver="sat-b")
    saved = json.loads(scenario_text(_scenario([plain])))["links"][0]
    assert not set(schema_links.OPTIONAL_FIELDS) & set(saved)
    full = LinkConfig(name="isl", transmitter="sat-a", receiver="sat-b", tx_antenna_boresight_b=[0.0, 0.0, 1.0],
                      tx_antenna_beamwidth_deg=20.0, rx_antenna_boresight_b=[1.0, 0.0, 0.0],
                      rx_antenna_beamwidth_deg=40.0)
    back = LinkConfig(name="back", transmitter="sat-b", receiver="gs", forward_from="isl")
    scenario = _scenario([full, back])
    scenario.validate()
    assert Scenario.from_dict(json.loads(scenario_text(scenario))).links == [full, back]
    assert full.antenna_ends == ("tx", "rx") and schema_links.leaves(back)[-1] == "stored"
    for change, message in ((dict(tx_antenna_boresight_b=[0.0, 0.0, 1.0]), "go together"),
                            (dict(tx_antenna_beamwidth_deg=10.0), "go together"),
                            (dict(tx_antenna_boresight_b=[0.0, 0.0, 0.0], tx_antenna_beamwidth_deg=10.0),
                             "non-zero"),
                            (dict(tx_antenna_boresight_b=[0.0, 0.0, 1.0], tx_antenna_beamwidth_deg=0.0),
                             "beamwidth"),
                            (dict(receiver="gs", rx_antenna_boresight_b=[0.0, 0.0, 1.0],
                                  rx_antenna_beamwidth_deg=10.0), "ground station tracks")):
        fields = dict(name="isl", transmitter="sat-a", receiver="sat-b") | change
        with pytest.raises(ScenarioValidationError, match=message):
            _scenario([LinkConfig(**fields)]).validate()
    orbit_only = _scenario([full])
    orbit_only.simulation_mode = "orbit_only"
    with pytest.raises(ScenarioValidationError, match="orbit-only"):
        orbit_only.validate()
    for links, message in (([LinkConfig(name="a", transmitter="sat-a", receiver="sat-b", forward_from="nope")],
                            "not another link"),
                           ([LinkConfig(name="a", transmitter="sat-a", receiver="sat-b"),
                             LinkConfig(name="b", transmitter="sat-a", receiver="gs", forward_from="a")],
                            "must be that link's receiver"),
                           ([LinkConfig(name="a", transmitter="sat-a", receiver="sat-b", forward_from="b"),
                             LinkConfig(name="b", transmitter="sat-b", receiver="sat-a", forward_from="a")],
                            "loop")):
        with pytest.raises(ScenarioValidationError, match=message):
            _scenario(links).validate()


def test_a_link_contact_is_an_event_with_the_data_it_sent():
    """Each span a link closes is a link contact on the Timeline, named by
    the link, with the data sent in it and its trace (XL-9); links are not
    counted as spacecraft in the headline figures."""
    from spacemissionstudio.engine import events, run_summary

    t = np.arange(0.0, 301.0, 30.0)
    result = _crosslink_run(t)
    for name, series in _crosslink_link_series(t).items():
        result.series[name] = series
    found = [e for e in events.extract_events(result) if e.kind == events.LINK_CONTACT]
    assert [(e.spacecraft, e.start_s, e.end_s) for e in found] == [("isl", 45.0, 165.0)]
    assert found[0].row == "isl link contact" and found[0].quantity("data") == pytest.approx(500.0 * 120.0 / 1e9)
    span, data = events.trace_of(result, found[0])
    assert data.value == pytest.approx(found[0].quantity("data")) and data.equation_id == "events.link_data"
    assert not [f for f in run_summary.summarize(result) if f.key.startswith("isl.")]
    assert events.LINK_CONTACT not in events.missing_kinds(result)
    assert "no links" in events.missing_kinds(_crosslink_run(t))[events.LINK_CONTACT]


def _crosslink_link_series(t):
    """A link closed at samples 2..5 (60..150 s), sending 500 bit/s then."""
    closed = ((t >= 60.0) & (t <= 150.0)).astype(float)
    volume = np.concatenate([[0.0], np.cumsum(500.0 * np.diff(t) * closed[:-1])])
    return {"link.isl.link_closed": TimeSeries("link.isl.link_closed", t, ("link_closed",), closed[:, None]),
            "link.isl.data_volume": TimeSeries("link.isl.data_volume", t, ("data_volume",), volume[:, None],
                                               units="bit")}
