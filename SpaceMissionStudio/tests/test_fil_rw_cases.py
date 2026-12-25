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
"""The standard wheel cases RW-01 to RW-11 (slice FIL-17, decisions FL-1
to FL-6): a reference firmware passes each, and a broken one (a sign
error, no current limit, no command timeout) fails RW-03, RW-08 and
RW-10."""

import sys
import tempfile
from pathlib import Path

import pytest

from spacemissionstudio.fil.cases import ERROR, PASSED, run_case, wheel_limits
from spacemissionstudio.fil.interfaces import get
from spacemissionstudio.fil.library.reaction_wheel import standard_cases
from spacemissionstudio.fil.plants.wheel_drive import DriveParameters
from spacemissionstudio.schema.scenario import ActuatorConfig

RW = get("reaction_wheel", 1)
_WINDOWS = sys.platform == "win32"
_DATA = Path(__file__).resolve().parent / "data" / "fil"
_RATE_NS = 10_000_000  # [ns] 100 Hz
# The templates' custom wheel, with some Coulomb friction for RW-06.
_WHEEL = ActuatorConfig(kind="reaction_wheel", name="rw1", params={
    "gsHat_B": [1.0, 0.0, 0.0], "rw_type": "custom", "maxMomentum": 6.0, "Omega_max": 6000.0, "u_max": 0.05,
    "fCoulomb": 0.0005, "useRWfriction": True})
#: Judged on the host's timing, not on the firmware: RW-11's dropped steps (a 10 ms deadline on a busy CI
#: runner). Its step time is still checked.
_HOST_TIMED = {("RW-11", "dropped_steps")}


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
    options = FlagOptions(warnings="embedded", warnings_as_errors=True, libraries=() if _WINDOWS else ("m",))
    result = build(device_spec(source, RW, ("rw_firmware.c",), options=options, device="rw1", rate_ns=_RATE_NS),
                   compiler, root / "builds")
    assert result.succeeded, result.error + "\n" + "\n".join(f.text for f in result.findings)
    assert not result.findings, [f.text for f in result.findings]
    return result.programs["fil_host"]


@pytest.fixture(scope="module")
def programs(compiler, tmp_path_factory):
    root = Path(tempfile.mkdtemp(prefix="smsr")) if _WINDOWS else tmp_path_factory.mktemp("rwcases")
    return {name: _build(compiler, root / name, f"rw_{name}") for name in ("reference", "broken")}


@pytest.fixture(scope="module")
def cases():
    found = standard_cases(wheel_limits(_WHEEL))
    inputs = {s.name for s in RW.signals("inputs")}
    for case in found:  # each case is one the scenario section accepts
        case.validate(f"case {case.id}", inputs, set(DriveParameters.__dataclass_fields__) | {"initial_speed_rad_s"})
    return {case.id: case for case in found}


def _run(program, case, tmp_path):
    return run_case(case, program, RW, _WHEEL, "rw1", _RATE_NS, DriveParameters(), seed=3, run_dir=tmp_path / case.id)


_IDS = [f"RW-{k:02d}" for k in (*range(1, 12), *range(13, 17))]


def test_the_library_has_rw_01_to_rw_11_and_the_fault_cases(cases):
    """The wheel library has the bench cases RW-01 to RW-11, and the fault
    cases RW-13 to RW-16 (slice FIL-42), each with criteria and a title."""
    assert list(cases) == _IDS
    assert [cases[f"RW-{k}"].faults[0].kind for k in range(13, 17)] == ["encoder_stuck", "seized", "current_bias",
                                                                         "bit_flip"]
    assert all(case.kind == "bench" and case.criteria and case.title for case in cases.values())


@pytest.mark.parametrize("case_id", _IDS)
def test_the_reference_firmware_passes_each_case(programs, cases, case_id, tmp_path):
    """The reference firmware passes each criterion of each standard case."""
    result = _run(programs["reference"], cases[case_id], tmp_path)
    assert result.error is None, result.error
    failed = [(c.criterion.metric, c.value, c.limit, c.note) for c in result.criteria
              if c.verdict != PASSED and (case_id, c.criterion.metric) not in _HOST_TIMED]
    assert failed == []


@pytest.mark.parametrize("case_id", ["RW-03", "RW-08", "RW-10"])
def test_the_broken_firmware_fails_the_case_of_each_fault(programs, cases, case_id, tmp_path):
    """The broken firmware fails the case of each of its faults."""
    result = _run(programs["broken"], cases[case_id], tmp_path)
    assert result.error is None, result.error
    assert result.verdict == "failed", [(c.criterion.metric, c.value, c.limit) for c in result.criteria]


def test_the_broken_firmware_still_passes_power_on(programs, cases, tmp_path):
    """Its faults show only where a case looks for them."""
    assert _run(programs["broken"], cases["RW-01"], tmp_path).verdict == PASSED


def test_a_case_with_a_missing_program_is_an_error(cases, tmp_path):
    """A case whose program does not exist is an error, not a failure."""
    result = _run(tmp_path / "no_such_program", cases["RW-01"], tmp_path)
    assert result.verdict == ERROR and "could not start" in result.error


def test_the_same_program_and_seed_give_the_same_series(programs, cases, tmp_path):
    """Design section 9.7: the same program and seed, bit for bit."""
    import numpy as np

    first = _run(programs["reference"], cases["RW-02"], tmp_path / "a")
    again = _run(programs["reference"], cases["RW-02"], tmp_path / "b")
    timing = {"step_time_us", "round_trip_us"}
    for name, values in first.bench.series.items():
        if name not in timing:
            assert np.array_equal(values, again.bench.series[name], equal_nan=True), name


def test_the_fault_cases_change_what_the_firmware_reads_and_what_the_wheel_does(programs, cases, tmp_path):
    """Slice FIL-42 on the reference firmware: a stuck encoder keeps the
    measured speed, a seized wheel stops, a bias shifts the measured
    current, and a bit flip corrupts one command. The result lists each
    fault with the steps it acted."""
    import numpy as np

    def run(case_id):
        result = _run(programs["reference"], cases[case_id], tmp_path)
        assert result.error is None, result.error
        series = result.bench.series
        return result, series, series["time_s"]

    result, s, t = run("RW-13")
    stuck = (t >= 3.0) & (t < 6.0)
    assert np.ptp(s["speed_meas_rad_s"][stuck]) == 0.0 and np.ptp(s["encoder_count"][stuck]) == 0.0
    assert np.ptp(s["encoder_count"][t >= 6.5]) > 0.0  # counting again after the fault
    assert result.bench.faults[0]["steps_applied"] == int(stuck.sum())
    _, s, t = run("RW-14")
    assert np.max(np.abs(s["wheel_speed_rad_s"][t >= 2.1])) < 1e-9
    _, s, t = run("RW-15")
    assert np.mean(s["current_meas_A"][t < 0.5]) == pytest.approx(0.05, abs=0.005)  # idle: the bias, with noise
    result, s, t = run("RW-16")
    flipped = np.abs(s["cmd_torque_Nm"]) > 1e30
    assert flipped.sum() == 1 and t[flipped][0] == pytest.approx(1.5)
    assert result.bench.faults[0]["steps_applied"] == 1
