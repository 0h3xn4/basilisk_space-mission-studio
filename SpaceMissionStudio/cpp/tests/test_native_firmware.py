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
"""The firmware's loops in C++ (``cpp/firmware``) against the ones in
Python (``fil``): the same numbers in every step of each bench and of the
closed loop, the same faults, dropped steps and reasons, and no Python in
a step."""

import importlib
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.fil import native
from spacemissionstudio.fil.monte_carlo import TIMING_SERIES
from spacemissionstudio.fil.plants.wheel_drive import DriveParameters
from spacemissionstudio.schema.firmware import BenchFault, CaseConfig, CriterionConfig, SegmentConfig

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / "tests"))
sys.path.insert(0, str(Path(__file__).parent))

from ground_link_runs import python_in_the_steps  # noqa: E402 -- needs the path

_DATA = _ROOT / "tests" / "data" / "fil"
_WINDOWS = sys.platform == "win32"
#: For each interface: the module with its cases, the tests' module with its bench, the interface's name there, the device.
_BENCHES = {"magnetorquer": ("test_fil_magnetorquer", "MTB", "mtb1"), "thruster_valve": ("test_fil_thrusters", "THR", "thr1"),
            "sun_sensor": ("test_fil_sun_sensor", "CSS", "css1"), "magnetometer": ("test_fil_magnetometer", "TAM", "tam1"),
            "imu": ("test_fil_imu", "IMU", "imu1"), "star_tracker": ("test_fil_star_tracker", "ST", "st1"),
            "power": ("test_fil_power", "PCU", "pcu1"), "heater": ("test_fil_heater", "HTR", "heaters"),
            "data_handling": ("test_fil_data_handling", "DHS", "data_store")}

pytestmark = pytest.mark.skipif(not native.there(), reason="this installation has no part in C++")


@pytest.fixture(scope="module")
def build(tmp_path_factory):
    """``build(source, interface, device, rate_ns, defines)``: the program."""
    from spacemissionstudio.fil.build import build as made
    from spacemissionstudio.fil.compilers import find_compilers
    from spacemissionstudio.fil.device_build import device_spec
    from spacemissionstudio.fil.flags import FlagOptions

    finding = find_compilers(chosen="")
    if finding.selected is None:
        pytest.skip(f"no usable C compiler: {finding.summary}")

    def program(source: str, interface, device: str, rate_ns: int, defines: tuple[str, ...] = ()) -> Path:
        root = Path(tempfile.mkdtemp(prefix="smsn")) if _WINDOWS else tmp_path_factory.mktemp("firmware")
        (root / "src").mkdir()
        (root / "src" / "fw.c").write_text(source, encoding="utf-8")
        options = FlagOptions(libraries=() if _WINDOWS else ("m",), defines=defines)
        result = made(device_spec(root / "src", interface, ("fw.c",), options=options, device=device, rate_ns=rate_ns),
                      finding.selected, root / "builds")
        assert result.succeeded, result.error
        return result.programs["fil_host"]

    return program


@pytest.fixture
def both(monkeypatch):
    """``both(run)``: what ``run()`` gives with the part in C++ and without it."""

    def runs(run):
        in_cpp = run()
        with monkeypatch.context() as patch:
            patch.setattr(native, "there", lambda: False)
            return in_cpp, run()

    return runs


def _differences(a: dict, b: dict) -> list:
    """The series that are not the same: bit for bit on Linux, where Python and the extension have one maths library."""
    assert list(a) == list(b)
    found = []
    for name in a:
        if name.split(".")[0] in TIMING_SERIES:
            assert np.array_equal(np.isnan(a[name]), np.isnan(b[name])), name
        elif _WINDOWS or name == "pointing_error_deg":  # NumPy adds the squares of the error in an order of its own
            if a[name].shape != b[name].shape or not np.allclose(a[name], b[name], rtol=1e-9, atol=1e-15, equal_nan=True):
                found.append(name)
        elif not np.array_equal(a[name], b[name], equal_nan=True):
            found.append((name, a[name].shape, b[name].shape, int(np.argmax(a[name] != b[name]))))
    return found


def _same(a, b, ends_well: bool = True) -> None:
    """Two bench results."""
    assert a.error == b.error and (a.error is None) == ends_well, (a.error, b.error)
    assert _differences(a.series, b.series) == []
    assert (a.steps, a.dropped_steps, a.unwritten_steps, a.faults) == (b.steps, b.dropped_steps, b.unwritten_steps, b.faults)


