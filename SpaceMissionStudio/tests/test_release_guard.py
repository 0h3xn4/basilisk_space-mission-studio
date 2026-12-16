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
import os
import re
import shutil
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
    publish, and no step tries to. The issue goes to the repository's owner,
    only where Issues are on, and a failed write does not decide the run
    (GUARD-6, GUARD-7)."""
    workflow = _workflow()
    assert workflow["permissions"] == {"contents": "read"}
    job = workflow["jobs"]["guard"]
    assert job["permissions"] == {"contents": "read", "issues": "write"}
    assert job["env"]["OWNER"] == "${{ github.repository_owner }}"
    text = _WORKFLOW.read_text(encoding="utf-8")
    assert not re.search(r"git (tag|push)|gh release|dispatches|/releases(?![?.])", text)
    issue_step = next(s for s in job["steps"] if s.get("name") == "The issue")
    assert issue_step["if"] == "github.event_name != 'pull_request' && steps.issues.outputs.on == 'true'"
    assert issue_step["continue-on-error"] is True
    assert "assignees: [$o]" in issue_step["run"] and "state=closed" in issue_step["run"]


# The steps after "Unfinished releases" are run as GitHub runs them (bash
# -eo pipefail, one step after another, ``if`` and ``continue-on-error``
# honoured) against a stand-in ``gh`` that answers like GitHub: with Issues
# off, every call under /issues and /labels is HTTP 410. On 2026-12-16 the
# real guard failed this way on develop (runs 49728498107, 49747178121).

_FAKE_GH = """import os, sys
args = sys.argv[1:]
assert args[0] == "api", args
rest = args[1:]
method = rest[rest.index("-X") + 1] if "-X" in rest else ("POST" if ("-f" in rest or "--input" in rest) else "GET")
path = next(a for i, a in enumerate(rest) if not a.startswith("-") and (i == 0 or rest[i - 1] not in ("-X", "-f", "--jq", "--input")))
if "--input" in rest:
    sys.stdin.read()
with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as log:
    log.write(f"{method} {path}\\n")
issues = os.environ["FAKE_ISSUES"]
repo = "repos/" + os.environ["GITHUB_REPOSITORY"]
if path == repo:
    if issues == "error":
        sys.exit("gh: Bad credentials (HTTP 401)")
    print(issues.split("-")[0])  # "true-then-410": on when asked, refused when written
elif "/issues" in path or "/labels" in path:
    if issues != "true":
        sys.exit("gh: Issues has been disabled in this repository. (HTTP 410)")
    if path.endswith("/labels/release-unfinished"):
        sys.exit("gh: Not Found (HTTP 404)")
    if method == "POST" and path == repo + "/issues":
        print(7)
    elif "/comments?" in path:
        print(0)
    elif "/issues?" in path:
        print(os.environ.get("FAKE_OPEN_ISSUE", ""))
else:
    sys.exit(f"gh: unexpected call {method} {path}")
