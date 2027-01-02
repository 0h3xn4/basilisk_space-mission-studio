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
"""The release workflow (.github/workflows/spacemissionstudio-release.yml)
and the installers' PDF editions (decision PDF-29, the owner 2026-12-09):
the release attaches no PDF; the .deb and the Windows setup carry each PDF
that scripts/build_pdf_docs.py --list names, the workflow checks both
installers hold them all, byte for byte, and the attach job refuses a PDF
among the release files. The runner builds no PDF and installs no PDF
tool (decision PDF-23)."""

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT.parent / ".github" / "workflows" / "spacemissionstudio-release.yml"
WINDOWS_WORKFLOW = ROOT.parent / ".github" / "workflows" / "spacemissionstudio-windows-installer.yml"
DEB_STEP = "The .deb carries every PDF edition"
SETUP_STEP = "The installed setup holds every PDF edition"
CHECK_STEP = "Check every file against its checksum"
ATTACH_STEP = "Attach to the release (a missing release is created as a draft)"
PUBLISH_STEP = "Publish the release (when asked)"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "packaging" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


pdf_editions = _load("pdf_editions")


def _jobs() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]


def _step(job: str, name: str) -> dict:
    steps = [step for step in _jobs()[job]["steps"] if step.get("name") == name]
    assert len(steps) == 1, f"{job}: no single step {name!r}"
    return steps[0]


def _listed_pdfs() -> list[str]:
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_pdf_docs.py"), "--list"],
                         check=True, capture_output=True, text=True, timeout=600).stdout
    return [line.rsplit(" -> ", 1)[1] for line in out.splitlines() if " -> " in line]


needs_bash = pytest.mark.skipif(os.name == "nt" or shutil.which("bash") is None,
                                reason="the step is a bash script of the Linux job")


# -- packaging/pdf_editions.py: one list, copied and checked ----------------------------------------------------

def test_the_list_is_the_one_build_pdf_docs_names():
    """pdf_editions.py reads the names from build_pdf_docs.py, in its
    order: the 22 PDFs committed in docs/pdf/."""
    assert pdf_editions.names() == _listed_pdfs()
    assert len(pdf_editions.names()) == 22
    assert pdf_editions.missing(ROOT / "docs" / "pdf", pdf_editions.names()) == []


def test_copy_puts_every_pdf_into_the_folder_byte_for_byte(tmp_path):
    """build_deb.sh's step: every listed PDF, as committed, and then the
    check of that folder passes."""
    dest = tmp_path / "usr" / "share" / "doc" / "spacemissionstudio" / "pdf"
    assert pdf_editions.copy(dest) == []
    assert sorted(p.name for p in dest.iterdir()) == sorted(_listed_pdfs())
    for name in _listed_pdfs():
        assert (dest / name).read_bytes() == (ROOT / "docs" / "pdf" / name).read_bytes()
    assert pdf_editions.check(dest) == []


def test_copy_stops_on_a_missing_pdf_and_copies_nothing(tmp_path):
    """No installer with a partial set: one missing or empty PDF stops the
    copy, names it, and nothing is copied."""
    source = tmp_path / "pdf"
    source.mkdir()
    names = pdf_editions.names()
    for name in names:
        os.symlink(ROOT / "docs" / "pdf" / name, source / name) if os.name != "nt" else \
            shutil.copyfile(ROOT / "docs" / "pdf" / name, source / name)
    (source / "SMS-SRelD.pdf").unlink()
    (source / "SMS-UM.pdf").unlink()
    (source / "SMS-UM.pdf").write_bytes(b"")
    dest = tmp_path / "out"
    problems = pdf_editions.copy(dest, source, names)
    assert len(problems) == 1 and "lacks 2 of the 22 PDF editions" in problems[0]
    assert "SMS-UM.pdf" in problems[0] and "SMS-SRelD.pdf" in problems[0]
    assert not dest.exists()


def test_check_names_a_missing_and_a_changed_pdf(tmp_path):
    """The release workflow's check of an installer: a PDF that is not
    there, and one that differs from docs/pdf/, each fail it."""
    folder = tmp_path / "docs"
    assert pdf_editions.copy(folder) == []
    (folder / "SMS-ICD.pdf").unlink()
    (folder / "SMS-UM.pdf").write_bytes(b"%PDF-1.7 another file\n")
    problems = pdf_editions.check(folder)
    assert any("lacks 1 of the 22 PDF editions: SMS-ICD.pdf" in problem for problem in problems)
    assert any("SMS-UM.pdf differ from" in problem for problem in problems)


