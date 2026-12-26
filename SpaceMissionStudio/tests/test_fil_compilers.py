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


"""The compiler finder of firmware in the loop (slice FIL-02, decision
FIL-1; design section 10.1).

Fake compilers stand in for GCC, Clang, MSVC and zig: small Python
programs on a temporary ``PATH`` that print the recorded version text of
each and write a program when asked to compile. The real compilers of the
machine are tested too: the system compiler on Linux, and MSVC through
``vswhere.exe`` on the Windows runner. Its detection time goes into the
test report (``record_property``) and, as a warning, into the job's log,
which the decisions quote (slice FIL-02, "Done when")."""

import json
import os
import sys
import textwrap
import time
import warnings
from pathlib import Path

import pytest

from spacemissionstudio.fil import compilers

WINDOWS = sys.platform == "win32"

# Recorded version texts (the first lines of each).
GCC_VERSION = ("gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0\nCopyright (C) 2023 Free Software Foundation, Inc.\n"
               "This is free software; see the source for copying conditions.")
CLANG_VERSION = ("Ubuntu clang version 18.1.3 (1ubuntu1)\nTarget: x86_64-pc-linux-gnu\nThread model: posix\n"
                 "InstalledDir: /usr/lib/llvm-18/bin")
CLANG_CL_VERSION = ("clang version 19.1.5\nTarget: x86_64-pc-windows-msvc\nThread model: posix\n"
                    "InstalledDir: C:\\Program Files\\LLVM\\bin")
MSVC_BANNER = ("Microsoft (R) C/C++ Optimizing Compiler Version 19.44.35211 for x64\n"
               "Copyright (C) Microsoft Corporation.  All rights reserved.\n\n"
               "usage: cl [ option... ] filename... [ /link linkoption... ]")
ZIG_VERSION = "0.17.1"
MINGW_VERSION = ("gcc.exe (MinGW-W64 x86_64-ucrt-posix-seh, built by Brecht Sanders, r1) 14.2.0\n"
                 "Copyright (C) 2024 Free Software Foundation, Inc.")

_FAKE = textwrap.dedent('''\
    import json, os, sys, time
    from pathlib import Path

    me = Path(sys.argv[0])
    spec = json.loads(me.with_name(me.stem + ".json").read_text())
    with open(me.with_name(me.stem + ".calls"), "a") as log:
        log.write(" ".join(sys.argv[1:]) + "\\n")
    args = sys.argv[1:]
    if spec.get("zig") and args[:1] == ["cc"]:
        args = args[1:]
    if spec.get("zig") and args == ["version"]:
        print(spec["version"]); sys.exit(0)
    if args == ["--version"] or (spec.get("msvc") and not args):
        print(spec["version"]); sys.exit(0)
    if args == ["-dumpmachine"]:
        print(spec["machine"]); sys.exit(0)
    out = next((a[3:] for a in args if a.startswith("/Fe")), None)
    if "-o" in args:
        out = args[args.index("-o") + 1]
    probe = spec.get("probe", "ok")
    if probe == "hang":
        me.with_name(me.stem + ".pid").write_text(str(os.getpid()))
        time.sleep(30)
    if probe == "no-stdint":
        print("sms_fil_probe.c:3:10: fatal error: stdint.h: No such file or directory"); sys.exit(1)
    if probe == "no-crt":
        print("/usr/bin/ld: cannot find crt1.o: No such file or directory"); sys.exit(1)
    Path(out).write_text("program")
    with open(me.with_name(me.stem + ".args"), "w") as log:
        log.write(json.dumps(args))
''')


