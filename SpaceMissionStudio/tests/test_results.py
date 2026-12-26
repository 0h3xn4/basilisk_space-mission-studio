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
"""Tests for spacemissionstudio.engine.results -- no Basilisk import, runs anywhere."""

import csv

import json

import numpy as np
import pytest

from spacemissionstudio.engine.results import (
    CommandSummary,
    ReportEntry,
    ResultSet,
    ResultsError,
    RunProvenance,
    TimeSeries,
    conservation_drift_warnings,
    output_path,
)

_EARTH_MU = 3.986004418e14  # [m^3/s^2]


def _circular_orbit_rv(radius_m=7.0e6, n=200, num_orbits=1.0):
    """An exact (to floating-point precision) circular two-body orbit --
    specific energy and angular momentum are both truly constant, so this
    is the clean "no warning" baseline for conservation_drift_warnings.
    """
    omega = np.sqrt(_EARTH_MU / radius_m ** 3)
    t = np.linspace(0.0, num_orbits * 2.0 * np.pi / omega, n)
    r = radius_m * np.column_stack([np.cos(omega * t), np.sin(omega * t), np.zeros_like(t)])
    v = radius_m * omega * np.column_stack([-np.sin(omega * t), np.cos(omega * t), np.zeros_like(t)])
    return r, v


def _sample_series(name="s", n=10):
    t = np.linspace(0.0, 90.0, n)
    data = np.column_stack([np.sin(t), np.cos(t), t * 0.01])
    return TimeSeries(name=name, time_s=t, columns=("x", "y", "z"), data=data, units="m")


def test_time_series_shape_mismatch_rejected():
    """A series with one data row fewer than its times is refused."""
    t = np.linspace(0, 10, 5)
    data = np.zeros((4, 3))  # one row short
    with pytest.raises(ResultsError, match="must match"):
        TimeSeries(name="bad", time_s=t, columns=("x", "y", "z"), data=data)


def test_time_series_column_count_mismatch_rejected():
    """A series with two column names for three data columns is refused."""
    t = np.linspace(0, 10, 5)
    data = np.zeros((5, 3))
    with pytest.raises(ResultsError, match="columns"):
        TimeSeries(name="bad", time_s=t, columns=("x", "y"), data=data)  # 2 names for 3 columns


def test_time_series_accepts_1d_data_as_single_column():
    """One-dimensional data becomes a single column."""
    t = np.linspace(0, 10, 5)
    ts = TimeSeries(name="scalar", time_s=t, columns=("value",), data=np.arange(5.0))
    assert ts.data.shape == (5, 1)


def test_to_csv_round_trips_values(tmp_path):
    """A series' CSV has a header of time and unit-tagged columns, one row per
    sample, and the values read back."""
    ts = _sample_series()
    path = ts.to_csv(tmp_path / "out.csv")
    with open(path, newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0] == ["time_s", "x_m", "y_m", "z_m"]
    assert len(rows) == 1 + len(ts.time_s)
    # spot-check the first data row round-trips numerically
    assert float(rows[1][0]) == pytest.approx(ts.time_s[0])
    assert float(rows[1][1]) == pytest.approx(ts.data[0, 0])


def test_result_set_add_and_export(tmp_path):
    """A result exports one CSV file per series."""
    rs = ResultSet(scenario_name="test")
    rs.add(_sample_series("sat-1.position_N"))
    rs.add(_sample_series("sat-1.velocity_N"))
    paths = rs.export_csv(tmp_path / "out")
    assert set(paths) == {"sat-1.position_N", "sat-1.velocity_N"}
    for p in paths.values():
        assert p.exists()


def _sample_provenance(**overrides) -> RunProvenance:
    defaults = dict(
        spacemissionstudio_version="9.9.9", basilisk_version="2.12.0",
        run_started_utc="2030-01-01T00:00:00+00:00", integrator="rkf78", dynamics_task_rate_s=10.0,
    )
    defaults.update(overrides)
    return RunProvenance(**defaults)


