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

"""The build pipeline of firmware in the loop (slices FIL-04 and FIL-05;
design section 11): a build with the system compiler, a reused build, a
refused flag, a cancel, a path that leaves the folder, a failed compile
with its findings in ``build.json``, and the export's own build (slice
SW-06: ``fsw_host`` and ``fsw_adapter_host``, found by the SIL form)."""

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

from spacemissionstudio.fil import build as fil_build
from spacemissionstudio.fil.build import BuildError, BuildSpec, Target
from spacemissionstudio.fil.compilers import Cancelled, find_compilers
from spacemissionstudio.fil.flags import FlagError, FlagOptions, check, compile_flags, refusal

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"


@pytest.fixture
def short_home(tmp_path, monkeypatch):
    """The app's home folder: ``tmp_path``, but a short folder on Windows.
    MSVC's ``cl.exe`` cannot open a path over 260 characters (decision
    FB-11), and pytest's folders there are about 110 characters long."""
    if sys.platform != "win32":
        yield tmp_path
        return
    folder = Path(tempfile.mkdtemp(prefix="sms"))
    monkeypatch.setattr(Path, "home", lambda: folder)
    yield folder
    shutil.rmtree(folder, ignore_errors=True)


@pytest.fixture(scope="module")
def compiler():
    """The system compiler that passes the probe, or skip."""
    finding = find_compilers(chosen="")
    if finding.selected is None:
        pytest.skip(f"no usable C compiler: {finding.summary}")
    return finding.selected


def _project(folder: Path, body: str = "return add(2, 3) == 5 ? 0 : 1;") -> Path:
    (folder / "include").mkdir(parents=True)
    (folder / "include" / "add.h").write_text("#ifndef ADD_H\n#define ADD_H\nint add(int a, int b);\n#endif\n")
    (folder / "add.c").write_text('#include "add.h"\nint add(int a, int b) { return a + b; }\n')
    (folder / "main.c").write_text('#include <stdio.h>\n#include "add.h"\nint main(void) { ' + body + " }\n")
    return folder


def _spec(folder: Path, **options) -> BuildSpec:
    return BuildSpec(folder, (Target("demo", ("main.c", "add.c"), include_dirs=("include",)),),
                     FlagOptions(warnings="minimal", **options))


def test_a_build_with_the_system_compiler_is_recorded_and_reused(compiler, tmp_path):
    """The snapshot's files are hashed, compiled in parallel and linked;
    build.json names the key, the compiler, each command, the sources and
    the program with their SHA-256. The same sources and flags reuse the
    build; a changed file builds again under a new key. Hidden and build*
    folders stay out of the snapshot."""
    from spacemissionstudio.hashing import file_sha256

    source = _project(tmp_path / "src")
    (source / ".git").mkdir()
    (source / ".git" / "HEAD").write_text("ref")
    (source / "build").mkdir()
    (source / "build" / "old.o").write_bytes(b"\0")
    result = fil_build.build(_spec(source), compiler, tmp_path / "builds")
    assert result.succeeded and not result.reused, result.error
    program = result.programs["demo"]
    assert program.is_file()
    record = json.loads((result.folder / "build.json").read_text())
    assert record["succeeded"] and record["build_key"] == result.key and result.folder.name == result.key[:16]
    assert set(record["sources"]) == {"add.c", "main.c", "include/add.h"}
    assert record["sources"]["add.c"] == file_sha256(source / "add.c")
    assert record["programs"]["demo"]["sha256"] == file_sha256(program)
    assert record["compiler"]["command"] == list(compiler.command) and len(record["commands"]) == 3
    assert record["app_version"] and record["built_utc"].endswith("Z")
    again = fil_build.build(_spec(source), compiler, tmp_path / "builds")
    assert again.reused and again.key == result.key and again.programs["demo"] == program
    (source / "add.c").write_text('#include "add.h"\nint add(int a, int b) { return b + a; }\n')
    changed = fil_build.build(_spec(source), compiler, tmp_path / "builds")
    assert changed.succeeded and not changed.reused and changed.key != result.key
    if sys.platform != "win32":
        assert oct((tmp_path / "builds").stat().st_mode & 0o777) == "0o700"


def test_refused_flags_say_why(tmp_path):
    """Flags that load code into the compiler or read outside the snapshot
    are refused with the reason (design section 11.3); an include folder
    inside the source folder is fine."""
    (tmp_path / "inc").mkdir()
    for flag in ("-fplugin=evil.so", "-Xclang", "-specs=x", "@flags.txt", "-B/tmp", "--sysroot=/", "-isystem",
                 "-I/usr/include", "-I../outside", "/analyze:plugin", "-o", "-load"):
        assert refusal(flag, tmp_path), flag
    assert refusal("-Iinc", tmp_path) == "" and refusal("-DFOO=1", tmp_path) == "" and refusal("-O3") == ""
    with pytest.raises(FlagError, match="fplugin"):
        check(FlagOptions(extra=("-fplugin=evil.so",)), tmp_path)
    with pytest.raises(FlagError, match="outside the source folder"):
        check(FlagOptions(include_dirs=("../x",)), tmp_path)
    with pytest.raises(FlagError, match="C standard"):
        check(FlagOptions(standard="c89"))
    with pytest.raises(FlagError, match="define"):
        check(FlagOptions(defines=("1BAD",)))
    embedded = compile_flags(False, FlagOptions())
    assert embedded[:5] == ["-std=c11", "-O2", "-g", "-ffp-contract=off", "-fno-common"] and "-Wconversion" in embedded
    assert compile_flags(True, FlagOptions(warnings="minimal", warnings_as_errors=True))[-2:] == ["/W3", "/WX"]
    # MSVC knows c11 and c17 only, and has no gnu names
    for standard, msvc in (("c99", "c11"), ("gnu99", "c11"), ("gnu11", "c11"), ("gnu17", "c17"), ("c17", "c17")):
        assert f"/std:{msvc}" in compile_flags(True, FlagOptions(standard=standard)), standard