def fake(folder: Path, name: str, version: str, machine: str = "x86_64-linux-gnu", **spec) -> Path:
    """A fake compiler ``name`` in ``folder``: a launcher that runs the
    fake program with this Python."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.py").write_text(_FAKE)
    (folder / f"{name}.json").write_text(json.dumps({"version": version, "machine": machine, **spec}))
    if WINDOWS:
        launcher = folder / f"{name}.cmd"
        launcher.write_text(f'@"{sys.executable}" "{folder / (name + ".py")}" %*\r\n')
    else:
        launcher = folder / name
        launcher.write_text(f"#!{sys.executable}\nimport runpy, sys\nsys.argv[0] = {str(folder / name)!r}\n"
                            f"runpy.run_path({str(folder / (name + '.py'))!r}, run_name='__main__')\n")
        launcher.chmod(0o755)
    return launcher


def calls(launcher: Path) -> list[str]:
    log = launcher.with_name(launcher.stem + ".calls")
    return log.read_text().splitlines() if log.exists() else []


def linux_search(folder: Path, chosen: str = "", cc: str = "", bundled: str | None = None):
    environ = {"PATH": str(folder)}
    if cc:
        environ["CC"] = cc
    return compilers.candidates(chosen, environ=environ, windows=False, bundled=lambda: bundled)


# ---- reading the version texts ---------------------------------------------------------------------------------

@pytest.mark.parametrize(("text", "command", "kind", "version"), [
    (GCC_VERSION, "/usr/bin/gcc", "gcc", "13.3.0"),
    (MINGW_VERSION, "C:/mingw64/bin/gcc.exe", "gcc", "14.2.0"),
    (CLANG_VERSION, "/usr/bin/clang", "clang", "18.1.3"),
    ("Apple clang version 15.0.0 (clang-1500.3.9.4)\nTarget: arm64-apple-darwin23.4.0", "/usr/bin/cc", "clang",
     "15.0.0"),
    (CLANG_CL_VERSION, "C:/LLVM/bin/clang-cl.exe", "clang-cl", "19.1.5"),
    (MSVC_BANNER, "C:/VS/bin/cl.exe", "msvc", "19.44.35211"),
    (ZIG_VERSION, "/opt/spacemissionstudio/compiler/zig/zig", "zig", "0.17.1"),
    ("tcc version 0.9.27 (x86_64 Linux)", "/usr/bin/tcc", "unknown", ""),
])
def test_the_family_and_version_are_read_from_each_compilers_text(text, command, kind, version):
    assert compilers.kind_of(text, [command]) == kind
    assert compilers.version_of(kind, text) == version


@pytest.mark.parametrize(("output", "reason"), [
    ("probe.c:3:10: fatal error: stdint.h: No such file or directory",
     "the C library headers are not installed (no stdint.h)"),
    ("probe.c(2): fatal error C1083: Cannot open include file: 'math.h': No such file or directory",
     "the C library headers are not installed (no math.h)"),
    ("/usr/bin/ld: cannot find crt1.o: No such file or directory", "the C library to link with is not installed"),
    ("LINK : fatal error LNK1104: cannot open file 'libcmt.lib'", "the C library to link with is not installed"),
    ("cl : Command line warning D9002 : ignoring unknown option '/std:c11'", "it does not know the C11 standard"),
    ("something odd\nerror: the licence has expired", "error: the licence has expired"),
    ("", "it failed with no message"),
])
def test_a_failed_probe_says_why(output, reason):
    assert compilers.probe_reason(output) == reason


# ---- the order of the search ------------------------------------------------------------------------------------

@pytest.mark.skipif(WINDOWS, reason="the Linux order; the Windows order is tested below")
def test_on_linux_the_order_is_the_choice_cc_then_cc_gcc_clang_and_the_bundled_zig_last(tmp_path):
    tools = tmp_path / "bin"
    for name in ("cc", "gcc", "clang", "my-gcc"):
        fake(tools, name, GCC_VERSION)
    zig = fake(tmp_path / "zig", "zig", ZIG_VERSION, zig=True)
    found, notes = linux_search(tools, chosen=str(tools / "my-gcc"), cc="clang", bundled=str(zig))
    assert [(Path(c.command[0]).name, c.source) for c in found] == [
        ("my-gcc", "chosen"), ("clang", "environment"), ("cc", "path"), ("gcc", "path"), ("zig", "bundled")]
    assert found[-1].command[1:] == ("cc",)  # zig is called as "zig cc"
    assert notes == []


@pytest.mark.skipif(WINDOWS, reason="symbolic links need rights on Windows")
def test_one_program_under_two_names_is_listed_once_under_its_first_name(tmp_path):
    tools = tmp_path / "bin"
    gcc = fake(tools, "gcc", GCC_VERSION)
    (tools / "cc").symlink_to(gcc)
    found, _notes = linux_search(tools)
    assert [Path(c.command[0]).name for c in found] == ["cc"]  # the link's own name: ccache's links need it


@pytest.mark.skipif(WINDOWS, reason="$CC is searched on Linux only (design section 10.1)")
def test_cc_with_a_launcher_keeps_its_words_and_a_missing_cc_is_a_note(tmp_path):
    tools = tmp_path / "bin"
    fake(tools, "ccache", GCC_VERSION)
    fake(tools, "gcc", GCC_VERSION)
    found, _notes = linux_search(tools, cc="ccache gcc")
    assert Path(found[0].command[0]).name == "ccache" and found[0].command[1:] == ("gcc",)
    _found, notes = linux_search(tools, cc="no-such-cc", chosen="no-such-compiler")
    assert notes == ["The chosen compiler no-such-compiler does not exist or is not on the PATH.",
                     "$CC names no-such-cc, which does not exist or is not on the PATH."]


def test_on_windows_the_order_is_msvc_then_clang_cl_clang_gcc(tmp_path):
    tools = tmp_path / "bin"
    for name, text in (("gcc", MINGW_VERSION), ("clang", CLANG_VERSION), ("clang-cl", CLANG_CL_VERSION)):
        fake(tools, name, text)
    cl = fake(tmp_path / "vs", "cl", MSVC_BANNER, msvc=True)
    studio = compilers.Candidate((str(cl),), compilers.SOURCE_VISUAL_STUDIO, {"PATH": str(cl.parent)})
    found, _notes = compilers.candidates("", environ={"PATH": str(tools), "CC": "gcc"}, windows=True,
                                         visual_studio=lambda: studio, bundled=lambda: None)
    assert [(Path(c.command[0]).stem, c.source) for c in found] == [
        ("cl", "visual-studio"), ("clang-cl", "path"), ("clang", "path"), ("gcc", "path")]
    assert found[0].environment == {"PATH": str(cl.parent)}  # vcvars64.bat's environment goes with it


def test_the_environment_that_vcvars_prints_is_read():
    text = "PATH=C:\\VS\\bin;C:\\Windows\nINCLUDE=C:\\VS\\include\n=C:=C:\\work\n  not a variable\nLIB=\n"
    assert compilers._parse_set_output(text) == {"PATH": "C:\\VS\\bin;C:\\Windows", "INCLUDE": "C:\\VS\\include",
                                                 "LIB": ""}


# ---- the Visual Studio lookup says which way it went (decision MSVC-1) ----------------------------------------

def _studio(tmp_path, *, vcvars=True):
    """A Visual Studio installer and installation under ``tmp_path``: the environment that points at them,
    and the installation folder."""
    installer = tmp_path / "x86" / "Microsoft Visual Studio" / "Installer"
    installer.mkdir(parents=True)
    (installer / "vswhere.exe").write_text("")
    installation = tmp_path / "VS"
    build = installation / "VC" / "Auxiliary" / "Build"
    build.mkdir(parents=True)
    if vcvars:
        (build / "vcvars64.bat").write_text("")
    return {"ProgramFiles(x86)": str(tmp_path / "x86"), "ComSpec": "cmd.exe"}, installation


def _fake_run(vswhere, vcvars=None):
    """A stand-in for ``compilers._run``: ``vswhere`` and ``vcvars`` are a ``_Ran`` or an exception for each
    program (``vcvars64.bat`` runs as one command line, a string), and the calls are kept."""
    calls = []

    def run(command, *, timeout, cancelled=None):
        calls.append((command, timeout))
        answer = vcvars if isinstance(command, str) else vswhere
        if isinstance(answer, BaseException):
            raise answer
        return answer

    run.calls = calls
    return run


def _lookup(environ, run):
    return compilers.visual_studio_lookup(windows=True, environ=environ, run=run)


def test_the_lookup_finds_cl_and_keeps_the_environment_of_vcvars(tmp_path):
    """vswhere.exe names the installation, vcvars64.bat prints its banner, the mark and the environment:
    cl.exe is found on that PATH, and the banner is kept apart as the step's output."""
    environ, installation = _studio(tmp_path)
    cl = fake(tmp_path / "msvc", "cl", MSVC_BANNER, msvc=True)
    banner = "** Visual Studio 2026 Developer Command Prompt v18.0\n[vcvarsall.bat] Environment initialized for: 'x64'"
    run = _fake_run(compilers._Ran(0, f"{installation}\n"),
                    compilers._Ran(0, f"{banner}\nSMS-VCVARS64-ENVIRONMENT\nPATH={cl.parent}\nINCLUDE=C:\\VS\n"))
    lookup = _lookup(environ, run)
    assert lookup.outcome == compilers.VS_FOUND and not lookup.failed, lookup.describe()
    # Windows' which() spells the extension as PATHEXT does (cl.CMD): compare as the file system does.
    assert [os.path.normcase(word) for word in lookup.candidate.command] == [os.path.normcase(str(cl.absolute()))]
    assert lookup.candidate.environment == {"PATH": str(cl.parent), "INCLUDE": "C:\\VS"}  # not the banner
    assert [step.program for step in lookup.steps] == ["vswhere.exe", "vcvars64.bat"]
    assert lookup.steps[1].output_tail == banner  # the batch file's own output, without the environment
    command_line, timeout = run.calls[1]
    assert str(installation / "VC" / "Auxiliary" / "Build" / "vcvars64.bat") in command_line
    assert timeout == compilers.VISUAL_STUDIO_TIMEOUT_S == 180.0


