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
"""Monte Carlo of bench cases (slice FIL-20, decisions FMC-1 to FMC-6): the
draws, the statistics per criterion, and the two checks a single run
cannot make (state across a reset, determinism)."""

import sys
import tempfile
from pathlib import Path

import pytest

from spacemissionstudio.fil.cases import ERROR, PASSED, wheel_limits
from spacemissionstudio.fil.interfaces import get
from spacemissionstudio.fil.library.reaction_wheel import standard_cases
from spacemissionstudio.fil.monte_carlo import DETERMINISM_FINDING, STATE_FINDING, draws, same_series
from spacemissionstudio.fil.monte_carlo import run_bench_case as run_case
from spacemissionstudio.fil.plants.wheel_drive import DriveParameters
from spacemissionstudio.schema.firmware import DispersionSpec
from spacemissionstudio.schema.scenario import ActuatorConfig

RW = get("reaction_wheel", 1)
_WINDOWS = sys.platform == "win32"
_DATA = Path(__file__).resolve().parent / "data" / "fil"
_RATE_NS = 10_000_000  # [ns] 100 Hz
_WHEEL = ActuatorConfig(kind="reaction_wheel", name="rw1", params={
    "gsHat_B": [1.0, 0.0, 0.0], "rw_type": "custom", "maxMomentum": 6.0, "Omega_max": 6000.0, "u_max": 0.05})


@pytest.fixture(scope="module")
def compiler():
    from spacemissionstudio.fil.compilers import find_compilers

    finding = find_compilers(chosen="")
    if finding.selected is None:
        pytest.skip(f"no usable C compiler: {finding.summary}")
    return finding.selected


def _build(compiler, root: Path, folder: str) -> Path:
    from spacemissionstudio.fil.build import build
    from spacemissionstudio.fil.device_build import device_spec
    from spacemissionstudio.fil.flags import FlagOptions

    source = root / "src"
    source.mkdir(parents=True)
    (source / "rw_firmware.c").write_text((_DATA / folder / "rw_firmware.c").read_text(encoding="utf-8"))
    options = FlagOptions(libraries=() if _WINDOWS else ("m",))
    result = build(device_spec(source, RW, ("rw_firmware.c",), options=options, device="rw1", rate_ns=_RATE_NS),
                   compiler, root / "builds")
    assert result.succeeded, result.error
    return result.programs["fil_host"]


@pytest.fixture(scope="module")
def programs(compiler, tmp_path_factory):
    root = Path(tempfile.mkdtemp(prefix="smsm")) if _WINDOWS else tmp_path_factory.mktemp("montecarlo")
    return {name: _build(compiler, root / name, f"rw_{name}") for name in ("reference", "static_state")}


def _torque_case(runs: int = 4, between: str = "new_process"):
    """RW-03 (torque step), short, with k_t and the bus voltage spread."""
    case = {c.id: c for c in standard_cases(wheel_limits(_WHEEL))}["RW-03"]
    case.runs, case.seed, case.between_runs = runs, 7, between
    case.dispersions = [DispersionSpec("kt_Nm_per_A", "normal", std_deviation=0.001),
                        DispersionSpec("bus_voltage_V", "uniform", bounds=[-1.0, 1.0])]
    return case


def test_the_draws_follow_the_seed_and_the_spreads():
    """The same seed gives the same draws; each run differs; a uniform draw stays inside its bounds."""
    drive = DriveParameters()
    case = _torque_case(runs=50)
    first, again = draws(case, drive, 50, 7), draws(case, drive, 50, 7)
    assert first == again and first != draws(case, drive, 50, 8)
    assert len({d["kt_Nm_per_A"] for d in first}) == 50
    assert all(drive.bus_voltage_V - 1.0 <= d["bus_voltage_V"] <= drive.bus_voltage_V + 1.0 for d in first)