def test_a_refused_flag_or_a_path_outside_stops_the_build_before_it_starts(compiler, tmp_path):
    """A refused flag, a source that is not in the folder and a link that
    leaves it are refused; nothing is built and no snapshot stays."""
    source = _project(tmp_path / "src")
    with pytest.raises(FlagError):
        fil_build.build(_spec(source, extra=("-fplugin=evil.so",)), compiler, tmp_path / "builds")
    spec = BuildSpec(source, (Target("demo", ("main.c", "../secret.c")),))
    with pytest.raises(BuildError, match="not in the source folder"):
        fil_build.build(spec, compiler, tmp_path / "builds")
    if sys.platform != "win32":
        (tmp_path / "secret.c").write_text("int secret;\n")
        os.symlink(tmp_path / "secret.c", source / "secret.c")
        with pytest.raises(BuildError, match="outside the source folder"):
            fil_build.build(_spec(source), compiler, tmp_path / "builds")
    assert not list((tmp_path / "builds").glob("incoming-*"))


def test_a_cancelled_build_stops_and_leaves_no_snapshot(compiler, tmp_path):
    """Cancel during the snapshot or the compiles raises Cancelled and
    keeps no half-made build."""
    source = _project(tmp_path / "src")
    with pytest.raises(Cancelled):
        fil_build.build(_spec(source), compiler, tmp_path / "builds", cancelled=lambda: True)
    assert not [p for p in (tmp_path / "builds").iterdir() if (p / "build.json").exists()]
    assert not list((tmp_path / "builds").glob("incoming-*"))


def test_a_failed_compile_gives_its_findings_and_is_recorded_but_never_reused(compiler, tmp_path):
    """A compile error fails the build with its first error as the reason;
    the warnings and the error are findings with file, line and flag, in
    build.json too. The failed build is built again next time."""
    source = _project(tmp_path / "src", body="int unused; return undefined_name;")
    spec = BuildSpec(source, (Target("demo", ("main.c", "add.c"), include_dirs=("include",)),),
                     FlagOptions(warnings="minimal"))
    result = fil_build.build(spec, compiler, tmp_path / "builds")
    assert not result.succeeded and "undefined_name" in result.error and not result.programs
    errors = [f for f in result.findings if f.severity == "error"]
    assert errors and errors[0].file.endswith("main.c") and errors[0].line == 3
    record = json.loads((result.folder / "build.json").read_text())
    assert not record["succeeded"] and record["findings"] and record["programs"] == {}
    assert not fil_build.build(spec, compiler, tmp_path / "builds").reused


def test_old_builds_are_pruned_to_the_newest_few(compiler, tmp_path):
    """Builds folders keep the newest KEEP_BUILDS builds."""
    source = _project(tmp_path / "src")
    for i in range(fil_build.KEEP_BUILDS + 2):
        (source / "add.c").write_text(f'#include "add.h"\nint add(int a, int b) {{ return a + b + {i} - {i}; }}\n')
        assert fil_build.build(_spec(source), compiler, tmp_path / "builds").succeeded
    assert len([p for p in (tmp_path / "builds").iterdir() if p.is_dir()]) == fil_build.KEEP_BUILDS


@pytest.mark.requires_basilisk
@pytest.mark.requires_gui
def test_the_export_builds_in_the_app_and_the_sil_form_takes_its_program(compiler, tmp_path, short_home, qtbot):
    """Slice SW-06 (review FSW-UX-02): the export's fsw_host and
    fsw_adapter_host build with the FIL pipeline, answer "info", replay the
    recorded run, and the latest build is what the SIL form chooses, its
    SHA-256 checked against the record. A program changed after the build
    is not taken."""
    import subprocess

    from spacemissionstudio.fil.export_build import build_export, builds_folder, latest_programs
    from spacemissionstudio.fsw_export.records import export_flight_software
    from spacemissionstudio.gui.sil_dialog import SilRunDialog, default_program
    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(next(_TEMPLATES.glob("06_*.json")))
    export = tmp_path / "export"
    export_flight_software(scenario, "sat-1", export, steps=10)
    assert default_program(export) is None
    result = build_export(export, compiler)
    assert result.succeeded, result.error
    assert set(result.programs) == {"fsw_host", "fsw_adapter_host"}
    assert result.folder.is_relative_to(builds_folder(export)) and not (export / "build").exists()
    assert not [f for f in result.findings if f.severity == "error"]
    host = result.programs["fsw_host"]
    replay = subprocess.run([str(host), "replay", str(export / "tests/data/replay_inputs.trace"),  # noqa: S603
                             str(tmp_path / "out.trace"), "--expect",
                             str(export / "tests/data/replay_expected.trace")],
                            capture_output=True, text=True, timeout=120)
    assert replay.returncode == 0, replay.stdout + replay.stderr
    assert latest_programs(export) == result.programs
    assert default_program(export) == host
    form = SilRunDialog("sat-1", export)
    qtbot.addWidget(form)
    assert form.path_edit.text() == str(host) and "built in the app" in form.kind_label.text()
    host.write_bytes(host.read_bytes() + b"\0")  # changed after the build: no longer the recorded program
    assert "fsw_host" not in latest_programs(export)