@pytest.mark.parametrize(("vswhere", "vcvars", "outcome", "words"), [
    (compilers._Ran(0, "\n"), None, compilers.VS_NO_CPP_TOOLS, "no Visual Studio has the C++ x64 tools"),
    (compilers._Ran(87, "Error 0x57: bad argument"), None, compilers.VS_VSWHERE_FAILED, "exit 87"),
    (OSError("access denied"), None, compilers.VS_VSWHERE_FAILED, "OSError: access denied"),
    (compilers.subprocess.TimeoutExpired("vswhere", 180.0), None, compilers.VS_VSWHERE_TIMEOUT, "no exit (stopped)"),
    (None, compilers._Ran(1, "[ERROR:vcvars64.bat] Invalid command line argument"), compilers.VS_VCVARS_FAILED,
     "exit 1"),
    (None, compilers._Ran(0, "no mark: the && chain stopped"), compilers.VS_VCVARS_FAILED, "no mark"),
    (None, compilers.subprocess.TimeoutExpired("cmd", 180.0), compilers.VS_VCVARS_TIMEOUT,
     "did not finish in 180 s"),
    (None, OSError("no cmd.exe"), compilers.VS_VCVARS_FAILED, "OSError: no cmd.exe"),
    (None, compilers._Ran(0, "SMS-VCVARS64-ENVIRONMENT\nPATH=C:\\nowhere\n"), compilers.VS_NO_CL, "no cl.exe"),
])
def test_each_way_the_lookup_fails_is_named_with_the_program_its_exit_and_its_output(
        tmp_path, vswhere, vcvars, outcome, words):
    """A lookup that finds no compiler says which step stopped it, with the exit code (or that the step was
    stopped), the end of the output and the time, so a failed CI job explains itself (decision MSVC-1)."""
    environ, installation = _studio(tmp_path)
    lookup = _lookup(environ, _fake_run(compilers._Ran(0, f"{installation}\n") if vswhere is None else vswhere,
                                        vcvars))
    text = lookup.describe()
    assert lookup.candidate is None
    assert lookup.outcome == outcome, text
    assert words in text
    assert lookup.failed == (outcome != compilers.VS_NO_CPP_TOOLS)
    assert text.startswith(f"Visual Studio lookup: {outcome} after ")


