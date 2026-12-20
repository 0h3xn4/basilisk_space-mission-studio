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
"""The ``changes`` job of the SpaceMissionStudio workflow (decision CI-7):
only a pull request that touches nothing but Markdown skips the tests. A
push to develop always runs them, because its previous commit may never
have been tested: on 2026-12-19 the run of #520 was cancelled by the
docs-only merge #528, whose run skipped every test shard and showed
develop green with #520 untested.

The job's bash step runs here as GitHub runs it, in a small repository."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

_WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "spacemissionstudio.yml"

pytestmark = pytest.mark.skipif(
    not _WORKFLOW.exists() or sys.platform == "win32" or not shutil.which("bash") or not shutil.which("git"),
    reason="runs the workflow's bash step (Linux or macOS, with git)")


def _classify_step() -> dict:
    """The step of the ``changes`` job that decides the test path."""
    workflow = yaml.safe_load(_WORKFLOW.read_text(encoding="utf-8"))
    return next(step for step in workflow["jobs"]["changes"]["steps"] if step.get("id") == "classify")


def _git(repo: Path, *args: str) -> str:
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    return subprocess.run(["git", *args], cwd=repo, env=env, check=True, capture_output=True,
                          text=True, timeout=60).stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A repository with one commit holding code and a manual."""
    path = tmp_path / "repo"
    path.mkdir()
    _git(path, "init", "-q")
    (path / "tool.py").write_text("x = 1\n", encoding="utf-8")
    (path / "MANUAL.md").write_text("# Manual\n", encoding="utf-8")
    _git(path, "add", "-A")
    _git(path, "commit", "-q", "-m", "base")
    return path


def _commit(repo: Path, name: str, text: str) -> str:
    """Commit one changed file; return the commit before it."""
    before = _git(repo, "rev-parse", "HEAD")
    (repo / name).write_text(text, encoding="utf-8")
    _git(repo, "commit", "-q", "-am", f"change {name}")
    return before


def _classify(repo: Path, tmp_path: Path, event: str, base: str = "") -> dict:
    """Run the step for ``event`` with ``base`` as the pull request's base
    or the push's previous commit; return its outputs."""
    out = tmp_path / "github_output"
    out.write_text("", encoding="utf-8")
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path), "GITHUB_OUTPUT": str(out), "EVENT": event,
           "PR_BASE": base if event == "pull_request" else "", "PUSH_BEFORE": base if event == "push" else ""}
    subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", _classify_step()["run"]],
                   cwd=repo, env=env, check=True, capture_output=True, text=True, timeout=60)
    return dict(line.split("=", 1) for line in out.read_text(encoding="utf-8").splitlines() if "=" in line)


def test_a_docs_only_pull_request_skips_the_tests(repo, tmp_path):
    """A pull request that changes only Markdown takes the docs path, with
    its base commit as the base of the pre-commit job."""
    base = _commit(repo, "MANUAL.md", "# Manual\n\nMore.\n")
    assert _classify(repo, tmp_path, "pull_request", base) == {"code": "false", "base": base}


def test_a_pull_request_with_code_runs_the_tests(repo, tmp_path):
    """A pull request that changes a file other than Markdown runs the tests."""
    base = _commit(repo, "tool.py", "x = 2\n")
    assert _classify(repo, tmp_path, "pull_request", base)["code"] == "true"


def test_a_docs_only_push_to_develop_still_runs_the_tests(repo, tmp_path):
    """The previous commit's run may have been cancelled or failed, so a
    docs-only push must not take its tests on trust (#520 under #528)."""
    untested = _commit(repo, "tool.py", "x = 2\n")
    before = _commit(repo, "MANUAL.md", "# Manual\n\nMore.\n")
    assert untested != before
    outputs = _classify(repo, tmp_path, "push", before)
    assert outputs["code"] == "true"
    assert outputs["base"] == before  # still the base of the pre-commit job


def test_a_manual_run_runs_the_tests_with_no_base(repo, tmp_path):
    """A manual run has no base commit and runs the tests."""
    assert _classify(repo, tmp_path, "workflow_dispatch") == {"code": "true", "base": ""}
