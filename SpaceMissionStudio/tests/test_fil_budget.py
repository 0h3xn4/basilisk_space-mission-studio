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
"""The step-time budget (firmware-in-the-loop slice FIL-41): the
program's own step time on the host, times a host-to-target scale the
user sets, against the device period."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.engine.equations import EQUATIONS
from spacemissionstudio.fil.bench import WheelLimits
from spacemissionstudio.fil.cases import FAILED, PASSED, judge
from spacemissionstudio.fil.library.reaction_wheel import standard_cases
from spacemissionstudio.fil.metrics import EQUATIONS as METRIC_EQUATIONS
from spacemissionstudio.fil.metrics import MetricError, compute
from spacemissionstudio.fil.plants.wheel_drive import DriveParameters
from spacemissionstudio.schema.firmware import CriterionConfig

_T = np.round(np.arange(0.0, 1.0, 0.001), 10)  # [s] 1 kHz for 1 s: a 1000 us period
_WHEEL = WheelLimits(0.01, 600.0, 0.05)  # [kg*m^2], [rad/s], [N*m]


def _series(step_us: np.ndarray) -> dict:
    return {"time_s": _T, "step_time_us": step_us}


def test_the_target_step_time_is_the_hosts_times_the_scale():
    """t_99,target = S * t_99; the trace gives both numbers. Dropped steps
    (no time) do not count, and a scale of 0 is refused."""
    steps = np.full(_T.size, 20.0)
    steps[:5] = np.nan  # dropped
    value = compute("target_step_time_p99", _series(steps), "", options={"scale": 25.0})
    assert value.value == pytest.approx(500.0)
    assert [q.value for q in value.trace.inputs] == [pytest.approx(20.0), 25.0]
    assert compute("target_step_time_p99", _series(steps), "").value == pytest.approx(20.0)  # scale 1
    with pytest.raises(MetricError, match="scale must be over 0"):
        compute("target_step_time_p99", _series(steps), "", options={"scale": 0.0})


def test_overruns_count_the_steps_a_slower_device_would_miss():
    """At 1 kHz with a scale of 40, a 30 us host step is 1200 us on the
    target: over the 1000 us period. The period comes from the steps, or
    from the option period_us."""
    steps = np.full(_T.size, 20.0)
    steps[100:110] = 30.0
    series = _series(steps)
    assert compute("budget_overruns", series, "", options={"scale": 40.0}).value == 10.0
    assert compute("budget_overruns", series, "", options={"scale": 10.0}).value == 0.0
    assert compute("budget_overruns", series, "", options={"scale": 40.0, "period_us": 500.0}).value == _T.size
    period = next(q for q in compute("budget_overruns", series, "").trace.inputs if q.symbol == "T")
    assert period.value == pytest.approx(1000.0)


def test_the_budget_criterion_is_in_the_wheel_library_and_judged():
    """RW-11 checks the budget (scale 1 by default), and a criterion with a
    scale passes or fails on it. Both metrics have a catalogue entry."""
    rw11 = next(c for c in standard_cases(_WHEEL) if c.id == "RW-11")
    budget = next(c for c in rw11.criteria if c.metric == "budget_overruns")
    assert budget.options == {"scale": 1.0} and budget.limit == 0.0
    steps = np.full(_T.size, 30.0)
    for scale, verdict in ((10.0, PASSED), (40.0, FAILED)):
        criterion = CriterionConfig("budget_overruns", "", "<=", 0.0, "[-]", options={"scale": scale})
        assert judge(criterion, _series(steps), _WHEEL, DriveParameters()).verdict == verdict
    for metric in ("target_step_time_p99", "budget_overruns"):
        assert METRIC_EQUATIONS[metric] in EQUATIONS


_DATA = Path(__file__).resolve().parent / "data" / "fil"
_TEMPLATE = (Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"
             / "07_attitude_pointing_with_adcs_hardware.json")


@pytest.mark.skipif(sys.platform == "win32" or shutil.which("cc") is None, reason="the host's ELF objects")
def test_the_section_sizes_are_read_from_an_elf_object(tmp_path):
    """Code, constants, data and zeroed data are told apart by their
    section flags, as the host's own compiler lays them out."""
    from spacemissionstudio.fil.target_size import TargetSizeError, elf_sections

    source = tmp_path / "s.c"
    source.write_text("const int table[64] = {1};\nint counter = 3;\nint zeroed[32];\n"
                      "int step(int x) { return table[x & 63] + counter + zeroed[x & 31]; }\n")
    subprocess.run(["cc", "-O1", "-c", str(source), "-o", str(tmp_path / "s.o")], check=True, timeout=120)  # noqa: S603,S607
    sizes = elf_sections((tmp_path / "s.o").read_bytes())
    assert sizes.text > 0 and sizes.rodata >= 256 and sizes.data >= 4 and sizes.bss >= 128
    assert sizes.flash == sizes.text + sizes.rodata + sizes.data and sizes.ram == sizes.data + sizes.bss
    with pytest.raises(TargetSizeError, match="not an ELF"):
        elf_sections(b"MZ not elf")


def _zig() -> str | None:
    return os.environ.get("SMS_TEST_ZIG") or shutil.which("zig")


@pytest.mark.skipif(_zig() is None, reason="needs zig (on the PATH, or SMS_TEST_ZIG)")
def test_fil_size_measures_the_reference_firmware_on_a_microcontroller(tmp_path, capsys):
    """`fil size` compiles the project's own file for a Cortex-M4 and an
    M0+, prints its sections and gates on --max-flash. A zig that is not
    there is a failed measurement."""
    from spacemissionstudio import cli

    data = json.loads(_TEMPLATE.read_text(encoding="utf-8"))
    data["firmware"] = {"version": 1, "projects": [{
        "id": "wheel-fw", "name": "Wheel firmware", "interface": {"kind": "reaction_wheel", "version": 1},
        "spacecraft": "sat-1", "devices": ["rw-1"], "source": {"folder": "fw"}}]}
    (tmp_path / "fw").mkdir()
    shutil.copy(_DATA / "rw_reference" / "rw_firmware.c", tmp_path / "fw" / "rw_firmware.c")
    scenario = tmp_path / "wheel.json"
    scenario.write_text(json.dumps(data), encoding="utf-8")
    flash = {}
    for target in ("cortex-m4", "cortex-m0plus"):
        assert cli.main(["fil", "size", str(scenario), "--target", target, "--zig", _zig()]) == 0
        out = capsys.readouterr().out
        assert "rw_firmware.c" in out and f"{target} (zig " in out
        flash[target] = int(out.split(" B of flash")[0].rsplit(" ", 1)[1])
    assert flash["cortex-m4"] > 0 and flash["cortex-m0plus"] > 0
    assert cli.main(["fil", "size", str(scenario), "--zig", _zig(), "--max-flash", "10"]) == 5
    assert "is over --max-flash 10 B" in capsys.readouterr().err
    assert cli.main(["fil", "size", str(scenario), "--zig", str(tmp_path / "no-zig")]) == 3
