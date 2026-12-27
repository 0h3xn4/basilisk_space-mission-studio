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
"""The 32-bit build beside the 64-bit one (firmware-in-the-loop slice
FIL-40): ``fil test --also-32-bit`` builds the firmware a second time as
a 32-bit program, runs the same cases and shows both verdicts."""

import dataclasses
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

from spacemissionstudio import cli
from spacemissionstudio.fil import report as fil_report
from spacemissionstudio.fil.build import BuildError, BuildSpec, Target, build
from spacemissionstudio.fil.compilers import zig_target
from spacemissionstudio.fil.flags import FlagOptions, compile_flags, link_flags

_DATA = Path(__file__).resolve().parent / "data" / "fil"
_TEMPLATE = (Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"
             / "07_attitude_pointing_with_adcs_hardware.json")


def test_the_32_bit_target_is_the_same_processor_family():
    """zig's 32-bit target: x86 for x86-64 and arm for aarch64 on Linux,
    x86 with MinGW's library on Windows; the computer's own word size keeps
    the targets of before."""
    assert zig_target("x86_64", windows=False, bits=32) == "x86-linux-musl"
    assert zig_target("aarch64", windows=False, bits=32) == "arm-linux-musleabihf"
    assert zig_target("AMD64", windows=True, bits=32) == "x86-windows-gnu"
    assert zig_target("x86_64", windows=False) == "x86_64-linux-musl"
    assert zig_target("AMD64", windows=True) is None


def test_gcc_and_clang_get_m32_and_zig_its_target():
    """Without a zig target a 32-bit build compiles and links with -m32;
    with one, the target says the word size."""
    options = FlagOptions(word_bits=32)
    assert "-m32" in compile_flags(False, options, (), None)
    assert link_flags(False, options) == ["-m32"]
    assert "-m32" not in compile_flags(False, options, (), "x86-linux-musl")
    assert link_flags(False, options, "x86-linux-musl")[:3] == ["-target", "x86-linux-musl", "-static"]
    assert "-m32" not in compile_flags(False, FlagOptions(), (), None)


def _compiler(kind: str, command: tuple[str, ...]):
    from spacemissionstudio.fil.compilers import Compiler, Probe

    return Compiler(command=command, source="test", kind=kind, version="1", target="x86_64", version_text="",
                    probe=Probe(True, "", 0.0))


def _spec(folder: Path, bits: int = 0) -> BuildSpec:
    return BuildSpec(source_folder=folder, targets=(Target("main", ("main.c",)),),
                     options=FlagOptions(word_bits=bits))


def test_the_build_key_changes_only_for_a_32_bit_build(tmp_path):
    """A build of the computer's own word size keeps its key from before
    slice FIL-40; a 32-bit build has its own key."""
    from spacemissionstudio.fil.build import build_key

    hashes = {"main.c": "0" * 64}
    compiler = _compiler("gcc", ("/usr/bin/gcc",))
    own = build_key(hashes, _spec(tmp_path), compiler)
    assert own != build_key(hashes, _spec(tmp_path, 32), compiler)
    from spacemissionstudio.fil.build import RECORD_FORMAT, compiler_identity

    before = dataclasses.asdict(FlagOptions())
    del before["word_bits"]  # the options as they were before the word size
    data = {"sources": hashes, "targets": [dataclasses.asdict(t) for t in _spec(tmp_path).targets],
            "options": before, "interface": {}, "compiler": compiler_identity(compiler), "format": RECORD_FORMAT}
    assert own == hashlib.sha256(json.dumps(data, sort_keys=True).encode("utf-8")).hexdigest()


def test_clang_cl_cannot_build_a_32_bit_program(tmp_path):
    """clang-cl uses the 64-bit libraries of Visual Studio: the build says so before it starts."""
    (tmp_path / "main.c").write_text("int main(void) { return 0; }\n", encoding="utf-8")
    with pytest.raises(BuildError, match="needs zig, GCC or Clang"):
        build(_spec(tmp_path, 32), _compiler("clang-cl", ("clang-cl.exe",)), tmp_path / "builds")


