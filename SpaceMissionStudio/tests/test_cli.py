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
"""Tests for spacemissionstudio.cli. ``validate`` and ``spaceweather-resolve``
need no Basilisk build and run unconditionally; the ``run``/
``kernels-status`` tests here specifically check the graceful
no-Basilisk error path, so they're skipped on a machine that DOES have
Basilisk (where that premise doesn't hold) -- see ``conftest.py`` for the
general ``requires_basilisk``/``requires_gui`` markers this mirrors
inline for the same reason.
"""

import importlib.util
import json

import pytest

from spacemissionstudio import cli

_BASILISK_AVAILABLE = importlib.util.find_spec("Basilisk") is not None


def _write_scenario(path, **overrides):
    from spacemissionstudio.schema import GravityConfig, OrbitIC, Scenario, SpacecraftConfig

    scenario = Scenario(
        name=overrides.pop("name", "cli test scenario"),
        epoch_utc=overrides.pop("epoch_utc", "2030-01-01T00:00:00"),
        gravity=GravityConfig(central_body="earth", central_body_degree=0),
        spacecraft=[SpacecraftConfig(
            name="sat-1",
            orbit=OrbitIC(type="cartesian", position_km=[7000.0, 0.0, 0.0], velocity_km_s=[0.0, 7.5, 0.0]),
        )],
        **overrides,
    )
    scenario.save(path)
    return scenario


def test_validate_accepts_a_valid_scenario(tmp_path, capsys):
    """validate on a valid scenario exits 0 and prints OK."""
    path = tmp_path / "scenario.json"
    _write_scenario(path)
    rc = cli.main(["validate", str(path)])
    assert rc == 0
    assert "OK:" in capsys.readouterr().out


def test_validate_rejects_an_invalid_scenario(tmp_path, capsys):
    """validate on a scenario with an empty name exits 1 and prints INVALID to
    stderr."""
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"schema_version": 1, "name": "", "epoch_utc": "2030-01-01T00:00:00"}))
    rc = cli.main(["validate", str(path)])
    assert rc == 1
    assert "INVALID" in capsys.readouterr().err


def test_validate_rejects_malformed_json(tmp_path, capsys):
    """validate on a file that is not JSON exits 1 and prints INVALID to
    stderr."""
    path = tmp_path / "malformed.json"
    path.write_text("{not json")
    rc = cli.main(["validate", str(path)])
    assert rc == 1
    assert "INVALID" in capsys.readouterr().err


def test_spaceweather_resolve_reports_resolution(tmp_path, capsys):
    """spaceweather-resolve exits 0 and says what the scenario's space weather
    resolved to, from the bundled CelesTrak SW-All data."""
    path = tmp_path / "scenario.json"
    _write_scenario(path)
    rc = cli.main(["spaceweather-resolve", str(path)])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Resolved to:" in out
    assert "From real data:" in out and "SW-All" in out


def test_spaceweather_resolve_reports_a_clean_error_instead_of_a_traceback(tmp_path, capsys):
    """Regression test for an audit finding: cmd_spaceweather_resolve() had
    no exception handling around sw.resolve(), unlike every other command
    in this file -- a SpaceWeatherError (e.g. source="local_file" pointing
    at a missing file, which schema validation allows since it only
    requires the path string to be non-empty) used to propagate as a raw
    traceback instead of this file's "ERROR: ..." + specific exit code
    convention.
    """
    from spacemissionstudio.schema.scenario import SpaceWeatherConfig

    path = tmp_path / "scenario.json"
    _write_scenario(path, space_weather=SpaceWeatherConfig(
        source="local_file", local_file_path=str(tmp_path / "does_not_exist.csv")))

    rc = cli.main(["spaceweather-resolve", str(path)])

    assert rc == 3
    assert "ERROR: space weather resolve failed" in capsys.readouterr().err


def test_generate_constellation_writes_new_scenario(tmp_path, capsys):
    """generate-constellation writes a scenario with 6 uniquely named
    spacecraft on classical elements and says how many it generated."""
    path = tmp_path / "template.json"
    _write_scenario(path)
    out_path = tmp_path / "constellation.json"

    rc = cli.main([
        "generate-constellation", str(path), "--out", str(out_path),
        "--total-satellites", "6", "--planes", "2", "--phasing-factor", "1",
        "--altitude-km", "700", "--inclination-deg", "98.0",
    ])
    assert rc == 0
    assert "Generated 6 spacecraft" in capsys.readouterr().out

    from spacemissionstudio.schema import load_scenario

    generated = load_scenario(out_path)
    assert len(generated.spacecraft) == 6
    assert len({sc.name for sc in generated.spacecraft}) == 6
    assert all(sc.orbit.type == "classical_elements" for sc in generated.spacecraft)



@pytest.mark.skipif(not _BASILISK_AVAILABLE, reason="needs Basilisk (mean to osculating elements)")
def test_generate_constellation_places_mean_elements_when_the_run_models_j2(tmp_path):
    """Audit E4: with spherical-harmonics gravity (degree >= 2) the slots
    get equal mean semi-major axes, so their osculating ones differ and
    they are written with their true anomaly; with a point mass the
    pattern is written as it is."""
    from spacemissionstudio.schema import GravityConfig, load_scenario

    for degree, expected_anomaly in ((10, "true"), (0, "mean")):
        path = tmp_path / f"template_{degree}.json"
        _write_scenario(path)
        scenario = load_scenario(path)
        scenario.gravity = GravityConfig(central_body="earth", central_body_degree=degree)
        scenario.save(path)
        out_path = tmp_path / f"constellation_{degree}.json"
        assert cli.main([
            "generate-constellation", str(path), "--out", str(out_path),
            "--total-satellites", "4", "--planes", "1", "--phasing-factor", "0",
            "--altitude-km", "550", "--inclination-deg", "53.0",
        ]) == 0
        orbits = [sc.orbit for sc in load_scenario(out_path).spacecraft]
        assert {orbit.anomaly_type for orbit in orbits} == {expected_anomaly}
        spread_m = (max(o.semi_major_axis_km for o in orbits) - min(o.semi_major_axis_km for o in orbits)) * 1e3
        assert (spread_m > 1000.0) if degree else (spread_m == 0.0)  # [m] equal mean, unequal osculating

def test_generate_constellation_phasing_keeping(tmp_path, capsys):
    """generate-constellation --phasing-keeping makes each plane's first
    satellite the chief of the others, with the law asked for, and says so;
    a template without station-keeping is refused, saying why."""
    from spacemissionstudio.schema import GravityConfig, OrbitIC, Scenario, SpacecraftConfig, load_scenario
    from spacemissionstudio.schema.scenario import StationKeepingConfig

    def write(path, station_keeping):
        Scenario(name="phasing", epoch_utc="2030-01-01T00:00:00",
                 gravity=GravityConfig(central_body="earth", third_body_perturbers=["sun"]),
                 spacecraft=[SpacecraftConfig(
                     name="sat-1", orbit=OrbitIC(type="cartesian", position_km=[7000.0, 0.0, 0.0],
                                                 velocity_km_s=[0.0, 7.5, 0.0]),  # [km], [km/s]
                     station_keeping=StationKeepingConfig(
                         target_altitude_km=550.0, deadband_km=15.0, thrust_n=0.05, isp_s=1500.0,  # [km], [km], [N], [s]
                         propellant_kg=5.0) if station_keeping else None)]).save(path)  # [kg]

    arguments = ["--total-satellites", "6", "--planes", "2", "--phasing-factor", "1", "--altitude-km", "550",
                 "--inclination-deg", "53", "--eccentricity", "0.001", "--phasing-keeping",
                 "--phasing-control-law", "hill_pd"]
    path, out_path = tmp_path / "template.json", tmp_path / "constellation.json"
    write(path, station_keeping=True)
    assert cli.main(["generate-constellation", str(path), "--out", str(out_path), *arguments]) == 0
    assert "4 of them hold their separation from their plane's first satellite (hill_pd)" in capsys.readouterr().out
    phasing = {sc.name: sc.phasing_keeping for sc in load_scenario(out_path).spacecraft}
    assert phasing["sat-01-01"] is None and phasing["sat-02-01"] is None
    assert {name: p.chief_spacecraft for name, p in phasing.items() if p is not None} == {
        "sat-01-02": "sat-01-01", "sat-01-03": "sat-01-01", "sat-02-02": "sat-02-01", "sat-02-03": "sat-02-01"}

    write(path, station_keeping=False)
    assert cli.main(["generate-constellation", str(path), "--out", str(out_path), *arguments]) == 1
    assert "needs the template spacecraft 'sat-1' to have station-keeping" in capsys.readouterr().err


def test_generate_constellation_append_keeps_existing_spacecraft(tmp_path, capsys):
    """generate-constellation --append keeps the original spacecraft beside the
    generated ones."""
    path = tmp_path / "template.json"
    _write_scenario(path)  # one spacecraft named "sat-1"
    out_path = tmp_path / "constellation.json"

    rc = cli.main([
        "generate-constellation", str(path), "--out", str(out_path), "--append",
        "--total-satellites", "2", "--planes", "1", "--phasing-factor", "0",
        "--altitude-km", "700", "--inclination-deg", "0.0",
    ])
    assert rc == 0

    from spacemissionstudio.schema import load_scenario

    generated = load_scenario(out_path)
    assert len(generated.spacecraft) == 3  # original sat-1 + 2 generated
    assert "sat-1" in {sc.name for sc in generated.spacecraft}


def _write_scenario_with_spacecraft(path, spacecraft):
    from spacemissionstudio.schema import GravityConfig, Scenario

    scenario = Scenario(name="cli test scenario", epoch_utc="2030-01-01T00:00:00",
                         gravity=GravityConfig(central_body="earth", central_body_degree=0), spacecraft=spacecraft)
    scenario.save(path)
    return scenario


def test_generate_constellation_requires_template_spacecraft_flag_when_ambiguous(tmp_path, capsys):
    """With two spacecraft in the file and no --template-spacecraft,
    generate-constellation exits 1 asking for the flag."""
    from spacemissionstudio.schema import OrbitIC, SpacecraftConfig

    path = tmp_path / "template.json"
    _write_scenario_with_spacecraft(path, [
        SpacecraftConfig(name="a", orbit=OrbitIC(type="cartesian", position_km=[7000, 0, 0],
                                                  velocity_km_s=[0, 7.5, 0])),
        SpacecraftConfig(name="b", orbit=OrbitIC(type="cartesian", position_km=[7000, 0, 0],
                                                  velocity_km_s=[0, 7.5, 0])),
    ])
    rc = cli.main([
        "generate-constellation", str(path), "--out", str(tmp_path / "out.json"),
        "--total-satellites", "2", "--planes", "1", "--phasing-factor", "0",
        "--altitude-km", "700", "--inclination-deg", "0.0",
    ])
    assert rc == 1
    assert "--template-spacecraft" in capsys.readouterr().err


def test_generate_constellation_uses_named_template_spacecraft(tmp_path, capsys):
    """generate-constellation copies the spacecraft named by
    --template-spacecraft."""
    from spacemissionstudio.schema import OrbitIC, SpacecraftConfig

    path = tmp_path / "template.json"
    _write_scenario_with_spacecraft(path, [
        SpacecraftConfig(name="a", dry_mass_kg=10.0,
                          orbit=OrbitIC(type="cartesian", position_km=[7000, 0, 0], velocity_km_s=[0, 7.5, 0])),
        SpacecraftConfig(name="b", dry_mass_kg=99.0,
                          orbit=OrbitIC(type="cartesian", position_km=[7000, 0, 0], velocity_km_s=[0, 7.5, 0])),
    ])
    out_path = tmp_path / "out.json"
    rc = cli.main([
        "generate-constellation", str(path), "--out", str(out_path), "--template-spacecraft", "b",
        "--total-satellites", "2", "--planes", "1", "--phasing-factor", "0",
        "--altitude-km", "700", "--inclination-deg", "0.0",
    ])
    assert rc == 0

    from spacemissionstudio.schema import load_scenario

    generated = load_scenario(out_path)
    assert all(sc.dry_mass_kg == 99.0 for sc in generated.spacecraft)


def test_generate_constellation_rejects_unknown_template_spacecraft_name(tmp_path, capsys):
    """A --template-spacecraft the file does not have exits 1, naming it."""
    path = tmp_path / "template.json"
    _write_scenario(path)
    rc = cli.main([
        "generate-constellation", str(path), "--out", str(tmp_path / "out.json"),
        "--template-spacecraft", "does-not-exist",
        "--total-satellites", "2", "--planes", "1", "--phasing-factor", "0",
        "--altitude-km", "700", "--inclination-deg", "0.0",
    ])
    assert rc == 1
    assert "does-not-exist" in capsys.readouterr().err