def test_the_lookup_names_a_missing_installer_or_vcvars(tmp_path):
    """No Visual Studio is not a failure; an installation without vcvars64.bat is one."""
    assert compilers.visual_studio_lookup(windows=False).outcome == compilers.VS_NOT_WINDOWS
    lookup = _lookup({"ProgramFiles(x86)": str(tmp_path / "none")}, _fake_run(None))
    assert lookup.outcome == compilers.VS_NO_INSTALLER and not lookup.failed and lookup.steps == ()
    environ, installation = _studio(tmp_path / "b", vcvars=False)
    lookup = _lookup(environ, _fake_run(compilers._Ran(0, f"{installation}\n")))
    assert lookup.outcome == compilers.VS_NO_VCVARS and lookup.failed
    assert "vcvars64.bat does not exist" in lookup.describe()


def test_a_long_output_is_kept_from_its_end():
    """The end of an output holds the error: that end is kept."""
    tail = compilers._tail("x" * 5000 + "the error")
    assert tail.endswith("the error") and len(tail) == compilers._TAIL_CHARS + 3


def test_a_visual_studio_that_could_not_be_set_up_is_a_note_of_the_search(tmp_path, monkeypatch):
    """Settings › Firmware shows why an installed Visual Studio is not in the list."""
    environ, installation = _studio(tmp_path)
    run = _fake_run(compilers._Ran(0, f"{installation}\n"), compilers.subprocess.TimeoutExpired("cmd", 180.0))
    real = compilers.visual_studio_lookup
    monkeypatch.setattr(compilers, "visual_studio_lookup",
                        lambda cancelled=None: real(windows=True, environ=environ, run=run))
    _found, notes = compilers.candidates("", environ={"PATH": ""}, windows=True, bundled=lambda: None)
    assert notes == ["Visual Studio's C++ compiler could not be set up: vcvars64.bat did not finish in 180 s"]


