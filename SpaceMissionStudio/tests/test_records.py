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

"""Records written as one file per change (packaging/records.py,
changes/README.md, decisions REC-1 to REC-6): two pull requests that add
records merge without a conflict, the release puts every record into its
document and loses none, and malformed record files are named."""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("records", _ROOT / "packaging" / "records.py")
records = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(records)

_CHANGELOG = f"""# Changelog

## Unreleased

{records.UNRELEASED_NOTE}

## 1.0.0 (2027-01-01)

The first.

### Added

- **Older.**
"""

_SUMMARY = "SpaceMissionStudio 1.1.0 brings two changes.\n"


# ---- This checkout ----------------------------------------------------------------------------------

def test_the_waiting_record_files_are_well_formed():
    """Every file in changes/ has a good name and the form of its kind, so
    the release can put it into its document (``records.py check``)."""
    assert records.problems(_ROOT) == []
    records.unreleased_entries(_ROOT)  # parses


def test_no_entry_is_written_into_the_unreleased_section():
    """REC-1: a pull request adds its CHANGELOG entries as a file in
    changes/changelog/; an entry written into ``## Unreleased`` is where
    every pull request used to conflict."""
    section = records.unreleased_section((_ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
    assert section.strip() == records.UNRELEASED_NOTE, (
        "Write the entry as a file in changes/changelog/ (changes/README.md), not in CHANGELOG.md.")


def test_the_generators_check_without_writing():
    """REC-4: ``--check`` compares the listings that the release refreshes
    and writes nothing, so the release check can run it on any commit."""
    outputs = [_ROOT / o for outs in records.RELEASE_GENERATED.values() for o in outs]
    before = {p: p.read_bytes() for p in outputs}
    for tool, outs in records.RELEASE_GENERATED.items():
        result = subprocess.run([sys.executable, str(_ROOT / tool), "--check"], capture_output=True, text=True,
                                timeout=600, cwd=_ROOT)
        assert result.returncode in (0, 1), result.stderr
        for out in outs:
            name = Path(out).name
            assert f"{name}: current" in result.stdout or f"{name}: out of date" in result.stdout
            assert (result.returncode == 1) >= (f"{name}: out of date" in result.stdout)
    assert {p: p.read_bytes() for p in outputs} == before


# ---- Two branches ----------------------------------------------------------------------------------

def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    return subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                           "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args],
                          cwd=repo, env=env, capture_output=True, text=True, timeout=60, check=check)


def _repo(tmp_path: Path, changelog: str = _CHANGELOG) -> Path:
    if shutil.which("git") is None:
        pytest.skip("git is not installed")
    repo = tmp_path / "repo"
    (repo / "docs" / "ui").mkdir(parents=True)
    (repo / "CHANGELOG.md").write_text(changelog, encoding="utf-8")
    (repo / "docs" / "DECISIONS.md").write_text("# Decisions\n\n## Old (2027-01-01)\n\n- Old.\n", encoding="utf-8")
    (repo / "docs" / "ui" / "TEST_CHANGES.md").write_text("# Test changes\n\n## Old\n\nNone.\n", encoding="utf-8")
    for kind in records.KINDS:
        records.folder(kind, repo).mkdir(parents=True)
        (records.folder(kind, repo) / ".gitkeep").write_text("", encoding="utf-8")
    _git(repo, "init", "-q", "-b", "develop")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    return repo


def _branch(repo: Path, name: str, files: dict[str, str]) -> None:
    _git(repo, "switch", "-q", "-c", name, "develop")
    for path, text in files.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(text, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", name)
    _git(repo, "switch", "-q", "develop")


def _records_of(topic: str, day: str, heading: str) -> dict[str, str]:
    return {
        f"changes/changelog/{day}-{topic}.md": f"### {heading}\n\n- **{topic} entry.** Line one\n  line two.\n",
        f"changes/decisions/{day}-{topic}.md": f"## {topic} ({day})\n\n- **Decision {topic}-1:** why.\n",
        f"changes/test-changes/{day}-{topic}.md": f"## {topic} ({day})\n\n`tests/test_{topic}.py` changed.\n",
    }


def test_two_branches_adding_records_merge_cleanly_and_the_release_keeps_both(tmp_path):
    """The bottleneck of December 2026: two pull requests that each add a
    CHANGELOG entry, a decision and a test change merge into develop one
    after the other without a conflict, and the release puts every record
    into its document, the oldest file first, and leaves no file behind."""
    repo = _repo(tmp_path)
    _branch(repo, "one", _records_of("alpha", "2027-01-20", "Changed"))
    _branch(repo, "two", _records_of("beta", "2027-01-10", "Added"))
    assert _git(repo, "merge", "--no-ff", "-q", "-m", "merge one", "one").returncode == 0
    merged = _git(repo, "merge", "--no-ff", "-q", "-m", "merge two", "two", check=False)
    assert merged.returncode == 0, merged.stdout + merged.stderr
    assert _git(repo, "status", "--porcelain").stdout == ""
    assert records.problems(repo) == []
    assert len(records.waiting(repo)) == 6

    changed = records.release(repo, "1.1.0", "2027-02-01", _SUMMARY, regenerate=False)
    assert set(changed) == {"CHANGELOG.md", "docs/DECISIONS.md", "docs/ui/TEST_CHANGES.md",
                            *_records_of("alpha", "2027-01-20", "Changed"), *_records_of("beta", "2027-01-10", "Added")}
    assert records.waiting(repo) == []
    changelog = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
    assert changelog == _CHANGELOG.replace("## 1.0.0", (
        "## 1.1.0 (2027-02-01)\n\nSpaceMissionStudio 1.1.0 brings two changes.\n\n"
        "### Added\n\n- **beta entry.** Line one\n  line two.\n\n"
        "### Changed\n\n- **alpha entry.** Line one\n  line two.\n\n## 1.0.0"), 1)
    assert records.unreleased_entries(repo) == {}
    decisions = (repo / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    assert decisions == ("# Decisions\n\n## Old (2027-01-01)\n\n- Old.\n\n"
                         "## beta (2027-01-10)\n\n- **Decision beta-1:** why.\n\n"
                         "## alpha (2027-01-20)\n\n- **Decision alpha-1:** why.\n")
    tests = (repo / "docs" / "ui" / "TEST_CHANGES.md").read_text(encoding="utf-8")
    assert tests.index("## beta") < tests.index("## alpha") and tests.startswith("# Test changes\n\n## Old\n")

    # The release's own pull request, merged while a third one adds records,
    # does not conflict with it either: the third one's files wait for the
    # next release.
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "release 1.1.0")
    _git(repo, "switch", "-q", "-c", "three", "HEAD~1")
    for path, text in _records_of("gamma", "2027-01-30", "Fixed").items():
        (repo / path).write_text(text, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "three")
    _git(repo, "switch", "-q", "develop")
    merged = _git(repo, "merge", "--no-ff", "-q", "-m", "merge three", "three", check=False)
    assert merged.returncode == 0, merged.stdout + merged.stderr
    assert len(records.waiting(repo)) == 3
    assert list(records.unreleased_entries(repo)) == ["Fixed"]


def test_entries_written_into_the_changelog_itself_conflicted(tmp_path):
    """Why REC-1: two pull requests that each add an entry at the top of
    the Unreleased section (the way before) conflict when the second one
    merges. This is the failure the record files remove."""
    old_style = _CHANGELOG.replace(records.UNRELEASED_NOTE, "### Added\n\n- **Base entry.**")
    repo = _repo(tmp_path, old_style)
    for name in ("one", "two"):
        _branch(repo, name, {"CHANGELOG.md": old_style.replace(
            "### Added\n\n", f"### Added\n\n- **Entry {name}.**\n")})
    assert _git(repo, "merge", "--no-ff", "-q", "-m", "merge one", "one").returncode == 0
    merged = _git(repo, "merge", "--no-ff", "-q", "-m", "merge two", "two", check=False)
    assert merged.returncode != 0 and "CONFLICT" in merged.stdout
    _git(repo, "merge", "--abort")
    # Such old entries are not lost: the release takes them with the files.
    records.release(repo, "1.1.0", "2027-02-01", _SUMMARY, regenerate=False)
    assert "- **Entry one.**\n- **Base entry.**" in (repo / "CHANGELOG.md").read_text(encoding="utf-8")


# ---- Malformed files and refused releases -----------------------------------------------------------

def test_malformed_record_files_are_named(tmp_path):
    """Each kind's form is checked, so a mistake shows in the pull request
    and not at the release."""
    repo = tmp_path
    (repo / "CHANGELOG.md").write_text(_CHANGELOG, encoding="utf-8")
    bad = {
        "changes/changelog/Feature.md": "### Added\n\n- **A.**\n",
        "changes/changelog/2027-01-01-text-first.md": "Some text.\n\n### Added\n\n- **A.**\n",
        "changes/changelog/2027-01-02-unknown-heading.md": "### New\n\n- **A.**\n",
        "changes/changelog/2027-01-03-no-list.md": "### Added\n\nA sentence.\n",
        "changes/changelog/2027-01-04-section.md": "### Added\n\n- **A.**\n\n## 9.9.9 (2027-01-01)\n",
        "changes/decisions/2027-01-05-no-heading.md": "- **Decision X-1:** why.\n",
        "changes/test-changes/2027-01-06-empty.md": "\n",
        "changes/decisions/2027-01-07-good.md": "## Good (2027-01-07)\n\n- Fine.\n",
        "changes/decisions/.gitkeep": "",
    }
    for path, text in bad.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(text, encoding="utf-8")
    found = records.problems(repo)
    assert [line.split(":")[0] for line in found] == [
        "changes/changelog/2027-01-01-text-first.md", "changes/changelog/2027-01-02-unknown-heading.md",
        "changes/changelog/2027-01-03-no-list.md", "changes/changelog/2027-01-04-section.md",
        "changes/changelog/Feature.md", "changes/decisions/2027-01-05-no-heading.md",
        "changes/test-changes/2027-01-06-empty.md"]
    assert "'### New' is not one of Added, Changed" in found[1]
    with pytest.raises(records.RecordError):
        records.release(repo, "1.1.0", "2027-02-01", _SUMMARY, regenerate=False)
    assert (repo / "CHANGELOG.md").read_text(encoding="utf-8") == _CHANGELOG  # nothing written
    assert len(records.waiting(repo)) == 8


def test_a_release_needs_a_new_version_a_summary_and_entries(tmp_path):
    """The release refuses what the release check would refuse later."""
    entries = {"Added": ["- **A.**"]}
    with pytest.raises(records.RecordError, match="already has a section 1.0.0"):
        records.release_changelog(_CHANGELOG, "1.0.0", "2027-02-01", _SUMMARY, entries)
    with pytest.raises(records.RecordError, match="needs a summary"):
        records.release_changelog(_CHANGELOG, "1.1.0", "2027-02-01", " \n", entries)
    with pytest.raises(records.RecordError, match="nothing to release"):
        records.release_changelog(_CHANGELOG, "1.1.0", "2027-02-01", _SUMMARY, {})
    with pytest.raises(records.RecordError, match="not a version"):
        records.release_changelog(_CHANGELOG, "1.1", "2027-02-01", _SUMMARY, entries)
    with pytest.raises(records.RecordError, match="no '## Unreleased' section"):
        records.release_changelog("# Changelog\n\n## 1.0.0 (2027-01-01)\n", "1.1.0", "2027-02-01", _SUMMARY, entries)


def test_a_decision_waiting_for_the_release_is_read_with_its_document(tmp_path):
    """A test that looks for a decision finds one that still waits in
    changes/decisions/ (``records.with_waiting``)."""
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "DECISIONS.md").write_text("# Decisions\n", encoding="utf-8")
    records.folder("decisions", tmp_path).mkdir(parents=True)
    (records.folder("decisions", tmp_path) / "2027-01-01-x.md").write_text("## X\n\n- **Decision X-1.**\n",
                                                                           encoding="utf-8")
    assert records.with_waiting("decisions", tmp_path) == "# Decisions\n\n## X\n\n- **Decision X-1.**\n"