def test_generate_constellation_rejects_invalid_walker_parameters(tmp_path, capsys):
    """10 satellites in 3 planes (not divisible) exits 1 with INVALID."""
    path = tmp_path / "template.json"
    _write_scenario(path)
    rc = cli.main([
        "generate-constellation", str(path), "--out", str(tmp_path / "out.json"),
        "--total-satellites", "10", "--planes", "3", "--phasing-factor", "0",  # 10 not divisible by 3
        "--altitude-km", "700", "--inclination-deg", "0.0",
    ])
    assert rc == 1
    assert "INVALID" in capsys.readouterr().err


@pytest.mark.usefixtures("basilisk_unavailable")
def test_run_without_basilisk_reports_clear_error(tmp_path, capsys):
    """Without Basilisk, run exits 2 saying Basilisk is not installed."""
    path = tmp_path / "scenario.json"
    _write_scenario(path)
    rc = cli.main(["run", str(path), "--out-dir", str(tmp_path / "out")])
    assert rc == 2
    assert "Basilisk is not installed" in capsys.readouterr().err


@pytest.mark.usefixtures("basilisk_unavailable")
def test_kernels_status_without_basilisk_reports_clear_error(capsys):
    """Without Basilisk, kernels-status exits 2 saying Basilisk is not
    installed."""
    rc = cli.main(["kernels-status"])
    assert rc == 2
    assert "Basilisk is not installed" in capsys.readouterr().err


def _script_sequence(marker="unused"):
    from spacemissionstudio.schema.command import Command

    return [Command(kind="propagate", params={"stop_condition": "duration", "duration_days": 0.001}),
            Command(kind="script_block", params={"code": f"open({str(marker)!r}, 'w').write('ran')"})]


def test_validate_notes_script_blocks(tmp_path, capsys):
    """validate says a scenario has script blocks and that run needs
    --allow-scripts for them (SRS-S-03)."""
    path = tmp_path / "scenario.json"
    _write_scenario(path, mission_sequence=_script_sequence())
    assert cli.main(["validate", str(path)]) == 0
    assert "NOTE: 1 script_block(s) (mission_sequence[1])" in capsys.readouterr().out


def test_run_refuses_script_blocks_without_allow_scripts(tmp_path, capsys):
    """Without --allow-scripts, run stops before building anything, with
    exit code 1 and the block's path (SRS-S-03)."""
    path, marker = tmp_path / "scenario.json", tmp_path / "marker.txt"
    _write_scenario(path, mission_sequence=_script_sequence(marker))
    assert cli.main(["run", str(path), "--out-dir", str(tmp_path / "out")]) == 1
    assert not marker.exists()
    err = capsys.readouterr().err
    assert "mission_sequence[1]" in err and "--allow-scripts" in err
    assert not (tmp_path / "out").exists()


@pytest.mark.requires_basilisk
def test_run_with_allow_scripts_runs_them(tmp_path, capsys):
    """With --allow-scripts the script block runs."""
    path, marker = tmp_path / "scenario.json", tmp_path / "marker.txt"
    _write_scenario(path, mission_sequence=_script_sequence(marker))
    assert cli.main(["run", str(path), "--out-dir", str(tmp_path / "out"), "--allow-scripts"]) == 0
    assert marker.read_text() == "ran"


def test_help_opens_with_a_one_line_purpose_for_users():
    """``spacemissionstudio --help`` starts with what the tool does, examples
    and where the guide is, not the module's developer docstring."""
    help_text = cli.build_parser().format_help()
    description = help_text.split("\n\n")[1]
    assert description == "Check, run and analyse SpaceMissionStudio scenarios without the GUI."
    assert "spacemissionstudio run scenario.json --out-dir out" in help_text
    assert "docs/user-manual/command-line.md" in help_text
    assert "SimulationService" not in help_text  # internal names stay in the docstring


def test_version_prints_tool_basilisk_and_python_versions(capsys):
    """``spacemissionstudio --version`` (and ``-V``) prints three lines:
    the tool's version, the Basilisk line and Python, exits 0, and logs
    nothing (no "Logging to" line on stderr)."""
    from spacemissionstudio import __version__

    for flag in ("--version", "-V"):
        assert cli.main([flag]) == 0
        captured = capsys.readouterr()
        lines = captured.out.splitlines()
        assert len(lines) == 3
        assert lines[0] == f"SpaceMissionStudio {__version__}"
        assert lines[1].startswith("Basilisk ")
        assert lines[2].startswith("Python ")
        assert captured.err == ""


def test_version_says_when_basilisk_is_missing_or_not_qualified(monkeypatch):
    """The Basilisk line names the qualified version when another one is
    installed, and says simulations cannot run when none is."""
    from spacemissionstudio import dependencies

    base = {"python": "3.11.0", "platform": "linux x86_64"}
    qualified = dependencies.QUALIFIED_BASILISK_VERSION
    monkeypatch.setattr(dependencies, "dependency_versions", lambda: {**base, "bsk": qualified})
    assert cli.version_text().splitlines()[1] == f"Basilisk {qualified}"

    monkeypatch.setattr(dependencies, "dependency_versions", lambda: {**base, "bsk": "9.9.9"})
    assert cli.version_text().splitlines()[1] == (
        f"Basilisk 9.9.9 (not qualified; SpaceMissionStudio is qualified with {qualified})")

    monkeypatch.setattr(dependencies, "dependency_versions", lambda: dict(base))
    monkeypatch.setattr(dependencies, "basilisk_version", lambda: None)
    assert cli.version_text().splitlines()[1] == "Basilisk not installed (simulations cannot run)"


def test_version_before_a_command_prints_the_versions_and_exits(capsys):
    """``--version`` given with other arguments goes through the parser:
    it still prints the versions to stdout and exits with status 0."""
    with pytest.raises(SystemExit) as exit_info:
        cli.build_parser().parse_args(["--version", "validate", "scenario.json"])
    assert exit_info.value.code == 0
    assert capsys.readouterr().out.startswith("SpaceMissionStudio ")


@pytest.mark.parametrize("flag", ["--vizard-save-file=viz.bin", "--vizard-live-stream", "--vizard-camera-target=sat-1",
                                  "--vizard-no-orbit-lines", "--vizard-trail", "--vizard-ground-tracks"])
def test_run_rejects_the_removed_vizard_flags(flag, capsys):
    """The --vizard-* flags were removed (2026-11-10): run refuses them as
    unknown arguments (argparse exits with status 2)."""
    with pytest.raises(SystemExit) as exit_info:
        cli.build_parser().parse_args(["run", "scenario.json", flag])
    assert exit_info.value.code == 2
    assert "unrecognized arguments" in capsys.readouterr().err


def test_station_keeping_summary_reports_delta_v_and_propellant_used(capsys):
    """The station-keeping summary gives the final cumulative delta-V, the
    propellant used and the propellant left."""
    import numpy as np

    from spacemissionstudio.engine.results import ResultSet, TimeSeries
    from spacemissionstudio.schema import GravityConfig, OrbitIC, Scenario, SpacecraftConfig, StationKeepingConfig

    scenario = Scenario(
        name="sk test", epoch_utc="2030-01-01T00:00:00", gravity=GravityConfig(),
        spacecraft=[SpacecraftConfig(
            name="sat-1",
            orbit=OrbitIC(type="cartesian", position_km=[7000.0, 0.0, 0.0], velocity_km_s=[0.0, 7.5, 0.0]),
            station_keeping=StationKeepingConfig(target_altitude_km=500.0, deadband_km=1.0, thrust_n=0.01,
                                                  isp_s=1500.0, propellant_kg=2.0),
        )],
    )
    result = ResultSet(scenario_name="sk test")
    t = np.array([0.0, 100.0, 200.0])
    result.add(TimeSeries("sat-1.station_keeping.delta_v", t, ("cumulative_delta_v",),
                           np.array([[0.0], [0.5], [1.25]]), units="m/s"))
    result.add(TimeSeries("sat-1.station_keeping.propellant_remaining", t, ("propellant_remaining",),
                           np.array([[2.0], [1.9], [1.75]]), units="kg"))

    cli._print_station_keeping_summary(scenario, result)
    out = capsys.readouterr().out
    assert "sat-1" in out
    assert "1.250 m/s delta-V" in out
    assert "0.250 kg propellant used" in out
    assert "1.750 kg remaining" in out


def test_station_keeping_summary_includes_phasing_delta_v_breakdown(capsys):
    """A phasing follower's summary adds its altitude-keeping and phasing
    delta-V and lists both; the chief, without station keeping, is not
    summarized."""
    import numpy as np

    from spacemissionstudio.engine.results import ResultSet, TimeSeries
    from spacemissionstudio.schema import (
        GravityConfig,
        OrbitIC,
        PhasingKeepingConfig,
        Scenario,
        SpacecraftConfig,
        StationKeepingConfig,
    )

    scenario = Scenario(
        name="phasing test", epoch_utc="2030-01-01T00:00:00", gravity=GravityConfig(),
        spacecraft=[
            SpacecraftConfig(
                name="chief",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=7000.0, eccentricity=0.0,
                              inclination_deg=0.0, raan_deg=0.0, arg_periapsis_deg=0.0, true_anomaly_deg=0.0),
            ),
            SpacecraftConfig(
                name="follower",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=7000.0, eccentricity=0.0,
                              inclination_deg=0.0, raan_deg=0.0, arg_periapsis_deg=0.0, true_anomaly_deg=10.0),
                station_keeping=StationKeepingConfig(target_altitude_km=500.0, deadband_km=1.0, thrust_n=0.01,
                                                      isp_s=1500.0, propellant_kg=2.0),
                phasing_keeping=PhasingKeepingConfig(chief_spacecraft="chief", target_separation_km=[100.0]),
            ),
        ],
    )
    result = ResultSet(scenario_name="phasing test")
    t = np.array([0.0, 100.0])
    result.add(TimeSeries("follower.station_keeping.delta_v", t, ("cumulative_delta_v",),
                           np.array([[0.0], [1.0]]), units="m/s"))
    result.add(TimeSeries("follower.station_keeping.propellant_remaining", t, ("propellant_remaining",),
                           np.array([[2.0], [1.8]]), units="kg"))
    result.add(TimeSeries("follower.phasing_keeping.delta_v", t, ("cumulative_delta_v",),
                           np.array([[0.0], [0.5]]), units="m/s"))

    cli._print_station_keeping_summary(scenario, result)
    out = capsys.readouterr().out
    assert "follower: 1.500 m/s delta-V" in out  # 1.0 (altitude) + 0.5 (phasing)
    assert "altitude-keeping: 1.000 m/s" in out
    assert "phasing vs. 'chief': 0.500 m/s" in out
    assert out.count("m/s delta-V") == 1  # chief itself has no station_keeping -- not summarized


def test_station_keeping_summary_skips_spacecraft_without_the_config(capsys):
    """A spacecraft without station keeping prints no summary."""
    from spacemissionstudio.engine.results import ResultSet
    from spacemissionstudio.schema import GravityConfig, OrbitIC, Scenario, SpacecraftConfig

    scenario = Scenario(
        name="no sk", epoch_utc="2030-01-01T00:00:00", gravity=GravityConfig(),
        spacecraft=[SpacecraftConfig(
            name="sat-1",
            orbit=OrbitIC(type="cartesian", position_km=[7000.0, 0.0, 0.0], velocity_km_s=[0.0, 7.5, 0.0]),
        )],
    )
    result = ResultSet(scenario_name="no sk")

    cli._print_station_keeping_summary(scenario, result)
    assert capsys.readouterr().out == ""


def test_monte_carlo_rejects_scenario_without_enabled_flag(tmp_path, capsys):
    """monte-carlo on a scenario with Monte Carlo off exits 1 saying so."""
    path = tmp_path / "scenario.json"
    _write_scenario(path)  # monte_carlo.enabled defaults to False
    rc = cli.main(["monte-carlo", str(path), "--archive-dir", str(tmp_path / "mc")])
    assert rc == 1
    assert "monte_carlo.enabled is false" in capsys.readouterr().err


@pytest.mark.usefixtures("basilisk_unavailable")
def test_monte_carlo_without_basilisk_reports_clear_error(tmp_path, capsys):
    """Without Basilisk, monte-carlo exits 2 saying Basilisk is not
    installed."""
    from spacemissionstudio.schema import MonteCarloConfig

    path = tmp_path / "scenario.json"
    _write_scenario(path, monte_carlo=MonteCarloConfig(enabled=True, num_runs=2))
    rc = cli.main(["monte-carlo", str(path), "--archive-dir", str(tmp_path / "mc")])
    assert rc == 2
    assert "Basilisk is not installed" in capsys.readouterr().err


