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

"""engine.monte_carlo_results: the pickle-free batch summary and the
spread measured from it (Basilisk-free, on synthetic circular orbits)."""

import json
import math

import numpy as np
import pytest

from spacemissionstudio.engine import monte_carlo_results as mcr

_R_M = 6778.0e3  # [m] orbit radius
_N_RAD_S = math.sqrt(3.986004415e14 / _R_M ** 3)  # [rad/s] mean motion


def _circular_batch(phase_rad, radius_offsets_m=None, inclinations_rad=None, samples=50, names=("sat-1",)):
    """Equatorial (or slightly inclined) circular orbits, one per run, each
    ``phase_rad[k]`` ahead of the others and ``radius_offsets_m[k]`` higher."""
    runs = len(phase_rad)
    radius_offsets_m = np.zeros(runs) if radius_offsets_m is None else np.asarray(radius_offsets_m)
    inclinations_rad = np.zeros(runs) if inclinations_rad is None else np.asarray(inclinations_rad)
    t = np.linspace(0.0, 6000.0, samples)  # [s]
    positions, velocities = [], []
    for k in range(runs):
        r = _R_M + radius_offsets_m[k]
        u = _N_RAD_S * t + phase_rad[k]
        ci, si = math.cos(inclinations_rad[k]), math.sin(inclinations_rad[k])
        pos = np.stack([r * np.cos(u), r * np.sin(u) * ci, r * np.sin(u) * si], axis=1)
        vel = np.stack([-r * _N_RAD_S * np.sin(u), r * _N_RAD_S * np.cos(u) * ci, r * _N_RAD_S * np.cos(u) * si], 1)
        positions.append(pos)
        velocities.append(vel)
    positions, velocities = np.stack(positions), np.stack(velocities)
    return mcr.MonteCarloBatch("synthetic", "earth", t, list(range(runs)), [],
                               {name: positions for name in names}, {name: velocities for name in names},
                               [{f"{names[0]} drag coefficient [-]": 2.2 + 0.1 * k} for k in range(runs)],
                               "2030-01-01T00:00:00")


def test_a_large_along_track_spread_does_not_show_up_as_radial():
    """Runs on the same circle 450 km apart along track: a straight-line
    frame gave them a false radial spread of ~15 km (the orbit curving away
    from the chord); the curvilinear offsets give none."""
    spread_rad = 450e3 / _R_M  # [rad]
    batch = _circular_batch(np.linspace(-spread_rad, spread_rad, 11))
    rel = mcr.offsets(batch.positions["sat-1"], batch.velocities["sat-1"])
    assert np.abs(rel[..., 0]).max() < 1.0  # [m] radial
    assert rel[:, 0, 1] == pytest.approx(np.linspace(-450e3, 450e3, 11), rel=1e-6)  # [m] arc along track
    assert np.abs(rel[..., 2]).max() < 1.0  # [m] cross-track


def test_radial_and_cross_track_offsets_are_measured_from_the_mean():
    """A run 2 km higher, and one tilted out of the plane, show up where they should."""
    batch = _circular_batch([0.0, 0.0, 0.0], radius_offsets_m=[0.0, 2000.0, 0.0],
                            inclinations_rad=[0.0, 0.0, 1e-3])
    rel = mcr.offsets(batch.positions["sat-1"], batch.velocities["sat-1"])
    radial = rel[:, 0, 0]
    assert radial[1] - radial[0] == pytest.approx(2000.0, abs=1.0)  # [m]
    quarter = int(np.argmin(np.abs(batch.time_s - math.pi / 2 / _N_RAD_S)))  # the third run's most northern point
    cross = rel[:, quarter, 2]
    assert cross[2] - cross[0] == pytest.approx(_R_M * 1e-3, rel=0.01)  # [m]


def test_save_and_load_round_trip_without_pickles(tmp_path):
    """The summary is a plain .npz and .json; reading it never unpickles
    (S-04): every array loads with allow_pickle=False."""
    batch = _circular_batch([0.0, 1e-4, -1e-4], names=("chief", "follower"))
    mcr.save(batch, tmp_path)
    with np.load(tmp_path / mcr.SUMMARY_NPZ, allow_pickle=False) as data:
        assert all(data[key].dtype != object for key in data.files)
    loaded = mcr.load(tmp_path)
    assert loaded.spacecraft == ["chief", "follower"]
    assert loaded.runs == [0, 1, 2] and loaded.failed == [] and loaded.epoch_utc == "2030-01-01T00:00:00"
    np.testing.assert_array_equal(loaded.positions["follower"], batch.positions["follower"])
    assert loaded.drawn == batch.drawn


