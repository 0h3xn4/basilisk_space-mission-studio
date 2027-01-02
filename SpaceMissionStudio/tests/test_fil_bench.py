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
"""The wheel bench (slice FIL-15, decisions FB15-1 to FB15-6): a C
firmware built in the test drives Basilisk's wheel through the motor
drive; a crash or a hang of the firmware is an error of that run, and the
next run works."""

import math
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.fil.interfaces import get
from spacemissionstudio.fil.plants.wheel_drive import DriveParameters
from spacemissionstudio.schema.scenario import ActuatorConfig

RW = get("reaction_wheel", 1)
_WINDOWS = sys.platform == "win32"
_RATE_NS = 10_000_000  # [ns] 100 Hz
_JS = 0.01  # [kg*m^2]
_U_MAX = 0.05  # [N*m]

# Torque mode: current control at cmd_torque / k_t. Speed mode: a P loop on the measured speed.
# FW_CRASH_AT / FW_HANG_AT (defines): misbehave at that step.
_FIRMWARE = r"""
#include <string.h>
#include "fil_reaction_wheel_v1.h"

static FilRwConfig cfg;
static unsigned long steps;

void fil_rw_init(void)
{
}

void fil_rw_reset(const FilRwConfig *config, const FilRwInputs *inputs)
{
    (void)inputs;
    cfg = *config;
    steps = 0;
}

void fil_rw_step(const FilRwInputs *inputs, FilRwOutputs *outputs, FilRwTelemetry *telemetry)
{
    float torque = 0.0f;
    steps++;
#ifdef FW_CRASH_AT
    if (steps == FW_CRASH_AT) {
        volatile int *nowhere = (volatile int *)0;
        *nowhere = 1;
    }
#endif
#ifdef FW_HANG_AT
    if (steps == FW_HANG_AT) {
        for (;;) {
        }
    }
#endif
    memset(telemetry, 0, sizeof *telemetry);
    if (inputs->cmd_mode == FIL_RW_CMD_TORQUE) {
        torque = inputs->cmd_torque_Nm;
    } else if (inputs->cmd_mode == FIL_RW_CMD_SPEED) {
        torque = 0.01f * (inputs->cmd_speed_rad_s - inputs->speed_meas_rad_s);
    }
    outputs->drive_mode = inputs->cmd_mode == FIL_RW_CMD_IDLE ? FIL_RW_DRIVE_OFF : FIL_RW_DRIVE_CURRENT;
    outputs->current_cmd_A = torque / cfg.kt_Nm_per_A;
    outputs->voltage_cmd_V = 0.0f;
    outputs->status_flags = inputs->bus_voltage_V < 22.0f ? FIL_RW_STATUS_UNDERVOLTAGE : 0u;
    telemetry->speed_est_rad_s = inputs->speed_meas_rad_s;
    telemetry->config_echo_kt_Nm_per_A = cfg.kt_Nm_per_A;
    telemetry->debug[2] = (float)inputs->cmd_seq;
}
"""


@pytest.fixture(scope="module")
def compiler():
    from spacemissionstudio.fil.compilers import find_compilers

    finding = find_compilers(chosen="")
    if finding.selected is None:
        pytest.skip(f"no usable C compiler: {finding.summary}")
    return finding.selected


def _folder(tmp_path_factory, name: str) -> Path:
    return Path(tempfile.mkdtemp(prefix="smsb")) if _WINDOWS else tmp_path_factory.mktemp(name)


def _program(compiler, root: Path, defines: tuple[str, ...] = ()) -> Path:
    from spacemissionstudio.fil.build import build
    from spacemissionstudio.fil.device_build import device_spec
    from spacemissionstudio.fil.flags import FlagOptions

    source = root / "src"
    source.mkdir(parents=True)
    (source / "fw.c").write_text(_FIRMWARE)
    options = FlagOptions(warnings="embedded", warnings_as_errors=True, defines=defines)
    result = build(device_spec(source, RW, ("fw.c",), options=options, device="rw1", rate_ns=_RATE_NS),
                   compiler, root / "builds")
    assert result.succeeded, result.error + "\n" + "\n".join(f.text for f in result.findings)
    return result.programs["fil_host"]