def test_no_subcommand_is_an_error():
    """The command line without a subcommand exits with an error."""
    with pytest.raises(SystemExit):
        cli.main([])


def test_unknown_scenario_file_is_a_clear_error(tmp_path, capsys):
    """validate on a file that does not exist exits 1 with INVALID."""
    rc = cli.main(["validate", str(tmp_path / "does_not_exist.json")])
    assert rc == 1
    assert "INVALID" in capsys.readouterr().err


def _write_chief_scenario(path, **overrides):
    from spacemissionstudio.schema import GravityConfig, OrbitIC, Scenario, SpacecraftConfig

    scenario = Scenario(
        name=overrides.pop("name", "cli phasing test scenario"),
        epoch_utc=overrides.pop("epoch_utc", "2030-01-01T00:00:00"),
        # "sun" is required: station_keeping's eclipse gate needs a sun
        # ephemeris (Scenario.validate() rejects station_keeping without
        # it) -- see schema.scenario's own cross-field check.
        gravity=GravityConfig(central_body="earth", central_body_degree=0, third_body_perturbers=["sun"]),
        spacecraft=[SpacecraftConfig(
            name="chief-1", dry_mass_kg=100.0,
            orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6928.0, eccentricity=0.001,
                          inclination_deg=45.0, raan_deg=0.0, arg_periapsis_deg=0.0, true_anomaly_deg=0.0),
        )],
        **overrides,
    )
    scenario.save(path)
    return scenario


@pytest.mark.skipif(not _BASILISK_AVAILABLE, reason="needs a real Basilisk build (real Hill-frame transform)")
def test_generate_phasing_formation_writes_new_scenario(tmp_path, capsys):
    """generate-phasing-formation adds a follower with phasing keeping 50 km
    from the chief, and station keeping, after the chief."""
    path = tmp_path / "chief.json"
    _write_chief_scenario(path)
    out_path = tmp_path / "formation.json"

    rc = cli.main([
        "generate-phasing-formation", str(path), "--out", str(out_path),
        "--chief", "chief-1", "--follower-name", "follower-1", "--along-track-km", "50",
    ])
    assert rc == 0
    assert "Generated follower 'follower-1'" in capsys.readouterr().out

    from spacemissionstudio.schema import load_scenario

    generated = load_scenario(out_path)
    assert [sc.name for sc in generated.spacecraft] == ["chief-1", "follower-1"]
    follower = generated.spacecraft[1]
    assert follower.phasing_keeping.chief_spacecraft == "chief-1"
    assert follower.phasing_keeping.target_separation_km == [50.0]
    assert follower.station_keeping is not None


@pytest.mark.skipif(not _BASILISK_AVAILABLE, reason="needs a real Basilisk build (real Hill-frame transform)")
def test_generate_phasing_formation_takes_a_control_law(tmp_path):
    """--control-law puts a Basilisk formation law on the generated follower."""
    path = tmp_path / "chief.json"
    _write_chief_scenario(path)
    out_path = tmp_path / "formation.json"
    rc = cli.main([
        "generate-phasing-formation", str(path), "--out", str(out_path), "--chief", "chief-1",
        "--follower-name", "follower-1", "--along-track-km", "1", "--control-law", "hill_pd",
    ])
    assert rc == 0

    from spacemissionstudio.schema import load_scenario

    assert load_scenario(out_path).spacecraft[1].phasing_keeping.control_law == "hill_pd"


@pytest.mark.skipif(not _BASILISK_AVAILABLE, reason="needs a real Basilisk build (real Hill-frame transform)")
def test_generate_phasing_formation_rejects_zero_along_track_km(tmp_path, capsys):
    """generate-phasing-formation with a 0 km separation exits 1 with
    INVALID."""
    path = tmp_path / "chief.json"
    _write_chief_scenario(path)
    rc = cli.main([
        "generate-phasing-formation", str(path), "--out", str(tmp_path / "out.json"),
        "--chief", "chief-1", "--follower-name", "follower-1", "--along-track-km", "0",
    ])
    assert rc == 1
    assert "INVALID" in capsys.readouterr().err


def test_generate_phasing_formation_rejects_unknown_chief_name(tmp_path, capsys):
    """generate-phasing-formation with a chief the file does not have exits 1
    with ERROR."""
    path = tmp_path / "chief.json"
    _write_chief_scenario(path)
    rc = cli.main([
        "generate-phasing-formation", str(path), "--out", str(tmp_path / "out.json"),
        "--chief", "does-not-exist", "--follower-name", "follower-1", "--along-track-km", "50",
    ])
    assert rc == 1
    assert "ERROR" in capsys.readouterr().err


@pytest.mark.usefixtures("basilisk_unavailable")
def test_generate_phasing_formation_without_basilisk_reports_clear_error(tmp_path, capsys):
    """Without Basilisk, generate-phasing-formation exits 2 saying Basilisk is
    not installed."""
    path = tmp_path / "chief.json"
    _write_chief_scenario(path)
    rc = cli.main([
        "generate-phasing-formation", str(path), "--out", str(tmp_path / "out.json"),
        "--chief", "chief-1", "--follower-name", "follower-1", "--along-track-km", "50",
    ])
    assert rc == 2
    assert "Basilisk is not installed" in capsys.readouterr().err


def test_generate_phasing_formation_passes_every_request_field_through(tmp_path, monkeypatch):
    """Regression test: --eclipse-sunlit-threshold was missing from the CLI
    even though PhasingFormationRequest (and the GUI's own phasing dialog)
    support it. Captures the request instead of running the real
    (Basilisk-backed) generator, so this runs anywhere.
    """
    import dataclasses

    from spacemissionstudio.engine import formation

    path = tmp_path / "chief.json"
    _write_chief_scenario(path)
    captured = {}

    class _Captured(Exception):
        pass

    def fake_generate(request, chief, template, central_body, j2=0.0):
        captured["request"] = request
        raise _Captured

    monkeypatch.setattr(formation, "generate_phasing_follower", fake_generate)
    # The capture stops the command: main reports it as an internal error (audit R13).
    assert cli.main([
        "generate-phasing-formation", str(path), "--out", str(tmp_path / "out.json"),
        "--chief", "chief-1", "--follower-name", "follower-1", "--along-track-km", "50",
        "--eclipse-sunlit-threshold", "0.5", "--station-keeping-target-altitude-km", "540",
    ]) == cli.EXIT_INTERNAL_ERROR
    request = captured["request"]
    assert request.eclipse_sunlit_threshold == 0.5  # [-]
    assert request.station_keeping_target_altitude_km == 540.0  # [km]

    # Every request field must be reachable from the command line.
    subparsers = next(action for action in cli.build_parser()._actions if action.dest == "command")
    parser_dests = {action.dest for action in subparsers.choices["generate-phasing-formation"]._actions}
    field_to_dest = {"chief_name": "chief"}
    for field in dataclasses.fields(formation.PhasingFormationRequest):
        assert field_to_dest.get(field.name, field.name) in parser_dests, field.name


def test_phasing_defaults_agree_between_schema_generator_and_cli():
    """One default per setting: the schema's PhasingKeepingConfig, the
    phasing-formation generator's request, and the CLI must not drift
    apart (the correction window used to be 21 days in all of them, and
    was shortened to 3 days in response to a real user's "the phasing is
    very slow")."""
    import dataclasses

    from spacemissionstudio.engine import formation
    from spacemissionstudio.schema.scenario import PhasingKeepingConfig

    request_defaults = {f.name: f.default for f in dataclasses.fields(formation.PhasingFormationRequest)
                        if f.default is not dataclasses.MISSING}
    schema_defaults = {f.name: f.default for f in dataclasses.fields(PhasingKeepingConfig)
                       if f.default is not dataclasses.MISSING}
    for name in request_defaults.keys() & schema_defaults.keys():
        assert request_defaults[name] == schema_defaults[name], name

    subparsers = next(action for action in cli.build_parser()._actions if action.dest == "command")
    cli_defaults = {action.dest: action.default for action in subparsers.choices["generate-phasing-formation"]._actions}
    for name in request_defaults.keys() & schema_defaults.keys():
        assert cli_defaults[name] == request_defaults[name], name
    assert schema_defaults["correction_window_days"] == 3.0  # [day]


@pytest.mark.requires_basilisk
def test_lifetime_reports_reentry_and_the_disposal_rules(capsys):
    """Template 18 at 400 km re-enters in March 2031 (about 15 months);
    with a burn down to a 200 km perigee, within weeks."""
    from pathlib import Path

    path = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates" \
        / "18_leo_station_keeping.json"
    assert cli.main(["lifetime", str(path)]) == 0
    out = capsys.readouterr().out
    assert "leo-sat-1: re-entry 2031-" in out and "5-year rule: met" in out
    assert cli.main(["lifetime", str(path), "--deorbit-perigee-km", "200"]) == 0
    assert "-> perigee 200 km" in capsys.readouterr().out


@pytest.mark.requires_basilisk
def test_budget_prints_the_ad10_table(capsys):
    """Template 18 without a run: the table, a total and the notes."""
    from pathlib import Path

    path = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates" \
        / "18_leo_station_keeping.json"
    assert cli.main(["budget", str(path)]) == 0
    out = capsys.readouterr().out
    assert "Launcher injection errors, in-plane" in out and "Residual" in out and out.count("Total") == 1
    assert "NOTE: no collision avoidances entered" in out


@pytest.mark.requires_basilisk
def test_budget_launch_delays_prints_one_row_per_launch_date(capsys, monkeypatch):
    """``budget --launch-delays``: the planned launch and 1-5 years late,
    the worst marked (drag and disposal stubbed: the real ones take a
    minute or two)."""
    from pathlib import Path
    from types import SimpleNamespace

    from spacemissionstudio.engine import propellant_budget as pb

    drag = {2030: 100.0, 2031: 300.0, 2032: 200.0, 2033: 150.0, 2034: 120.0, 2035: 110.0}  # [m/s]
    original = pb.launch_delay_sweep

    def stubbed(scenario, name, result=None):
        return original(scenario, name, result, reentry_solver=lambda *_a: (0.0, 400.0, 0.5, []),
                        makeup=lambda _s, _sc, start, *_a: SimpleNamespace(
                            delta_v_m_s=drag[start.year], altitude_km=400.0, warnings=[]))

    monkeypatch.setattr(pb, "launch_delay_sweep", stubbed)
    path = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates" \
        / "18_leo_station_keeping.json"
    assert cli.main(["budget", str(path), "--launch-delays"]) == 0
    out = capsys.readouterr().out
    rows = [line for line in out.splitlines() if line[:4].isdigit()]
    assert [line[:10] for line in rows] == [f"{year}-01-01" for year in range(2030, 2036)]
    assert rows[1].endswith("<- worst") and sum("worst" in line for line in rows) == 1
    assert "NOTE: worst case: launch 2031-01-01" in out