def _same_cases(cases, run, both) -> None:
    for case in cases:
        # A case that counts dropped steps gets a deadline, and a busy computer can miss it in one of the two runs.
        case = replace(case, criteria=[c for c in case.criteria if c.metric != "dropped_steps"])
        a, b = both(lambda case=case: run(case))
        assert a.bench is not None and b.bench is not None, (case.id, a.error, b.error)
        _same(a.bench, b.bench)


@pytest.mark.parametrize("kind", _BENCHES)
def test_each_case_of_the_library_gives_the_same_numbers(kind, build, both, tmp_path):
    """The library's standard cases and fault cases, with the reference
    firmware: a fault of each kind is among them."""
    name, interface, device = _BENCHES[kind]
    bench, library = importlib.import_module(name), importlib.import_module(f"spacemissionstudio.fil.library.{kind}")
    program = build(bench._REFERENCE.read_text(encoding="utf-8"), getattr(bench, interface), device, bench._RATE_NS)
    cases = [*library.standard_cases(), *library.fault_cases()]
    if kind in ("power", "heater", "data_handling"):  # their plant is in Python in both runs: only the exchange differs
        cases = sorted(cases, key=lambda case: case.duration_s)[:3]
    _same_cases(cases, lambda case: bench._run(program, case, tmp_path), both)


# -- the wheel ------------------------------------------------------------------------------------------------------

_WHEEL = importlib.import_module("test_fil_bench")


@pytest.fixture(scope="module")
def wheel_program(build):
    return lambda defines=(), source=_WHEEL._FIRMWARE: build(source, _WHEEL.RW, "rw1", _WHEEL._RATE_NS, defines)


def _commands(t: float) -> dict:
    """Off, a torque both ways, a speed, and a bus that sags."""
    if t < 0.1:
        return {}
    if t < 1.0:
        return {"cmd_mode": 1, "cmd_torque_Nm": 0.05 * np.sin(9.0 * t).item(), "bus_voltage_V": 28.0 - 20.0 * t}
    return {"cmd_mode": 2, "cmd_speed_rad_s": -30.0, "freeze_cmd_seq": t > 1.5, "temperature_degC": 40.0}


def test_each_case_of_the_wheel_gives_the_same_numbers(build, both, tmp_path):
    """The library's cases with the reference firmware."""
    from spacemissionstudio.fil.cases import run_case, wheel_limits
    from spacemissionstudio.fil.library.reaction_wheel import fault_cases, standard_cases

    source = (_DATA / "rw_reference" / "rw_firmware.c").read_text(encoding="utf-8")
    program, wheel = build(source, _WHEEL.RW, "rw1", _WHEEL._RATE_NS), _WHEEL._wheel()
    cases = [c for c in [*standard_cases(wheel_limits(wheel)), *fault_cases()] if c.runs <= 1 and not c.dispersions]
    _same_cases(cases, lambda case: run_case(case, program, _WHEEL.RW, wheel, "rw1", _WHEEL._RATE_NS, DriveParameters(),
                                             run_dir=tmp_path / case.id), both)


@pytest.mark.parametrize("drive", [DriveParameters(), DriveParameters(current_lag_s=0.02, current_step_A=0.0, duty_max=0.5),
                                   DriveParameters(winding_inductance_H=0.05, current_max_A=0.4)])
def test_a_wheel_with_faults_gives_the_same_numbers(drive, wheel_program, both, tmp_path):
    """Each fault of the wheel, two of them at once, in each kind of drive."""
    from spacemissionstudio.fil.bench import run_bench

    faults = (BenchFault("encoder_stuck", start_s=0.3, end_s=0.4), BenchFault("encoder_off", start_s=0.5, end_s=0.6),
              BenchFault("current_bias", start_s=0.35, end_s=0.7, value=0.1), BenchFault("friction", start_s=0.2, end_s=1.8, value=0.02),
              BenchFault("seized", start_s=0.8, end_s=0.95), BenchFault("bit_flip", start_s=0.45, signal="cmd_torque_Nm", bit=30),
              BenchFault("bit_flip", start_s=1.2, signal="encoder_count", bit=31), BenchFault("bit_flip", start_s=0.255, signal="cmd_seq", bit=3))
    a, b = both(lambda: run_bench(_WHEEL._setup(program, tmp_path, duration_s=2.0, commands=_commands, drive=drive, faults=faults,
                                                initial_speed_rad_s=12.0))) if (program := wheel_program()) else None
    _same(a, b)
    assert all(fault["steps_applied"] for fault in a.faults) and np.ptp(a.series["wheel_speed_rad_s"]) > 10.0