def test_a_series_csv_sent_alone_says_its_time_scale_epoch_and_frame(tmp_path):
    """Audit 2026-12 HF-15: a colleague given one CSV took time_s as UTC
    seconds or the frame as Earth-fixed. With provenance, each series file
    starts with # lines: the series and unit, time_s as TDB seconds since
    t0 with t0 in UTC, and the frame (EME2000) when the series has one; the
    rows below are as before."""
    from spacemissionstudio.engine import frames

    provenance = _sample_provenance(time_system={"epoch_utc": "2030-01-01T00:00:00"}, central_body="earth",
                                    frames=frames.definitions(),
                                    series_frames=frames.series_frames(["sat-1.position_N", "sat-1.mass"]))
    rs = ResultSet(scenario_name="test", provenance=provenance)
    rs.add(_sample_series("sat-1.position_N"))
    rs.add(TimeSeries("sat-1.mass", np.array([0.0, 10.0]), ("mass",), np.array([100.0, 99.0]), units="kg"))
    paths = rs.export_csv(tmp_path / "out")
    lines = paths["sat-1.position_N"].read_text(encoding="utf-8").splitlines()
    assert lines[:4] == ["# SpaceMissionStudio result series sat-1.position_N, unit m",
                         "# time_s: TDB seconds since t0; t0 = 2030-01-01T00:00:00 UTC",
                         "# frame: N = EME2000 (SPICE J2000), centred on earth",
                         "time_s,x_m,y_m,z_m"]
    mass = paths["sat-1.mass"].read_text(encoding="utf-8").splitlines()
    assert mass[:3] == ["# SpaceMissionStudio result series sat-1.mass, unit kg",
                        "# time_s: TDB seconds since t0; t0 = 2030-01-01T00:00:00 UTC", "time_s,mass_kg"]
    from spacemissionstudio import reproduction

    with open(paths["sat-1.position_N"], newline="", encoding="utf-8") as stream:
        assert reproduction.series_rows(stream)[0] == ["time_s", "x_m", "y_m", "z_m"]  # readers skip the # lines


def test_result_set_provenance_defaults_to_none():
    """A new result has no provenance."""
    rs = ResultSet(scenario_name="test")
    assert rs.provenance is None


def test_result_set_export_csv_without_provenance_writes_no_sidecar(tmp_path):
    """Without provenance, export writes no provenance.json and the series
    files start with their header row, as before."""
    rs = ResultSet(scenario_name="test")
    rs.add(_sample_series("sat-1.position_N"))
    paths = rs.export_csv(tmp_path / "out")
    assert paths["sat-1.position_N"].read_text(encoding="utf-8").startswith("time_s,")
    assert "provenance" not in paths
    assert not (tmp_path / "out" / "provenance.json").exists()


def test_result_set_export_csv_with_provenance_writes_sidecar_json(tmp_path):
    """With provenance, export writes provenance.json holding every provenance
    field."""
    rs = ResultSet(scenario_name="test", provenance=_sample_provenance())
    rs.add(_sample_series("sat-1.position_N"))
    paths = rs.export_csv(tmp_path / "out")
    assert "provenance" in paths
    written = json.loads(paths["provenance"].read_text())
    assert written == {
        "spacemissionstudio_version": "9.9.9",
        "basilisk_version": "2.12.0",
        "run_started_utc": "2030-01-01T00:00:00+00:00",
        "integrator": "rkf78",
        "dynamics_task_rate_s": 10.0,
        # the integrator's tolerances (E3), None when not filled by engine.service
        "integrator_relative_tolerance": None,
        "integrator_absolute_tolerance": None,
        # 'Record every' asked and used (audit SIM-10), None when not filled by engine.service
        "record_interval_s": None,
        "effective_record_interval_s": None,
        # the run's seeds (E5), None and empty when not filled by engine.service
        "rng_seed": None,
        "rng_seeds": {},
        "rng_seed_note": RunProvenance.__dataclass_fields__["rng_seed_note"].default,
        # configuration record (R01), empty when not filled by engine.service
        "qualified_basilisk_version": "",
        "basilisk_qualified": False,
        "dependency_versions": {},
        "scenario_sha256": "",
        "data_files": {},
        # frames and time scales (R02), empty when not filled by engine.service
        "time_system": {},
        "frames": {},
        "transformations": {},
        "series_frames": {},
        # the central body and its GM (audit 3.1), empty and 0 when not filled by engine.service
        "central_body": "",
        "central_body_mu_m3_s2": 0.0,
        # the file the run was loaded from (transparency audit 2b), empty when not filled by the CLI
        "scenario_file": "",
        "scenario_file_sha256": "",
        # the effective configuration (transparency audit 2c), empty when not filled by engine.service
        "effective_defaults": {},
        "effective_config_note": "",
        "device_parameters": {},
        "scenario_file_migrations": [],
        # the project configuration (transparency audit 3b), empty when not filled by engine.service
        "configuration": {},
        # the run's warnings (transparency audit 2f)
        "run_warnings": [],
    }