def _report_with(bits_verdicts: list[tuple[str, str]]) -> dict:
    return {"cases": [{"id": "RW-02", "verdict": "passed"}],
            "verdicts": [{"case": "RW-02", "metric": "steady_state_error", "signal": "motor_torque_Nm",
                          "value": 0.5, "verdict": "passed"}],
            "word_size": {"bits": 32, "build_key": "k", "program_sha256": "s", "compiler": {}, "error": "",
                          "cases": [{"id": "RW-02", "verdict": bits_verdicts[0][0], "error": ""}],
                          "verdicts": [{"case": "RW-02", "metric": "steady_state_error", "signal": "motor_torque_Nm",
                                        "value": 100.0, "verdict": bits_verdicts[0][1]}]}}


def test_the_differences_name_the_case_and_the_criterion():
    """A case and a criterion whose verdict differs between the builds are
    named with both values; builds that agree give no line."""
    lines = fil_report.word_size_differences(_report_with([("failed", "failed")]))
    assert lines[0] == "case RW-02: passed here, failed with the 32-bit build"
    assert "0.5 passed here, 100 failed with 32 bits" in lines[1]
    assert fil_report.word_size_differences(_report_with([("passed", "passed")])) == []
    assert fil_report.word_size_differences({"cases": [], "verdicts": []}) == []


def _zig() -> str | None:
    found = os.environ.get("SMS_TEST_ZIG") or shutil.which("zig")
    return found if found and Path(found).is_file() else None


@pytest.fixture
def home(tmp_path, monkeypatch):
    """The firmware's own folder in the test's folder."""
    root = Path(tempfile.mkdtemp(prefix="smsw")) if sys.platform == "win32" else tmp_path / "fil"
    monkeypatch.setattr("spacemissionstudio.fil.project.data_dir", lambda: root)
    return root


def _scenario(tmp_path: Path, firmware: str) -> Path:
    data = json.loads(_TEMPLATE.read_text(encoding="utf-8"))
    project = {"id": "wheel-fw", "name": "Wheel firmware", "interface": {"kind": "reaction_wheel", "version": 1},
               "spacecraft": "sat-1", "devices": ["rw-1"], "source": {"folder": "fw"}}
    data["firmware"] = {"version": 1, "projects": [project]}
    (tmp_path / "fw").mkdir(exist_ok=True)
    shutil.copy(_DATA / firmware / "rw_firmware.c", tmp_path / "fw" / "rw_firmware.c")
    path = tmp_path / "wheel.json"
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return path


@pytest.mark.skipif(sys.platform == "win32", reason="long has 32 bits in both builds on Windows")
def test_a_long_that_wraps_fails_only_in_the_32_bit_build(home, tmp_path, capsys):
    """The test firmware keeps its time in a long: the 64-bit program
    passes RW-02, the 32-bit one fails it after 2.147 s. The exit status
    is 5, the summary names the difference and the report holds both
    builds' verdicts."""
    pytest.importorskip("Basilisk")
    zig = _zig()
    if zig is None:
        pytest.skip("no zig: set SMS_TEST_ZIG or put zig on the PATH")
    out_dir = tmp_path / "evidence"
    status = cli.main(["fil", "test", str(_scenario(tmp_path, "rw_long_time")), "--case", "RW-02",
                       "--compiler", zig, "--also-32-bit", "--out", str(out_dir)])
    out = capsys.readouterr().out
    assert status == 5, out
    assert "RW-02    PASSED" in out
    assert "32-bit:    0 of 1 cases passed; the verdicts differ:" in out
    assert "case RW-02: passed here, failed with the 32-bit build" in out
    report = fil_report.read(out_dir / "fil_report.json")
    assert report["cases"][0]["verdict"] == "passed"
    assert report["word_size"]["bits"] == 32 and report["word_size"]["cases"][0]["verdict"] == "failed"
    assert report["word_size"]["build_key"] != report["summary"]["build_key"]
    assert "The 32-bit build" in (out_dir / "fil_report.html").read_text(encoding="utf-8")


@pytest.mark.skipif(sys.platform == "win32", reason="the reference firmware's 32-bit build needs zig's musl target")
def test_the_reference_firmware_passes_in_both_builds(home, tmp_path, capsys):
    """The reference firmware has no word-size fault: both builds pass."""
    pytest.importorskip("Basilisk")
    zig = _zig()
    if zig is None:
        pytest.skip("no zig: set SMS_TEST_ZIG or put zig on the PATH")
    status = cli.main(["fil", "test", str(_scenario(tmp_path, "rw_reference")), "--case", "RW-02",
                       "--compiler", zig, "--also-32-bit"])
    out = capsys.readouterr().out
    assert status == 0, out
    assert "32-bit:    1 of 1 cases passed; the same verdicts as above" in out
