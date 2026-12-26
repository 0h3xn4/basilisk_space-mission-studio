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
"""The event model (UX/UI guidelines, "events as a timeline with a
sortable, exportable table"): passes, eclipses, burns, thruster firings
and mode changes read from a run's recorded series."""

import csv
import math

import numpy as np
import pytest

from spacemissionstudio.engine import events
from spacemissionstudio.engine.results import ResultSet, TimeSeries

_T = np.arange(10, dtype=float) * 60.0  # [s] ten samples, one a minute


def _result(**series):
    result = ResultSet("test")
    for name, (columns, data) in series.items():
        result.add(TimeSeries(name.replace("__", "."), _T, columns, np.asarray(data, dtype=float)))
    return result


def test_a_pass_runs_between_the_samples_either_side_of_it_with_its_peak_elevation():
    """Each edge is midway between the last sample out of view and the first
    in view (audit 2026-12 SIM-05); a pass cut by the end of the record ends
    at its last sample."""
    elevation = np.radians([0, 5, 20, 45, 30, 2, 0, 0, 0, 0])  # [rad]
    result = _result(**{"gs__access_to_sat__has_access": (("has_access",), [0, 1, 1, 1, 1, 1, 0, 0, 1, 1]),
                        "gs__access_to_sat__elevation": (("elevation",), elevation)})
    passes = [e for e in events.extract_events(result) if e.kind == events.ACCESS]
    assert [(e.start_s, e.end_s) for e in passes] == [(30.0, 330.0), (450.0, 540.0)]
    assert passes[0].spacecraft == "sat" and passes[0].other == "gs" and passes[0].row == "gs - sat"
    assert passes[0].detail == "max elevation 45.0 deg"
    assert math.isclose(passes[0].duration_s, 300.0)


def test_eclipses_are_umbra_or_penumbra_by_their_lowest_sunlight():
    """An eclipse reaching zero sunlight is umbra, one that does not is
    penumbra with its lowest sunlight; each spans its samples and half a
    sample interval either side, so a one-sample eclipse is not 0 s long."""
    factor = [1, 0.6, 0, 0, 0.5, 1, 1, 0.4, 1, 1]  # [-] illumination factor
    result = _result(**{"sat__eclipse__illumination_factor": (("illumination_factor",), factor)})
    eclipses = events.extract_events(result)
    assert [(e.label, e.start_s, e.end_s) for e in eclipses] == [
        ("eclipse (umbra)", 30.0, 270.0), ("eclipse (penumbra)", 390.0, 450.0)]
    assert eclipses[1].detail == "lowest sunlight 40%"


def test_a_station_keeping_burn_reports_the_delta_v_it_added():
    """A station-keeping burn spans its burn-on samples and reports the delta-V
    added during it."""
    burn = [0, 0, 1, 1, 0, 0, 0, 0, 0, 0]
    delta_v = [0, 0, 0, 0.5, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0]  # [m/s] cumulative
    result = _result(**{"sat__station_keeping__burn_on": (("burn_on",), burn),
                        "sat__station_keeping__delta_v": (("cumulative_delta_v",), delta_v)})
    (event,) = events.extract_events(result)
    assert (event.kind, event.label, event.start_s, event.end_s) == (events.BURN, "station-keeping burn", 90.0,
                                                                     210.0)
    assert event.detail == "delta-V 1.000 m/s"


def test_geo_burns_are_split_east_west_and_north_south():
    """GEO burns are reported as east-west or north-south."""
    burn = np.zeros((10, 2))
    burn[1, 0] = burn[5:7, 1] = 1
    result = _result(**{"geo__geo_station_keeping__burn_on": (("east_west", "north_south"), burn)})
    assert [e.label for e in events.extract_events(result)] == ["east-west burn", "north-south burn"]


def test_phasing_states_give_two_burns_and_the_drift_between_them():
    """Phasing states give the start burn, the drift and the stop burn."""
    state = [0, 1, 1, 2, 2, 2, 3, 0, 0, 0]  # idle, burn out, drift, burn restore
    result = _result(**{"f1__phasing_keeping__state": (("state",), state)})
    found = [(e.kind, e.label, e.start_s, e.end_s) for e in events.extract_events(result)]
    assert found == [(events.BURN, "phasing burn (start drift)", 30.0, 150.0),
                     (events.MODE, "phasing drift", 150.0, 330.0),
                     (events.BURN, "phasing burn (stop drift)", 330.0, 390.0)]