def test_a_folder_without_a_summary_or_of_another_format_is_refused(tmp_path):
    """A plain message, never a traceback, so the GUI can show it."""
    with pytest.raises(mcr.MonteCarloResultsError, match="has no Monte Carlo results"):
        mcr.load(tmp_path)
    mcr.save(_circular_batch([0.0, 1e-4]), tmp_path)
    meta = json.loads((tmp_path / mcr.SUMMARY_JSON).read_text())
    meta["format"] = 99
    (tmp_path / mcr.SUMMARY_JSON).write_text(json.dumps(meta))
    with pytest.raises(mcr.MonteCarloResultsError, match="format-1"):
        mcr.load(tmp_path)
    meta["format"] = 1
    meta["runs"] = [0, 1, 2]  # one more run than the arrays hold
    (tmp_path / mcr.SUMMARY_JSON).write_text(json.dumps(meta))
    with pytest.raises(mcr.MonteCarloResultsError, match="do not match"):
        mcr.load(tmp_path)


def test_result_set_has_per_run_series_and_the_spread(monkeypatch):
    """Per-run series hold at most MAX_PLOTTED_RUNS columns; the spread is
    computed over every run."""
    monkeypatch.setattr(mcr, "MAX_PLOTTED_RUNS", 4)
    batch = _circular_batch(np.linspace(-1e-3, 1e-3, 9))
    result = mcr.to_result_set(batch)
    assert sorted(result.series) == [f"sat-1.monte_carlo.{field}" for field in
                                     ("along_track_offset", "along_track_offset_envelope", "altitude",
                                      "altitude_envelope", "cross_track_offset", "cross_track_offset_envelope",
                                      "radial_offset", "radial_offset_envelope", "spread")]
    assert list(result.series["sat-1.monte_carlo.altitude"].columns) == ["run_0", "run_1", "run_2", "run_3"]
    altitude = result.series["sat-1.monte_carlo.altitude"].data
    assert altitude == pytest.approx(_R_M - 6378.1366e3)  # [m] above Earth's equatorial radius
    spread = result.series["sat-1.monte_carlo.spread"]
    assert list(spread.columns) == ["radial", "along_track", "cross_track"]
    expected = np.std(np.linspace(-1e-3, 1e-3, 9)) * _R_M  # [m] all nine runs
    assert spread.data[:, 1] == pytest.approx(expected, rel=1e-6)


def test_run_table_lists_drawn_values_and_where_each_run_ended():
    """The run table gives each run's drawn values and final RTN offsets; the
    spread is their standard deviation and the lowest altitude is reported."""
    batch = _circular_batch([0.0, 1e-4, -1e-4])
    labels, rows = mcr.run_table(batch)
    assert labels == ["Run", "sat-1 drag coefficient [-]", "sat-1 final radial offset [km]",
                      "sat-1 final along-track offset [km]", "sat-1 final cross-track offset [km]"]
    assert [row[0] for row in rows] == [0.0, 1.0, 2.0]
    assert rows[1][1] == pytest.approx(2.3)
    assert rows[1][3] == pytest.approx(1e-4 * _R_M / 1e3, rel=1e-6)  # [km] leads the mean
    summary = mcr.final_spread(batch, "sat-1")
    assert summary.along_track_m == pytest.approx(np.std([0.0, 1e-4, -1e-4]) * _R_M, rel=1e-6)
    assert summary.altitude_min_m == pytest.approx(_R_M - 6378.1366e3)


