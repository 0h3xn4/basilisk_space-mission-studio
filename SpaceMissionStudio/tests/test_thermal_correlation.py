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
"""Thermal review R13 (decisions CR-01 to CR-07): measured temperatures
read from CSV, compared with a solved case column by column, and the fit
of chosen parameters that brings the case closer. No Basilisk: the
solves are stand-ins."""

from __future__ import annotations

from types import SimpleNamespace as NS

import numpy as np
import pytest

from spacemissionstudio.thermal import correlation, sweeps
from spacemissionstudio.thermal.correlation import CorrelationError, FitParameter


def _csv(tmp_path, text, name="measured.csv"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_measured_temperatures_read_in_degc_with_kelvin_columns_and_gaps(tmp_path):
    """Comments are skipped, a "[K]" column is converted, a blank cell is a
    missing sample, and the times are kept."""
    path = _csv(tmp_path, "# TVAC run 3, hot plateau\ntime_s,battery,radiator [K]\n0,20.5,250\n60,,251.5\n"
                          "120,21.0,253.15\n")
    found = correlation.read_measurements(path)
    assert found.names == ["battery", "radiator"] and found.source == "measured.csv"
    assert list(found.time_s) == [0.0, 60.0, 120.0]
    assert found.values_c[0, 1] == pytest.approx(-23.15) and found.values_c[2, 1] == pytest.approx(-20.0)
    assert np.isnan(found.values_c[1, 0])


def test_utc_times_count_from_the_case_s_epoch(tmp_path):
    """time_utc samples become seconds from the epoch the case was flown at."""
    path = _csv(tmp_path, "time_utc,battery\n2026-03-20T12:00:00Z,20\n2026-03-20T12:01:30Z,21\n")
    found = correlation.read_measurements(path)
    assert list(found.times_s("2026-03-20T12:00:00Z")) == [0.0, 90.0]
    with pytest.raises(CorrelationError, match="no epoch"):
        found.times_s(None)


@pytest.mark.parametrize(("text", "message"), [
    ("t,battery\n0,20\n", "first column must be time_s or time_utc"),
    ("time_s,battery,battery\n0,20,21\n", "more than once"),
    ("time_s,battery\n60,20\n0,21\n", "increase"),
    ("time_s,battery\n0,20,5\n", "3 cells, the header has 2"),
    ("time_s,battery\n0,warm\n", "'warm' is not a number"),
    ("time_s,battery\n", "at least one row"),
    ("time_utc,battery\nyesterday,20\n", "does not read"),
])
def test_a_wrong_measured_file_is_refused_saying_why(tmp_path, text, message):
    """A wrong first column, a column twice, times that go back, a ragged
    row, a word for a number, no samples or a UTC time that does not read
    are refused with the place."""
    with pytest.raises(CorrelationError, match=message):
        correlation.read_measurements(_csv(tmp_path, text))


def _case(series: dict, end_s=600.0, name="hot"):
    time_s = np.linspace(0.0, end_s, 61)
    return NS(name=name, time_s=time_s, flight={}, temperature_c=lambda node: series[node](time_s))


_THERMAL = NS(nodes=[NS(name="battery"), NS(name="radiator")], sensors=[NS(name="TS-BAT-1", node="battery")])


def test_the_comparison_gives_each_column_s_differences_and_what_it_left_out():
    """A node column and a thermal sensor column are compared at the
    measured times inside the pass; an unknown column and samples after
    the pass are left out and named."""
    case = _case({"battery": lambda t: 20.0 + t / 600.0, "radiator": lambda t: -30.0 + 0.0 * t})
    measured = correlation.Measurements(["battery", "TS-BAT-1", "heater"],
                                        np.array([[19.0, 20.0, 1.0], [21.0, 21.0, 1.0], [5.0, 5.0, 1.0]]),
                                        time_s=np.array([0.0, 600.0, 900.0]))
    found = correlation.compare(case, measured, _THERMAL)
    battery, sensor = found.rows
    assert (battery.name, battery.node, battery.count) == ("battery", "battery", 2)
    assert battery.mean_k == pytest.approx(0.5) and battery.std_k == pytest.approx(0.5)
    assert battery.max_abs_k == pytest.approx(1.0) and battery.rms_k == pytest.approx(np.sqrt(0.5))
    assert (sensor.node, sensor.mean_k, sensor.max_abs_k) == ("battery", pytest.approx(0.0), pytest.approx(0.0))
    assert found.count == 4 and found.rms_k == pytest.approx(0.5)
    assert any("1 of 3 sample times are outside" in note for note in found.left_out)
    assert any(note.startswith("heater: no node or thermal sensor") for note in found.left_out)
    assert found.outside(0.9) == ["battery"]


def _fake(monkeypatch, response):
    """``sweeps`` with each solve answered by ``response(overrides)``: a
    dict node -> constant temperature [degC]."""
    calls = []
    monkeypatch.setattr(sweeps, "_resolved", lambda prepared, case: _THERMAL)
    monkeypatch.setattr(sweeps, "current_value", lambda thermal, path, spacecraft=None: 0.5)

    def solve(prepared, case, overrides):
        calls.append(dict(overrides))
        temps = response(overrides)
        return _case({node: (lambda t, v=value: v + 0.0 * t) for node, value in temps.items()}, name=case.name)

    monkeypatch.setattr(sweeps, "_solve", solve)
    return calls


_MEASURED = correlation.Measurements(["battery", "radiator"], np.array([[16.0, -12.0], [16.0, -12.0]]),
                                     time_s=np.array([60.0, 300.0]))


def test_the_fit_finds_two_parameters_that_match_the_measurements(monkeypatch):
    """Two parameters, each driving one node linearly, are found within
    the bounds, and the RMS drops to almost zero; the model is not
    changed, the fit proposes overrides."""
    def response(o):
        return {"battery": 10.0 + 20.0 * o["heaters[h].power_w"], "radiator": -40.0 + 40.0 * o["faces[r].emissivity"]}

    calls = _fake(monkeypatch, response)
    parameters = [FitParameter("heaters[h].power_w", 0.0, 1.0), FitParameter("faces[r].emissivity", 0.1, 0.9)]
    found = correlation.fit(NS(spacecraft=None), NS(name="hot"), _MEASURED, parameters)
    assert found.converged and found.start == [0.5, 0.5]
    assert found.values == pytest.approx([0.3, 0.7], abs=1e-4)
    assert found.before.rms_k > 1.0 and found.after.rms_k < 1e-3
    assert found.overrides() == {"heaters[h].power_w": found.values[0], "faces[r].emissivity": found.values[1]}
    assert len(found.solves) == len(calls) <= correlation.DEFAULT_MAX_SOLVES


def test_the_fit_stays_within_the_bounds(monkeypatch):
    """A match that needs a value beyond the bound stops at the bound."""
    _fake(monkeypatch, lambda o: {"battery": 10.0 + 20.0 * o["p"], "radiator": -12.0})
    found = correlation.fit(NS(spacecraft=None), NS(name="hot"), _MEASURED, [FitParameter("p", 0.0, 0.2)])
    assert found.values == pytest.approx([0.2]) and found.after.rms_k == pytest.approx(np.sqrt(2.0 ** 2 / 2), abs=1e-6)


def test_a_fit_out_of_solves_gives_its_best_and_says_it_did_not_converge(monkeypatch):
    """With too few solves the fit stops, not converged, at its best so far."""
    _fake(monkeypatch, lambda o: {"battery": 10.0 + 20.0 * o["p"] ** 3, "radiator": -12.0})
    found = correlation.fit(NS(spacecraft=None), NS(name="hot"), _MEASURED, [FitParameter("p", 0.0, 1.0)],
                            max_solves=3)
    assert not found.converged and len(found.solves) == 3
    assert found.after.rms_k <= found.before.rms_k


@pytest.mark.parametrize(("parameters", "message"), [
    ([], "at least one parameter"),
    ([FitParameter("p", 0.0, 1.0), FitParameter("p", 0.0, 2.0)], "given twice"),
    ([FitParameter("p", 1.0, 1.0)], "below the highest"),
])
def test_wrong_fit_parameters_are_refused(monkeypatch, parameters, message):
    """No parameter, one twice or empty bounds are refused before solving."""
    calls = _fake(monkeypatch, lambda o: {"battery": 0.0, "radiator": 0.0})
    with pytest.raises(CorrelationError, match=message):
        correlation.fit(NS(spacecraft=None), NS(name="hot"), _MEASURED, parameters)
    assert calls == []
