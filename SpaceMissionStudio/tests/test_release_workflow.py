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
attaches the PDF editions committed in docs/pdf/ of the tagged commit
(decision PDF-23): the Linux job copies each PDF that
scripts/build_pdf_docs.py --list names, a missing one stops the release,
SHA256SUMS-linux lists them, and the attach job checks, attests, attaches
and counts them. The runner builds no PDF and installs no PDF tool."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT.parent / ".github" / "workflows" / "spacemissionstudio-release.yml"
PDF_STEP = "The PDF editions of the tagged commit"


def _jobs() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]


def _step(job: str, name: str) -> dict:
    steps = [step for step in _jobs()[job]["steps"] if step.get("name") == name]
    assert len(steps) == 1, f"{job}: no single step {name!r}"
    return steps[0]


def _listed_pdfs() -> list[str]:
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_pdf_docs.py"), "--list"],
                         check=True, capture_output=True, text=True).stdout
    return [line.rsplit(" -> ", 1)[1] for line in out.splitlines() if " -> " in line]


def _run_pdf_step(tmp_path: Path, leave_out: str | None = None) -> subprocess.CompletedProcess:
    """Run the Linux job's PDF step with bash in a copy of the folders it
    reads: scripts/ and docs/pdf/ (less the PDF ``leave_out``)."""
    work = tmp_path / "SpaceMissionStudio"
    (work / "docs" / "pdf").mkdir(parents=True)
    os.symlink(ROOT / "scripts", work / "scripts")
    for pdf in (ROOT / "docs" / "pdf").glob("SMS-*.pdf"):
        if pdf.name != leave_out:
            os.symlink(pdf, work / "docs" / "pdf" / pdf.name)
    env = dict(os.environ, PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ.get("PATH", ""))
    return subprocess.run(["bash", "-eo", "pipefail", "-c", _step("linux", PDF_STEP)["run"]],
                          cwd=work, env=env, capture_output=True, text=True)


needs_bash = pytest.mark.skipif(os.name == "nt" or shutil.which("bash") is None,
                                reason="the step is a bash script of the Linux job")


@needs_bash
def test_the_linux_job_copies_every_listed_pdf_edition(tmp_path):
    """Each PDF that build_pdf_docs.py --list names is copied to dist/ and
    its checksum printed, byte for byte the committed file."""
    result = _run_pdf_step(tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    listed = _listed_pdfs()
    assert len(listed) == 22
    dist = tmp_path / "SpaceMissionStudio" / "dist"
    assert sorted(p.name for p in dist.iterdir()) == sorted(listed)
    for name in listed:
        assert (dist / name).read_bytes() == (ROOT / "docs" / "pdf" / name).read_bytes()
        assert name in result.stdout
    assert f"{len(listed)} PDF editions:" in result.stdout


@needs_bash
def test_a_missing_pdf_edition_stops_the_release(tmp_path):
    """No partial set: without one listed PDF the step fails and names it."""
    result = _run_pdf_step(tmp_path, leave_out="SMS-SRelD.pdf")
    assert result.returncode != 0
    assert "docs/pdf/SMS-SRelD.pdf is missing" in result.stdout
    assert not (tmp_path / "SpaceMissionStudio" / "dist" / "SMS-UM.pdf").exists()


def test_the_pdf_editions_are_summed_uploaded_and_attached():
    """SHA256SUMS-linux, the Linux artifact, the attach job's check, the
    attestation, the attached files and the publish count include them."""
    linux = _jobs()["linux"]["steps"]
    names = [step.get("name") for step in linux]
    sums = _step("linux", "The .deb's bill of materials, and SHA256SUMS-linux")["run"]
    assert names.index(PDF_STEP) < names.index("The .deb's bill of materials, and SHA256SUMS-linux")
    assert "SMS-*.pdf > SHA256SUMS-linux" in sums
    upload = [step for step in linux if step.get("uses", "").startswith("actions/upload-artifact")][0]
    assert "SpaceMissionStudio/dist/SMS-*.pdf" in upload["with"]["path"]
    check = _step("attach", "Check every file against its checksum")["run"]
    assert "build_pdf_docs.py --list" in check and "pdfs=(./SMS-*.pdf)" in check
    attest = [step for step in _jobs()["attach"]["steps"] if step.get("uses", "").startswith("actions/attest")][0]
    assert "release/SMS-*.pdf" in attest["with"]["subject-path"]
    assert "../release/SMS-*.pdf" in _step("attach", "Attach to the release (a missing release is created as a draft)")["run"]
    assert "../release/SMS-*.pdf" in _step("attach", "Publish the release (when asked)")["run"]


def test_the_runner_builds_no_pdf():
    """Decision PDF-23: no PDF tool is installed and no PDF is built."""
    text = WORKFLOW.read_text(encoding="utf-8")
    for tool in ("pandoc", "qpdf", "poppler", "playwright", "build_pdf_docs.py --all", "build_pdf_docs.py --doc"):
        assert tool not in text, tool
