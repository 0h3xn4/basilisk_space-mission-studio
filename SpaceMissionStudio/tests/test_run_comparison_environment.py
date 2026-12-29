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
"""Audit HF-10: Compare and the comparison JSON say what differs between
two runs outside their scenarios (versions, reference data files, the
configuration, plugins), from each run's provenance."""

import json

import numpy as np

from spacemissionstudio.engine import run_comparison
from spacemissionstudio.engine.results import ResultSet, RunProvenance, TimeSeries


def _provenance(**changes) -> RunProvenance:
    base = dict(spacemissionstudio_version="3.0.0", basilisk_version="2.12.0", run_started_utc="2026-12-01T00:00:00Z",
                integrator="rk4", dynamics_task_rate_s=10.0, basilisk_qualified=True,
                dependency_versions={"numpy": "2.3.0"},
                data_files={"spice:de430.bsp": {"path": "/data/de430.bsp", "size_bytes": 10, "sha256": "a" * 64},
                            "space_weather": {"path": "/data/sw.csv", "size_bytes": 5, "sha256": "b" * 64}},
                configuration={"file": None, "overrides": {}})
    base.update(changes)
    return RunProvenance(**base)


def _result(provenance) -> ResultSet:
    result = ResultSet("demo", provenance=provenance)
    time = np.arange(0.0, 600.0, 60.0)
    result.add(TimeSeries("sat.position_N", time, ("x", "y", "z"), np.zeros((time.size, 3)), "m"))
    return result


def test_the_same_environment_has_no_differences():
    assert run_comparison.environment(_provenance().to_dict(), _provenance().to_dict()) == []


def test_versions_data_files_and_configuration_that_differ_are_listed():
    a = _provenance().to_dict()
    b = _provenance(spacemissionstudio_version="3.1.0", dependency_versions={"numpy": "2.4.0"},
                    data_files={"spice:de430.bsp": {"path": "/other/de430.bsp", "size_bytes": 10, "sha256": "a" * 64},
                                "space_weather": {"path": "/data/sw.csv", "size_bytes": 6, "sha256": "c" * 64},
                                "magnetic_field": {"path": "/data/WMM.COF", "size_bytes": 1, "sha256": "d" * 64}},
                    configuration={"file": {"path": "/p/project.toml", "sha256": "e" * 64},
                                   "overrides": {"checks.long_step_s": {"value": 120.0}}}).to_dict()
    found = run_comparison.environment(a, b)
    assert found == [
        ("SpaceMissionStudio version", "3.0.0", "3.1.0"),
        ("numpy version", "2.3.0", "2.4.0"),
        ("Data file magnetic_field", "(none)", "WMM.COF, SHA-256 dddddddddddd"),
        ("Data file space_weather", "sw.csv, SHA-256 bbbbbbbbbbbb", "sw.csv, SHA-256 cccccccccccc"),
        ("Configuration file", "(none)", "project.toml, SHA-256 eeeeeeeeeeee"),
        ("Configuration checks.long_step_s", "(none)", "120.0"),
    ]  # the same de430.bsp in another folder is the same file


def test_commands_from_the_ground_are_a_difference():
    """A run that took commands is not the run of its scenario alone; the same record is no difference."""
    commands = [{"spacecraft": "sat-1", "record": "ground_commands_sat-1.txt", "sha256": "f" * 64, "count": 2}]
    plain, commanded = _provenance().to_dict(), _provenance(ground_commands=commands).to_dict()
    assert run_comparison.environment(plain, commanded) == [
        ("Commands from the ground to sat-1", "(none)", "2, record SHA-256 ffffffffffff")]
    assert run_comparison.environment(commanded, commanded) == []


def test_a_run_without_provenance_says_so():
    assert run_comparison.environment(None, None) == []
    assert run_comparison.environment(_provenance().to_dict(), None) == [("Provenance", "recorded", "(not recorded)")]


def test_the_comparison_json_and_the_command_line_carry_the_environment():
    found = run_comparison.compare({"name": "s"}, _result(_provenance()), {"name": "s"},
                                   _result(_provenance(basilisk_version="2.13.0", basilisk_qualified=False)))
    record = json.loads(run_comparison.json_text(found, None, None))
    assert record["environment_differences"] == [
        {"item": "Basilisk version", "a": "2.12.0", "b": "2.13.0"},
        {"item": "Basilisk is the qualified version", "a": "yes", "b": "no"}]
    assert record["scenario_differences"] == []  # the existing keys stay as they were
    lines = run_comparison.lines(found)
    assert "Environment differences: 2" in lines and "  Basilisk version: 2.12.0 -> 2.13.0" in lines
    same = run_comparison.compare({"name": "s"}, _result(None), {"name": "s"}, _result(None))
    assert "Environment differences: not recorded (no provenance)" in run_comparison.lines(same)
