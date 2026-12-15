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

"""The release guard (packaging/release_guard.py and its workflow,
decision GUARD-1): a dated CHANGELOG section without its tag or without a
published release is reported, and overdue from the next day, until it is
finished or withdrawn with a reason; 2.25.0's case of 2026-12-11 is caught
the next day. The workflow runs every day and after pushes, tags and
releases, writes one issue for the owner and never tags or publishes."""

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parent.parent
_WORKFLOWS = _ROOT.parent / ".github" / "workflows"
_WORKFLOW = _WORKFLOWS / "spacemissionstudio-release-guard.yml"
_spec = importlib.util.spec_from_file_location("release_guard", _ROOT / "packaging" / "release_guard.py")
release_guard = importlib.util.module_from_spec(_spec)
sys.modules.setdefault("release_guard", release_guard)  # the dataclass looks its module up
_spec.loader.exec_module(release_guard)

# develop on 2026-12-11, after #430: 2.25.0 prepared, 2.24.0 the newest tag.
_CHANGELOG = """# Changelog

## Unreleased

- Something new.

## 2.25.0 (2026-12-11)

A summary.

## 2.24.0 (2026-12-09)

An older one.
"""
_TAGS = ("abc\trefs/tags/spacemissionstudio-v2.24.0\n"
         "def\trefs/tags/spacemissionstudio-v2.24.0^{}\n"
         "123\trefs/tags/v2.25.0\n")
_RELEASES = [{"tag_name": "spacemissionstudio-v2.24.0", "draft": False}]


def test_the_2_25_0_case_is_open_on_its_day_and_overdue_the_next():
    """2.25.0 was merged on 2026-12-11 and never tagged: on that day it is
    open, from 2026-12-12 it is overdue. A ``v2.25.0`` tag (Basilisk's
    pattern) does not count."""
    unfinished, problems = release_guard.check(_CHANGELOG, _TAGS, _RELEASES, "", "2026-12-11")
    assert problems == []
    assert [(i.version, i.tagged, i.overdue) for i in unfinished] == [("2.25.0", False, False)]
    unfinished, _ = release_guard.check(_CHANGELOG, _TAGS, _RELEASES, "", "2026-12-12")
    assert [(i.version, i.days, i.overdue, i.state) for i in unfinished] == [("2.25.0", 1, True, "not tagged")]
    assert release_guard.title(unfinished) == "Release 2.25.0 is not tagged"


def test_a_tag_without_a_published_release_is_not_finished():
    """The tag alone is not the end: a draft, or no release, stays open
    until the release is published."""
    tags = _TAGS + "fed\trefs/tags/spacemissionstudio-v2.25.0\n"
    for releases in (_RELEASES, _RELEASES + [{"tag_name": "spacemissionstudio-v2.25.0", "draft": True}]):
        unfinished, _ = release_guard.check(_CHANGELOG, tags, releases, "", "2026-12-11")
        assert [(i.version, i.state) for i in unfinished] == [("2.25.0", "tagged, not published")]
    published = _RELEASES + [{"tag_name": "spacemissionstudio-v2.25.0", "draft": False}]
    assert release_guard.check(_CHANGELOG, tags, published, "", "2026-12-20") == ([], [])


def test_a_withdrawn_release_needs_a_reason_and_no_tag():
    """A line ``X.Y.Z  reason`` withdraws a release; a line without a reason,
    a version the CHANGELOG lacks, or a version that has a tag is a problem."""
    assert release_guard.check(_CHANGELOG, _TAGS, _RELEASES, "# comment\n2.25.0  ships in 2.26.0\n",
                               "2026-12-15") == ([], [])
    _, problems = release_guard.check(_CHANGELOG, _TAGS, _RELEASES, "2.25.0\n", "2026-12-15")
    assert problems == ["packaging/withdrawn_releases.txt, line 1: 2.25.0 has no reason."]
    _, problems = release_guard.check(_CHANGELOG, _TAGS, _RELEASES, "2.25\tx\n2.9.9 typo\n", "2026-12-15")
    assert len(problems) == 2 and "'2.25\tx' is not a version" in problems[0] and "2.9.9" in problems[1]
    _, problems = release_guard.check(_CHANGELOG, _TAGS, _RELEASES, "2.24.0  wrong\n", "2026-12-15")
    assert problems == ["packaging/withdrawn_releases.txt names 2.24.0, but its tag exists: take it off the list."]


def test_the_report_says_what_to_do():
    """The issue's body carries the marker, the table and the three ways to
    finish; with nothing open it says so."""
    unfinished, _ = release_guard.check(_CHANGELOG, _TAGS, _RELEASES, "", "2026-12-13")
    text = release_guard.report(unfinished, [], "2026-12-13")
    assert text.startswith(release_guard.MARKER)
    assert "| 2.25.0 | 2026-12-11 | not tagged | yes, 2 d |" in text
    assert "SpaceMissionStudio tag release" in text and "withdrawn_releases.txt" in text
    assert "Every prepared release" in release_guard.report([], [], "2026-12-13")
    two = unfinished + [release_guard.Unfinished("2.26.0", "2026-12-13", True, 0)]
    assert release_guard.title(two) == "2 releases are not finished: 2.25.0, 2.26.0"