def test_result_set_export_csv_with_provenance_and_no_series_still_writes_sidecar(tmp_path):
    """A result with provenance and no series still writes provenance.json,
    creating the folder."""
    # export_csv() must mkdir the output directory itself in this case --
    # with at least one series, TimeSeries.to_csv() already does that, but
    # a ResultSet with ONLY provenance and no series (e.g. a mission with
    # no propagate command) must not silently skip writing it.
    rs = ResultSet(scenario_name="test", provenance=_sample_provenance())
    paths = rs.export_csv(tmp_path / "out")
    assert set(paths) == {"provenance"}
    assert paths["provenance"].exists()


def test_result_set_rejects_duplicate_series_name():
    """Adding a second series with the same name is refused."""
    rs = ResultSet(scenario_name="test")
    rs.add(_sample_series("dup"))
    with pytest.raises(ResultsError, match="already added"):
        rs.add(_sample_series("dup"))


def test_result_set_warnings_defaults_to_empty_list():
    """A new result has no warnings."""
    assert ResultSet(scenario_name="test").warnings == []


# -- conservation_drift_warnings ---------------------------------------------

def test_conservation_drift_warnings_clean_circular_orbit_has_no_warnings():
    """Three revolutions of an exact circular orbit give no energy or momentum
    warning."""
    r, v = _circular_orbit_rv(num_orbits=3.0)
    assert conservation_drift_warnings("sat-1", _EARTH_MU, r, v) == []


def test_conservation_drift_warnings_too_few_samples_has_no_warnings():
    """A single sample gives no warning."""
    r, v = _circular_orbit_rv(n=1)
    assert conservation_drift_warnings("sat-1", _EARTH_MU, r, v) == []


def test_conservation_drift_warnings_detects_injected_energy_and_momentum_drift():
    """A speed that grows 10 % over one orbit gives both an energy and an
    angular-momentum warning naming the spacecraft."""
    r, v = _circular_orbit_rv(n=200, num_orbits=1.0)
    # A velocity magnitude that grows 10% over the run is not anything a
    # real two-body orbit would do on its own -- injected here to
    # simulate exactly the kind of silent numerical blowup this function
    # exists to catch.
    growth = np.linspace(1.0, 1.10, r.shape[0])[:, None]
    drifting_v = v * growth

    warnings = conservation_drift_warnings("sat-1", _EARTH_MU, r, drifting_v)

    assert len(warnings) == 2  # both energy and angular momentum exceed tolerance
    assert any("sat-1" in w and "energy" in w for w in warnings)
    assert any("sat-1" in w and "angular momentum" in w for w in warnings)


def test_conservation_drift_warnings_respects_custom_tolerance():
    """A 0.1 % drift passes the default 1 % tolerance but trips a 1e-6
    tolerance on both quantities."""
    r, v = _circular_orbit_rv(n=200, num_orbits=1.0)
    growth = np.linspace(1.0, 1.001, r.shape[0])[:, None]  # a tiny, sub-1% drift
    drifting_v = v * growth

    assert conservation_drift_warnings("sat-1", _EARTH_MU, r, drifting_v) == []  # within the default 1% tolerance
    # The same tiny drift DOES trip a much tighter tolerance.
    tight = conservation_drift_warnings("sat-1", _EARTH_MU, r, drifting_v, energy_tol=1e-6, momentum_tol=1e-6)
    assert len(tight) == 2