def test_cancel_reaches_the_visual_studio_lookup(monkeypatch):
    """Cancel can stop the Visual Studio step too (its limit is now 180 s)."""
    seen = []

    def lookup(cancelled=None):
        seen.append(cancelled)
        raise compilers.Cancelled

    monkeypatch.setattr(compilers, "visual_studio_lookup", lookup)
    monkeypatch.setattr(compilers.sys, "platform", "win32")
    stop = lambda: False  # noqa: E731 -- the same object must arrive; the lookup itself raises Cancelled
    with pytest.raises(compilers.Cancelled):
        compilers.find_compilers("", probe=False, cancelled=stop)
    assert seen == [stop]


# ---- identify, probe and select ---------------------------------------------------------------------------------

def test_fake_gcc_clang_msvc_and_zig_are_identified_and_probed(tmp_path):
    gcc = fake(tmp_path / "a", "gcc", GCC_VERSION)
    clang = fake(tmp_path / "b", "clang", CLANG_VERSION, machine="x86_64-pc-linux-gnu")
    cl = fake(tmp_path / "c", "cl", MSVC_BANNER, msvc=True)
    zig = fake(tmp_path / "d", "zig", ZIG_VERSION, machine="x86_64-linux-musl", zig=True)
    found = [compilers.Candidate((str(gcc),), "path"), compilers.Candidate((str(clang),), "path"),
             compilers.Candidate((str(cl),), "visual-studio", dict(os.environ)),
             compilers.Candidate((str(zig), "cc"), "bundled")]
    finding = compilers.find_compilers("", candidate_list=(found, []))
    assert [(c.kind, c.version, c.target) for c in finding.compilers] == [
        ("gcc", "13.3.0", "x86_64-linux-gnu"), ("clang", "18.1.3", "x86_64-pc-linux-gnu"),
        ("msvc", "19.44.35211", "x64"), ("zig", "0.17.1", "x86_64-linux-musl")]
    assert all(c.usable for c in finding.compilers)
    assert finding.selected.command == (str(gcc),)
    assert finding.summary == "Builds use GCC 13.3.0 (PATH)."
    # MSVC got its own flags; zig builds a static musl program on Linux (the owner's answer to Q3).
    cl_args = json.loads(cl.with_name("cl.args").read_text())
    assert cl_args[:5] == list(compilers.MSVC_PROBE_FLAGS) and any(a.startswith("/Fe") for a in cl_args)
    zig_args = json.loads(zig.with_name("zig.args").read_text())
    if WINDOWS:
        assert "-target" not in zig_args
    else:
        assert zig_args[zig_args.index("-target") + 1].endswith("-linux-musl") and "-static" in zig_args
    # zig keeps its cache in the app's folder (design section 11.2).
    assert "version" in calls(zig)