def test_the_summary_keeps_at_most_max_samples():
    """The summary keeps at most MAX_SAMPLES samples, striding as needed."""
    assert mcr.stride_for(mcr.MAX_SAMPLES) == 1
    assert mcr.stride_for(mcr.MAX_SAMPLES + 1) == 2
    assert -(-86401 // mcr.stride_for(86401)) <= mcr.MAX_SAMPLES  # a day at 1 s


def test_identical_runs_report_zero_spread_not_rounding_noise():
    """Template 09's runs differ only in mass, which two-body motion ignores:
    the spread is ~1e-28 km and must read 0 km."""
    batch = _circular_batch([0.0, 0.0, 0.0])
    assert mcr.format_km(4.14e-25) == "0 km" and mcr.format_km(447960.0) == "448 km"
    assert "along-track 0 km, radial 0 km, cross-track 0 km" in mcr.summary_lines(batch)[1]


def test_a_folder_holding_only_system_clutter_counts_as_empty(tmp_path):
    """Audit M17: a folder a file manager has touched (.DS_Store, Thumbs.db, desktop.ini,
    hidden folders) is still empty for a new batch; a real file is not."""
    from spacemissionstudio.engine.monte_carlo_results import folder_state

    for name in (".DS_Store", "Thumbs.db", "desktop.ini"):
        (tmp_path / name).write_text("")
    (tmp_path / ".cache").mkdir(exist_ok=True)
    assert folder_state(tmp_path) == "empty"
    (tmp_path / "notes.txt").write_text("mine")
    assert folder_state(tmp_path) == "other"


def test_outcomes_round_trip_and_an_older_summary_opens_without_them(tmp_path):
    """Monte Carlo plan A1 and MC-3: the outcomes are optional keys of
    format 1. A summary with them loads them back; one without them (as
    written before) opens, with no outcome, and its run table, asked for
    outcomes, has no outcome or status column; its default table is as
    before either way."""
    batch = _circular_batch([0.0, 1e-4, -1e-4])
    default = mcr.run_table(batch)
    batch.outcomes = [{"run_length": 1.0, "sat-1.delta_v": 0.1 * k} for k in range(3)]
    batch.outcome_units = {"run_length": "h", "sat-1.delta_v": "m/s"}
    mcr.save(batch, tmp_path / "with")
    loaded = mcr.load(tmp_path / "with")
    assert loaded.outcomes == batch.outcomes and loaded.outcome_units == batch.outcome_units
    assert mcr.run_table(loaded) == default
    labels, rows = mcr.run_table(loaded, outcomes=True)
    assert labels == default[0] + ["Run length [h]", "sat-1 delta-V [m/s]"]
    assert [row[-1] for row in rows] == [0.0, pytest.approx(0.1), pytest.approx(0.2)]

    mcr.save(_circular_batch([0.0, 1e-4, -1e-4]), tmp_path / "without")
    meta = json.loads((tmp_path / "without" / mcr.SUMMARY_JSON).read_text(encoding="utf-8"))
    assert not {"outcomes", "outcome_units", "failed_drawn", "requirements", "probability_bound"} & set(meta)
    older = mcr.load(tmp_path / "without")
    assert older.outcomes == [] and older.failed_drawn == {} and older.requirements == []
    assert mcr.run_table(older, outcomes=True) == default
    meta["outcomes"] = [{"run_length": 1.0}]  # one row for three runs
    (tmp_path / "without" / mcr.SUMMARY_JSON).write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(mcr.MonteCarloResultsError, match="1 outcome rows for 3 runs"):
        mcr.load(tmp_path / "without")


def test_a_folder_with_the_outcome_files_of_the_data_writer_is_a_batch(tmp_path):
    """Basilisk's data writer also writes one file per key of the runs'
    custom data (the outcomes): an earlier batch's folder with them is still
    "batch", so --overwrite can replace it."""
    for name in ("MonteCarlo.data", "run0.data", "run0.json", "spacemissionstudio_outcomes.data",
                 "spacemissionstudio_outcome_units.data", "spacemissionstudio_data_files.data"):
        (tmp_path / name).write_bytes(b"")
    assert mcr.folder_state(tmp_path) == "batch"
    assert {path.name for path in mcr.batch_files(tmp_path)} >= {"spacemissionstudio_outcomes.data",
                                                                 "spacemissionstudio_data_files.data"}


def test_the_data_files_of_each_run_round_trip_and_an_older_summary_has_none(tmp_path):
    """Decision MC-19: each successful run's data files (path and SHA-256 by
    kind) are an optional key of format 1. They load back, and
    case_data_files gives one case's, reading only the JSON file. A summary
    without them (written before) opens with none, and its cases have no
    record (None: not checked). A table that does not fit the runs is
    refused."""
    batch = _circular_batch([0.0, 1e-4, -1e-4])
    batch.runs = [0, 2, 3]
    batch.data_files = [{"space_weather": {"path": "/data/SW-All.txt", "sha256": f"{k}" * 64},
                         "spice:de430.bsp": {"path": "/data/de430.bsp", "sha256": "f" * 64}} for k in range(3)]
    mcr.save(batch, tmp_path / "with")
    assert mcr.load(tmp_path / "with").data_files == batch.data_files
    assert mcr.case_data_files(tmp_path / "with", 2) == batch.data_files[1]
    assert mcr.case_data_files(tmp_path / "with", 1) is None  # not a successful run of the batch
    (tmp_path / "with" / mcr.SUMMARY_NPZ).unlink()
    assert mcr.case_data_files(tmp_path / "with", 3) == batch.data_files[2]  # the JSON file is enough

    mcr.save(_circular_batch([0.0, 1e-4, -1e-4]), tmp_path / "without")
    meta = json.loads((tmp_path / "without" / mcr.SUMMARY_JSON).read_text(encoding="utf-8"))
    assert "data_files" not in meta
    assert mcr.load(tmp_path / "without").data_files == []
    assert mcr.case_data_files(tmp_path / "without", 0) is None
    assert mcr.case_data_files(tmp_path / "no such folder", 0) is None
    meta["data_files"] = [{"space_weather": {"path": "x", "sha256": "0" * 64}}]  # one row for three runs
    (tmp_path / "without" / mcr.SUMMARY_JSON).write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(mcr.MonteCarloResultsError, match="data_files is not a table of data files"):
        mcr.load(tmp_path / "without")
    assert mcr.case_data_files(tmp_path / "without", 0) is None


def test_the_batch_seed_round_trips_and_a_summary_without_one_has_none(tmp_path):
    """The batch seed (Monte Carlo plan B1) is an optional key of the
    summary (format 1 still): written only when the batch had one, read
    back, and None for a summary without it; a seed that is not a whole
    number is refused."""
    batch = _circular_batch(np.array([0.0, 1e-4]))
    mcr.save(batch, tmp_path / "none")
    assert "seed" not in json.loads((tmp_path / "none" / mcr.SUMMARY_JSON).read_text())
    assert mcr.load(tmp_path / "none").seed is None
    batch.seed = 42
    mcr.save(batch, tmp_path / "seeded")
    meta = json.loads((tmp_path / "seeded" / mcr.SUMMARY_JSON).read_text())
    assert meta["seed"] == 42 and meta["format"] == 1
    assert mcr.load(tmp_path / "seeded").seed == 42
    meta["seed"] = "42"
    (tmp_path / "seeded" / mcr.SUMMARY_JSON).write_text(json.dumps(meta))
    with pytest.raises(mcr.MonteCarloResultsError, match="seed is not a whole number"):
        mcr.load(tmp_path / "seeded")


def test_a_thermal_run_table_lists_its_failed_runs_with_their_status():
    """Monte Carlo plan B8: a thermal batch's failed runs (a draw the model
    refused) are found in its run table, with their draws and a Status
    column, when the table is asked for them; by default the table is as
    before."""
    t = np.linspace(0.0, 10.0, 3)
    temps = np.array([[10.0, 12.0, 11.0], [20.0, 22.0, 21.0]])
    batch = mcr.MonteCarloBatch("Thermal", "earth", t, [0, 2], [1], {}, {}, [{"a [-]": 0.1}, {"a [-]": 0.3}],
                                kind="thermal", temperatures_c={"battery": temps}, failed_drawn={1: {"a [-]": 0.2}})
    labels, rows = mcr.run_table(batch, "battery")
    assert labels[-1] == "battery mean [degC]" and [row[0] for row in rows] == [0.0, 2.0]
    labels, rows = mcr.run_table(batch, "battery", outcomes=True)
    assert labels[-1] == mcr.STATUS_LABEL and [row[0] for row in rows] == [0.0, 1.0, 2.0]
    assert rows[1][1] == 0.2 and math.isnan(rows[1][2]) and rows[1][-1] == mcr.FAILED
    assert rows[0][-1] == rows[2][-1] == mcr.SUCCEEDED


# -- Custom outcomes (Monte Carlo plan C2, decision MC-48) --------------------------------------------


def _series(name="sat-1.rw_speeds", columns=("rw-1", "rw-2"), data=None, units="rad/s"):
    from spacemissionstudio.engine.results import TimeSeries

    data = np.array([[1.0, -2.0], [3.0, 4.0], [-5.0, 0.5], [2.0, np.nan]]) if data is None else np.asarray(data)
    return TimeSeries(name, np.arange(len(data), dtype=float), columns, data, units=units)


@pytest.mark.parametrize("reduction, column, expected", [
    ("minimum", "rw-1", -5.0),
    ("maximum", "rw-2", 4.0),
    ("mean", "rw-1", 0.25),
    ("final", "rw-2", 0.5),  # the last finite sample: the NaN of the last row is skipped
    ("maximum_magnitude", None, 5.0),  # |(3, 4)| = 5 and |(-5, 0.5)| = 5.02...: the row with a NaN is left out
])
def test_a_series_reduces_to_the_known_number(reduction, column, expected):
    """Each reduction of a small series gives its value by hand."""
    if reduction == "maximum_magnitude":
        expected = math.hypot(-5.0, 0.5)
    assert mcr.reduce_series(_series(), reduction, column) == pytest.approx(expected, rel=1e-12)


def test_a_series_that_cannot_reduce_says_why():
    """A series of several columns without a column, an unknown column, or a
    series without a finite sample: a clear error or no value."""
    with pytest.raises(mcr.MonteCarloResultsError, match="has the columns"):
        mcr.reduce_series(_series(), "maximum")
    with pytest.raises(mcr.MonteCarloResultsError, match="has no column 'rw-3'"):
        mcr.reduce_series(_series(), "maximum", "rw-3")
    assert mcr.reduce_series(_series(columns=("a",), data=[[1.0], [7.0]]), "maximum") == 7.0  # one column: none named
    assert mcr.reduce_series(_series(columns=("a",), data=[[np.nan]]), "mean") is None


def test_a_runs_custom_outcomes_are_its_series_reduced_and_reach_the_table_and_requirements():
    """custom_outcomes reduces each configured series of a run, keyed
    "<spacecraft>.<name>" with the series' unit; a series the run did not
    record has no value and a problem. The Runs table lists the custom
    outcome after the built-in ones, and a requirement on it is judged with
    its unit."""
    from spacemissionstudio.engine import monte_carlo_requirements as requirements
    from spacemissionstudio.engine.results import ResultSet
    from spacemissionstudio.schema.scenario import MonteCarloOutcomeConfig

    result = ResultSet("test")
    result.add(_series())
    outcomes = [MonteCarloOutcomeConfig("peak_wheel_speed", "sat-1", "rw_speeds", "maximum_magnitude"),
                MonteCarloOutcomeConfig("last_rate", "sat-1", "body_rate_omega_BN_B", "final", "x")]
    values, units, problems = mcr.custom_outcomes(result, outcomes)
    assert values == {"sat-1.peak_wheel_speed": pytest.approx(math.hypot(-5.0, 0.5))}
    assert units == {"sat-1.peak_wheel_speed": "rad/s"}
    assert problems == ["monte_carlo.outcomes 'last_rate': the run recorded no series sat-1.body_rate_omega_BN_B"]

    batch = _circular_batch([0.0, 0.1])
    batch.outcomes = [{"sat-1.delta_v": 1.0, "sat-1.peak_wheel_speed": 3.0},
                      {"sat-1.delta_v": 2.0, "sat-1.peak_wheel_speed": 6.0}]
    batch.outcome_units = {"sat-1.delta_v": "m/s", "sat-1.peak_wheel_speed": "rad/s"}
    labels, rows = mcr.run_table(batch, outcomes=True)
    assert labels.index("sat-1 peak wheel speed [rad/s]") > labels.index("sat-1 delta-V [m/s]")
    batch.requirements = [{"name": "R-1", "spacecraft": "sat-1", "outcome": "peak_wheel_speed", "at_most": 5.0,
                           "confidence": 0.9}]
    [judged] = requirements.evaluate(batch)
    assert (judged.unit, judged.evaluated, judged.not_met, judged.not_met_runs) == ("rad/s", 2, 1, (batch.runs[1],))


# -- envelopes over time (plan C4, decision MC-50) --------------------------------------------------------


def test_the_envelope_is_the_runs_percentiles_at_each_sample(tmp_path):
    """A thermal batch's node and an operations batch's profile get an
    ``.envelope`` series: at each sample, the runs' percentiles that the
    batch shows (in ascending order), by its percentile method, the same
    as numpy.percentile over the runs. It survives the summary's round
    trip; the orbit batch's series are as before."""
    rng = np.random.default_rng(3)
    t = np.linspace(0.0, 600.0, 7)  # [s]
    temps = 20.0 + rng.normal(0.0, 2.0, (11, 7))  # [degC]
    thermal = mcr.MonteCarloBatch("Thermal", "earth", t, list(range(11)), [], {}, {}, [{} for _ in range(11)],
                                  kind="thermal", temperatures_c={"battery": temps},
                                  percentiles=[95.0, 5.0, 50.0], percentile_method="linear")
    mcr.save(thermal, tmp_path / "thermal")
    series = mcr.to_result_set(mcr.load(tmp_path / "thermal")).series["thermal_monte_carlo.battery.envelope"]
    assert list(series.columns) == ["P5", "P50", "P95"] and series.units == "degC"
    expected = np.percentile(temps, [5.0, 50.0, 95.0], axis=0, method="linear").T
    np.testing.assert_allclose(series.data, expected)
    assert np.all(series.data[:, 0] <= series.data[:, 1]) and np.all(series.data[:, 1] <= series.data[:, 2])
    assert np.all(series.data[:, 0] >= temps.min(axis=0)) and np.all(series.data[:, 2] <= temps.max(axis=0))

    soc = np.linspace(0.6, 0.9, 5)[:, None] - np.linspace(0.0, 0.2, 7)[None, :]  # [-] five runs
    operations = mcr.MonteCarloBatch("Ops", "earth", t, list(range(5)), [], {}, {}, [{} for _ in range(5)],
                                     kind="operations", profiles={"eo-sat state of charge": soc},
                                     profile_units={"eo-sat state of charge": "-"})
    series = mcr.to_result_set(operations).series["operations_monte_carlo.eo-sat state of charge.envelope"]
    assert list(series.columns) == ["P1", "P5", "P50", "P95", "P99"] and series.units == "-"
    np.testing.assert_allclose(series.data[:, 2], np.median(soc, axis=0))
    labels, data = mcr.percentile_envelope(soc, [], "linear")
    assert labels == [] and data.shape == (7, 0)


def test_an_orbit_batch_has_envelopes_of_its_altitude_and_offsets(monkeypatch):
    """Backlog item MC-L1 (decision MC-54): an orbit batch's altitude and
    its three offsets get an ``_envelope`` series, the runs' percentiles at
    each sample over EVERY run (not only the plotted ones), by the batch's
    percentiles and method; no percentile shown, no envelope."""
    monkeypatch.setattr(mcr, "MAX_PLOTTED_RUNS", 3)
    batch = _circular_batch(np.linspace(-1e-3, 1e-3, 9))
    batch.percentiles, batch.percentile_method = [90.0, 10.0], "nearest"
    result = mcr.to_result_set(batch)
    radius_m = 6378.1366e3
    altitude = np.linalg.norm(batch.positions["sat-1"], axis=2) - radius_m
    series = result.series["sat-1.monte_carlo.altitude_envelope"]
    assert list(series.columns) == ["P10", "P90"] and series.units == "m"
    np.testing.assert_allclose(series.data, np.percentile(altitude, [10.0, 90.0], axis=0, method="nearest").T)
    along = mcr.offsets(batch.positions["sat-1"], batch.velocities["sat-1"])[:, :, 1]
    np.testing.assert_allclose(result.series["sat-1.monte_carlo.along_track_offset_envelope"].data,
                               np.percentile(along, [10.0, 90.0], axis=0, method="nearest").T)
    assert result.series["sat-1.monte_carlo.along_track_offset_envelope"].data[-1, 1] > 0.0  # all 9 runs
    batch.percentiles = []
    assert not [name for name in mcr.to_result_set(batch).series if name.endswith("_envelope")]


def test_every_series_of_a_batch_has_a_title():
    """E2E-20: the percentile series showed their code names in Results › Monte Carlo."""
    from spacemissionstudio.engine.results import TimeSeries
    from spacemissionstudio.plot_categories import categorize

    series = TimeSeries("x", np.zeros(1), ("p5", "p95"), np.zeros((1, 2)), units="m")
    titles = {}
    for field in ("altitude", "spread", "altitude_envelope", *(f"{axis}_offset{kind}" for axis in (
            "radial", "along_track", "cross_track") for kind in ("", "_envelope"))):
        display = categorize(f"sat-1.monte_carlo.{field}", series)
        titles[field] = display.title
        assert display.unit == "km" and display.factor == 0.001
    assert titles["along_track_offset_envelope"] == "Monte Carlo: Along-track Offset, Percentiles of the Runs"
    assert len(set(titles.values())) == len(titles)