@pytest.mark.requires_basilisk
def test_lifetime_and_budget_write_what_they_were_computed_from(tmp_path, capsys, monkeypatch):
    """Transparency audit, Phase 2g: ``lifetime`` and ``budget`` printed with
    no provenance, and a lifetime could not be exported at all. ``--out``
    writes the inputs, the drag and rules used, the results and the
    provenance: the scenario file's SHA-256 and the data files read. A
    launch-delay sweep's ``--out`` (refused until Phase 9) writes its
    record, with the same provenance."""
    import hashlib
    import json
    import shutil
    from pathlib import Path
    from types import SimpleNamespace

    from spacemissionstudio.engine import propellant_budget as pb

    path = tmp_path / "18.json"
    shutil.copy(Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"
                / "18_leo_station_keeping.json", path)
    file_sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
    assert cli.main(["lifetime", str(path), "--max-years", "2", "--out", str(tmp_path / "life.json")]) == 0
    life = json.loads((tmp_path / "life.json").read_text(encoding="utf-8"))
    assert life["kind"] == "lifetime" and life["inputs"]["drag_coeff"] == 2.2
    assert life["model"]["drag_coeff"] == 2.2 and life["model"]["rules"]["lifetime.reentry_altitude_km"] == 120.0  # [km]
    assert life["results"]["reentered"] and life["results"]["rules"]["zero_debris_5_year_rule"] == "met"
    assert len(life["decay"]["time_s"]) == len(life["decay"]["perigee_altitude_km"]) > 100
    assert (life["provenance"]["scenario_file"], life["provenance"]["scenario_file_sha256"]) == ("18.json",
                                                                                                 file_sha256)
    assert "space_weather" in life["provenance"]["data_files"]

    original = pb.compute_budget
    files = {"space_weather": {"path": "SW-All.txt", "sha256": "1" * 64}}
    monkeypatch.setattr(pb, "compute_budget", lambda scenario, name, result=None: original(
        scenario, name, result, reentry_solver=lambda *_a: (0.0, 400.0, 0.5, [], files),
        makeup=lambda *_a, **_k: SimpleNamespace(delta_v_m_s=100.0, altitude_km=400.0, warnings=[])))
    assert cli.main(["budget", str(path), "--out", str(tmp_path / "budget.json")]) == 0
    budget = json.loads((tmp_path / "budget.json").read_text(encoding="utf-8"))
    assert budget["kind"] == "propellant_budget" and budget["inputs"]["from_run"] is False
    assert budget["model"]["rules"]["propellant_budget.cam_count_factor"] == 4.0
    assert budget["provenance"]["configuration"] == {"file": None, "overrides": {}}
    out = capsys.readouterr().out
    assert budget["results"]["rows"] and all(row["contributor"] in out for row in budget["results"]["rows"])
    assert budget["provenance"]["data_files"] == files and budget["provenance"]["scenario_file_sha256"] == file_sha256
    monkeypatch.setattr(pb, "compute_budget", original)
    sweep = pb.launch_delay_sweep
    monkeypatch.setattr(pb, "launch_delay_sweep", lambda scenario, name, result=None: sweep(
        scenario, name, result, reentry_solver=lambda *_a: (0.0, 400.0, 0.5, [], files),
        makeup=lambda *_a, **_k: SimpleNamespace(delta_v_m_s=100.0, altitude_km=400.0, warnings=[])))
    assert cli.main(["budget", str(path), "--launch-delays", "--out", str(tmp_path / "sweep.json")]) == 0
    record = json.loads((tmp_path / "sweep.json").read_text(encoding="utf-8"))
    assert record["kind"] == "launch_delay_sweep" and record["results"]["cases"]
    assert record["provenance"]["scenario_file_sha256"] == file_sha256


@pytest.mark.requires_basilisk
def test_assumptions_lists_the_parameters_and_a_run_records_its_configuration(tmp_path, capsys):
    """Transparency audit, Phase 3b, 3d: ``assumptions`` lists every
    parameter with its unit and source; for a scenario whose project file
    changes some, CHANGED with the default replaced. ``--yaml`` prints the
    defaults file. ``validate`` says the file changes them, and the run's
    provenance names the file, its SHA-256 and each value changed."""
    import hashlib

    from spacemissionstudio.schema import SimSettings

    assert cli.main(["assumptions"]) == 0
    out = capsys.readouterr().out
    assert "propellant_budget.cam_count_factor" in out and "AD10 Sec. 5.6" in out and "CHANGED" not in out
    assert cli.main(["assumptions", "--yaml"]) == 0
    assert "# propellant_budget.cam_count_factor: 4.0  # [-]" in capsys.readouterr().out
    assert cli.main(["assumptions", "--area", "nowhere"]) == 2
    err = capsys.readouterr().err
    assert "areas: " in err and "lifetime" in err and "propellant_budget" in err

    project = tmp_path / "project.yaml"
    project.write_text("parameters:\n  propellant_budget.residual_fraction: 0.05\n", encoding="utf-8")
    path = tmp_path / "s.json"
    _write_scenario(path, sim_settings=SimSettings(duration_days=0.01), config_file="project.yaml")  # [day]
    assert cli.main(["assumptions", str(path), "--changed"]) == 0
    out = capsys.readouterr().out
    assert "propellant_budget.residual_fraction" in out and "CHANGED (default 0.01)" in out
    assert "cam_count_factor" not in out
    assert cli.main(["validate", str(path)]) == 0
    assert "CONFIG: project.yaml changes 1 parameter(s)" in capsys.readouterr().out
    assert cli.main(["run", str(path), "--out-dir", str(tmp_path / "out")]) == 0
    record = json.loads((tmp_path / "out" / "provenance.json").read_text())["configuration"]
    assert record["file"]["sha256"] == hashlib.sha256(project.read_bytes()).hexdigest()
    assert record["overrides"]["propellant_budget.residual_fraction"]["default"] == 0.01


def test_lifetime_drag_coefficient_defaults_to_ad10s_end_of_life_value():
    """lifetime's drag coefficient defaults to 2.2 (AD10's end-of-life value),
    takes 'own', and refuses a negative value. The default is the named
    parameter lifetime.default_drag_coeff, taken when the option is unset
    (a project file may change it)."""
    from spacemissionstudio.config import registry

    parser = cli.build_parser()
    assert parser.parse_args(["lifetime", "s.json"]).drag_coeff is None
    assert registry.default("lifetime.default_drag_coeff") == 2.2
    assert parser.parse_args(["lifetime", "s.json", "--drag-coeff", "own"]).drag_coeff == "own"
    with pytest.raises(SystemExit):
        parser.parse_args(["lifetime", "s.json", "--drag-coeff", "-1"])


@pytest.mark.requires_basilisk
def test_budget_altitudes_prints_one_row_per_altitude(capsys, monkeypatch):
    """``budget --altitudes 400,500``: the worst launch date per altitude and
    whether it fits the tank (drag and disposal stubbed)."""
    from pathlib import Path
    from types import SimpleNamespace

    from spacemissionstudio.engine import propellant_budget as pb

    original = pb.altitude_trade

    def makeup(_s, spacecraft, start, *_a):
        altitude_km = spacecraft.orbit.semi_major_axis_km - pb.REQ_EARTH_M / 1e3
        return SimpleNamespace(delta_v_m_s=(400.0 if altitude_km < 450.0 else 100.0) * (2.0 if start.year == 2032 else 1.0),
                               altitude_km=altitude_km, warnings=[])

    monkeypatch.setattr(pb, "altitude_trade", lambda scenario, name, altitudes, result=None: original(
        scenario, name, altitudes, result, reentry_solver=lambda *_a: (0.0, 400.0, 0.5, []), makeup=makeup))
    path = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates" \
        / "18_leo_station_keeping.json"
    assert cli.main(["budget", str(path), "--altitudes", "400,500"]) == 0
    out = capsys.readouterr().out
    rows = [line.split() for line in out.splitlines() if line.strip().endswith(("yes", "no"))]
    assert [(r[0], r[2], r[-1]) for r in rows] == [("400km", "2032-01-01", "no"), ("500km", "2032-01-01", "yes")]
    assert "NOTE: lowest altitude whose worst launch fits the 2 kg tank: 500 km" in out


def test_budget_altitudes_parse():
    """budget's --altitudes is unset by default, empty when given bare, takes a
    comma-separated list in km and refuses an altitude below the allowed range
    (40 km)."""
    parser = cli.build_parser()
    assert parser.parse_args(["budget", "s.json"]).altitudes is None
    assert parser.parse_args(["budget", "s.json", "--altitudes"]).altitudes == []
    assert parser.parse_args(["budget", "s.json", "--altitudes", "400, 450"]).altitudes == [400.0, 450.0]
    with pytest.raises(SystemExit):
        parser.parse_args(["budget", "s.json", "--altitudes", "40"])


@pytest.mark.requires_basilisk
def test_run_reports_an_output_folder_it_cannot_write(tmp_path, capsys):
    """Audit H3: an --out-dir that sits under a file is an error the user
    sees (exit status 3), not a traceback."""
    path, blocker = tmp_path / "scenario.json", tmp_path / "a_file"
    from spacemissionstudio.schema import SimSettings

    _write_scenario(path, sim_settings=SimSettings(duration_days=0.01))  # [d]
    blocker.write_text("not a folder")
    assert cli.main(["run", str(path), "--out-dir", str(blocker / "out")]) == 3
    assert "ERROR: could not write the results" in capsys.readouterr().err


def test_run_refuses_an_output_folder_it_cannot_write_before_the_simulation(tmp_path, capsys, monkeypatch):
    """Audit R8: an --out-dir under a file, or without write access, failed
    only after the whole simulation; it is now found first, and nothing is
    simulated."""
    from spacemissionstudio.engine import service

    def no_simulation(*args, **kwargs):
        raise AssertionError("the run started")

    monkeypatch.setattr(service, "SimulationService", no_simulation)
    path, blocker = tmp_path / "scenario.json", tmp_path / "a_file"
    _write_scenario(path)
    blocker.write_text("not a folder")
    assert cli.main(["run", str(path), "--out-dir", str(blocker / "out")]) == 3
    captured = capsys.readouterr()
    assert "ERROR: could not write the results" in captured.err and "Running" not in captured.out


def test_a_run_into_a_used_folder_names_the_files_it_did_not_write(tmp_path, capsys):
    """Audit R7: a run into a folder another run had used left that run's
    files beside its own with no word; it now names them in a WARNING
    (the files are left: they may be the user's)."""
    from spacemissionstudio.schema import SimSettings

    path, out = tmp_path / "scenario.json", tmp_path / "out"
    _write_scenario(path, sim_settings=SimSettings(duration_days=0.01))  # [d]
    out.mkdir()
    (out / "old-sat.position_N.csv").write_text("an earlier run's\n")
    assert cli.main(["run", str(path), "--out-dir", str(out)]) == 0
    err = capsys.readouterr().err
    assert "also holds 1 file(s) this run did not write: old-sat.position_N.csv" in err
    assert cli.main(["run", str(path), "--out-dir", str(out)]) == 0  # its own files again: still only the one
    assert "also holds 1 file(s)" in capsys.readouterr().err


def test_ccsds_messages_larger_than_the_limit_are_refused_unread(tmp_path, capsys, monkeypatch):
    """Audit R9: ccsds-validate read a file whole; /dev/zero ran until the
    process was killed. A message larger than MAX_CCSDS_MESSAGE_BYTES
    (500 MB; 1 kB here) is refused, for import too."""
    monkeypatch.setattr(cli, "MAX_CCSDS_MESSAGE_BYTES", 1000)
    message, path = tmp_path / "big.oem", tmp_path / "scenario.json"
    message.write_text("COMMENT x\n" * 200, encoding="ascii")
    _write_scenario(path)
    assert cli.main(["ccsds-validate", str(message)]) == 1
    assert "larger than 0 MB: not a CCSDS message" in capsys.readouterr().err
    assert cli.main(["ccsds-import", str(message), str(path), "--spacecraft", "sat-1"]) == 1
    assert "larger than 0 MB" in capsys.readouterr().err


@pytest.mark.parametrize("message", ["missing.opm", "."])
def test_ccsds_import_reports_a_message_it_cannot_read(tmp_path, capsys, message):
    """Audit M12: a missing message file, or a folder, gave a traceback."""
    path = tmp_path / "scenario.json"
    _write_scenario(path)
    rc = cli.main(["ccsds-import", str(tmp_path / message), str(path), "--spacecraft", "sat-1"])
    assert rc == 1
    assert "ERROR: could not read" in capsys.readouterr().err


@pytest.mark.parametrize("stride", ["0", "-3", "x"])
def test_run_refuses_an_oem_stride_below_one(stride, capsys):
    """Audit L7: --oem-stride 0 or -3 was accepted silently."""
    with pytest.raises(SystemExit) as exited:
        cli.build_parser().parse_args(["run", "s.json", "--oem-stride", stride])
    assert exited.value.code == 2
    assert "a whole number of 1 or more" in capsys.readouterr().err


@pytest.mark.parametrize("argv", [
    ["generate-phasing-formation", "s.json", "--out", "o.json", "--chief", "c", "--follower-name", "f",
     "--along-track-km", "10", "--radial-km", "nan"],
    ["lifetime", "s.json", "--max-years", "inf"],
    ["generate-constellation", "s.json", "--out", "o.json", "--altitude-km=-inf", "--inclination-deg", "53",
     "--planes", "2", "--total-satellites", "4", "--phasing-factor", "1"],
])
def test_number_options_refuse_nan_and_infinity(argv, capsys):
    """float() accepts "nan" and "inf": every number option refuses them
    with a usage error, before they reach Basilisk (generate-phasing-formation
    --radial-km nan ended in a Basilisk AttributeError)."""
    with pytest.raises(SystemExit) as exited:
        cli.build_parser().parse_args(argv)
    assert exited.value.code == 2
    assert "a finite number" in capsys.readouterr().err


def test_budget_refuses_altitudes_with_launch_delays(capsys):
    """Audit L8: --altitudes silently overrode --launch-delays."""
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args(["budget", "s.json", "--launch-delays", "--altitudes", "400,450"])
    assert "not allowed with argument" in capsys.readouterr().err


