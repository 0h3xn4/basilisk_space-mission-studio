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
"""Tests for spacemissionstudio.engine.run_folder: the command line's run
folder and the app's reproduction bundle hold the same files (audit
2026-12 CQ-05)."""

from pathlib import Path

from spacemissionstudio import cli, reproduction
from spacemissionstudio.engine.mission_engine import MissionEngine
from spacemissionstudio.engine.service import SimulationService
from spacemissionstudio.schema import load_scenario

TEMPLATES = Path(cli.__file__).resolve().parent / "scenarios" / "templates"
# A Mission Sequence with reports, so the run has a command summary and a pipeline.
TEMPLATE = TEMPLATES / "08_mission_sequence_orbit_raise.json"


def test_the_app_bundle_holds_every_file_of_the_command_line_run_folder(tmp_path):
    """``spacemissionstudio run --out-dir`` and Results › Export ›
    Reproduction bundle write the same run files: the series, provenance,
    scenario as run, events, trace, pipeline and command summary. The
    bundle adds only its manifest (and an inputs folder when the scenario
    refers to files). Before CQ-05 the bundle lacked command_summary.csv and
    pipeline.json."""
    cli_dir = tmp_path / "cli"
    assert cli.main(["run", str(TEMPLATE), "--out-dir", str(cli_dir)]) == 0

    scenario = load_scenario(TEMPLATE)
    result, summary = MissionEngine(scenario, service=SimulationService(scenario)).run()
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    reproduction.export_bundle(bundle, scenario, result, TEMPLATES, command_summary=summary)

    cli_files = {path.name for path in cli_dir.iterdir()}
    bundle_files = {path.name for path in bundle.iterdir()} - {reproduction.MANIFEST, reproduction.INPUTS}
    assert {"command_summary.csv", "pipeline.json", "events.csv", "trace.json"} <= cli_files
    assert bundle_files == cli_files


def test_a_bundle_without_a_command_summary_writes_none(tmp_path):
    """A run held without its Mission Sequence summary (a run reopened from
    Run › History) gives a bundle without command_summary.csv, as before."""
    scenario = load_scenario(TEMPLATE)
    result, _summary = MissionEngine(scenario, service=SimulationService(scenario)).run()
    reproduction.export_bundle(tmp_path, scenario, result, TEMPLATES)
    names = {path.name for path in tmp_path.iterdir()}
    assert "command_summary.csv" not in names and "pipeline.json" in names