def test_a_compiler_that_fails_the_probe_is_listed_with_why_and_the_next_one_builds(tmp_path):
    broken = fake(tmp_path / "a", "cc", GCC_VERSION, probe="no-stdint")
    clang = fake(tmp_path / "b", "clang", CLANG_VERSION)
    finding = compilers.find_compilers("", candidate_list=(
        [compilers.Candidate((str(broken),), "path"), compilers.Candidate((str(clang),), "path")], []))
    first, second = finding.compilers
    assert not first.usable and first.probe.reason == "the C library headers are not installed (no stdint.h)"
    assert finding.selected is second and finding.summary == "Builds use Clang 18.1.3 (PATH)."


def test_a_chosen_compiler_that_fails_is_not_replaced_by_another(tmp_path):
    chosen = fake(tmp_path / "a", "my-gcc", GCC_VERSION, probe="no-crt")
    clang = fake(tmp_path / "b", "clang", CLANG_VERSION)
    finding = compilers.find_compilers(str(chosen), candidate_list=(
        [compilers.Candidate((str(chosen),), "chosen"), compilers.Candidate((str(clang),), "path")], []))
    assert finding.selected is None
    assert finding.summary == "Your chosen compiler failed the probe: the C library to link with is not installed."
    assert finding.compilers[1].usable  # still listed, and usable once the choice is cleared


def test_a_program_that_is_no_known_compiler_is_listed_but_never_used(tmp_path):
    odd = fake(tmp_path / "a", "tcc", "tcc version 0.9.27 (x86_64 Linux)")
    finding = compilers.find_compilers(str(odd), candidate_list=([compilers.Candidate((str(odd),), "chosen")], []))
    assert finding.compilers[0].kind == "unknown" and finding.compilers[0].probe is None
    assert finding.selected is None
    assert finding.summary == "Your chosen compiler failed the probe: it is not GCC, Clang, MSVC or zig."


def test_with_no_compiler_the_finding_says_what_to_install():
    finding = compilers.find_compilers("", candidate_list=([], []))
    assert finding.selected is None and finding.compilers == ()
    assert finding.summary == ("No C compiler was found. Install GCC or Clang (Linux), or Visual Studio "
                               "(Windows).")