def test_comms_pointing_alternates_sun_and_ground_station_pointing():
    """Comms pointing gives alternating Sun-pointing and
    ground-station-pointing modes."""
    result = _result(**{"sat__comms_pointing__active_mode": (("active_mode",), [0, 0, 1, 1, 1, 0, 0, 0, 0, 0])})
    found = [(e.label, e.start_s, e.end_s) for e in events.extract_events(result)]
    assert found == [("Sun pointing", 0.0, 90.0), ("ground-station pointing", 90.0, 270.0),
                     ("Sun pointing", 270.0, 540.0)]


def test_thruster_firings_name_the_thrusters_that_fired():
    """A thruster firing spans its samples and names the thrusters that
    fired."""
    on_time = np.zeros((10, 2))  # [s] on-time requests
    on_time[3, 1] = 0.2
    on_time[4, 0] = 0.1
    result = _result(**{"sat__thruster_on_time": (("thruster_0", "thruster_1"), on_time)})
    (event,) = events.extract_events(result)
    assert (event.kind, event.start_s, event.end_s, event.detail) == (events.THRUSTER, 150.0, 270.0,
                                                                      "thruster_0, thruster_1")


@pytest.mark.parametrize("step_s", [1.0, 10.0, 30.0, 60.0, 90.0])
def test_a_pass_duration_is_not_short_by_a_sample_at_any_recording_interval(step_s):
    """Audit 2026-12 SIM-05: a pass from 100 s to 400 s was reported 240 s
    long at 60 s sampling (first to last sample in view) and a pass seen in
    one sample lasted 0 s. Edges midway between samples are each within
    half an interval of the truth, so the duration is within one interval."""
    time_s = np.arange(0.0, 1000.0 + step_s / 2, step_s)
    in_view = ((time_s >= 100.0) & (time_s <= 400.0)).astype(float)
    result = ResultSet("test")
    result.add(TimeSeries("gs.access_to_sat.has_access", time_s, ("has_access",), in_view))
    (found,) = events.extract_events(result)
    assert abs(found.start_s - 100.0) <= step_s / 2 and abs(found.end_s - 400.0) <= step_s / 2
    assert abs(found.duration_s - 300.0) <= step_s


def test_a_one_sample_pass_lasts_one_sample_interval():
    """A pass seen in a single sample spans the interval around it, not 0 s."""
    result = _result(**{"gs__access_to_sat__has_access": (("has_access",), [0, 0, 0, 1, 0, 0, 0, 0, 0, 0])})
    (found,) = events.extract_events(result)
    assert (found.start_s, found.end_s, found.duration_s) == (150.0, 210.0, 60.0)


def test_an_event_s_trace_gives_its_edges_between_the_samples_either_side():
    """The span trace gives the four samples and the two midpoints it used,
    and finds the event again from its times (events.trace_of)."""
    result = _result(**{"gs__access_to_sat__has_access": (("has_access",), [0, 0, 1, 1, 1, 0, 0, 0, 0, 0])})
    (found,) = events.extract_events(result)
    span = events.trace_of(result, found)[0]
    values = {q.symbol: q.value for q in span.inputs + span.intermediates}
    assert values == {"t_first": 120.0, "t_last": 240.0, "t_before": 60.0, "t_after": 300.0, "t_start": 90.0,
                      "t_end": 270.0}
    assert span.value == 180.0


def test_events_are_sorted_and_an_empty_or_missing_result_gives_none():
    """Events come out in time order; no result, or an empty one, gives
    none."""
    result = _result(**{"sat__eclipse__illumination_factor": (("f",), [1, 1, 1, 1, 1, 0, 0, 1, 1, 1]),
                        "gs__access_to_sat__has_access": (("has_access",), [0, 1, 0, 0, 0, 0, 0, 0, 0, 0])})
    assert [e.kind for e in events.extract_events(result)] == [events.ACCESS, events.ECLIPSE]
    assert events.extract_events(None) == []
    assert events.extract_events(ResultSet("empty")) == []