def test_the_command_line_exits_1_on_a_problem(tmp_path, capsys):
    """``check`` and ``copy`` exit with 1 and say why; 0 when all is well."""
    assert pdf_editions.main(["check", str(tmp_path)]) == 1
    assert "lacks 22 of the 22 PDF editions" in capsys.readouterr().err
    assert pdf_editions.main(["copy", str(tmp_path / "out")]) == 0
    assert pdf_editions.main(["check", str(tmp_path / "out")]) == 0
    assert "22 PDF editions checked" in capsys.readouterr().out


# -- the installers' build scripts include the PDFs ---------------------------------------------------------------

def test_build_deb_copies_the_pdfs_into_usr_share_doc():
    """build_deb.sh copies the PDFs with pdf_editions.py (which stops on a
    missing one) into /usr/share/doc/spacemissionstudio/pdf of the
    staging tree, before the package is built."""
    script = (ROOT / "packaging" / "build_deb.sh").read_text(encoding="utf-8")
    line = 'python3 "$script_dir/pdf_editions.py" copy "$staging/usr/share/doc/spacemissionstudio/pdf"'
    assert line in script
    assert script.index(line) < script.index("dpkg-deb --build")
    assert "set -euo pipefail" in script  # a failed copy stops the build


def test_the_windows_setup_installs_the_pdfs_with_a_start_menu_shortcut():
    """spacemissionstudio.iss takes every SMS-*.pdf of docs/pdf/ into
    {app}\\docs, removes an older set first and puts a Start Menu
    shortcut to that folder."""
    iss = (ROOT / "packaging" / "windows" / "spacemissionstudio.iss").read_text(encoding="utf-8")
    assert '#define PdfDir "..\\..\\docs\\pdf"' in iss
    assert (ROOT / "packaging" / "windows" / "..\\..\\docs\\pdf".replace("\\", "/")).resolve() == \
        (ROOT / "docs" / "pdf").resolve()
    files = iss[iss.index("[Files]"):iss.index("[InstallDelete]")]
    assert 'Source: "{#PdfDir}\\SMS-*.pdf"; DestDir: "{app}\\docs"' in files
    assert "skipifsourcedoesntexist" not in files  # no PDF, no setup
    install_delete = iss[iss.index("[InstallDelete]"):iss.index("[Icons]")]
    assert 'Type: filesandordirs; Name: "{app}\\docs"' in install_delete
    icons = iss[iss.index("[Icons]"):iss.index("[Run]")]
    assert 'Name: "{group}\\SpaceMissionStudio Documents (PDF)"; Filename: "{app}\\docs"' in icons


@needs_bash
@pytest.mark.skipif(shutil.which("dpkg-deb") is None, reason="dpkg-deb is missing")
def test_the_linux_job_checks_the_pdfs_of_the_deb(tmp_path):
    """The Linux job's step, run with bash on a small .deb: it passes when
    the .deb holds every PDF and fails, naming it, when one is missing."""
    work = tmp_path / "SpaceMissionStudio"
    (work / "dist").mkdir(parents=True)
    os.symlink(ROOT / "scripts", work / "scripts")
    os.symlink(ROOT / "packaging", work / "packaging")
    os.symlink(ROOT / "docs", work / "docs")
    (tmp_path / "runner").mkdir()  # RUNNER_TEMP exists on a runner
    run = _step("linux", DEB_STEP)["run"]

    def build(leave_out=None):
        tree = tmp_path / "tree"
        shutil.rmtree(tree, ignore_errors=True)
        assert pdf_editions.copy(tree / "usr" / "share" / "doc" / "spacemissionstudio" / "pdf") == []
        if leave_out:
            (tree / "usr" / "share" / "doc" / "spacemissionstudio" / "pdf" / leave_out).unlink()
        (tree / "DEBIAN").mkdir()
        (tree / "DEBIAN" / "control").write_text("Package: spacemissionstudio\nVersion: 9.9.9\nArchitecture: amd64\n"
                                                 "Maintainer: test <test@example.invalid>\nDescription: test\n")
        subprocess.run(["dpkg-deb", "--build", "-Znone", str(tree), str(work / "dist" / "spacemissionstudio_9.9.9_amd64.deb")],
                       check=True, capture_output=True, timeout=600)
        env = dict(os.environ, VERSION="9.9.9", RUNNER_TEMP=str(tmp_path / "runner"),
                   PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ.get("PATH", ""))
        return subprocess.run(["bash", "-eo", "pipefail", "-c", run], cwd=work, env=env, capture_output=True, text=True,
                              timeout=600)

    result = build()
    assert result.returncode == 0, result.stdout + result.stderr
    assert "22 PDF editions checked" in result.stdout
    result = build(leave_out="SMS-SRelD.pdf")
    assert result.returncode != 0
    assert "SMS-SRelD.pdf" in result.stderr