def test_a_probe_with_no_answer_stops_at_its_time_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(compilers, "PROBE_TIMEOUT_S", 1.0)  # [s]
    slow = fake(tmp_path / "a", "gcc", GCC_VERSION, probe="hang")
    start = time.perf_counter()
    finding = compilers.find_compilers("", candidate_list=([compilers.Candidate((str(slow),), "path")], []))
    assert time.perf_counter() - start < 20.0  # [s]
    assert finding.compilers[0].probe.reason == "no answer in 1 s"


def test_cancel_stops_the_compiler_that_runs_now(tmp_path):
    """Cancel stops the compiler that runs, and the programs it started; it
    does not wait for the step to end, up to 60 s for a probe (review of
    #424, 2026-12-12: closing the window during a probe waited 30 s)."""
    import threading

    slow = fake(tmp_path / "a", "gcc", GCC_VERSION, probe="hang")
    pid_file = slow.with_name("gcc.pid")
    stop = threading.Event()

    def cancel_once_the_probe_runs() -> None:
        deadline = time.perf_counter() + 20.0  # [s]
        while not (pid_file.exists() and pid_file.read_text()) and time.perf_counter() < deadline:
            time.sleep(0.02)  # [s]
        stop.set()

    threading.Thread(target=cancel_once_the_probe_runs, daemon=True).start()
    start = time.perf_counter()
    with pytest.raises(compilers.Cancelled):
        compilers.find_compilers("", cancelled=stop.is_set,
                                 candidate_list=([compilers.Candidate((str(slow),), "path")], []))
    assert pid_file.read_text()
    assert time.perf_counter() - start < 15.0  # [s] the fake probe sleeps 30 s
    if not WINDOWS:  # os.kill(pid, 0) would end the process on Windows
        with pytest.raises(ProcessLookupError):
            os.kill(int(pid_file.read_text()), 0)


def test_identification_is_kept_per_executable_and_done_again_when_it_changes(tmp_path):
    gcc = fake(tmp_path / "a", "gcc", GCC_VERSION)
    search = ([compilers.Candidate((str(gcc),), "path")], [])
    compilers.find_compilers("", probe=False, candidate_list=search)
    assert calls(gcc) == ["--version", "-dumpmachine"]
    compilers.find_compilers("", probe=False, candidate_list=search)
    assert calls(gcc) == ["--version", "-dumpmachine"]  # from the cache: no new call
    later = gcc.stat().st_mtime_ns + 5_000_000_000
    os.utime(gcc, ns=(later, later))  # a new compiler in the same place
    compilers.find_compilers("", probe=False, candidate_list=search)
    assert calls(gcc) == ["--version", "-dumpmachine"] * 2
    kept = json.loads((compilers.data_dir() / "compilers.json").read_text())
    assert kept["version"] == 1 and list(kept["entries"].values())[0]["kind"] == "gcc"


def test_the_choice_is_kept_and_an_empty_one_means_automatic(tmp_path):
    assert compilers.chosen_compiler() == ""
    compilers.set_chosen_compiler("  /opt/gcc/bin/gcc  ")
    assert compilers.chosen_compiler() == "/opt/gcc/bin/gcc"
    assert (Path.home() / ".spacemissionstudio" / "fil" / "compiler.json").is_file()
    compilers.set_chosen_compiler("")
    assert compilers.chosen_compiler() == ""
    (compilers.data_dir() / "compiler.json").write_text("not json")
    assert compilers.chosen_compiler() == ""


def test_a_search_can_be_cancelled_and_reports_each_step(tmp_path, monkeypatch):
    gcc = fake(tmp_path / "a", "gcc", GCC_VERSION)
    steps = []
    # A running program is asked about Cancel every CANCEL_POLL_S. Ask so
    # often that every launch outlasts a poll, as a Python launcher on a
    # Windows runner often does (0.1 s): Cancel is pressed only once both
    # identification calls were made, so the search stops before the probe.
    monkeypatch.setattr(compilers, "CANCEL_POLL_S", 0.001)
    with pytest.raises(compilers.Cancelled):
        compilers.find_compilers("", candidate_list=([compilers.Candidate((str(gcc),), "path")], []),
                                 progress=steps.append, cancelled=lambda: len(steps) >= 2 and len(calls(gcc)) >= 2)
    assert steps == ["Looking for C compilers", f"Identifying {gcc}"]
    assert calls(gcc) == ["--version", "-dumpmachine"]  # stopped before the probe