def test_same_series_leaves_out_the_hosts_timing():
    """The bit-for-bit check ignores the step time and the round trip, not a firmware output."""
    import numpy as np

    a = {"time_s": np.arange(3.0), "motor_current_A": np.zeros(3), "step_time_us": np.array([1.0, 2.0, 3.0])}
    b = {**a, "step_time_us": np.array([9.0, 9.0, 9.0])}
    assert same_series(a, b)
    assert not same_series(a, {**b, "motor_current_A": np.array([0.0, 0.0, 1e-12])})


def test_the_reference_firmware_passes_every_run_and_gets_the_statistics(programs, tmp_path):
    """Four dispersed runs of RW-03 from new processes: every run passes, each criterion has its pass rate,
    worst run and percentiles, and neither check finds anything."""
    pytest.importorskip("Basilisk")
    result = run_case(_torque_case(), programs["reference"], RW, _WHEEL, "rw1", _RATE_NS, DriveParameters(),
                      run_dir=tmp_path / "mc")
    assert result.error is None, result.error
    assert result.verdict == PASSED
    mc = result.monte_carlo
    assert len(mc.runs) == 4 and mc.passed_runs == 4 and mc.findings == [] and mc.seed == 7
    for stat in mc.stats:
        assert stat.pass_rate == 1.0 and stat.runs_with_value == 4 and set(stat.percentiles) == {5.0, 50.0, 95.0}
        assert stat.worst_run in range(4)


def test_reset_between_runs_finds_state_kept_across_the_reset(programs, tmp_path):
    """With a second RESET between runs, a firmware whose step counter survives the reset is found: run 1
    flown again at the end differs from its first flight. The reference firmware gives no finding."""
    pytest.importorskip("Basilisk")
    case = _torque_case(runs=2, between="reset")
    clean = run_case(case, programs["reference"], RW, _WHEEL, "rw1", _RATE_NS, DriveParameters(),
                     run_dir=tmp_path / "clean")
    assert clean.error is None, clean.error
    faulty = run_case(case, programs["static_state"], RW, _WHEEL, "rw1", _RATE_NS, DriveParameters(),
                      run_dir=tmp_path / "faulty")
    assert faulty.verdict == ERROR
    assert STATE_FINDING in faulty.error
    assert DETERMINISM_FINDING not in faulty.error  # from power-on it is deterministic


def test_the_report_carries_the_runs_and_the_statistics(programs, tmp_path):
    """fil_report.json's case entry of a dispersed case has its runs, draws, findings and statistics."""
    pytest.importorskip("Basilisk")
    import json

    from spacemissionstudio.fil import report as fil_report
    from spacemissionstudio.schema import firmware

    result = run_case(_torque_case(runs=2), programs["reference"], RW, _WHEEL, "rw1", _RATE_NS, DriveParameters(),
                      run_dir=tmp_path / "mc")
    project = firmware.FirmwareProject(id="fw", name="fw", interface=firmware.InterfaceRef("reaction_wheel"),
                                       spacecraft="sat", source=firmware.SourceConfig(folder="src"))
    context = fil_report.ReportContext(project, "rw1", RW, "0" * 64, None, "scenario")
    entry = json.loads(json.dumps(fil_report.build(context, [result])))["cases"][0]["monte_carlo"]
    assert (entry["runs"], entry["seed"], entry["between_runs"], entry["passed_runs"]) == (2, 7, "new_process", 2)
    assert len(entry["draws"]) == 2 and set(entry["draws"][0]) == {"kt_Nm_per_A", "bus_voltage_V"}
    assert [c["metric"] for c in entry["criteria"]] == [c.metric for c in result.case.criteria]
    assert set(entry["criteria"][0]["percentiles"]) == {"p5", "p50", "p95"}


def test_a_plain_run_record_has_no_firmware_block():
    """The run record writes the firmware block only for a run with firmware: every other record is as before."""
    from spacemissionstudio.engine.results import RunProvenance

    fields = {f.name: f for f in RunProvenance.__dataclass_fields__.values()}
    assert "firmware" in fields
    record = RunProvenance.__new__(RunProvenance)
    for name, f in fields.items():
        object.__setattr__(record, name, f.default_factory() if callable(f.default_factory) else f.default)
    assert "firmware" not in record.to_dict()