def test_both_installers_are_checked_in_the_workflows():
    """The Linux job checks the .deb after it is built; the Windows job
    checks the installed setup's docs folder; the Windows installer
    workflow does the same."""
    linux = [step.get("name") for step in _jobs()["linux"]["steps"]]
    assert linux.index("Build the wheel, the sdist and the .deb") < linux.index(DEB_STEP)
    assert "packaging/pdf_editions.py check" in _step("linux", DEB_STEP)["run"]
    assert "usr/share/doc/spacemissionstudio/pdf" in _step("linux", DEB_STEP)["run"]
    windows = [step.get("name") for step in _jobs()["windows"]["steps"]]
    assert windows.index("Install it silently, as a user would") < windows.index(SETUP_STEP)
    assert windows.index(SETUP_STEP) < windows.index("Run the installed tool")
    setup = _step("windows", SETUP_STEP)["run"]
    assert "packaging\\pdf_editions.py check" in setup and '"docs"' in setup and "LASTEXITCODE" in setup
    assert "packaging\\pdf_editions.py check" in WINDOWS_WORKFLOW.read_text(encoding="utf-8")


# -- the release attaches no PDF ------------------------------------------------------------------------------------

def test_the_release_attaches_no_pdf():
    """Decision PDF-29: no PDF in SHA256SUMS-linux, the Linux artifact, the
    attestation, the attached files or the publish count; the attach job
    fails when a PDF is among the release files."""
    sums = _step("linux", "The .deb's bill of materials, and SHA256SUMS-linux")["run"]
    assert "pdf" not in sums.lower()
    upload = [step for step in _jobs()["linux"]["steps"] if step.get("uses", "").startswith("actions/upload-artifact")][0]
    assert "pdf" not in upload["with"]["path"].lower()
    attest = [step for step in _jobs()["attach"]["steps"] if step.get("uses", "").startswith("actions/attest")][0]
    assert "pdf" not in attest["with"]["subject-path"].lower()
    assert "pdf" not in _step("attach", ATTACH_STEP)["run"].lower()
    assert "pdf" not in _step("attach", PUBLISH_STEP)["run"].lower()
    check = _step("attach", CHECK_STEP)["run"]
    assert 'pdfs=(./*.pdf)' in check and 'test "${#pdfs[@]}" = 0' in check


@needs_bash
def test_the_attach_check_of_a_release_without_the_windows_setup(tmp_path):
    """Decision WIN-1: with WINDOWS=false the Linux files alone pass, and
    a setup program among them fails; without it, a missing setup fails."""
    release, work = tmp_path / "release", tmp_path / "SpaceMissionStudio"
    release.mkdir()
    work.mkdir()
    names = ["spacemissionstudio-9.9.9-py3-none-any.whl", "spacemissionstudio-9.9.9.tar.gz",
             "spacemissionstudio_9.9.9_amd64.deb", "spacemissionstudio_9.9.9_amd64.cdx.json"]
    for name in names:
        (release / name).write_bytes(name.encode())
    subprocess.run(f"sha256sum {' '.join(names)} > SHA256SUMS-linux", shell=True, check=True, cwd=release, timeout=600)

    def run(windows):
        return subprocess.run(["bash", "-eo", "pipefail", "-c", _step("attach", CHECK_STEP)["run"]], cwd=work,
                              env=dict(os.environ, WINDOWS=windows), capture_output=True, text=True, timeout=600)

    result = run("false")
    assert result.returncode == 0, result.stdout + result.stderr
    assert run("true").returncode != 0
    (release / "spacemissionstudio-9.9.9-setup.exe").write_bytes(b"MZ")
    assert run("false").returncode != 0


@needs_bash
def test_the_attach_check_refuses_a_pdf_among_the_release_files(tmp_path):
    """The attach job's count, run with bash on the eleven files: it
    passes, and one PDF more fails it."""
    release = tmp_path / "release"
    work = tmp_path / "SpaceMissionStudio"
    release.mkdir()
    work.mkdir()
    names = ["spacemissionstudio-9.9.9-py3-none-any.whl", "spacemissionstudio-9.9.9.tar.gz",
             "spacemissionstudio_9.9.9_amd64.deb", "spacemissionstudio-9.9.9-setup.exe",
             "spacemissionstudio_9.9.9_amd64.cdx.json", "spacemissionstudio-9.9.9-setup.cdx.json"]
    for name in names:
        (release / name).write_bytes(name.encode())

    def run():
        for which, files in (("linux", names[:3] + names[4:5]), ("windows", [names[3], names[5]])):
            subprocess.run(f"cd {release} && sha256sum {' '.join(files)} > SHA256SUMS-{which}", shell=True, check=True,
                           timeout=600)
        return subprocess.run(["bash", "-eo", "pipefail", "-c", _step("attach", CHECK_STEP)["run"]],
                              cwd=work, capture_output=True, text=True, timeout=600)

    result = run()
    assert result.returncode == 0, result.stdout + result.stderr
    (release / "SMS-UM.pdf").write_bytes(b"%PDF-1.7\n")
    result = run()
    assert result.returncode != 0
    assert "the release attaches none" in result.stdout


