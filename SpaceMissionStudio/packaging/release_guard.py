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

"""Finds the releases that were prepared but not finished
(``docs/developer/releasing.md``, section 6, "Unfinished releases"). The
"SpaceMissionStudio release guard" workflow runs it on ``develop`` every
day and after each push, tag and release; it can also be run locally::

    python3 packaging/release_guard.py --tags "$(git ls-remote --tags origin)" \\
        --releases releases.json

2.25.0 was prepared and merged on 2026-12-11 (a dated CHANGELOG section,
the version files set), but the tag workflow was never started, and
nothing said so until 2026-12-15. This script says so.

A release is prepared when ``CHANGELOG.md`` has a section
``## X.Y.Z (YYYY-MM-DD)``. It is finished when the tag
``spacemissionstudio-vX.Y.Z`` exists and its GitHub release is published
(not a draft): the release workflow has built and attached every file.
A prepared release that will never be tagged is withdrawn on purpose: a
line ``X.Y.Z  reason`` in ``packaging/withdrawn_releases.txt``.

A release that is not finished is *open* on the day of its heading's date,
and *overdue* from the next day (UTC): the release check wants the tag on
the heading's date, so an overdue release also needs its heading dated
again before the tag.

Exit status: 0 when nothing is overdue, 1 when a release is overdue, 2 when
``withdrawn_releases.txt`` is wrong (a line without a reason, a version that
is not in the CHANGELOG, or one that has a tag). It never tags or publishes
anything. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TAG_PREFIX = "spacemissionstudio-v"
WITHDRAWN = "packaging/withdrawn_releases.txt"
# A comment in the issue's body: the workflow finds its issue by it.
MARKER = "<!-- spacemissionstudio-release-guard -->"


@dataclass(frozen=True)
class Unfinished:
    """A prepared release that is not finished."""

    version: str
    dated: str  # the heading's date, YYYY-MM-DD
    tagged: bool  # whether the tag exists (then it is not published)
    days: int  # days since the heading's date (UTC)

    @property
    def overdue(self) -> bool:
        """From the day after the heading's date."""
        return self.days >= 1

    @property
    def tag(self) -> str:
        return f"{TAG_PREFIX}{self.version}"

    @property
    def state(self) -> str:
        return "tagged, not published" if self.tagged else "not tagged"


def dated_sections(changelog: str) -> list[tuple[str, str]]:
    """Each released section's version and date, ``## X.Y.Z (date)``, newest first."""
    return re.findall(r"^## (\d+\.\d+\.\d+) \((\d{4}-\d{2}-\d{2})\)", changelog, re.MULTILINE)


def tag_names(tags: str) -> set[str]:
    """The tag names in ``git ls-remote --tags`` output (or plain names, one a line)."""
    return {line.split()[-1].removeprefix("refs/tags/").removesuffix("^{}")
            for line in tags.splitlines() if line.strip()}


def published_tags(releases: list[dict]) -> set[str]:
    """The tags of the published releases in GitHub's release list (drafts left out)."""
    return {r["tag_name"] for r in releases if not r.get("draft") and r.get("tag_name")}