def test_a_late_step_and_a_missing_output_are_the_same(wheel_program, both, tmp_path):
    """Every step late, and an output that the firmware leaves out."""
    from spacemissionstudio.fil.bench import run_bench

    program = wheel_program()
    a, b = both(lambda: run_bench(_WHEEL._setup(program, tmp_path, duration_s=0.05, commands=_commands, deadline_s=1e-9,
                                                step_timeout_s=5.0)))
    _same(a, b)
    assert a.dropped_steps == a.steps == 6


@pytest.mark.parametrize(("define", "reason"), [("FW_CRASH_AT=50", "program"), ("FW_HANG_AT=20", "did not answer")])
def test_a_crash_and_a_hang_have_the_same_reason(define, reason, wheel_program, both, tmp_path):
    """The reason, and the steps before it."""
    from spacemissionstudio.fil.bench import run_bench

    program = wheel_program((define,))
    a, b = both(lambda: run_bench(_WHEEL._setup(program, tmp_path, commands=_commands, step_timeout_s=1.0)))
    assert reason in a.error and reason in b.error
    if "CRASH" in define and not _WINDOWS:  # a write to a program that has just gone fails in one of two ways
        assert a.error.split(";")[-1].split(":")[-1] == b.error.split(";")[-1].split(":")[-1]
    assert a.steps == b.steps and _differences(a.series, b.series) == []


def test_one_program_flies_many_runs(wheel_program, tmp_path):
    """The Monte Carlo with one process for all runs finds no difference
    between the first flight of run 1 and the one after the others."""
    from spacemissionstudio.fil.monte_carlo import run_monte_carlo
    from spacemissionstudio.schema.firmware import DispersionSpec

    case = CaseConfig("X-1", "bench", 0.5, criteria=[CriterionConfig("max_abs", "motor_current_A", "<=", 10.0, "[A]")],
                      profile=[SegmentConfig("cmd_mode", "hold", value=1.0), SegmentConfig("cmd_torque_Nm", "hold", value=0.02)],
                      runs=3, seed=4, between_runs="reset", dispersions=[DispersionSpec("kt_Nm_per_A", "normal", std_deviation=0.001)])
    result = run_monte_carlo(case, wheel_program(), _WHEEL.RW, _WHEEL._wheel(), "rw1", _WHEEL._RATE_NS, DriveParameters(),
                             run_dir=tmp_path)
    assert result.findings == [] and [r.error for r in result.runs] == [None] * 3


# -- the closed loop ------------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def wheels(build):
    loop = importlib.import_module("test_fil_closed_loop")
    source = (_DATA / "rw_reference" / "rw_firmware.c").read_text(encoding="utf-8")
    return loop, [loop.Firmware(name, build(source, loop.RW, name, loop._RATE_NS)) for name in loop._WHEELS[:2]]


def test_the_closed_loop_is_the_same(wheels, both, tmp_path):
    """Two of four wheels run firmware, the flight software every tenth step."""
    from spacemissionstudio.fil.closed_loop import run_closed_loop

    loop, firmware = wheels
    a, b = both(lambda: run_closed_loop(loop._setup(loop._scenario(0.1), firmware, 5.0, tmp_path)))
    assert a.error is None and b.error is None and a.steps == b.steps == 501
    assert _differences(a.series, b.series) == []
    assert _differences({k: v.data for k, v in a.result.series.items()}, {k: v.data for k, v in b.result.series.items()}) == []
    assert (a.dropped_steps, a.unwritten_steps) == (b.dropped_steps, b.unwritten_steps)


def test_a_step_has_no_python(wheels, wheel_program, tmp_path):
    """Neither on the bench nor in the closed loop."""
    from spacemissionstudio.fil.bench import run_bench
    from spacemissionstudio.fil.closed_loop import run_closed_loop

    program, (loop, firmware) = wheel_program(), wheels
    setup = _WHEEL._setup(program, tmp_path, duration_s=5.0)  # 501 steps; what comes before the run is in this thread
    assert python_in_the_steps(lambda: run_bench(setup), at_least=100) == {}
    closed = loop._setup(loop._scenario(0.1), firmware, 5.0, tmp_path)
    ours = {path.name for folder in ("fil", "sil") for path in (_ROOT / "spacemissionstudio" / folder).rglob("*.py")}
    called = python_in_the_steps(lambda: run_closed_loop(closed), at_least=100)  # the scenario's other models may be in Python
    assert [function for function in called if function[0] in ours or "MsgPayload" in function[0] and "Torque" in function[0]] == []