def test_the_runner_builds_no_pdf():
    """Decision PDF-23: no PDF tool is installed and no PDF is built."""
    text = WORKFLOW.read_text(encoding="utf-8")
    for tool in ("pandoc", "qpdf", "poppler", "playwright", "build_pdf_docs.py --all", "build_pdf_docs.py --doc"):
        assert tool not in text, tool


# -- the Windows GUI smoke test stops its child from outside (decisions F12-21, F12-22) -----------------------------

gui_smoke = _load("gui_smoke")
INSTALLED_TOOL_STEP = "Run the installed tool"


def test_the_windows_gui_smoke_step_runs_gui_smoke_py():
    """The Windows job's GUI check is packaging/gui_smoke.py, run with the
    runner's Python, given the installed Python and the version."""
    script = _step("windows", INSTALLED_TOOL_STEP)["run"]
    assert 'python -I (Join-Path $env:GITHUB_WORKSPACE "SpaceMissionStudio\\packaging\\gui_smoke.py") ' \
           "$env:INSTALLED_PYTHON $version" in script
    assert "smoke_gui.py" not in script  # the old script, written by the step itself


def test_no_release_step_ends_its_own_process():
    """No step calls TerminateProcess on its own process: on Windows that
    call hung or crashed after the check had passed (runs 49775130863 and
    49777652313). The smoke script stops its child from outside."""
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "GetCurrentProcess" not in text
    assert "kernel32" not in text
    code = gui_smoke.child_code("<wait>")
    assert "TerminateProcess" not in code
    assert "os._exit" not in code
    marker_line = f"print({gui_smoke.MARKER!r}, flush=True)"
    assert code.index('assert app.font().family() == "Inter"') < code.index(marker_line), \
        "the marker comes after the last check"
    assert code.endswith("<wait>")


def test_gui_smoke_names_its_arguments(capsys):
    """Without the installed Python and the version, the script exits 2
    with its usage."""
    assert gui_smoke.main([]) == 2
    assert "usage: gui_smoke.py INSTALLED_PYTHON VERSION" in capsys.readouterr().err


# -- packaging/check_ground_link.py: a run's telemetry from the installed app (decision GL-67) -------------------

def test_both_installed_apps_deliver_a_run_s_telemetry():
    """Linux: offline but for this computer itself, whose loopback device the step brings up. Windows: in the
    release workflow and in the workflow that tests the setup program."""
    linux = _step("linux", "Run the installed tool with no network")["run"]
    assert '"$python" -I "$RUNNER_TEMP/check_ground_link.py"' in linux
    assert "from spacemissionstudio.engine.controller_extension import extension; extension()" in linux  # CTL-7
    assert "controller_extension as c; assert c.rod_momentum()" in linux  # ROD-2
    assert "sudo unshare --net sh -c 'ip link set lo up && exec \"$@\"' sh" in linux
    for workflow in (WORKFLOW, WINDOWS_WORKFLOW):
        assert 'SpaceMissionStudio\\packaging\\check_ground_link.py")' in workflow.read_text(encoding="utf-8")


def test_the_ground_link_check_counts_whole_packets_only():
    """Bytes that end inside a packet are an error, not a packet less."""
    check = _load("check_ground_link")
    packet = bytes([0x0A, 0, 0xC0, 0, 0, 3]) + b"abcd"  # the length field: 4 bytes of data, less one
    assert check.count_packets(packet * 3) == 3 and check.count_packets(b"") == 0
    for cut in (packet[:-1], packet + packet[:4]):
        with pytest.raises(ValueError):
            check.count_packets(cut)


def test_the_ground_link_check_asks_for_no_file_that_the_packages_leave_out(monkeypatch):
    """The gravity field, the albedo map and the space weather are in no package (Q-02): the check's run is built
    without them."""
    from spacemissionstudio import api
    from spacemissionstudio.engine import kernels, spaceweather
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.scenarios.catalog import TEMPLATES_DIR

    asked, cached_path = [], kernels.cached_path
    monkeypatch.setattr(kernels, "cached_path", lambda file: asked.append(file.value) or cached_path(file))
    monkeypatch.setattr(spaceweather, "resolve_for", lambda *args, **kwargs: pytest.fail("the space weather"))
    scenario = api.load(next(TEMPLATES_DIR.glob("07_*.json")))
    _load("check_ground_link").use_packaged_data_only(scenario)
    SimulationService(scenario).build()
    assert asked and not {"GGM03S.txt", "Earth_ALB_2018_CERES_All_5x5.csv"} & set(asked)