def withdrawn(text: str) -> tuple[dict[str, str], list[str]]:
    """``({version: reason}, problems)`` from ``withdrawn_releases.txt``:
    one ``X.Y.Z  reason`` a line, ``#`` starts a comment."""
    found, problems = {}, []
    for number, line in enumerate(text.splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        version, _, reason = line.partition(" ")
        if not re.fullmatch(r"\d+\.\d+\.\d+", version):
            problems.append(f"{WITHDRAWN}, line {number}: '{version}' is not a version X.Y.Z.")
        elif not reason.strip():
            problems.append(f"{WITHDRAWN}, line {number}: {version} has no reason.")
        else:
            found[version] = reason.strip()
    return found, problems


def check(changelog: str, tags: str, releases: list[dict], withdrawn_text: str,
          today: str) -> tuple[list[Unfinished], list[str]]:
    """``(unfinished, problems)``: the prepared releases that are not finished,
    newest first, and what is wrong with the list of withdrawn releases."""
    names, published = tag_names(tags), published_tags(releases)
    gone, problems = withdrawn(withdrawn_text)
    sections = dated_sections(changelog)
    versions = {version for version, _ in sections}
    for version in gone:
        if version not in versions:
            problems.append(f"{WITHDRAWN} names {version}, which CHANGELOG.md has no dated section for.")
        elif f"{TAG_PREFIX}{version}" in names:
            problems.append(f"{WITHDRAWN} names {version}, but its tag exists: take it off the list.")
    day = date.fromisoformat(today)
    unfinished = []
    for version, dated in sections:
        tag = f"{TAG_PREFIX}{version}"
        if version in gone or (tag in names and tag in published):
            continue
        unfinished.append(Unfinished(version, dated, tag in names, (day - date.fromisoformat(dated)).days))
    return unfinished, problems


def title(unfinished: list[Unfinished]) -> str:
    """The issue's title."""
    if len(unfinished) == 1:
        item = unfinished[0]
        return f"Release {item.version} is {item.state}"
    return f"{len(unfinished)} releases are not finished: " + ", ".join(i.version for i in unfinished)


def report(unfinished: list[Unfinished], problems: list[str], today: str) -> str:
    """The result as Markdown: the workflow's summary and, where Issues are on, the issue's body."""
    lines = [MARKER, f"# Unfinished releases on {today}", ""]
    if unfinished:
        lines += ["A release is finished when its tag exists and its GitHub release is published. "
                  "These were prepared (a dated section in `SpaceMissionStudio/CHANGELOG.md`) but are not:", "",
                  "| Version | Heading date | State | Overdue |", "|---|---|---|---|"]
        lines += [f"| {i.version} | {i.dated} | {i.state} | "
                  f"{f'yes, {i.days} d' if i.overdue else 'not yet (today)'} |" for i in unfinished]
        lines += ["", "Finish each one (`SpaceMissionStudio/docs/developer/releasing.md`, section 6):", "",
                  "- **Not tagged:** date its CHANGELOG heading today if it is older, merge that, then run "
                  "Actions > \"SpaceMissionStudio tag release\" with the version.",
                  "- **Tagged, not published:** wait for Actions > \"SpaceMissionStudio release\" for the tag, "
                  "or run it again; then check and publish the draft.",
                  f"- **Never to be tagged** (for example, a later release includes it): add a line "
                  f"`X.Y.Z  reason` to `SpaceMissionStudio/{WITHDRAWN}` and merge it.", "",
                  "This issue closes itself when every release above is finished or withdrawn. "
                  "The guard runs every day and after each push to `develop`, tag and release."]
    else:
        lines.append("Every prepared release is tagged and published, or withdrawn.")
    if problems:
        lines += ["", "## Problems in the list of withdrawn releases", ""] + [f"- {p}" for p in problems]
    return "\n".join(lines) + "\n"


def result(unfinished: list[Unfinished], problems: list[str], text: str) -> dict:
    """What ``--json`` writes; the workflow's steps read it with ``jq``."""
    return {
        "title": title(unfinished) if unfinished else "",
        "body": text,
        "unfinished": [asdict(i) | {"overdue": i.overdue, "state": i.state} for i in unfinished],
        "overdue": sum(i.overdue for i in unfinished),
        "problems": problems,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--tags", default="", help="the existing tags: git ls-remote --tags output, or names")
    parser.add_argument("--releases", type=Path, default=None,
                        help="a JSON file with GitHub's release list (one array, or an array of pages)")
    parser.add_argument("--today", default=None, help="the date to check against (YYYY-MM-DD); default today, UTC")
    parser.add_argument("--json", type=Path, default=None, help="also write the result as JSON to this file")
    args = parser.parse_args(argv)
    today = args.today or datetime.now(timezone.utc).date().isoformat()
    releases = json.loads(args.releases.read_text(encoding="utf-8")) if args.releases else []
    if releases and isinstance(releases[0], list):  # gh api's pages, one array each
        releases = [r for page in releases for r in page]
    withdrawn_file = ROOT / WITHDRAWN
    unfinished, problems = check((ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), args.tags, releases,
                                 withdrawn_file.read_text(encoding="utf-8") if withdrawn_file.exists() else "",
                                 today)
    text = report(unfinished, problems, today)
    sys.stdout.write(text)
    if args.json:
        args.json.write_text(json.dumps(result(unfinished, problems, text), indent=2) + "\n", encoding="utf-8")
    if problems:
        return 2
    return 1 if any(i.overdue for i in unfinished) else 0


if __name__ == "__main__":
    sys.exit(main())
