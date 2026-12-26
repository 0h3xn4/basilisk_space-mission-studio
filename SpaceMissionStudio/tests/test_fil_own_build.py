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
"""A firmware project built by its own build system (slice SW-20): Make,
CMake and a script make the program the app's own build makes. The
commands never run before the user has agreed to exactly them, on this
computer."""

import json
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

from spacemissionstudio import cli
from spacemissionstudio.fil import build, recipe
from spacemissionstudio.fil.recipe import Recipe
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.base import ScenarioValidationError

_DATA = Path(__file__).resolve().parent / "data" / "fil"
_TEMPLATE = (Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"
             / "07_attitude_pointing_with_adcs_hardware.json")
_MAKEFILE = """include $(SMS_FIRMWARE_DIR)/sms_firmware.mk
out/firmware: rw_firmware.c $(SMS_SOURCES)
\tmkdir -p out
\t$(CC) -O2 $(SMS_CPPFLAGS) $^ -o $@ $(SMS_LDLIBS)
"""
_CMAKE = """cmake_minimum_required(VERSION 3.20)
project(wheel C)
include($ENV{SMS_FIRMWARE_DIR}/sms_firmware.cmake)
add_executable(firmware rw_firmware.c ${SMS_SOURCES})
target_include_directories(firmware PRIVATE ${SMS_INCLUDE_DIRS})
target_compile_definitions(firmware PRIVATE ${SMS_DEFINES})
target_link_libraries(firmware PRIVATE ${SMS_LIBRARIES})
set_target_properties(firmware PROPERTIES RUNTIME_OUTPUT_DIRECTORY_RELEASE ${CMAKE_SOURCE_DIR}/out
                                          RUNTIME_OUTPUT_DIRECTORY ${CMAKE_SOURCE_DIR}/out)
"""
_SCRIPT = """#!/bin/sh
set -e
mkdir -p out
make -f Makefile CC="${CC}"
"""
#: Judged on the host's timing, not on the firmware: RW-11's dropped steps (a 10 ms deadline on a busy CI
#: runner), as in test_fil_rw_cases. Its step time is still checked.
_HOST_TIMED = {("RW-11", "dropped_steps")}
_WITH_CMAKE = ["cmake -S . -B out/work -DCMAKE_BUILD_TYPE=Release", "cmake --build out/work --config Release"]


@pytest.fixture
def home(tmp_path, monkeypatch):
    """The firmware's own folder in the test's folder (short on Windows: FB-11)."""
    root = Path(tempfile.mkdtemp(prefix="smso")) if sys.platform == "win32" else tmp_path / "fil"
    monkeypatch.setattr("spacemissionstudio.fil.project.data_dir", lambda: root)
    monkeypatch.setattr("spacemissionstudio.fil.compilers.data_dir", lambda: root)
    return root


@pytest.fixture
def compiler(home):
    from spacemissionstudio.fil.compilers import find_compilers

    finding = find_compilers(chosen="")
    if finding.selected is None:
        pytest.skip(f"no usable C compiler: {finding.summary}")
    return finding.selected


def _scenario(tmp_path: Path, commands=None, program="out/firmware") -> Path:
    data = json.loads(_TEMPLATE.read_text(encoding="utf-8"))
    source = {"folder": "fw"}
    if commands is not None:
        source["build"] = {"commands": commands, "program": program}
    data["firmware"] = {"version": 1, "projects": [
        {"id": "wheel-fw", "name": "Wheel firmware", "interface": {"kind": "reaction_wheel", "version": 1},
         "spacecraft": "sat-1", "devices": ["rw-1"], "source": source}]}
    folder = tmp_path / "fw"
    folder.mkdir(exist_ok=True)
    (folder / "rw_firmware.c").write_text((_DATA / "rw_reference" / "rw_firmware.c").read_text(encoding="utf-8"),
                                          encoding="utf-8")
    (folder / "Makefile").write_text(_MAKEFILE, encoding="utf-8")
    (folder / "CMakeLists.txt").write_text(_CMAKE, encoding="utf-8")
    (folder / "make.sh").write_text(_SCRIPT, encoding="utf-8")
    (folder / "make.sh").chmod(0o755)
    path = tmp_path / "wheel.json"
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return path


def _build(path: Path, compiler, **options):
    from spacemissionstudio.fil.frames import project_interface
    from spacemissionstudio.fil.interfaces import get
    from spacemissionstudio.fil.project import build_project, target

    scenario = load_scenario(path)
    project = scenario.firmware.projects[0]
    return build_project(target(scenario, project), path, project_interface(project, get("reaction_wheel", 1)),
                         compiler, **options)


