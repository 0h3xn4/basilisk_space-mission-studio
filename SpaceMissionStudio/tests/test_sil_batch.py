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

"""External flight software in every case of a Monte Carlo batch (slice
SW-24, SRS-F-19), with Basilisk and a C toolchain: the batch draws and
flies as without it, a case whose program fails is a failed case with its
reason kept, and a case flies again with the program."""

import json
import subprocess
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio import cli
from spacemissionstudio.engine import monte_carlo_results
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.firmware import CriterionConfig, FirmwareConfig, SilSetup
from spacemissionstudio.schema.scenario import DispersionConfig
from spacemissionstudio.sil import batch as sil_batch
from spacemissionstudio.sil.contract import SilError
from spacemissionstudio.sil.runner import SilOptions

pytestmark = [pytest.mark.requires_basilisk]
_C = pytest.mark.requires_c_toolchain

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"


def _scenario(limit_deg=400.0):
    """Template 07 for half a minute: three cases, their initial body rates
    drawn, and one requirement on the pointing error."""
    scenario = load_scenario(next(_TEMPLATES.glob("07_*.json")))
    scenario.sim_settings.duration_days = 0.5 / 1440.0  # [day]
    mc = scenario.monte_carlo
    mc.enabled, mc.num_runs, mc.thread_count, mc.seed = True, 3, 1, 7
    mc.dispersions = [DispersionConfig("sat-1", "angular_rate_bn_b", "normal", std_deviation=1.0)]
    scenario.firmware = FirmwareConfig(sil=[SilSetup("sat-1", criteria=[
        CriterionConfig(metric="max", signal="pointing_error_deg", comparator="<=", limit=limit_deg, unit="deg")])])
    return scenario


@pytest.fixture(scope="module")
def program(tmp_path_factory):
    from spacemissionstudio.fsw_export.records import export_flight_software

    folder = tmp_path_factory.mktemp("silmc")
    export_flight_software(_scenario(), "sat-1", folder / "e", steps=10)
    for args in (["-S", str(folder / "e"), "-B", str(folder / "b"), "-DCMAKE_BUILD_TYPE=Release"],
                 ["--build", str(folder / "b"), "--config", "Release", "-j", "4", "--target", "fsw_host"]):
        done = subprocess.run(["cmake", *args], capture_output=True, text=True, timeout=1800)  # noqa: S603,S607
        assert done.returncode == 0, done.stdout + done.stderr
    return next(p for p in (folder / "b").rglob("fsw_host*") if p.is_file() and p.suffix in ("", ".exe"))


@_C
def test_a_batch_with_the_exported_program_is_the_batch_without_it(program, tmp_path, capsys):
    """The same draws, positions and outcomes, bit for bit, with two
    processes; the loop's outcomes come on top, and the provenance names
    the program. No case can be added; a case flies again only with a
    program, and repeats its outcomes."""
    from spacemissionstudio.engine.monte_carlo import run_monte_carlo

    scenario = _scenario()
    path = tmp_path / "mc.json"
    scenario.save(path)
    run_monte_carlo(scenario, scenario.monte_carlo, tmp_path / "plain")
    flown = tmp_path / "flown"
    args = ["monte-carlo", str(path), "--archive-dir", str(flown)]
    assert cli.main([*args, "--processes", "2", "--sil", f"sat-1={program}"]) == 0
    out = capsys.readouterr().out
    assert "flight-software criteria: all passed in 3 of 3 finished run(s)" in out
    plain, loop = monte_carlo_results.load(tmp_path / "plain"), monte_carlo_results.load(flown)
    assert loop.drawn == plain.drawn and len({tuple(d.values()) for d in loop.drawn}) == 3
    assert np.array_equal(loop.positions["sat-1"], plain.positions["sat-1"])
    for with_program, without in zip(loop.outcomes, plain.outcomes):
        extra = {key: value for key, value in with_program.items() if key not in without}
        assert {key: with_program[key] for key in without} == without
        assert extra.pop("sat-1.sil_max_pointing_error_deg") > 1.0  # [deg]
        assert extra == {"sat-1.sil_largest_residual": 0.0, "sat-1.sil_dropped_steps": 0.0,
                         "sat-1.sil_failed_criteria": 0.0}
    record = json.loads((flown / "archive.provenance.json").read_text())["monte_carlo_settings"]["flight_software"]
    assert [entry["spacecraft"] for entry in record] == ["sat-1"] and len(record[0]["binary_sha256"]) == 64
    assert "flight_software" not in json.loads(
        (tmp_path / "plain" / "archive.provenance.json").read_text())["monte_carlo_settings"]

    assert cli.main([*args, "--add-cases", "1"]) == 1
    assert "flown with external flight software" in capsys.readouterr().err
    case = [*args, "--case", "2", "--out-dir", str(tmp_path / "case")]
    assert cli.main(case) == 1
    assert "Give the program again (--sil)" in capsys.readouterr().err
    assert cli.main([*case, "--sil", f"sat-1={program}"]) == 0
    text = capsys.readouterr().out
    value = loop.outcomes[2]["sat-1.sil_max_pointing_error_deg"]
    assert "case 2 of the Monte Carlo batch" in text
    assert f"value {value:.6g}\n" in text  # as sil.report prints it