def test_missing_kinds_say_why_a_kind_is_absent():
    """A kind appears only when the run recorded the series it comes from."""
    result = _result(**{"gs__access_to_sat__has_access": (("has_access",), np.zeros(10))})
    missing = events.missing_kinds(result)
    assert events.ACCESS not in missing
    assert "sun" in missing[events.ECLIPSE] and events.BURN in missing


def test_csv_export_has_seconds_and_utc_columns(tmp_path):
    """The events CSV gives kind, station, start, end and duration in seconds,
    and UTC times when the epoch is known."""
    result = _result(**{"gs__access_to_sat__has_access": (("has_access",), [0, 1, 1, 0, 0, 0, 0, 0, 0, 0])})
    path = events.write_csv(events.extract_events(result), tmp_path / "events.csv", "2026-01-01T00:00:00")
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    assert rows[0]["kind"] == "pass" and rows[0]["ground_station"] == "gs"
    assert (rows[0]["start_s"], rows[0]["end_s"], rows[0]["duration_s"]) == ("30.000", "150.000", "120.000")
    assert rows[0]["start_utc"].startswith("2026-01-01")
    plain = events.write_csv(events.extract_events(result), tmp_path / "plain.csv")
    assert "start_utc" not in open(plain, encoding="utf-8").readline()


def test_events_carry_their_measured_values_with_units():
    """Each value the detail text gives is also a number in a known unit
    (docs/ux-audit.md U-31), so the Events table can give it a column."""
    elevation = np.radians([0, 5, 20, 45, 30, 2, 0, 0, 0, 0])  # [rad]
    factor = [1, 1, 1, 1, 1, 1, 0.4, 0.4, 1, 1]  # [-] illumination factor
    delta_v = [0, 0, 0, 0.5, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0]  # [m/s] cumulative
    on_time = np.zeros((10, 1))  # [s]
    on_time[8, 0] = 0.1  # [s]
    result = _result(**{"gs__access_to_sat__has_access": (("has_access",), [0, 1, 1, 1, 1, 1, 0, 0, 0, 0]),
                        "gs__access_to_sat__elevation": (("elevation",), elevation),
                        "sat__eclipse__illumination_factor": (("illumination_factor",), factor),
                        "sat__station_keeping__burn_on": (("burn_on",), [0, 0, 1, 1, 0, 0, 0, 0, 0, 0]),
                        "sat__station_keeping__delta_v": (("cumulative_delta_v",), delta_v),
                        "sat__thruster_on_time": (("thruster_0",), on_time)})
    by_kind = {e.kind: e for e in events.extract_events(result)}
    assert math.isclose(by_kind[events.ACCESS].quantity("max_elevation"), 45.0)
    assert math.isclose(by_kind[events.ECLIPSE].quantity("lowest_sunlight"), 40.0)
    assert math.isclose(by_kind[events.BURN].quantity("delta_v"), 1.0)
    assert by_kind[events.THRUSTER].quantities == () and by_kind[events.THRUSTER].note == "thruster_0"
    assert by_kind[events.ACCESS].quantity("delta_v") is None
    assert events.present_quantities(by_kind.values()) == ["max_elevation", "lowest_sunlight", "delta_v"]
    assert all(unit for _heading, unit, _fmt in events.QUANTITIES.values())


def test_csv_export_adds_one_column_per_measured_value(tmp_path):
    """``<quantity>_<unit>`` columns, empty where an event has no such value."""
    factor = [1, 1, 1, 1, 1, 1, 0.4, 0.4, 1, 1]  # [-] illumination factor
    result = _result(**{"gs__access_to_sat__has_access": (("has_access",), [0, 1, 1, 0, 0, 0, 0, 0, 0, 0]),
                        "sat__eclipse__illumination_factor": (("illumination_factor",), factor)})
    path = events.write_csv(events.extract_events(result), tmp_path / "events.csv")
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    assert "max_elevation_deg" not in rows[0]  # no elevation recorded, so no column
    assert rows[0]["lowest_sunlight_percent"] == ""
    assert math.isclose(float(rows[1]["lowest_sunlight_percent"]), 40.0)


