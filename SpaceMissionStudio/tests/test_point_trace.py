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
"""A trace for any plot point (engine.point_trace; slices TR-R1a-08 to
TR-R1a-10, decisions TR-18 to TR-20): an element computed again from the
recorded state equals the series' value, any other sample names what made
it, and a time between two samples gives the readout's interpolation."""

from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.engine import equations, point_trace
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.engine.trace import Ref, Trace

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"
_ELEMENTS = ("semi_major_axis", "eccentricity", "inclination", "raan", "arg_periapsis", "true_anomaly")


def _hand_made() -> ResultSet:
    result = ResultSet("hand")
    time_s = np.array([0.0, 10.0, 20.0])  # [s]
    result.add(TimeSeries("sat.battery_charge", time_s, ("charge",), np.array([5.0, 4.0, 2.0]), units="W*hr"))
    result.add(TimeSeries("sat.station_keeping.altitude", time_s, ("raw", "smoothed"),
                          np.array([[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]]), units="m"))
    return result


def test_a_sample_names_its_value_time_index_and_what_made_it():
    """A sample of a series that is not computed again is its recorded value,
    with a ref to the series at that column and index, and the lineage's
    module and message in its notes."""
    trace = point_trace.at(_hand_made(), "sat.battery_charge", 0, index=1)
    assert (trace.value, trace.unit, trace.kind, trace.equation_id) == (4.0, "[W*hr]", "sample",
                                                                         "point.recorded_sample")
    assert trace.inputs[0].link == Ref("series", "sat.battery_charge", 0, 1)
    assert "simpleBattery.SimpleBattery" in trace.notes[0] and "batPowerOutMsg.storageLevel" in trace.notes[0]
    logged = point_trace.at(_hand_made(), "sat.station_keeping.altitude", 1, index=2)
    assert logged.value == 6.0 and "smoothed" in logged.quantity and logged.notes[0].startswith("sms_module")


def test_a_time_between_two_samples_is_the_readouts_interpolation():
    """Between two samples the value is the linear interpolation, and the
    trace names both samples; at a sample's own time it is that sample."""
    result = _hand_made()
    trace = point_trace.at(result, "sat.battery_charge", time_s=15.0)
    assert trace.value == pytest.approx(np.interp(15.0, [0.0, 10.0, 20.0], [5.0, 4.0, 2.0]), rel=1e-15)
    assert trace.equation_id == "point.interpolated" and trace.input("t_0") == 10.0 and trace.input("t_1") == 20.0
    assert trace.input("y_0") == 4.0 and trace.input("y_1") == 2.0
    assert trace.input("t_0") <= trace.input("t") <= trace.input("t_1")
    assert point_trace.at(result, "sat.battery_charge", time_s=20.0).equation_id == "point.recorded_sample"
    assert Trace.from_dict(trace.to_dict()).to_dict() == trace.to_dict()


@pytest.mark.parametrize("call", [
    lambda r: point_trace.at(r, "sat.nothing", index=0),
    lambda r: point_trace.at(r, "sat.battery_charge", 3, index=0),
    lambda r: point_trace.at(r, "sat.battery_charge", index=3),
    lambda r: point_trace.at(r, "sat.battery_charge", time_s=21.0),
    lambda r: point_trace.at(r, "sat.battery_charge"),
])
def test_a_point_that_does_not_exist_is_refused(call):
    """An unknown series, column or sample, a time outside the run, or no
    point at all raise ``PointTraceError``."""
    with pytest.raises(point_trace.PointTraceError):
        call(_hand_made())


def test_the_point_entries_are_in_the_catalogue():
    """Each equation a point trace names is in the catalogue."""
    for entry in ("point.osculating_elements", "point.mean_elements", "point.recorded_sample",
                  "point.interpolated"):
        assert entry in equations.EQUATIONS