@_C
def test_a_failed_criterion_fails_the_check_of_the_batch(program, tmp_path, capsys):
    """Exit status 5 when a case misses a requirement criterion, as ``sil``."""
    path = tmp_path / "mc.json"
    _scenario(limit_deg=0.0).save(path)
    assert cli.main(["monte-carlo", str(path), "--archive-dir", str(tmp_path / "a"), "--runs", "1",
                     "--sil", f"sat-1={program}"]) == 5
    out = capsys.readouterr()
    assert "all passed in 0 of 1" in out.out and "criterion failed in 1 run(s)" in out.err


def test_a_program_that_fails_is_a_failed_case_with_its_reason(tmp_path, capsys):
    """A Python program that exits at once: the case is failed,
    its file says why with the program's output; the
    file goes with the batch it belongs to."""
    program = tmp_path / "fsw.py"
    program.write_text("import sys\nprint('sensor table missing', flush=True)\nsys.exit(4)\n")
    path = tmp_path / "mc.json"
    _scenario().save(path)
    args = ["monte-carlo", str(path), "--archive-dir", str(tmp_path / "a"), "--runs", "1", "--sil",
            f"sat-1={program}"]
    assert cli.main(args) == 3
    err = capsys.readouterr().err
    assert "did not connect" in err and "status 4" in err and "run0.flight-software.txt" in err
    kept = sil_batch.failure_file(tmp_path / "a", 0)
    assert "sensor table missing" in kept.read_text()
    assert kept in monte_carlo_results.batch_files(tmp_path / "a")


def test_what_a_batch_cannot_fly_is_refused_first(tmp_path):
    """Debug mode and a pace need a person or the clock; a scenario with a
    Mission Sequence is not flown in the loop. Each is said before a case."""
    from spacemissionstudio.engine.monte_carlo import MonteCarloError, run_monte_carlo

    program = tmp_path / "fsw.py"
    program.write_text("")
    for options in (SilOptions(str(program), debug=True), SilOptions(str(program), pace=1.0)):
        with pytest.raises(SilError, match="as fast as it answers"):
            sil_batch.for_batch("sat-1", options, tmp_path)
    scenario = load_scenario(next(_TEMPLATES.glob("08_*.json")))
    scenario.monte_carlo.enabled = True
    flown = sil_batch.for_batch("sat-1", SilOptions(str(program)), tmp_path)
    with pytest.raises(MonteCarloError, match="do not fly the Mission Sequence"):
        run_monte_carlo(scenario, scenario.monte_carlo, tmp_path / "a", flight_software=flown)
    assert not (tmp_path / "a").exists()