@pytest.mark.parametrize("commands", [["make"], _WITH_CMAKE, ["./make.sh"]], ids=["make", "cmake", "script"])
def test_the_projects_own_build_makes_a_program_that_passes_the_same_cases(home, tmp_path, compiler, capsys, commands):
    """fil test with --run-build-commands: the standard cases pass as with
    the app's build, the user's folder stays as it was, and the record
    names the commands and keeps their output."""
    if sys.platform == "win32" and commands != _WITH_CMAKE:
        pytest.skip("a Makefile and a shell script for a POSIX shell")
    path = _scenario(tmp_path, commands)
    before = sorted(p.name for p in (tmp_path / "fw").iterdir())
    status = cli.main(["fil", "test", str(path), "--run-build-commands", "--out", str(home / "evidence")])
    said = capsys.readouterr()
    assert status in (0, 5) and "built wheel-fw for rw-1" in said.out, said.err
    report = json.loads((home / "evidence" / "fil_report.json").read_text(encoding="utf-8"))
    failing = [v for v in report["verdicts"]
               if v["verdict"] != "passed" and (v["case"], v["metric"]) not in _HOST_TIMED]
    assert failing == [] and report["summary"]["counts"]["error"] == 0, said.out
    assert {"RW-01", "RW-11", "RW-16"} <= {case["id"] for case in report["cases"]}
    assert sorted(p.name for p in (tmp_path / "fw").iterdir()) == before
    (file,) = home.glob("projects/wheel-fw-*/builds/*/build.json")
    record = json.loads(file.read_text(encoding="utf-8"))
    assert record["own_build"]["commands"] == commands and f"$ {commands[0]}" in record["own_build"]["output"]
    assert record["sources"].keys() >= {"Makefile", "rw_firmware.c", "fil_gen/sms_firmware.mk"}
    again = _build(path, compiler, run_commands=True)
    assert again.succeeded and not again.reused and again.key == record["build_key"]
    assert build.built_by_app(again.programs["fil_host"])


def test_nothing_runs_before_the_user_agrees_to_exactly_these_commands(home, tmp_path, compiler, capsys):
    """Without an agreement the build is refused before it copies a file.
    An agreement is for these commands and this folder, and stays on this
    computer: the scenario file does not change."""
    mark = tmp_path / "ran"
    program = f"{sys.executable} -c \"open('{mark.as_posix()}', 'w')\"".replace("\\", "/")
    path = _scenario(tmp_path, [program])
    text = path.read_bytes()
    assert cli.main(["fil", "build", str(path)]) == 1
    said = capsys.readouterr().err
    assert "commands of its own" in said and "--run-build-commands" in said
    assert not mark.exists() and not list(home.glob("projects/*/builds/*"))
    folder = tmp_path / "fw"
    mine = Recipe((program,), "out/firmware")
    recipe.agree(mine, folder)
    assert recipe.agreed(mine, folder) and path.read_bytes() == text
    for other, where in ((Recipe((program, "make"), "out/firmware"), folder), (mine, tmp_path),
                         (Recipe((program,), "firmware"), folder)):
        assert not recipe.agreed(other, where)
    result = _build(path, compiler)
    assert mark.exists() and result.error == "the build commands ran, but made no out/firmware"
    recipe.forget(mine, folder)
    with pytest.raises(build.NotAgreed):
        _build(path, compiler)


@pytest.mark.parametrize("command, reason", [
    ("no-such-tool --all", "no-such-tool --all: cannot start"),
    (f"{Path(sys.executable).as_posix()} -c \"import sys; print('step 2 is wrong'); sys.exit(4)\"",
     "exit status 4: step 2 is wrong"),
], ids=["missing", "fails"])
def test_a_command_that_fails_ends_the_build_with_its_reason(home, tmp_path, compiler, command, reason):
    """The commands after it do not run, and there is no program."""
    result = _build(_scenario(tmp_path, [command, "never"]), compiler, run_commands=True)
    assert reason in result.error and not result.programs and len(result.record["commands"]) == 1


def test_a_program_outside_the_copy_is_not_taken(home, tmp_path):
    """A link the commands made cannot lead to another file."""
    if sys.platform == "win32":
        pytest.skip("a symbolic link needs a right of its own on Windows")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "firmware").symlink_to(shutil.which("true"))
    assert recipe.made_program(Recipe(("make",), "firmware"), tmp_path / "src") is None


@pytest.mark.parametrize("commands, program, message", [
    ([], "out/fw", "give 1 to 20 commands"), (["make 'all"], "out/fw", "check its quotes"),
    (["make"], "", "program must not be empty"), (["make"], "../fw", "must stay inside the source folder"),
])
def test_a_wrong_own_build_is_refused(tmp_path, commands, program, message):
    """Validate names the field and what to change."""
    with pytest.raises(ScenarioValidationError, match=message):
        load_scenario(_scenario(tmp_path, commands, program))


def test_the_section_reads_back_and_other_files_are_as_before(tmp_path):
    """source.build is written only when the project has it."""
    scenario = load_scenario(_scenario(tmp_path, ["make"]))
    scenario.save(tmp_path / "again.json")
    again = load_scenario(tmp_path / "again.json")
    assert again.firmware.projects[0].source.build == scenario.firmware.projects[0].source.build
    plain = load_scenario(_scenario(tmp_path))
    plain.save(tmp_path / "plain.json")
    assert '"build"' not in (tmp_path / "plain.json").read_text(encoding="utf-8")