def _run(tmp_path: Path, *args: str) -> tuple[int, dict]:
    out = tmp_path / "guard.json"
    proc = subprocess.run([sys.executable, str(_ROOT / "packaging" / "release_guard.py"), *args, "--json", str(out)],
                          capture_output=True, text=True, timeout=60)
    return proc.returncode, json.loads(out.read_text(encoding="utf-8"))


def test_the_command_line_reads_gh_api_pages_and_sets_the_exit_status(tmp_path):
    """On this repository's CHANGELOG: with every dated section tagged and
    published, status 0; with one release left out of the list, status 1
    (overdue) and that release in the JSON. Pages of ``gh api`` (an array of
    arrays) are read as one list."""
    changelog = (_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    gone, problems = release_guard.withdrawn((_ROOT / release_guard.WITHDRAWN).read_text(encoding="utf-8"))
    assert problems == []
    versions = [v for v, _ in release_guard.dated_sections(changelog) if v not in gone]
    assert len(versions) >= 2
    tags = "\n".join(f"spacemissionstudio-v{v}" for v in versions)
    releases = [{"tag_name": f"spacemissionstudio-v{v}", "draft": False} for v in versions]
    pages = tmp_path / "releases.json"
    pages.write_text(json.dumps([releases[:1], releases[1:]]), encoding="utf-8")
    status, result = _run(tmp_path, "--tags", tags, "--releases", str(pages), "--today", "2099-01-01")
    assert status == 0 and result["unfinished"] == [] and result["title"] == ""
    pages.write_text(json.dumps([releases[1:]]), encoding="utf-8")
    status, result = _run(tmp_path, "--tags", tags, "--releases", str(pages), "--today", "2099-01-01")
    assert status == 1 and result["overdue"] == 1
    assert [i["version"] for i in result["unfinished"]] == [versions[0]]


def test_every_withdrawn_release_of_this_repository_is_valid():
    """Each line of packaging/withdrawn_releases.txt has a reason and names a
    dated CHANGELOG section (2.25.0, whose changes ship in 2.26.0)."""
    gone, problems = release_guard.withdrawn((_ROOT / release_guard.WITHDRAWN).read_text(encoding="utf-8"))
    assert problems == [] and "2.25.0" in gone
    sections = dict(release_guard.dated_sections((_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")))
    assert all(version in sections for version in gone)


def _workflow() -> dict:
    return yaml.safe_load(_WORKFLOW.read_text(encoding="utf-8"))


@pytest.mark.skipif(not _WORKFLOW.exists(), reason="the repository's workflows are not here")
def test_the_workflow_runs_daily_and_after_pushes_tags_and_releases():
    """It runs on a schedule, on pushes to develop and tags, when a release
    is published and after the tag and release workflows, whose names must
    be the names in their files (else ``workflow_run`` never fires)."""
    triggers = _workflow()[True]  # YAML reads the key "on" as True
    assert triggers["schedule"] and "develop" in triggers["push"]["branches"]
    assert triggers["push"]["tags"] == ["spacemissionstudio-v*"]
    assert triggers["release"]["types"] == ["published"]
    names = {yaml.safe_load((_WORKFLOWS / f).read_text(encoding="utf-8"))["name"]
             for f in ("spacemissionstudio-tag-release.yml", "spacemissionstudio-release.yml")}
    assert set(triggers["workflow_run"]["workflows"]) == names
    assert "SpaceMissionStudio/packaging/withdrawn_releases.txt" in triggers["pull_request"]["paths"]


@pytest.mark.skipif(not _WORKFLOW.exists(), reason="the repository's workflows are not here")
def test_the_workflow_only_reads_the_repository_and_writes_issues():
    """Its token can write issues and nothing else: it cannot tag, push or
    publish, and no step tries to. The issue goes to the repository's owner."""
    workflow = _workflow()
    assert workflow["permissions"] == {"contents": "read"}
    job = workflow["jobs"]["guard"]
    assert job["permissions"] == {"contents": "read", "issues": "write"}
    assert job["env"]["OWNER"] == "${{ github.repository_owner }}"
    text = _WORKFLOW.read_text(encoding="utf-8")
    assert not re.search(r"git (tag|push)|gh release|dispatches|/releases(?![?.])", text)
    issue_step = next(s for s in job["steps"] if s.get("name") == "The issue")
    assert issue_step["if"] == "github.event_name != 'pull_request'"
    assert "assignees: [$o]" in issue_step["run"] and "state=closed" in issue_step["run"]