@pytest.fixture(scope="module")
def formation_run():
    """Template 05 (two spacecraft, J2, station keeping), 0.02 days."""
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(next(_TEMPLATES.glob("05_*.json")))
    scenario.sim_settings.duration_days = 0.02  # [day]
    service = SimulationService(scenario)
    service.build()
    return scenario, service.run()


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("kind", ["orbit_elements", "orbit_elements_mean"])
def test_each_element_computed_again_equals_the_series(formation_run, kind):
    """At 11 samples of each spacecraft of template 05, the point trace of
    each osculating and mean element equals the series' value within 1e-12,
    relative, and names the recorded state at that sample as its inputs."""
    scenario, result = formation_run
    for spacecraft in (sc.name for sc in scenario.spacecraft):
        count = len(result.series[f"{spacecraft}.position_N"].time_s)
        for index in np.linspace(0, count - 1, 11).astype(int):
            for element in _ELEMENTS:
                name = f"{spacecraft}.{kind}.{element}"
                trace = point_trace.at(result, name, 0, index=int(index), scenario=scenario)
                expected = float(result.series[name].data.reshape(-1)[index])
                assert trace.value == pytest.approx(expected, rel=1e-12, abs=1e-12), (name, index)
                assert trace.kind == "sample" and trace.equation_id.startswith("point.")
                assert trace.inputs[0].link == Ref("series", f"{spacecraft}.position_N", 0, int(index))
                assert trace.code.module == "spacemissionstudio.engine.point_trace"


@pytest.mark.requires_basilisk
def test_every_series_of_a_real_run_gives_a_trace_at_three_times(formation_run):
    """Every series of the run gives a trace at its first sample, between
    two samples, and at its last sample, each with a finite value."""
    scenario, result = formation_run
    for name, series in result.series.items():
        time = np.asarray(series.time_s, dtype=float)
        if time.size < 2:
            continue
        for kwargs in ({"index": 0}, {"time_s": float((time[0] + time[1]) / 2.0)}, {"index": time.size - 1}):
            trace = point_trace.at(result, name, 0, scenario=scenario, **kwargs)
            assert np.isfinite(float(trace.value)), (name, kwargs)


def test_a_logged_sample_of_a_debug_run_shows_its_controller_s_decision():
    """TR-R5-18: the trace of a sample of a series a controller logs names
    the controller's last decision at or before it, and the values it
    compared; a run without decisions has none."""
    import numpy as np

    from spacemissionstudio.engine import point_trace
    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    result = ResultSet(scenario_name="s")
    result.add(TimeSeries("sat.station_keeping.burn_on", np.array([0.0, 60.0, 120.0]), ("burn_on",),
                          np.array([0.0, 1.0, 1.0]), units="-"))
    plain = point_trace.at(result, "sat.station_keeping.burn_on", index=2)
    assert not plain.intermediates and not any("Decision" in note for note in plain.notes)
    result.decisions = [
        {"t_s": 60.0, "spacecraft": "sat", "family": "station_keeping", "controller": "satStationKeeping",
         "rule": "the smoothed altitude fell below the target altitude less the deadband", "outcome": "reboost starts",
         "values": [{"name": "smoothed altitude", "value": 547000.0, "unit": "m"},
                    {"name": "target altitude", "value": 550000.0, "unit": "m"}]},
        {"t_s": 60.0, "spacecraft": "other", "family": "station_keeping", "controller": "otherStationKeeping",
         "rule": "x", "outcome": "reboost starts", "values": []}]
    trace = point_trace.at(result, "sat.station_keeping.burn_on", index=2)
    assert any(note.startswith("Decision of satStationKeeping at t = 60 s: reboost starts, because the smoothed")
               for note in trace.notes)
    assert [(q.name, q.value, q.unit) for q in trace.intermediates] == [
        ("smoothed altitude (decision: reboost starts)", 547000.0, "[m]"),
        ("target altitude (decision: reboost starts)", 550000.0, "[m]")]
    assert point_trace.at(result, "sat.station_keeping.burn_on", index=0).intermediates == ()  # before it