def test_a_small_drift_and_its_tolerance_read_as_numbers_not_as_zero_percent():
    """Below 0.1 % the warning gives the drift and the limit as numbers, so
    a 2e-6 drift does not read "0.0%" against a "0.0001%" limit (DEC-11445)."""
    r, v = _circular_orbit_rv(n=200, num_orbits=1.0)
    drifting_v = v * np.linspace(1.0, 1.000002, r.shape[0])[:, None]

    energy, momentum = conservation_drift_warnings("sat-1", _EARTH_MU, r, drifting_v, energy_tol=1e-6,
                                                   momentum_tol=1e-6)
    assert energy.limit == momentum.limit == "1e-06"
    assert momentum.actual == "2.0e-06" and "drifted 2.0e-06 (limit 1e-06)" in momentum


def test_an_adaptive_integrator_gets_the_fine_tolerance_and_a_fixed_step_one_the_blow_up_one():
    """rkf45, rkf78 and dp87 runs warn above 1e-6, euler and rk2 runs above
    1 % (decision DEC-11445), each from its own parameter."""
    from spacemissionstudio.config import registry
    from spacemissionstudio.config.registry import Configuration
    from spacemissionstudio.engine.service import conservation_tolerance
    from spacemissionstudio.schema import Scenario
    from spacemissionstudio.schema.scenario import SimSettings

    def tolerance(integrator, configuration=None):
        scenario = Scenario(name="d", epoch_utc="2030-01-01T00:00:00", sim_settings=SimSettings(integrator=integrator))
        scenario.configuration = configuration
        return conservation_tolerance(scenario)

    assert [tolerance(name) for name in ("rkf45", "rkf78", "dp87")] == [1e-6] * 3
    assert [tolerance(name) for name in ("euler", "rk2")] == [0.01] * 2
    fixed = Configuration({"dynamics.conservation_tolerance_fixed_step":
                           registry.parameter("dynamics.conservation_tolerance_fixed_step").check(0.05)})
    assert tolerance("rk2", fixed) == 0.05 and tolerance("rkf78", fixed) == 1e-6


def test_command_summary_export_csv_long_format(tmp_path):
    """The command summary's CSV has one row per report, series and component,
    with the label (empty when none) and the values in order."""
    summary = CommandSummary(reports=[
        ReportEntry(label="checkpoint", t_s=100.0, values={
            "sat-1.position_N": np.array([1.0, 2.0, 3.0]),
            "sat-1.mass_kg": np.array([500.0]),
        }),
        ReportEntry(label=None, t_s=200.0, values={"sat-1.position_N": np.array([4.0, 5.0, 6.0])}),
    ], commands_executed=5)

    path = summary.export_csv(tmp_path / "command_summary.csv")
    with open(path, newline="") as f:
        rows = list(csv.reader(f))

    assert rows[0] == ["report_index", "t_s", "label", "series", "component", "value"]
    # 3 components (position) + 1 (mass) for report 0, 3 components for report 1.
    assert len(rows) == 1 + 4 + 3

    position_rows = [r for r in rows[1:] if r[0] == "0" and r[3] == "sat-1.position_N"]
    assert len(position_rows) == 3
    assert [r[4] for r in position_rows] == ["0", "1", "2"]
    assert [float(r[5]) for r in position_rows] == pytest.approx([1.0, 2.0, 3.0])
    assert position_rows[0][2] == "checkpoint"

    unlabeled_rows = [r for r in rows[1:] if r[0] == "1"]
    assert all(r[2] == "" for r in unlabeled_rows)


def test_command_summary_export_csv_creates_parent_dir(tmp_path):
    """The command summary's CSV export creates missing parent folders."""
    summary = CommandSummary(reports=[
        ReportEntry(label="x", t_s=0.0, values={"s": np.array([1.0])}),
    ])
    path = summary.export_csv(tmp_path / "nested" / "dir" / "out.csv")
    assert path.exists()