@pytest.fixture(scope="module")
def programs(compiler, tmp_path_factory):
    root = _folder(tmp_path_factory, "bench")
    return {"good": _program(compiler, root / "good"),
            "crash": _program(compiler, root / "crash", ("FW_CRASH_AT=50",)),
            "hang": _program(compiler, root / "hang", ("FW_HANG_AT=20",))}


def _wheel() -> ActuatorConfig:
    return ActuatorConfig(kind="reaction_wheel", name="rw1",
                          params={"gsHat_B": [1.0, 0.0, 0.0], "Js": _JS, "u_max": _U_MAX, "Omega_max": 6000.0})


def _setup(program: Path, tmp_path: Path, **values):
    from spacemissionstudio.fil.bench import BenchSetup

    defaults = {"program": program, "interface": RW, "wheel": _wheel(), "device": "rw1", "rate_ns": _RATE_NS,
                "duration_s": 1.0, "drive": DriveParameters(current_noise_A=0.0, current_step_A=0.0),
                "run_dir": tmp_path / "run"}
    defaults.update(values)
    return BenchSetup(**defaults)


def test_a_torque_command_spins_the_wheel_as_the_drive_and_the_wheel_say(programs, tmp_path):
    """Torque mode, 0.02 N*m for 1 s, ideal current loop: the wheel speed
    is u*t/Js at each step, from Basilisk's wheel; the outputs act over
    the step after the inputs (design section 8.4)."""
    from spacemissionstudio.fil.bench import run_bench

    torque = 0.02  # [N*m]
    result = run_bench(_setup(programs["good"], tmp_path,
                              commands=lambda t: {"cmd_mode": 1, "cmd_torque_Nm": torque}))
    assert result.ok, result.error
    s = result.series
    assert result.steps == 101 and result.dropped_steps == 0 and result.unwritten_steps == 0
    assert np.allclose(s["time_s"], np.arange(101) * 0.01)
    assert np.allclose(s["motor_torque_Nm"], torque, rtol=1e-6)
    assert np.allclose(s["wheel_speed_rad_s"], torque / _JS * s["time_s"], rtol=1e-6, atol=1e-9)
    assert s["config_echo_kt_Nm_per_A"][0] == pytest.approx(0.02, rel=1e-6)
    assert list(s["cmd_seq"][:4]) == [0, 1, 2, 3] and list(s["debug[2]"][:4]) == [0, 1, 2, 3]
    assert result.wheel.inertia_kg_m2 == pytest.approx(_JS)
    assert result.wheel.speed_max_rad_s == pytest.approx(6000.0 * 2.0 * math.pi / 60.0)


def test_the_encoder_and_the_count_measure_the_wheel(programs, tmp_path):
    """From 100 rad/s idle: the encoder's speed is within one count per
    step of the wheel's, the count follows the angle."""
    from spacemissionstudio.fil.bench import run_bench

    result = run_bench(_setup(programs["good"], tmp_path, duration_s=0.5, initial_speed_rad_s=100.0))
    assert result.ok, result.error
    s = result.series
    resolution = 2.0 * math.pi / 1024 / 0.01  # [rad/s] one count per step
    speed = s["wheel_speed_rad_s"]
    assert np.all(np.abs(s["speed_meas_rad_s"][2:] - speed[2:]) <= resolution + 1e-9)
    angle = np.cumsum(np.r_[0.0, 0.5 * (speed[1:] + speed[:-1]) * 0.01])
    assert np.array_equal(s["encoder_count"], np.floor(angle / (2.0 * math.pi) * 1024) % 2 ** 32)
    assert np.all(s["drive_mode"] == 0) and np.all(s["motor_torque_Nm"] == 0.0)


def test_a_speed_loop_on_the_bench_settles(programs, tmp_path):
    """A firmware speed loop is at its 10 rad/s command after 5 s on the bench, to an encoder step."""
    from spacemissionstudio.fil.bench import run_bench

    result = run_bench(_setup(programs["good"], tmp_path, duration_s=5.0,
                              commands=lambda t: {"cmd_mode": 2, "cmd_speed_rad_s": 10.0}))
    assert result.ok, result.error
    s = result.series
    assert s["wheel_speed_rad_s"][-1] == pytest.approx(10.0, abs=1.0)  # the encoder's step is 0.61 rad/s