"""


def _expression(text: str, event: str, steps: dict) -> str:
    """``${{ ... }}`` and ``if:`` expressions of the kinds this workflow uses."""
    def value(name: str) -> str:
        if name == "github.event_name":
            return event
        if name in ("github.token", "github.repository_owner"):
            return {"github.token": "t", "github.repository_owner": "owner"}[name]
        parts = name.split(".")  # steps.<id>.outputs.<key> or steps.<id>.outcome
        step = steps.get(parts[1], {"outcome": "", "outputs": {}})
        return step["outputs"].get(parts[3], "") if parts[2] == "outputs" else step["outcome"]
    return re.sub(r"\$\{\{\s*([\w.]+)\s*\}\}", lambda m: value(m.group(1)), text), value


def _condition(text: str | None, event: str, steps: dict) -> bool:
    if text is None:
        return True
    _, value = _expression("", event, steps)
    code = re.sub(r"(steps|github)\.[\w.]+", lambda m: repr(value(m.group(0))), text)
    return eval(code.replace("&&", " and ").replace("||", " or "))  # noqa: S307 - our own workflow file


def _run_steps(tmp_path: Path, *, today: str, issues: str, changelog: str = _CHANGELOG,
               event: str = "schedule", open_issue: str = "") -> dict:
    """Runs the steps after the guard's check of ``changelog`` on ``today``
    (2.25.0's case by default); returns the job's result."""
    unfinished, problems = release_guard.check(changelog, _TAGS, _RELEASES, "", today)
    status = 2 if problems else 1 if any(i.overdue for i in unfinished) else 0
    text = release_guard.report(unfinished, problems, today)
    temp = tmp_path / "temp"
    temp.mkdir()
    (temp / "report.md").write_text(text, encoding="utf-8")
    (temp / "guard.json").write_text(json.dumps(release_guard.result(unfinished, problems, text)), encoding="utf-8")
    bindir = tmp_path / "bin"
    bindir.mkdir()
    gh = bindir / "gh"
    gh.write_text(f"#!{sys.executable}\n" + _FAKE_GH, encoding="utf-8")
    gh.chmod(0o755)
    summary, log = tmp_path / "summary.md", tmp_path / "gh.log"
    summary.write_text("", encoding="utf-8")
    log.write_text("", encoding="utf-8")
    job = _workflow()["jobs"]["guard"]
    names = [s.get("name") for s in job["steps"]]
    steps = {"guard": {"outcome": "success", "outputs": {"status": str(status)}}}
    failed, output, ran = False, "", []
    for step in job["steps"][names.index("Unfinished releases") + 1:]:
        if failed or not _condition(step.get("if"), event, steps):
            if "id" in step:
                steps[step["id"]] = {"outcome": "skipped", "outputs": {}}
            continue
        out_file = tmp_path / f"out-{len(ran)}"
        out_file.write_text("", encoding="utf-8")
        env = {"PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}", "HOME": str(tmp_path), "RUNNER_TEMP": str(temp),
               "GITHUB_OUTPUT": str(out_file), "GITHUB_STEP_SUMMARY": str(summary),
               "GITHUB_REPOSITORY": "owner/repo", "FAKE_ISSUES": issues, "FAKE_LOG": str(log),
               "FAKE_OPEN_ISSUE": open_issue}
        for key, val in {**job["env"], **step.get("env", {})}.items():
            env[key] = _expression(str(val), event, steps)[0]
        proc = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step["run"]],
                              env=env, capture_output=True, text=True, timeout=60)
        output += proc.stdout + proc.stderr
        outcome = "success" if proc.returncode == 0 else "failure"
        outputs = dict(line.split("=", 1) for line in out_file.read_text(encoding="utf-8").splitlines() if "=" in line)
        if "id" in step:
            steps[step["id"]] = {"outcome": outcome, "outputs": outputs}
        ran.append((step["name"], outcome))
        if outcome == "failure" and not step.get("continue-on-error"):
            failed = True
    return {"green": not failed, "ran": ran, "output": output, "summary": summary.read_text(encoding="utf-8"),
            "calls": log.read_text(encoding="utf-8").splitlines()}


_needs_bash = pytest.mark.skipif(
    not _WORKFLOW.exists() or sys.platform == "win32" or not shutil.which("bash") or not shutil.which("jq"),
    reason="runs the workflow's bash steps (Linux or macOS, with jq)")


@_needs_bash
def test_with_issues_off_a_clean_develop_is_green_and_writes_nothing(tmp_path):
    """Nothing unfinished, Issues off: the run passes, quietly, without a
    call that GitHub would refuse."""
    clean = _CHANGELOG.replace("## 2.25.0 (2026-12-11)", "## Notes")
    job = _run_steps(tmp_path, today="2026-12-20", issues="false", changelog=clean)
    assert job["green"], job
    assert job["calls"] == ["GET repos/owner/repo"]
    assert "::" not in job["output"] and "No issue" not in job["summary"]


@_needs_bash
def test_with_issues_off_a_release_on_its_day_is_a_warning_and_the_summary_says_why(tmp_path):
    """2.25.0 on its day, Issues off (develop on 2026-12-16 failed here on
    HTTP 410): green, a warning annotation, and a summary that says there
    is no issue and why."""
    job = _run_steps(tmp_path, today="2026-12-11", issues="false")
    assert job["green"], job
    assert job["calls"] == ["GET repos/owner/repo"]
    assert "::warning::Release 2.25.0 is not tagged (not overdue yet" in job["output"]
    assert "**No issue:** Issues are turned off in this repository" in job["summary"]


@_needs_bash
def test_with_issues_off_an_overdue_release_fails_the_run_with_its_name(tmp_path):
    """The day after: the run fails on the overdue release itself, with an
    error annotation naming it, and not on HTTP 410."""
    job = _run_steps(tmp_path, today="2026-12-12", issues="false")
    assert not job["green"]
    assert job["ran"][-1] == ("Result", "failure")
    assert "::error::Release 2.25.0 is not tagged: overdue." in job["output"]
    assert "HTTP 410" not in job["output"]
    assert "**No issue:**" in job["summary"]


@_needs_bash
def test_with_issues_on_the_issue_is_opened_and_a_failed_write_does_not_decide_the_run(tmp_path):
    """Issues on: the issue is opened for the owner as before. If Issues
    are refused anyway (turned off between two calls), the run warns and
    its result is still the guard's: green on the release's day."""
    job = _run_steps(tmp_path, today="2026-12-11", issues="true")
    assert job["green"], job
    assert "POST repos/owner/repo/issues" in job["calls"] and "Opened #7: Release 2.25.0 is not tagged" in job["output"]
    (tmp_path / "again").mkdir()
    job = _run_steps(tmp_path / "again", today="2026-12-11", issues="true-then-410")
    assert job["green"], job
    assert ("The issue", "failure") in job["ran"]
    assert "::warning::The release guard could not write its issue" in job["output"]


@_needs_bash
def test_when_github_cannot_say_whether_issues_are_on_the_run_still_reports(tmp_path):
    """A failed read of the repository is not a failed guard: no issue, the
    summary says why, and the result is the guard's."""
    job = _run_steps(tmp_path, today="2026-12-12", issues="error")
    assert job["ran"][0] == ("Issues on or off", "success")
    assert "could not read whether Issues are on" in job["summary"]
    assert not job["green"] and "::error::Release 2.25.0 is not tagged: overdue." in job["output"]