def test_command_summary_csv_is_utf8_whatever_the_locale(tmp_path, monkeypatch):
    """Audit L12: the Command Summary CSV was written in the locale's
    encoding, so on Windows (cp1252) a label it cannot encode raised and
    other text came out garbled. Simulates that locale for this module."""
    import builtins

    import spacemissionstudio.engine.results as results_module

    def cp1252_default_open(*args, **kwargs):
        if "b" not in (args[1] if len(args) > 1 else kwargs.get("mode", "r")):
            kwargs.setdefault("encoding", "cp1252")
        return builtins.open(*args, **kwargs)

    monkeypatch.setattr(results_module, "open", cp1252_default_open, raising=False)
    label = "Bahn \u2192 Ziel \u0394v"  # an arrow and a capital delta: not in cp1252
    summary = CommandSummary(reports=[ReportEntry(label=label, t_s=0.0, values={"s": np.array([1.0])})])
    path = summary.export_csv(tmp_path / "out.csv")
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    assert rows[1][2] == label


def test_command_summary_export_csv_with_no_reports_writes_header_only(tmp_path):
    """A command summary without reports writes only the header."""
    path = CommandSummary().export_csv(tmp_path / "out.csv")
    with open(path, newline="") as f:
        rows = list(csv.reader(f))
    assert rows == [["report_index", "t_s", "label", "series", "component", "value"]]


def test_conservation_drift_warnings_stay_short():
    """Each warning is one scannable line in the Results tab (they used to
    be ~330-character paragraphs); the explanation lives in a tooltip."""
    r, v = _circular_orbit_rv(n=200, num_orbits=1.0)
    drifting_v = v * np.linspace(1.0, 1.10, r.shape[0])[:, None]
    for warning in conservation_drift_warnings("sat-1", _EARTH_MU, r, drifting_v):
        assert len(warning) <= 120, warning


@pytest.mark.parametrize("file_name", ["../escaped.csv", "sub/inner.csv", "/abs.csv"])
def test_output_path_refuses_a_file_name_that_leaves_the_folder(tmp_path, file_name):
    """Audit H3, second line of defence: every result file built from a
    scenario name must land directly inside the output folder."""
    with pytest.raises(ResultsError, match="would land outside"):
        output_path(tmp_path, file_name)


def test_output_path_accepts_a_plain_file_name(tmp_path):
    """A plain file name, spaces and non-ASCII letters included, is joined
    onto the output folder unchanged."""
    assert output_path(tmp_path, "Satellit Ü.csv") == tmp_path / "Satellit Ü.csv"


def test_result_set_export_csv_reports_progress_and_can_be_stopped(tmp_path):
    """Audit G2: the GUI writes an export in a worker with progress and
    Cancel. ``progress(written, total)`` comes before each file and once at
    the end; raising from it stops the export before the next file. The
    files are those written without it, byte for byte."""
    rs = ResultSet(scenario_name="test", provenance=_sample_provenance())
    rs.add(_sample_series("sat-1.position_N"))
    rs.add(_sample_series("sat-1.velocity_N"))
    calls = []
    paths = rs.export_csv(tmp_path / "with", progress=lambda written, total: calls.append((written, total)))
    assert calls == [(0, 3), (1, 3), (2, 3), (3, 3)]
    plain = rs.export_csv(tmp_path / "plain")
    for key, path in paths.items():
        assert path.read_bytes() == plain[key].read_bytes()

    class Stop(Exception):
        pass

    def stop_after_one(written, total):
        if written == 1:
            raise Stop

    with pytest.raises(Stop):
        rs.export_csv(tmp_path / "stopped", progress=stop_after_one)
    assert sorted(p.name for p in (tmp_path / "stopped").iterdir()) == ["sat-1.position_N.csv"]


def test_the_exported_provenance_lists_the_runs_warnings(tmp_path):
    """Transparency audit 2f: a run's warnings were printed or shown, never
    exported. provenance.json now lists them as run_warnings."""
    rs = ResultSet(scenario_name="test", provenance=_sample_provenance())
    rs.add(_sample_series("sat-1.position_N"))
    rs.warnings = ["sat-1: re-entered: below 100 km at t = 3.20 days"]
    written = json.loads(rs.export_csv(tmp_path / "out")["provenance"].read_text())
    assert written["run_warnings"] == ["sat-1: re-entered: below 100 km at t = 3.20 days"]
    assert rs.provenance_record() == written