def test_a_motor_has_the_temperature_of_its_settings(programs, tmp_path):
    """A case that gives no temperature runs the motor at the one of its settings."""
    from spacemissionstudio.fil.bench import run_bench

    drive = DriveParameters(current_noise_A=0.0, current_step_A=0.0, temperature_degC=55.0)
    result = run_bench(_setup(programs["good"], tmp_path, duration_s=0.1, drive=drive))
    assert result.ok and np.all(result.series["temperature_degC"] == 55.0)


def test_the_profile_drives_the_bus_and_can_freeze_the_command_count(programs, tmp_path):
    """The profile sets the bus voltage, and freeze_cmd_seq stops the command count."""
    from spacemissionstudio.fil.bench import FREEZE_SEQ, run_bench

    def commands(t):
        return {"cmd_mode": 1, "bus_voltage_V": 20.0 if t >= 0.5 else 28.0, FREEZE_SEQ: t >= 0.3}

    result = run_bench(_setup(programs["good"], tmp_path, commands=commands))
    s = result.series
    assert result.ok, result.error
    assert np.all((s["status_flags"] == 4) == (s["time_s"] >= 0.5 - 1e-9))
    frozen = s["cmd_seq"][s["time_s"] >= 0.3 - 1e-9]
    assert np.all(frozen == frozen[0]) and frozen[0] == 29


def test_a_noisy_current_sensor_repeats_with_its_seed(programs, tmp_path):
    """The current sensor's noise is the same for the same seed and differs for another."""
    from spacemissionstudio.fil.bench import run_bench

    drive = DriveParameters()
    runs = [run_bench(_setup(programs["good"], tmp_path / str(k), duration_s=0.2, drive=drive, seed=seed,
                             commands=lambda t: {"cmd_mode": 1, "cmd_torque_Nm": 0.01}))
            for k, seed in enumerate((1, 1, 2))]
    assert all(r.ok for r in runs)
    first, again, other = (r.series["current_meas_A"] for r in runs)
    assert np.array_equal(first, again) and not np.array_equal(first, other)
    assert np.allclose(first[1:] / 0.001, np.round(first[1:] / 0.001))  # the sensor's step size


def test_a_crashing_firmware_is_an_error_and_the_next_run_works(programs, tmp_path):
    """The crash ends that run with the reason; the series stop there."""
    from spacemissionstudio.fil.bench import run_bench

    crashed = run_bench(_setup(programs["crash"], tmp_path / "crash",
                               commands=lambda t: {"cmd_mode": 1, "cmd_torque_Nm": 0.01}))
    assert not crashed.ok
    assert "program" in crashed.error and ("signal" in crashed.error or "status" in crashed.error
                                            or "access violation" in crashed.error), crashed.error
    assert 45 <= crashed.steps <= 50
    good = run_bench(_setup(programs["good"], tmp_path / "good", duration_s=0.1))
    assert good.ok, good.error


def test_a_hanging_firmware_is_an_error_after_the_step_timeout(programs, tmp_path):
    """A firmware that stops answering ends the run with an error after the step timeout."""
    from spacemissionstudio.fil.bench import run_bench

    hung = run_bench(_setup(programs["hang"], tmp_path, step_timeout_s=1.0))
    assert not hung.ok and "did not answer" in hung.error, hung.error
    assert hung.steps < 25


def test_a_deadline_counts_late_steps_as_dropped(programs, tmp_path):
    """A deadline of 1 ns: every answer is late; the outputs are held (the
    drive stays off) and the count says so."""
    from spacemissionstudio.fil.bench import run_bench

    result = run_bench(_setup(programs["good"], tmp_path, duration_s=0.05, deadline_s=1e-9, step_timeout_s=5.0,
                              commands=lambda t: {"cmd_mode": 1, "cmd_torque_Nm": 0.01}))
    assert result.ok, result.error
    assert result.dropped_steps == result.steps and np.all(result.series["motor_torque_Nm"] == 0.0)


def test_a_program_for_another_device_is_refused(compiler, tmp_path_factory, tmp_path):
    """A program built for another device name is refused at the handshake."""
    from spacemissionstudio.fil.bench import run_bench

    result = run_bench(_setup(_program(compiler, _folder(tmp_path_factory, "other")), tmp_path, device="rw2"))
    assert not result.ok and "names its device 'rw1'" in result.error