def test_ctrl_c_and_unreported_file_errors_end_with_a_message(monkeypatch, capsys):
    """Audit L10 and L9: Ctrl-C printed a traceback (now status 130), and a
    write error a command does not report itself gave one too (status 3)."""
    def interrupted(args):
        raise KeyboardInterrupt

    def unwritable(args):
        raise PermissionError(13, "Permission denied", "out.json")

    for func, status, text in ((interrupted, 130, "Interrupted."), (unwritable, 3, "ERROR: [Errno 13] Permission")):
        monkeypatch.setattr(cli, "cmd_validate", func)
        assert cli.main(["validate", "whatever.json"]) == status
        assert text in capsys.readouterr().err


def test_an_internal_error_has_its_own_status_and_names_the_log(monkeypatch, capsys):
    """Audit R13: an unexpected exception printed a traceback and exited 1,
    the status of an invalid input (ICD-02), so a script could not tell a
    bug from a bad file. It is now one INTERNAL ERROR line naming the log
    file, which holds the traceback, and status 4."""
    import logging

    from spacemissionstudio.logging_setup import get_log_file_path

    def broken(args):
        raise RuntimeError("an engine fault")

    monkeypatch.setattr(cli, "cmd_validate", broken)
    assert cli.main(["validate", "whatever.json"]) == cli.EXIT_INTERNAL_ERROR == 4
    log = get_log_file_path()  # the test's own home (tests/conftest.py)
    err = capsys.readouterr().err
    assert "INTERNAL ERROR: RuntimeError: an engine fault" in err and str(log) in err
    assert "Traceback" not in err
    for handler in logging.getLogger().handlers:
        handler.flush()
    written = log.read_text(encoding="utf-8")
    assert "Traceback" in written and "RuntimeError: an engine fault" in written


@pytest.mark.parametrize("years", ["1e6", "-5", "0", "nan"])
def test_lifetime_refuses_a_look_ahead_outside_one_hundred_years(capsys, years):
    """Audit R6: --max-years 1e6 overflowed the date (a traceback, exit 1)
    and -5 exited 3. Like the other bounded options it is now a usage
    error (status 2) saying the range, before anything is loaded."""
    with pytest.raises(SystemExit) as exc:
        cli.main(["lifetime", "whatever.json", "--max-years", years])
    assert exc.value.code == 2
    assert "--max-years" in capsys.readouterr().err


def _save_low_orbit(path, eccentricity: float) -> None:
    """A scenario whose one orbit has a semi-major axis of 6500 km."""
    from spacemissionstudio.schema import GravityConfig, OrbitIC, Scenario, SpacecraftConfig

    Scenario(name="low", epoch_utc="2025-06-01T00:00:00", gravity=GravityConfig(central_body="earth"),
             spacecraft=[SpacecraftConfig(name="sat-1", orbit=OrbitIC(
                 type="classical_elements", semi_major_axis_km=6500.0, eccentricity=eccentricity,  # [km], [-]
                 inclination_deg=51.6, raan_deg=0.0, arg_periapsis_deg=0.0,
                 true_anomaly_deg=0.0))]).save(path)  # [deg]