@pytest.mark.slow
@pytest.mark.requires_basilisk
def test_a_real_leo_run_writes_eclipses_that_match_the_orbit(tmp_path):
    """Template 06 (550 km Sun-synchronous orbit) for 0.15 day through the
    CLI: ``events.csv`` lists its eclipses, one per orbital period, each no
    longer than the cylindrical-shadow bound with the Sun in the orbit
    plane (plus a few seconds of penumbra at each end)."""
    import json
    from pathlib import Path

    from spacemissionstudio import cli
    from spacemissionstudio.schema import load_scenario

    templates = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"
    scenario = load_scenario(templates / "06_attitude_pointing_basic.json")
    scenario.sim_settings.duration_days = 0.15  # [day] a little over two orbits
    path = tmp_path / "t06.json"
    path.write_text(json.dumps(scenario.to_dict()), encoding="utf-8")
    assert cli.main(["run", str(path), "--out-dir", str(tmp_path / "out")]) == 0
    rows = [r for r in csv.DictReader(open(tmp_path / "out" / "events.csv", encoding="utf-8"))
            if r["kind"] == "eclipse"]
    a_m = scenario.spacecraft[0].orbit.semi_major_axis_km * 1e3  # [m]
    period_s = 2 * math.pi * math.sqrt(a_m ** 3 / 3.986004418e14)  # [s] mu_Earth [m^3/s^2]
    longest_s = period_s / math.pi * math.asin(6378.1363e3 / a_m)  # [s] Sun in the orbit plane
    starts = [float(r["start_s"]) for r in rows]
    assert len(rows) >= 2
    assert starts[1] - starts[0] == pytest.approx(period_s, rel=0.005)
    for row in rows[:2]:  # the third is cut off by the end of the run
        assert 0.85 * longest_s < float(row["duration_s"]) < longest_s + 30.0  # [s]


def _flyby(names=("lead", "wing", "far")):
    """Three spacecraft on straight lines: wing passes lead at 300 m
    closest (t = 240 s), far stays 50 km away; wing was recorded every 30 s."""
    result = ResultSet("proximity")
    offsets = {"lead": lambda t: np.zeros((t.size, 3)),
               "wing": lambda t: np.stack([np.full(t.size, 300.0), 10.0 * (t - 240.0), np.zeros(t.size)], axis=1),
               "far": lambda t: np.tile([0.0, 0.0, 5e4], (t.size, 1))}
    base = np.array([7e6, 0.0, 0.0])
    for name in names:
        t = np.arange(0.0, 571.0, 30.0) if name == "wing" else _T
        r = base + offsets[name](t)
        result.add(TimeSeries(f"{name}.position_N", t, ("x", "y", "z"), r, units="m"))
        result.add(TimeSeries(f"{name}.velocity_N", t, ("x", "y", "z"), np.tile([0.0, 7500.0, 0.0], (t.size, 1)),
                              units="m/s"))
    return result


def test_two_spacecraft_nearer_than_the_proximity_range_make_a_close_approach():
    """A close approach (decision PX-11) is a span where two spacecraft are
    nearer than results.proximity_event_range_m (1 km), once per pair, with
    the least sampled range; a spacecraft recorded at other times is
    interpolated; its trace gives the rule, the samples and both positions."""
    result = _flyby()
    found = [e for e in events.extract_events(result) if e.kind == events.PROXIMITY]
    assert len(found) == 1
    event = found[0]
    assert (event.spacecraft, event.other, event.row) == ("lead", "wing", "wing - lead")
    # |y| = 10 (t - 240) < 954 m while 145 s < t < 335 s: samples 180, 240, 300 on lead's minute grid
    assert (event.start_s, event.end_s) == (150.0, 330.0)
    assert event.quantity("closest_range") == pytest.approx(300.0)
    assert event.detail == "closest 300.0 m"
    traces = events.trace_of(result, event)
    assert "results.proximity_event_range_m" in traces[0].equation and traces[0].value == pytest.approx(180.0)
    assert traces[1].quantity == "Closest range" and traces[1].value == pytest.approx(300.0)
    assert traces[1].equation_id == "events.closest_range"
    assert events.PROXIMITY not in events.missing_kinds(result)
    alone = _flyby(("lead",))
    assert "two spacecraft" in events.missing_kinds(alone)[events.PROXIMITY]
    assert not [e for e in events.extract_events(alone) if e.kind == events.PROXIMITY]