def test_the_bundled_zig_is_next_to_the_private_python_of_an_installation(tmp_path):
    python = tmp_path / "spacemissionstudio" / "python"
    python.mkdir(parents=True)
    assert compilers.bundled_zig(str(python)) is None
    zig = tmp_path / "spacemissionstudio" / "compiler" / "zig" / ("zig.exe" if WINDOWS else "zig")
    zig.parent.mkdir(parents=True)
    zig.write_text("")
    assert compilers.bundled_zig(str(python)) == str(zig)


@pytest.mark.parametrize(("machine", "windows", "target"), [
    ("x86_64", False, "x86_64-linux-musl"), ("aarch64", False, "aarch64-linux-musl"), ("AMD64", True, None)])
def test_zig_builds_static_musl_programs_on_linux(machine, windows, target):
    assert compilers.zig_target(machine, windows) == target


# ---- the real compilers of this machine ------------------------------------------------------------------------

@pytest.mark.skipif(WINDOWS, reason="the Windows runner's compiler is MSVC, tested below")
def test_the_system_compiler_passes_the_probe():
    finding = compilers.find_compilers("")
    if not finding.compilers:
        pytest.skip("this machine has no C compiler")
    assert finding.selected is not None, compilers.record(finding)
    assert finding.selected.kind in ("gcc", "clang")


@pytest.mark.skipif(not WINDOWS, reason="MSVC is on Windows only")
def test_msvc_is_found_through_vswhere_and_passes_the_probe(record_property):
    if not compilers.vswhere_path().is_file():
        pytest.skip("no Visual Studio installer on this machine")
    start = time.perf_counter()
    lookup = compilers.visual_studio_lookup()
    detection = time.perf_counter() - start  # [s]
    record_property("msvc_detection_s", f"{detection:.2f}")
    record_property("msvc_lookup", lookup.describe())
    studio = lookup.candidate
    assert studio is not None, lookup.describe()  # which step failed, its exit code, output and time (MSVC-1)
    compiler = compilers.identify(studio)
    assert not isinstance(compiler, str), compiler
    assert compiler.kind == "msvc" and compiler.target == "x64"
    probe = compilers.run_probe(compiler)
    record_property("msvc_probe_s", f"{probe.seconds:.2f}")
    assert probe.passed, probe
    warnings.warn(f"FIL-02 measurement: MSVC {compiler.version} detection {detection:.2f} s "  # [s]
                  f"(vswhere.exe and vcvars64.bat), probe {probe.seconds:.2f} s", UserWarning, stacklevel=1)


def test_the_probe_of_zig_with_an_empty_cache_says_it_is_its_first_use(tmp_path, monkeypatch):
    """Slice FIL-22 (decision FC3-3): while zig builds its C library into an
    empty cache (about 40 s), the step says so; with a cache it is a probe."""
    monkeypatch.setattr(compilers, "data_dir", lambda: tmp_path / "home")
    zig = fake(tmp_path / "d", "zig", ZIG_VERSION, machine="x86_64-linux-musl", zig=True)
    found = ([compilers.Candidate((str(zig), "cc"), "bundled")], [])
    steps = []
    assert compilers.zig_first_use()
    compilers.find_compilers("", candidate_list=found, progress=steps.append)
    assert compilers.FIRST_USE_TEXT in steps
    (compilers.zig_cache_dir() / "o").mkdir(parents=True)
    steps.clear()
    compilers.find_compilers("", candidate_list=found, progress=steps.append)
    assert compilers.FIRST_USE_TEXT not in steps and "Probing zig cc 0.17.1" in steps