def test_validate_prints_the_plausibility_warnings(tmp_path, capsys):
    """Audit L11: validate printed none of the GUI's plausibility checks; a
    perigee that re-enters within an orbit is now a WARNING line (the
    status stays 0). Until audit 2026-12 HF-01 this test used a perigee
    below the ground, which is now an error (the next test)."""
    path = tmp_path / "low.json"
    _save_low_orbit(path, 0.01)  # perigee at about 57 km  # [-]
    assert cli.main(["validate", str(path)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("OK:") and "WARNING: sat-1: perigee at" in out and "ERROR:" not in out


def test_validate_fails_an_initial_state_that_cannot_be_flown(tmp_path, capsys):
    """Audit 2026-12 HF-01: a perigee below the ground is an ERROR line, the
    first line says CHECK FAILED, and the status is 5 (it was a WARNING
    line after "OK:", status 0, so a script went on to run it)."""
    path = tmp_path / "low.json"
    _save_low_orbit(path, 0.1)  # perigee 528 km below the surface  # [-]
    assert cli.main(["validate", str(path)]) == cli.EXIT_CHECK_FAILED == 5
    out = capsys.readouterr().out
    assert out.startswith("CHECK FAILED:")
    assert "ERROR: sat-1: perigee is 528 km below Earth's surface" in out


@pytest.mark.requires_basilisk
def test_a_monte_carlo_batch_with_a_failed_run_exits_3(tmp_path, capsys, monkeypatch):
    """Audit 3.2: a batch with a failed run exited 4, which ICD-02 gives an
    internal error; a failed run is 3, as for ``run``."""
    from pathlib import Path

    from spacemissionstudio.engine import monte_carlo
    from spacemissionstudio.schema import MonteCarloConfig

    def one_run_fails(scenario, mc_config, archive_dir, **kwargs):
        Path(archive_dir).mkdir(parents=True)
        return [1]

    monkeypatch.setattr(monte_carlo, "run_monte_carlo", one_run_fails)
    path = tmp_path / "scenario.json"
    _write_scenario(path, monte_carlo=MonteCarloConfig(enabled=True, num_runs=2))
    assert cli.main(["monte-carlo", str(path), "--archive-dir", str(tmp_path / "mc")]) == 3
    assert "FAILED runs: [1]" in capsys.readouterr().err


def _write_monte_carlo_scenario(path, requirements):
    from spacemissionstudio.schema import MonteCarloConfig, MonteCarloRequirementConfig, SimSettings

    return _write_scenario(path, sim_settings=SimSettings(duration_days=60.0 / 86400.0, dynamics_task_rate_s=10.0),
                           monte_carlo=MonteCarloConfig(enabled=True, num_runs=2, requirements=[
                               MonteCarloRequirementConfig(**fields) for fields in requirements]))


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("limit_km, expected", [(0.0, 0), (1.0e6, 5)])
def test_monte_carlo_exits_5_when_a_requirement_is_not_shown_met(tmp_path, capsys, limit_km, expected):
    """Decision MC-10 (the owner's answer Q5, confirmed): a batch that ran
    but does not show a requirement with an allowed probability met exits
    5 (ICD-02, "its check did not pass"); one that shows it met exits 0.
    The command prints each outcome's range and the requirements table."""
    path = tmp_path / "scenario.json"
    _write_monte_carlo_scenario(path, [{"name": "R-ALT", "spacecraft": "sat-1", "outcome": "lowest_altitude",
                                        "at_least": limit_km, "confidence": 0.5, "max_probability": 0.9}])
    rc = cli.main(["monte-carlo", str(path), "--archive-dir", str(tmp_path / "mc")])
    out, err = capsys.readouterr()
    assert rc == expected == cli.EXIT_CHECK_FAILED * (expected == 5)
    assert "Outcomes over the runs:" in out and "sat-1 lowest altitude" in out
    assert "Requirements (monte_carlo.probability_bound: clopper_pearson" in out
    row = next(line for line in out.splitlines() if line.strip().startswith("R-ALT"))
    if expected == 0:
        assert row.rstrip().endswith("met") and "NOT SHOWN MET" not in err
    else:
        assert row.rstrip().endswith("not shown") and "NOT SHOWN MET: R-ALT" in err


@pytest.mark.requires_basilisk
def test_a_failed_run_exits_3_before_a_requirement_exits_5(tmp_path, capsys, monkeypatch):
    """A failed run (3) comes first: the requirement, not shown met as the
    crashed run counts against it, does not change the status (MC-10)."""
    from spacemissionstudio.engine import monte_carlo

    real = monte_carlo._execute_sim
    calls = []

    def second_run_crashes(sim, allow_scripts=False):
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError("forced crash")
        return real(sim, allow_scripts=allow_scripts)

    monkeypatch.setattr(monte_carlo, "_execute_sim", second_run_crashes)
    path = tmp_path / "scenario.json"
    _write_monte_carlo_scenario(path, [{"name": "R-ALT", "spacecraft": "sat-1", "outcome": "lowest_altitude",
                                        "at_least": 0.0, "confidence": 0.5, "max_probability": 0.1}])
    assert cli.main(["monte-carlo", str(path), "--archive-dir", str(tmp_path / "mc")]) == 3
    out, err = capsys.readouterr()
    assert "FAILED runs: [1]" in err and "NOT SHOWN MET" not in err
    row = next(line for line in out.splitlines() if line.strip().startswith("R-ALT"))
    assert row.split("at least 0 km")[1].split()[:3] == ["2", "1", "1"]  # evaluated, not met, of which crashed


@pytest.mark.requires_basilisk
def test_monte_carlo_case_runs_one_case_again_and_writes_what_run_writes(tmp_path, capsys):
    """Monte Carlo plan A3: --case N runs case N of the batch in
    --archive-dir again and writes what run --out-dir writes; its
    provenance.json names the batch and the case. The batch folder is not
    changed."""
    import json

    from spacemissionstudio import output_provenance

    path = tmp_path / "scenario.json"
    scenario = _write_monte_carlo_scenario(path, [])
    archive = tmp_path / "mc"
    assert cli.main(["monte-carlo", str(path), "--archive-dir", str(archive)]) == 0
    before = sorted(entry.name for entry in archive.iterdir())
    capsys.readouterr()
    out_dir = tmp_path / "case1"
    rc = cli.main(["monte-carlo", str(path), "--archive-dir", str(archive), "--case", "1", "--out-dir", str(out_dir)])
    out, err = capsys.readouterr()
    assert rc == 0, err
    assert "Running case 1 of the Monte Carlo batch" in out and "Case 1 ran again" in out
    assert {"provenance.json", cli.SCENARIO_AS_RUN, "sat-1.position_N.csv"} <= {p.name for p in out_dir.iterdir()}
    record = json.loads((out_dir / "provenance.json").read_text())
    assert record["monte_carlo_case"]["case"] == 1
    assert record["monte_carlo_case"]["archive_dir"] == str(archive.resolve())
    assert record["monte_carlo_case"]["scenario_sha256"] == output_provenance.scenario_sha256(scenario)
    assert record["scenario_file"] == "scenario.json"  # the file as read, as run records it
    assert sorted(entry.name for entry in archive.iterdir()) == before


@pytest.mark.requires_basilisk
def test_monte_carlo_case_of_a_changed_scenario_exits_1_naming_both_hashes(tmp_path, capsys):
    """Decision MC-17: the scenario changed since the batch, so the case is
    refused (exit 1, an input error); the message names both hashes and
    says to open the batch's own scenario. A case the batch does not have
    is refused the same way. Nothing is written."""
    from spacemissionstudio import output_provenance
    from spacemissionstudio.schema import load_scenario

    path = tmp_path / "scenario.json"
    _write_monte_carlo_scenario(path, [])
    archive = tmp_path / "mc"
    assert cli.main(["monte-carlo", str(path), "--archive-dir", str(archive)]) == 0
    batch_digest = output_provenance.scenario_sha256(load_scenario(path))
    assert cli.main(["monte-carlo", str(path), "--archive-dir", str(archive), "--case", "2",
                     "--out-dir", str(tmp_path / "none")]) == 1
    assert "the batch has no case 2: its cases are 0 to 1" in capsys.readouterr().err
    changed = _write_monte_carlo_scenario(path, [])
    changed.spacecraft[0].dry_mass_kg += 1.0  # [kg]
    changed.save(path)
    capsys.readouterr()
    assert cli.main(["monte-carlo", str(path), "--archive-dir", str(archive), "--case", "0",
                     "--out-dir", str(tmp_path / "case0")]) == 1
    err = capsys.readouterr().err
    assert batch_digest in err and output_provenance.scenario_sha256(load_scenario(path)) in err
    assert "Open the batch's own scenario (scenario.json)" in err
    assert not (tmp_path / "case0").exists()


def test_monte_carlo_out_dir_needs_case_and_case_refuses_overwrite(tmp_path, capsys):
    """--out-dir belongs to --case, and --case changes nothing in the batch
    folder, so --overwrite with it is refused: usage errors (2, ICD-02),
    before anything is read. --case is a whole number of 0 or more."""
    path = tmp_path / "scenario.json"
    assert cli.main(["monte-carlo", str(path), "--out-dir", str(tmp_path / "out")]) == 2
    assert "--out-dir is where --case writes its run" in capsys.readouterr().err
    assert cli.main(["monte-carlo", str(path), "--case", "0", "--overwrite"]) == 2
    assert "--overwrite is for a new batch" in capsys.readouterr().err
    with pytest.raises(SystemExit) as usage:
        cli.main(["monte-carlo", str(path), "--case", "-1"])
    assert usage.value.code == 2 and "a whole number of 0 or more" in capsys.readouterr().err


@pytest.mark.requires_basilisk
def test_runs_and_processes_change_this_batch_only_and_are_recorded(tmp_path, capsys):
    """Monte Carlo plan B7 (decision MC-33): --runs and --processes override
    the scenario's monte_carlo.num_runs and thread_count for this batch
    only. The batch runs that many cases; archive.provenance.json records
    both values of each; the scenario file is byte for byte as before, and
    its hash is the batch's (so Run this case still matches it). --report
    and --csv write the report and the Runs table after the batch."""
    import json

    from spacemissionstudio import output_provenance
    from spacemissionstudio.engine import monte_carlo_report, monte_carlo_results
    from spacemissionstudio.schema import load_scenario

    path = tmp_path / "scenario.json"
    _write_monte_carlo_scenario(path, [])  # num_runs 2, thread_count 1
    before = path.read_bytes()
    archive = tmp_path / "mc"
    rc = cli.main(["monte-carlo", str(path), "--archive-dir", str(archive), "--runs", "3", "--processes", "2",
                   "--report", str(tmp_path / "report.json"), "--csv", str(tmp_path / "runs.csv")])
    out, err = capsys.readouterr()
    assert rc == 0, err
    assert path.read_bytes() == before
    assert "--runs 3: for this batch only (the scenario file has monte_carlo.num_runs 2" in out
    assert "--processes 2: for this batch only (the scenario file has monte_carlo.thread_count 1" in out
    batch = monte_carlo_results.load(archive)
    assert len(batch.runs) + len(batch.failed) == 3
    record = json.loads((archive / "archive.provenance.json").read_text(encoding="utf-8"))
    settings = record["monte_carlo_settings"]
    assert (settings["num_runs"], settings["thread_count"]) == (3, 2)
    assert settings["overrides"] == {"num_runs": {"scenario": 2, "batch": 3},
                                     "thread_count": {"scenario": 1, "batch": 2}}
    assert record["scenario_sha256"] == output_provenance.scenario_sha256(load_scenario(path))
    report = monte_carlo_report.load(tmp_path / "report.json")
    assert report["settings"]["runs_requested"] == 3 and report["settings"]["overrides"] == settings["overrides"]
    assert (tmp_path / "runs.csv").is_file() and (tmp_path / "runs.csv.provenance.json").is_file()
    assert "Outcome statistics (monte_carlo.percentile_method: linear" in out
    capsys.readouterr()
    assert cli.main(["monte-carlo", str(path), "--archive-dir", str(tmp_path / "mc2")]) == 0
    record = json.loads((tmp_path / "mc2" / "archive.provenance.json").read_text(encoding="utf-8"))
    assert record["monte_carlo_settings"]["num_runs"] == 2 and record["monte_carlo_settings"]["overrides"] == {}
    assert "for this batch only" not in capsys.readouterr().out
    assert path.read_bytes() == before


def _save_summary(folder, requirements=()):
    """A synthetic orbit batch of 4 runs saved as a batch does (no
    Basilisk): Cd drawn, the lowest altitude 398 + k km."""
    import math

    import numpy as np

    from spacemissionstudio.engine import monte_carlo_results as mcr

    radius, rate = 6778.0e3, math.sqrt(3.986004415e14 / 6778.0e3 ** 3)  # [m], [rad/s]
    t = np.linspace(0.0, 600.0, 5)  # [s]
    u = rate * t[None, :] + np.arange(4)[:, None] * 1e-4
    r = np.stack([radius * np.cos(u), radius * np.sin(u), np.zeros_like(u)], axis=-1)
    v = np.stack([-radius * rate * np.sin(u), radius * rate * np.cos(u), np.zeros_like(u)], axis=-1)
    batch = mcr.MonteCarloBatch("summary batch", "earth", t, [0, 1, 2, 3], [], {"sat-1": r}, {"sat-1": v},
                                [{"sat-1 drag coefficient [-]": 2.2 + 0.2 * k} for k in range(4)],
                                outcomes=[{"sat-1.lowest_altitude": 398.0 + k} for k in range(4)],
                                outcome_units={"sat-1.lowest_altitude": "km"}, requirements=list(requirements))
    mcr.save(batch, folder)
    return batch


def test_summarize_prints_an_earlier_batch_and_writes_its_runs_table(tmp_path, capsys, monkeypatch):
    """Monte Carlo plan B7: --summarize DIR runs nothing. It prints what a
    batch prints (summary, outcomes, statistics, the strongest
    correlations), writes the Runs table (by default monte_carlo_runs.csv
    in the working folder, else --csv) and, with --report, the report. The
    batch folder is byte for byte as before."""
    from spacemissionstudio.engine import monte_carlo_report, monte_carlo_results

    folder = tmp_path / "mc"
    batch = _save_summary(folder)
    before = {entry.name: entry.read_bytes() for entry in folder.iterdir()}
    monkeypatch.chdir(tmp_path)
    assert cli.main(["monte-carlo", "--summarize", str(folder)]) == 0
    out = capsys.readouterr().out
    assert "nothing is run" in out and "4 run(s) summarized" in out
    assert "Outcome statistics (monte_carlo.percentile_method: linear" in out
    assert "Sensitivity (monte_carlo.sensitivity_measure: spearman; the 4 strongest of 4 pairs" in out
    rows = (tmp_path / "monte_carlo_runs.csv").read_text(encoding="utf-8").splitlines()
    assert rows[0].split(",") == monte_carlo_results.run_table(batch, outcomes=True)[0] and len(rows) == 5
    assert cli.main(["monte-carlo", "--summarize", str(folder), "--csv", str(tmp_path / "runs.csv"),
                     "--report", str(tmp_path / "report.md")]) == 0
    assert (tmp_path / "runs.csv").read_text(encoding="utf-8") == (tmp_path / "monte_carlo_runs.csv").read_text(
        encoding="utf-8")
    assert (tmp_path / "report.md").read_text(encoding="utf-8").startswith("# Monte Carlo report: summary batch")
    assert cli.main(["monte-carlo", "--summarize", str(folder), "--report", str(tmp_path / "report.json")]) == 0
    assert monte_carlo_report.load(tmp_path / "report.json")["batch"]["scenario_name"] == "summary batch"
    assert {entry.name: entry.read_bytes() for entry in folder.iterdir()} == before


def test_summarize_exits_5_for_a_requirement_not_shown_met_and_1_without_a_batch(tmp_path, capsys):
    """The check, as after the batch (decision MC-10): a requirement with an
    allowed probability not shown met exits 5; one shown met exits 0. A
    folder without a summary is an input error (1)."""
    met = {"name": "R-LOW", "spacecraft": "sat-1", "outcome": "lowest_altitude", "at_least": 300.0, "at_most": None,
           "confidence": 0.5, "max_probability": 0.9}
    _save_summary(tmp_path / "met", [met])
    assert cli.main(["monte-carlo", "--summarize", str(tmp_path / "met"), "--csv", str(tmp_path / "a.csv")]) == 0
    _save_summary(tmp_path / "not", [dict(met, at_least=500.0)])
    assert cli.main(["monte-carlo", "--summarize", str(tmp_path / "not"), "--csv",
                     str(tmp_path / "b.csv")]) == cli.EXIT_CHECK_FAILED
    out, err = capsys.readouterr()
    assert "NOT SHOWN MET: R-LOW" in err and (tmp_path / "b.csv").is_file()
    (tmp_path / "empty").mkdir()
    assert cli.main(["monte-carlo", "--summarize", str(tmp_path / "empty")]) == 1
    assert "has no Monte Carlo results" in capsys.readouterr().err


@pytest.mark.parametrize("argv, message", [
    (["scenario.json", "--summarize", "mc"], "give no scenario with it"),
    (["--summarize", "mc", "--runs", "5"], "--runs cannot go with it"),
    (["--summarize", "mc", "--processes", "2", "--overwrite"], "--processes, --overwrite cannot go with it"),
    (["--summarize", "mc", "--case", "1"], "--case cannot go with it"),
    ([], "give the scenario file, or --summarize DIR"),
    (["scenario.json", "--case", "0", "--report", "r.md"], "--report are for a batch"),
    (["scenario.json", "--case", "0", "--runs", "4"], "--runs are for a batch"),
    (["scenario.json", "--report", "report.txt"], "a .json or a .md file"),
])
def test_monte_carlo_flags_that_do_not_go_together_are_usage_errors(tmp_path, capsys, monkeypatch, argv, message):
    """Usage errors (2, ICD-02), said before anything is read or run: the
    scenario file is not even opened."""
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    assert cli.main(["monte-carlo"] + argv) == 2
    assert message in capsys.readouterr().err
    assert not any(work.iterdir())


@pytest.mark.parametrize("flag, value", [("--runs", "0"), ("--runs", "100001"), ("--processes", "0"),
                                         ("--processes", "257"), ("--runs", "2.5")])
def test_runs_and_processes_keep_the_scenario_files_limits(capsys, flag, value):
    """--runs from 1 to 100 000 and --processes from 1 to 256, as the
    scenario file's monte_carlo.num_runs and thread_count."""
    with pytest.raises(SystemExit) as usage:
        cli.main(["monte-carlo", "scenario.json", flag, value])
    assert usage.value.code == 2 and "a whole number from 1 to" in capsys.readouterr().err


@pytest.mark.requires_basilisk
def test_kernels_status_with_a_missing_kernel_exits_2(capsys, monkeypatch):
    """Audit 3.2: a missing support-data file is a missing component (2 in
    ICD-02), not an input error (1, as in 1.3.1 and earlier)."""
    from types import SimpleNamespace

    from spacemissionstudio.engine import kernels

    monkeypatch.setattr(kernels, "ensure_kernels", lambda: [
        SimpleNamespace(filename="de430.bsp", available=False, error="not downloaded", path=None, modified_utc=None)])
    assert cli.main(["kernels-status"]) == 2
    assert "FAIL  de430.bsp: not downloaded" in capsys.readouterr().out


@pytest.mark.requires_basilisk
@pytest.mark.requires_basilisk
def test_validate_and_run_say_what_loading_an_older_file_changed(tmp_path, capsys):
    """Transparency audit, Phase 2c: an older file was brought up to date
    silently. ``validate`` lists each value its migration changed, and the
    run's provenance records them (``scenario_file_migrations``); the
    run's effective configuration names the defaults it applied."""
    from spacemissionstudio.schema import SimSettings

    path = tmp_path / "old.json"
    data = _write_scenario(path, sim_settings=SimSettings(duration_days=0.01)).to_dict()  # [day]
    data["schema_version"] = 1
    data["space_weather"]["source"] = "celestrak"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert cli.main(["validate", str(path)]) == 0
    out = capsys.readouterr().out
    assert "MIGRATED: schema 1 -> 2: space_weather.source 'celestrak' -> 'synthetic'" in out
    assert "MIGRATED: schema 2 -> 3: space_weather.source 'synthetic' -> 'bundled'" in out
    assert cli.main(["run", str(path), "--out-dir", str(tmp_path / "out")]) == 0
    record = json.loads((tmp_path / "out" / "provenance.json").read_text())
    assert [(c["step"], c["path"]) for c in record["scenario_file_migrations"]] == [
        ("1 -> 2", "space_weather.source"), ("2 -> 3", "space_weather.source")]
    assert "effective_defaults" in record and record["effective_config_note"]


def test_validate_sums_up_retired_fields_in_one_line(tmp_path, capsys):
    """A file saved by an earlier version holds fields this version no
    longer has (four per spacecraft, one per 3D model). ``validate``
    sums them up in one line, not one line per field."""
    from spacemissionstudio.schema.migrations import RETIRED_SPACECRAFT_FIELDS

    path = tmp_path / "old.json"
    data = _write_scenario(path).to_dict()
    for sc in data["spacecraft"]:
        sc.update({name: None for name in RETIRED_SPACECRAFT_FIELDS})
    path.write_text(json.dumps(data), encoding="utf-8")
    assert cli.main(["validate", str(path)]) == 0
    lines = [line for line in capsys.readouterr().out.splitlines() if line.startswith("MIGRATED")]
    count = len(data["spacecraft"]) * len(RETIRED_SPACECRAFT_FIELDS)
    assert lines == [f"MIGRATED: schema retired fields: {count} field(s) this version no longer uses removed"]


def test_run_keeps_the_scenario_as_run_and_the_file_it_came_from(tmp_path, capsys):
    """Transparency audit 2a, 2b, 2f: the output folder holds the scenario
    as run (scenario_as_run.json), whose canonical hash is the provenance's
    scenario_sha256; the provenance names the file the run was loaded from
    and the SHA-256 of its bytes, and lists the run's warnings. Running the
    scenario as run again runs the same scenario."""
    import hashlib

    from spacemissionstudio.schema import SimSettings

    path = tmp_path / "scenario.json"
    scenario = _write_scenario(path, sim_settings=SimSettings(duration_days=0.01))  # [day]
    path.write_text(json.dumps(scenario.to_dict(), indent=4), encoding="utf-8")  # other bytes, same scenario
    assert cli.main(["run", str(path), "--out-dir", str(tmp_path / "out")]) == 0
    record = json.loads((tmp_path / "out" / "provenance.json").read_text())
    as_run = tmp_path / "out" / "scenario_as_run.json"
    assert "scenario as run" in capsys.readouterr().out
    assert record["scenario_file"] == "scenario.json"
    assert record["scenario_file_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    canonical = hashlib.sha256(json.dumps(json.loads(as_run.read_text()), sort_keys=True).encode()).hexdigest()
    assert canonical == record["scenario_sha256"] != record["scenario_file_sha256"]
    assert isinstance(record["run_warnings"], list)
    assert cli.main(["run", str(as_run), "--out-dir", str(tmp_path / "again")]) == 0
    again = json.loads((tmp_path / "again" / "provenance.json").read_text())
    assert again["scenario_sha256"] == record["scenario_sha256"]


def test_assumptions_marks_the_values_a_margin_policy_sets(tmp_path, capsys):
    """Transparency plan, Phase 6b: with AD10's summary table as the margin
    policy, ``assumptions --changed`` lists the policy (CHANGED) and the two
    margins it sets (SET BY), with the defaults they replace."""
    project = tmp_path / "project.yaml"
    project.write_text("parameters:\n  propellant_budget.margin_policy: ad10_summary_table\n", encoding="utf-8")
    path = tmp_path / "s.json"
    _write_scenario(path, config_file="project.yaml")
    assert cli.main(["assumptions", str(path), "--changed", "--area", "propellant_budget"]) == 0
    out = capsys.readouterr().out
    assert "propellant_budget.margin_policy" in out and "CHANGED (default ad10_equations)" in out
    residual = next(line for line in out.splitlines() if "residual_fraction" in line)
    assert "0.1 " in residual and "SET BY propellant_budget.margin_policy: ad10_summary_table (default 0.01)" in residual
    assert "uncertainty_fraction" in out and "cam_count_factor" not in out


def _project_folder(tmp_path):
    import shutil
    from pathlib import Path

    import spacemissionstudio

    templates = Path(spacemissionstudio.__file__).resolve().parent / "scenarios" / "templates"
    folder = tmp_path / "mission"
    folder.mkdir()
    for name in ("01_two_body_circular_orbit.json", "02_elliptical_orbit_with_perturbations.json"):
        shutil.copy2(templates / name, folder / name)
    return folder


def test_project_export_and_import_round_trip(tmp_path, capsys):
    """PROJ-03: ``project export FOLDER`` writes FOLDER/<name>.smsproj and
    says what it wrote; ``project import FILE FOLDER`` reads it into a new
    folder and says how many scenarios came in. Both exit with 0."""
    folder = _project_folder(tmp_path)
    assert cli.main(["project", "export", str(folder)]) == 0
    archive = folder / "mission.smsproj"
    assert archive.is_file()
    assert f"Wrote {archive}: 2 scenarios, 2 files." in capsys.readouterr().out
    target = tmp_path / "copy"
    assert cli.main(["project", "import", str(archive), str(target)]) == 0
    assert f"Imported 2 scenarios (2 files) into {target}." in capsys.readouterr().out
    for name in ("01_two_body_circular_orbit.json", "02_elliptical_orbit_with_perturbations.json"):
        assert (target / name).read_bytes() == (folder / name).read_bytes()


def test_project_export_takes_out_and_results(tmp_path, capsys):
    """``--out`` names the file; ``--results`` asks for the last runs (none
    saved here, so none goes in)."""
    folder = _project_folder(tmp_path)
    out = tmp_path / "elsewhere.smsproj"
    assert cli.main(["project", "export", str(folder), "--out", str(out), "--results"]) == 0
    assert out.is_file() and f"Wrote {out}: 2 scenarios, 2 files, the last run of" in capsys.readouterr().out


def test_project_refusals_exit_with_1_and_write_nothing(tmp_path, capsys):
    """A folder without a scenario, and a project file with a changed
    byte: ERROR on standard error, exit status 1, nothing written."""
    import zipfile

    (tmp_path / "empty").mkdir()
    assert cli.main(["project", "export", str(tmp_path / "empty")]) == 1
    assert "ERROR:" in capsys.readouterr().err and list((tmp_path / "empty").iterdir()) == []
    folder = _project_folder(tmp_path)
    assert cli.main(["project", "export", str(folder)]) == 0
    capsys.readouterr()
    changed = tmp_path / "changed.smsproj"
    with zipfile.ZipFile(folder / "mission.smsproj") as zin, zipfile.ZipFile(changed, "w") as zout:
        for info in zin.infolist():
            data = zin.read(info)
            zout.writestr(info.filename, data.replace(b"circular", b"Circular") if info.filename.endswith(".json")
                          and info.filename != "manifest.json" else data)
    target = tmp_path / "copy"
    assert cli.main(["project", "import", str(changed), str(target)]) == 1
    assert "does not match its SHA-256" in capsys.readouterr().err
    assert list(target.iterdir()) == []


@pytest.mark.parametrize("argv, message", [
    (["--summarize", "mc", "--add-cases", "2"], "--add-cases cannot go with it"),
    (["scenario.json", "--add-cases", "2", "--runs", "4"], "--runs cannot go with it"),
    (["scenario.json", "--add-cases", "2", "--case", "0"], "--case cannot go with it"),
    (["scenario.json", "--add-cases", "2", "--overwrite"], "--overwrite cannot go with it"),
])
def test_add_cases_with_flags_that_do_not_go_with_it_is_a_usage_error(tmp_path, capsys, monkeypatch, argv, message):
    """--add-cases (decision MC-49) adds to the batch in --archive-dir: a
    batch size or one case is a usage error (2), said before anything is read."""
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    assert cli.main(["monte-carlo"] + argv) == 2
    assert message in capsys.readouterr().err
    assert not any(work.iterdir())


@pytest.mark.requires_basilisk
def test_add_cases_grows_the_batch_and_prints_the_convergence(tmp_path, capsys):
    """Monte Carlo plan C3 (decision MC-49): --add-cases 2 runs cases 2 and 3
    of the two-case batch in --archive-dir, prints the bigger batch with
    the convergence of its requirement (now shown met), and leaves the scenario file as it
    was. A folder without a batch is refused (1)."""
    from spacemissionstudio.engine import monte_carlo_results

    path = tmp_path / "scenario.json"
    _write_monte_carlo_scenario(path, [{"name": "R-ALT", "spacecraft": "sat-1", "outcome": "lowest_altitude",
                                        "at_least": 0.0, "confidence": 0.9, "max_probability": 0.5}])  # [km]
    before = path.read_bytes()
    archive = tmp_path / "mc"
    # Two cases bound the probability at 0.68 (> 0.5, exit 5); four at 0.44: shown met.
    assert cli.main(["monte-carlo", str(path), "--archive-dir", str(archive)]) == cli.EXIT_CHECK_FAILED
    capsys.readouterr()
    rc = cli.main(["monte-carlo", str(path), "--archive-dir", str(archive), "--add-cases", "2"])
    out, err = capsys.readouterr()
    assert rc == 0, err
    assert "Adding 2 case(s) to the batch of 2" in out and "Convergence" in out and "Runs to show met" in out
    assert "All 4 run(s) succeeded." in out
    assert monte_carlo_results.load(archive).runs == [0, 1, 2, 3]
    assert path.read_bytes() == before
    assert cli.main(["monte-carlo", str(path), "--archive-dir", str(tmp_path / "none"), "--add-cases", "1"]) == 1
    assert "no Monte Carlo batch" in capsys.readouterr().err


@pytest.mark.requires_basilisk
def test_add_cases_to_a_batch_without_its_summary_is_refused_with_status_1(tmp_path, capsys):
    """Audit 2026-12 BLD-01: a batch without the summary that holds its
    cases (a batch from an older version) cannot take cases. The manual
    gives status 1 for a batch that cannot take cases; nothing runs."""
    from spacemissionstudio.engine import monte_carlo_results

    path = tmp_path / "scenario.json"
    _write_monte_carlo_scenario(path, [])
    archive = tmp_path / "mc"
    assert cli.main(["monte-carlo", str(path), "--archive-dir", str(archive)]) == 0
    (archive / monte_carlo_results.SUMMARY_JSON).unlink()
    names = sorted(p.name for p in archive.iterdir())
    capsys.readouterr()
    assert cli.main(["monte-carlo", str(path), "--archive-dir", str(archive), "--add-cases", "1"]) == 1
    assert "with its summary" in capsys.readouterr().err
    assert sorted(p.name for p in archive.iterdir()) == names


# --- spacemissionstudio pipeline and pipeline.json (slice TR-R2-12) ---------

def _template(prefix: str):
    from pathlib import Path

    folder = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"
    return next(folder.glob(f"{prefix}*.json"))


def _pipeline(capsys, prefix: str, kind: str) -> str:
    assert cli.main(["pipeline", str(_template(prefix)), "--format", kind]) == 0
    return capsys.readouterr().out


@pytest.mark.requires_basilisk
def test_pipeline_prints_the_modules_in_execution_order_as_text(capsys):
    """``pipeline`` builds template 01 without a run and prints the
    summary, the task, a row for each module in execution order (index,
    owner, device, tag, class, task, rate, priority, inputs and outputs),
    the connections and the inputs without a source module."""
    out = _pipeline(capsys, "01_", "text")
    lines = out.splitlines()
    assert lines[0].startswith("Pipeline of '01 - ") and "3 modules in 1 task(s), 1 spacecraft" in lines[0]
    header = next(index for index, line in enumerate(lines) if line.split()[:2] == ["#", "Spacecraft"])
    rows = [line.split() for line in lines[header + 1:header + 4]]
    assert [(row[0], row[1], row[3], row[4], row[5]) for row in rows] == [
        ("0", "shared", "SpiceInterfaceData", "SpiceInterface", "dynTask"),
        ("1", "shared", "midStepOrientation_earth", "MidStepPlanetOrientation", "dynTask"),
        ("2", "sat-1", "sat-1", "Spacecraft", "dynTask")]
    assert rows[2][2] == "hub"
    assert "Connections (2):" in out
    assert "  midStepOrientation_earth.planetOutMsg -> sat-1.gravField.gravBodies[0].planetBodyInMsg" in out
    assert "Inputs without a source module (1):\n  SpiceInterfaceData.epochInMsg" in out


@pytest.mark.requires_basilisk
def test_pipeline_json_is_the_documented_record_with_owners_and_the_journal(capsys):
    """``--format json`` prints one JSON object that follows
    ``pipeline_export.SCHEMA`` (format 1): template 14's modules in
    execution order with their spacecraft, device and flight software
    mark; the task; connections and unresolved inputs between modules of
    the record; the counts; and the build journal (the hub's mass)."""
    from spacemissionstudio.engine import pipeline_export

    record = json.loads(_pipeline(capsys, "14_", "json"))
    assert pipeline_export.problems(record) == []
    assert record["pipeline_format"] == 1 and record["spacecraft"] == ["sat-1"]
    modules = record["modules"]
    assert [m["index"] for m in modules] == sorted(m["index"] for m in modules)
    by_key = {m["key"]: m for m in modules}
    assert (by_key["sat-1"]["spacecraft"], by_key["sat-1"]["device"]) == ("sat-1", "hub")
    assert by_key["sat-1_mrpFeedback"]["flight_software"] and not by_key["sat-1"]["flight_software"]
    assert by_key["eclipse"]["shared"]
    assert record["tasks"] == [{"name": "dynTask", "process": "dynProcess", "process_priority": 100, "priority": -1,
                                "period_s": 1.0, "rate_hz": 1.0, "modules": len(modules)}]
    for connection in record["connections"]:
        assert connection["source"][0] in by_key and connection["target"][0] in by_key
    assert {"source": ["sat-1_mrpFeedback", "cmdTorqueOutMsg"], "target": ["sat-1_rwMotorTorque", "vehControlInMsg"],
            "payload": "CmdTorqueBodyMsgPayload"} in record["connections"]
    assert ["sat-1_mrpFeedback", "vehConfigInMsg"] in record["unresolved"]
    assert record["summary"] == {"modules": len(modules), "tasks": 1, "spacecraft": 1, "flight_software": 4,
                                 "connections": len(record["connections"]),
                                 "unresolved": len(record["unresolved"])}
    assert any(e["module"] == "sat-1" and e["attribute"] == "hub.mHub" and e["unit"] == "kg"
               for e in record["journal"])


@pytest.mark.requires_basilisk
def test_pipeline_dot_is_a_digraph_with_a_cluster_per_spacecraft_and_an_edge_per_connection(capsys):
    """``--format dot`` prints a Graphviz digraph (text; Graphviz is not
    needed): each module a node, the spacecraft's modules in its cluster,
    flight software rounded, each connection an edge, and each input
    without a source module a dashed edge from "(no module)"."""
    out = _pipeline(capsys, "14_", "dot")
    lines = out.splitlines()
    assert lines[0] == "digraph pipeline {" and lines[-1] == "}"
    assert out.count("{") == out.count("}")
    assert '  subgraph "cluster_1" {' in lines and '    label="sat-1";' in lines
    assert any(line.startswith('    "sat-1_mrpFeedback" [label="sat-1_mrpFeedback\\nmrpFeedback\\n')
               and line.endswith(", style=rounded];") for line in lines)
    assert any(line.startswith('  "sat-1_mrpFeedback" -> "sat-1_rwMotorTorque" [label="cmdTorqueOutMsg"')
               for line in lines)
    assert '  "(no module)" -> "sat-1_mrpFeedback" [label="vehConfigInMsg", style=dashed];' in lines
    # Not an exact count: Basilisk's graph lists the eclipse's positionInMsgs[0] link only at the first call in
    # a process (decision TR-91); test_pipeline_dot_has_an_edge_for_each_connection counts the edges.


def test_pipeline_dot_has_an_edge_for_each_connection():
    """``pipeline_export.dot`` of a record made by hand (no Basilisk): one
    edge for each connection, one dashed edge for each input without a
    source module, a cluster only for a spacecraft, and quotes and
    backslashes in names escaped."""
    from types import SimpleNamespace

    from spacemissionstudio.engine import pipeline_export

    def module(key, index, outputs=(), inputs=()):
        return {"key": key, "tag": key, "class": "C", "class_module": "m", "process": "p", "process_priority": 0,
                "task": "t", "task_priority": 0, "task_period_s": 0.5, "rate_hz": 2.0, "priority": -index,
                "index": index, "inputs": list(inputs), "outputs": list(outputs),
                "payloads": dict.fromkeys(list(inputs) + list(outputs), "XMsgPayload")}

    found = {"modules": {"eclipse": module("eclipse", 0, ["out"], ["in"]),
                         'sc"1': module('sc"1', 1, ["out"], ["in", "cfg"]),
                         'sc"1_nav\\x': module('sc"1_nav\\x', 2, [], ["in"])},
             "connections": [{"source": ["eclipse", "out"], "target": ['sc"1', "in"], "payload": "XMsgPayload"},
                             {"source": ['sc"1', "out"], "target": ['sc"1_nav\\x', "in"], "payload": "XMsgPayload"},
                             {"source": ['sc"1', "out"], "target": ["eclipse", "in"], "payload": "XMsgPayload"}],
             "unresolved": [['sc"1', "cfg"]]}
    record = pipeline_export.build(found, SimpleNamespace(name="hand made", spacecraft=[SimpleNamespace(name='sc"1')]))
    assert pipeline_export.problems(record) == []
    assert record["summary"] == {"modules": 3, "tasks": 1, "spacecraft": 1, "flight_software": 0, "connections": 3,
                                 "unresolved": 1}
    lines = pipeline_export.dot(record).splitlines()
    edges = [line for line in lines if " -> " in line]
    assert len(edges) == 4 and sum("style=dashed" in line for line in edges) == 1
    assert '  "sc\\"1" -> "sc\\"1_nav\\\\x" [label="out", tooltip="out -> in (XMsgPayload)"];' in lines
    assert sum(line.startswith("  subgraph ") for line in lines) == 1
    assert '    label="sc\\"1";' in lines
    assert pipeline_export.render(record, "json") == pipeline_export.json_text(record)
    with pytest.raises(ValueError, match="unknown pipeline format"):
        pipeline_export.render(record, "svg")


def test_pipeline_refuses_an_unknown_format_and_an_invalid_scenario(tmp_path, capsys):
    """``--format`` takes text, json or dot (usage error, 2); an invalid
    scenario file exits 1, as ``validate`` and ``run`` do."""
    with pytest.raises(SystemExit) as stopped:
        cli.main(["pipeline", "scenario.json", "--format", "svg"])
    assert stopped.value.code == 2
    path = tmp_path / "bad.json"
    path.write_text("{not json")
    assert cli.main(["pipeline", str(path)]) == 1
    assert "INVALID" in capsys.readouterr().err


@pytest.mark.usefixtures("basilisk_unavailable")
def test_pipeline_without_basilisk_reports_clear_error(tmp_path, capsys):
    """Without Basilisk, pipeline exits 2 saying Basilisk is not installed."""
    path = tmp_path / "scenario.json"
    _write_scenario(path)
    assert cli.main(["pipeline", str(path)]) == 2
    assert "Basilisk is not installed" in capsys.readouterr().err


@pytest.mark.requires_basilisk
def test_a_run_writes_pipeline_json_and_logs_the_build_summary(tmp_path, capsys, caplog):
    """``run --out-dir`` writes ``pipeline.json`` beside ``trace.json``:
    the record of ``pipeline --format json``. Since TR-99 the command-line
    run keeps the build journal (the lineage's configured_by), so the
    record holds it too (TR-97: null only when the build kept none). The
    service logs the build summary once at INFO (Run > Log), made from the
    same record."""
    import logging

    from spacemissionstudio.engine import pipeline_export
    from spacemissionstudio.schema import SimSettings

    path, out = tmp_path / "scenario.json", tmp_path / "out"
    _write_scenario(path, sim_settings=SimSettings(duration_days=0.01))  # [d]
    caplog.set_level(logging.INFO, logger="spacemissionstudio.engine.service")
    assert cli.main(["run", str(path), "--out-dir", str(out)]) == 0
    assert f"  pipeline: {out / 'pipeline.json'}" in capsys.readouterr().out
    record = json.loads((out / "pipeline.json").read_text(encoding="utf-8"))
    assert pipeline_export.problems(record) == []
    assert record["scenario"] == "cli test scenario"
    journal = record["journal"]
    assert isinstance(journal, list) and journal
    assert {"module": "gravBody.earth", "attribute": "isCentralBody"}.items() <= next(
        e for e in journal if e["attribute"] == "isCentralBody").items()
    assert [m["key"] for m in record["modules"]][-1] == "sat-1"
    summaries = [r for r in caplog.records if r.name == "spacemissionstudio.engine.service"
                 and r.getMessage().startswith("Built ")]
    assert len(summaries) == 1 and summaries[0].levelno == logging.INFO
    assert summaries[0].getMessage() == pipeline_export.summary_line(record)
    assert "modules in 1 task(s), 1 spacecraft" in summaries[0].getMessage()
    assert "tasks: dynTask " in summaries[0].getMessage() and "modules: shared " in summaries[0].getMessage()


@pytest.mark.requires_basilisk
def test_a_run_whose_results_are_affected_exits_6(tmp_path, capsys):
    """Audit 2026-12 HF-01: a run that re-entered at its start (a semi-major
    axis of 550 km, an altitude typed in its place) exited 0, so a script
    went on with its zeros. It now writes its files as before, says
    RESULTS AFFECTED and exits 6 (ICD-02)."""
    path = tmp_path / "s.json"
    _save_low_orbit(path, 0.0)  # [-]
    scenario = json.loads(path.read_text())
    scenario["spacecraft"][0]["orbit"]["semi_major_axis_km"] = 550.0  # [km]
    scenario["sim_settings"]["duration_days"] = 0.01  # [day]
    path.write_text(json.dumps(scenario))
    assert cli.main(["run", str(path), "--out-dir", str(tmp_path / "out")]) == cli.EXIT_RESULTS_AFFECTED == 6
    assert "RESULTS AFFECTED: sat-1 re-entered" in capsys.readouterr().err
    assert (tmp_path / "out" / "provenance.json").is_file()


# -- export-script and import-script (release R3, slice TR-R3-04) -----------------------------


def _exported(tmp_path, capsys):
    path = tmp_path / "scenario.json"
    _write_scenario(path)
    script = tmp_path / "scenario.py"
    assert cli.main(["export-script", str(path), "--out", str(script)]) == 0
    assert f"wrote {script}" in capsys.readouterr().out
    return path, script


def test_export_script_writes_a_script_that_import_script_reads_back(tmp_path, capsys):
    """Export script writes a script that import script reads back."""
    path, script = _exported(tmp_path, capsys)
    assert "# >>> SCENARIO VALUES >>>" in script.read_text(encoding="utf-8")
    before = path.read_bytes()
    assert cli.main(["import-script", str(script), str(path)]) == 0
    assert "no difference" in capsys.readouterr().out
    assert path.read_bytes() == before


def test_import_script_dry_run_prints_the_differences_and_writes_nothing(tmp_path, capsys):
    """Import script dry run prints the differences and writes nothing."""
    path, script = _exported(tmp_path, capsys)
    text = script.read_text(encoding="utf-8")
    script.write_text(text.replace('"dry_mass_kg": 100.0', '"dry_mass_kg": 120.0', 1), encoding="utf-8")
    assert script.read_text(encoding="utf-8") != text
    before = path.read_bytes()
    assert cli.main(["import-script", str(script), str(path), "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "1 difference from" in out and "spacecraft[sat-1].dry_mass_kg: 100.0 -> 120.0" in out
    assert "dry run: nothing written" in out
    assert path.read_bytes() == before
    assert cli.main(["import-script", str(script), str(path)]) == 0
    from spacemissionstudio.schema import load_scenario

    assert load_scenario(path).spacecraft[0].dry_mass_kg == 120.0
    assert f"wrote {path}" in capsys.readouterr().out


def test_import_script_refuses_a_script_edited_outside_its_marked_blocks(tmp_path, capsys):
    """Import script refuses a script edited outside its marked blocks."""
    path, script = _exported(tmp_path, capsys)
    text = script.read_text(encoding="utf-8")
    script.write_text(text.replace("def main(argv=None):", "def main(argv=None):  # mine", 1), encoding="utf-8")
    before = path.read_bytes()
    assert cli.main(["import-script", str(script), str(path)]) == 1
    assert "REFUSED" in capsys.readouterr().err
    assert path.read_bytes() == before
    script.write_bytes(b"\xff\xfe")
    assert cli.main(["import-script", str(script), str(path)]) == 1
    assert "not UTF-8" in capsys.readouterr().err
    assert cli.main(["import-script", str(tmp_path / "missing.py"), str(path)]) == 1
    assert "could not read" in capsys.readouterr().err


def test_import_script_writes_a_changed_parameter_into_the_configuration_file(tmp_path, capsys):
    """Import script writes a changed parameter into the configuration file."""
    path = tmp_path / "scenario.json"
    _write_scenario(path, config_file="project.yaml")
    config = tmp_path / "project.yaml"
    config.write_text("format: 1\nparameters:\n  propellant_budget.cam_count_factor: 3  # [-]\n", encoding="utf-8")
    script = tmp_path / "scenario.py"
    assert cli.main(["export-script", str(path), "--out", str(script)]) == 0
    text = script.read_text(encoding="utf-8")
    script.write_text(text.replace('"propellant_budget.cam_count_factor": 3.0',
                                   '"propellant_budget.cam_count_factor": 5.0'), encoding="utf-8")
    assert cli.main(["import-script", str(script), str(path)]) == 0
    assert "parameters.propellant_budget.cam_count_factor: 3.0 -> 5.0" in capsys.readouterr().out
    from spacemissionstudio.schema import load_scenario

    assert load_scenario(path).configuration.overrides == {"propellant_budget.cam_count_factor": 5.0}


def test_import_script_refuses_parameters_without_a_configuration_file(tmp_path, capsys):
    """Import script refuses parameters without a configuration file."""
    path, script = _exported(tmp_path, capsys)
    text = script.read_text(encoding="utf-8")
    script.write_text(text.replace("PARAMETERS = {}", 'PARAMETERS = {"propellant_budget.cam_count_factor": 2}'),
                      encoding="utf-8")
    before = path.read_bytes()
    assert cli.main(["import-script", str(script), str(path)]) == 1
    assert "names no project configuration file" in capsys.readouterr().err
    assert path.read_bytes() == before


def test_export_script_refuses_an_invalid_scenario(tmp_path, capsys):
    """Export script refuses an invalid scenario."""
    path = tmp_path / "bad.json"
    path.write_text("{}", encoding="utf-8")
    assert cli.main(["export-script", str(path), "--out", str(tmp_path / "s.py")]) == 1
    assert "INVALID" in capsys.readouterr().err
    assert not (tmp_path / "s.py").exists()
