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
"""The fixed-point checks (firmware-in-the-loop slice FIL-40, design
section 15.3): ``fil size --fixed-point`` compiles the firmware for a
microcontroller without a floating-point unit with ``-Wconversion
-Wdouble-promotion``, and lists the conversions and each floating-point
function the code calls."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from spacemissionstudio.fil.target_size import float_calls, undefined_symbols

_DATA = Path(__file__).resolve().parent / "data" / "fil"
_TEMPLATE = (Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"
             / "07_attitude_pointing_with_adcs_hardware.json")
_FLOAT_CODE = ("#include <math.h>\n#include <stdint.h>\n"
               "float g(float a, double b) { int32_t i = a; uint16_t s = i; return a * 2.5f + (float)b + sqrtf(a) + s; }\n")
_INTEGER_CODE = ("#include <stdint.h>\n"
                 "int32_t q15_mul(int32_t a, int32_t b) { return (int32_t)(((int64_t)a * b) >> 15); }\n")


def _zig() -> str | None:
    return os.environ.get("SMS_TEST_ZIG") or shutil.which("zig")


def test_the_floating_point_calls_are_told_from_the_others():
    """Arm's run-time helpers, the compiler run time's soft-float names
    and <math.h> functions do floating point; integer division, memcpy
    and the unwinder do not."""
    names = ["__aeabi_fadd", "__aeabi_d2iz", "__aeabi_ui2f", "__aeabi_l2d", "__addsf3", "__floatsisf",
             "__fixunsdfsi", "__extendsfdf2", "__truncdfsf2", "sqrtf", "fabs", "atan2f",
             "__aeabi_idiv", "__aeabi_uldivmod", "__aeabi_memcpy", "__aeabi_unwind_cpp_pr0", "memset", "fil_rw_step"]
    assert float_calls(names) == names[:12]


@pytest.mark.skipif(not sys.platform.startswith("linux") or shutil.which("cc") is None,
                    reason="needs the host's C compiler writing ELF objects (Linux)")
def test_the_undefined_names_are_read_from_the_symbol_table(tmp_path):
    """The functions an object calls but does not define come from its
    symbol table; the functions it defines are not among them."""
    source = tmp_path / "f.c"
    source.write_text(_FLOAT_CODE, encoding="utf-8")
    subprocess.run(["cc", "-O1", "-c", str(source), "-o", str(tmp_path / "f.o")], check=True,  # noqa: S603,S607
                   timeout=120)
    names = undefined_symbols((tmp_path / "f.o").read_bytes())
    assert "sqrtf" in names and "g" not in names


@pytest.mark.skipif(_zig() is None, reason="needs zig (on the PATH, or SMS_TEST_ZIG)")
def test_floating_point_code_calls_helpers_on_a_core_without_an_fpu(tmp_path):
    """On a Cortex-M0+ each floating-point operation is a call: the checks
    list them and the implicit conversions. Q15 integer code passes."""
    from spacemissionstudio.fil.target_size import measure

    (tmp_path / "float.c").write_text(_FLOAT_CODE, encoding="utf-8")
    (tmp_path / "q15.c").write_text(_INTEGER_CODE, encoding="utf-8")
    size = measure(tmp_path, ["float.c", "q15.c"], target="cortex-m0plus", zig=_zig(), fixed_point=True)
    assert {"__aeabi_fadd", "__aeabi_fmul", "__aeabi_f2iz", "sqrtf"} <= set(size.float_calls["float.c"])
    assert size.float_calls["q15.c"] == []
    assert [(f.file, f.line) for f in size.conversions] == [("float.c", 3), ("float.c", 3)]
    assert not size.fixed_point_passed
    lines = size.fixed_point_lines()
    assert lines[0] == "Conversions (-Wconversion -Wdouble-promotion): 2"
    assert "Floating point on cortex-m0plus: calls" in lines
    integer = measure(tmp_path, ["q15.c"], target="cortex-m0plus", zig=_zig(), fixed_point=True)
    assert integer.fixed_point_passed
    assert integer.fixed_point_lines()[-1] == "Floating point on cortex-m0plus: none"


@pytest.mark.skipif(_zig() is None, reason="needs zig (on the PATH, or SMS_TEST_ZIG)")
def test_fil_size_fixed_point_fails_the_floating_point_reference_firmware(tmp_path, capsys):
    """The reference firmware works in float: `fil size --fixed-point`
    compiles it for the M0+ by default, lists its calls and exits with 5."""
    from spacemissionstudio import cli

    data = json.loads(_TEMPLATE.read_text(encoding="utf-8"))
    data["firmware"] = {"version": 1, "projects": [{
        "id": "wheel-fw", "name": "Wheel firmware", "interface": {"kind": "reaction_wheel", "version": 1},
        "spacecraft": "sat-1", "devices": ["rw-1"], "source": {"folder": "fw"}}]}
    (tmp_path / "fw").mkdir()
    shutil.copy(_DATA / "rw_reference" / "rw_firmware.c", tmp_path / "fw" / "rw_firmware.c")
    scenario = tmp_path / "wheel.json"
    scenario.write_text(json.dumps(data), encoding="utf-8")
    assert cli.main(["fil", "size", str(scenario), "--zig", _zig(), "--fixed-point"]) == 5
    captured = capsys.readouterr()
    assert "cortex-m0plus (zig " in captured.out and "Floating point on cortex-m0plus: calls" in captured.out
    assert "rw_firmware.c: " in captured.out and "__aeabi_fmul" in captured.out
    assert "uses floating point" in captured.err
