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

"""Several spacecraft with their own programs in one SIL run (slice SW-25,
SRS-F-19), with Basilisk and a C toolchain: two exported flight softwares
reproduce the normal run bit for bit, one that fails stops the run and is
named, and the CLI and the record of the run cover both."""

import copy
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.firmware import FirmwareConfig, SilSetup
from spacemissionstudio.sil.contract import SilError
from spacemissionstudio.sil.report import SilReport

pytestmark = [pytest.mark.requires_basilisk, pytest.mark.requires_c_toolchain]

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"
_WINDOWS = sys.platform == "win32"


def _scenario(minutes=2.0):
    """Template 07 with a second spacecraft on another orbit, with other control gains."""
    scenario = load_scenario(next(_TEMPLATES.glob("07_*.json")))
    scenario.sim_settings.duration_days = minutes / 1440.0  # [day]
    second = copy.deepcopy(scenario.spacecraft[0])
    second.name = "sat-2"
    second.orbit.raan_deg = (second.orbit.raan_deg + 40.0) % 360.0  # [deg]
    second.control_params = {"K": 1.0, "P": 15.0}
    scenario.spacecraft.append(second)
    return scenario


@pytest.fixture(scope="module")
def programs(tmp_path_factory):
    """``{spacecraft: fsw_host}``."""
    from spacemissionstudio.fsw_export.records import export_flight_software

    scenario, found = _scenario(), {}
    for name in ("sat-1", "sat-2"):
        folder = tmp_path_factory.mktemp(name.replace("-", ""))
        export_flight_software(scenario, name, folder / "e", steps=10)
        for args in (["-S", str(folder / "e"), "-B", str(folder / "b"), "-DCMAKE_BUILD_TYPE=Release"],
                     ["--build", str(folder / "b"), "--config", "Release", "-j", "4", "--target", "fsw_host"]):
            done = subprocess.run(["cmake", *args], capture_output=True, text=True, timeout=1800)  # noqa: S603,S607
            assert done.returncode == 0, done.stdout + done.stderr
        found[name] = next(p for p in (folder / "b").rglob("fsw_host*") if p.is_file() and p.suffix in ("", ".exe"))
    return found


def _options(programs, **changes):
    from spacemissionstudio.sil.runner import OtherProgram, SilOptions

    return SilOptions(str(programs["sat-1"]), others=(OtherProgram("sat-2", str(programs["sat-2"])),), **changes)


def test_two_exported_programs_reproduce_the_normal_run_exactly(programs, tmp_path):
    """Each program flies its own spacecraft: no residual, every series as
    in the normal run, one report each, and a record of the run each."""
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.sil.runner import run_sil

    scenario = _scenario()
    normal = SimulationService(copy.deepcopy(scenario)).run()
    result, report = run_sil(scenario, "sat-1", _options(programs, trace_dir=str(tmp_path / "run")))
    assert [r.spacecraft for r in (report, *report.others)] == ["sat-1", "sat-2"]
    for flown in (report, *report.others):
        assert flown.completed and flown.steps == report.steps > 100, flown.spacecraft
        assert flown.max_abs_error == 0.0 and flown.signals_missing == 0
        assert flown.fsw_config_digest == flown.scenario_config_digest and not flown.warnings
    assert report.fsw_config_digest != report.others[0].fsw_config_digest
    assert set(result.series) == set(normal.series)
    for name, series in normal.series.items():
        assert np.array_equal(series.data, result.series[name].data, equal_nan=True), name
    for folder in (tmp_path / "run", tmp_path / "run" / "sat-2"):
        assert (folder / "inputs.trace").stat().st_size > 1000 and (folder / "report.json").is_file()
    again = SilReport.from_json((tmp_path / "run" / "report.json").read_text())
    assert [r.spacecraft for r in again.others] == ["sat-2"] and again.others[0].steps == report.steps
    assert "others" not in json.loads((tmp_path / "run" / "sat-2" / "report.json").read_text())
    assert "SIL run of sat-2" in "\n".join(report.summary_lines())


@pytest.mark.skipif(_WINDOWS, reason="the stand-in program is a shell script")
def test_a_program_that_does_not_connect_stops_the_run_and_is_named(programs, tmp_path):
    """sat-2's program exits at once: the error names sat-2, sat-1's
    report says why it ended, and no process is left waiting."""
    from spacemissionstudio.sil.runner import OtherProgram, SilOptions, SilRunError, run_sil

    script = tmp_path / "fsw.sh"
    script.write_text("#!/bin/sh\necho no sensor\nexit 3\n")
    script.chmod(0o755)
    with pytest.raises(SilRunError, match=r"sat-2: fsw\.sh did not connect.*status 3 \(no sensor\)") as error:
        run_sil(_scenario(0.2), "sat-1", SilOptions(str(programs["sat-1"]), others=(OtherProgram("sat-2", str(script)),)))
    report = error.value.report
    assert report.spacecraft == "sat-1" and not report.completed and report.failure is None
    assert "stopped with the run: the flight software of sat-2 failed" in report.warnings
    assert "no sensor" in report.others[0].log_tail and report.others[0].failure is error.value.failure


def test_a_spacecraft_has_one_program(programs):
    """The same spacecraft twice is refused before anything is built."""
    from spacemissionstudio.sil.runner import OtherProgram, SilOptions, run_sil

    program = str(programs["sat-1"])
    with pytest.raises(SilError, match="sat-1 is given more than one program"):
        run_sil(_scenario(), "sat-1", SilOptions(program, others=(OtherProgram("sat-1", program),)))


def test_the_command_line_flies_and_judges_both(programs, tmp_path, capsys):
    """``sil --also sat-2=PROGRAM``: both summaries, one JUnit case for the
    residuals of each, and sat-2's criterion that fails gives status 5."""
    from spacemissionstudio import cli
    from spacemissionstudio.schema.firmware import CriterionConfig

    scenario = _scenario(1.0)
    scenario.firmware = FirmwareConfig(sil=[SilSetup("sat-2", criteria=[
        CriterionConfig(metric="max", signal="pointing_error_deg", comparator="<=", limit=0.0, unit="deg")])])
    path = tmp_path / "two.json"
    scenario.save(path)
    args = ["sil", str(path), "--spacecraft", "sat-1", "--binary", str(programs["sat-1"]), "--max-error", "1e-9",
            "--also", f"sat-2={programs['sat-2']}", "--junit", str(tmp_path / "j.xml")]
    assert cli.main(args) == 5
    out = capsys.readouterr()
    assert "SIL run of sat-1" in out.out and "SIL run of sat-2" in out.out
    assert "1 requirement criteria did not pass" in out.err
    xml = (tmp_path / "j.xml").read_text()
    assert "sil.sat-1" in xml and "sil.sat-2" in xml and "criteria.sat-2" in xml
    with pytest.raises(SystemExit) as refused:
        cli.main([*args[:6], "--also", "sat-2"])
    assert refused.value.code == 2
