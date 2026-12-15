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

"""Records written as one file per change, put together at the release
(decisions REC-1 to REC-6, ``changes/README.md``).

Parallel pull requests used to add their records to the same places of the
same files (the CHANGELOG's Unreleased section, the end of
``docs/DECISIONS.md`` and ``docs/ui/TEST_CHANGES.md``), so every merge into
``develop`` made each open pull request conflict. Now a pull request adds
new files only:

* ``changes/changelog/<date>-<topic>.md``: its CHANGELOG entries, under
  ``### Added``, ``### Changed``, ... headings;
* ``changes/decisions/<date>-<topic>.md``: its ``docs/DECISIONS.md``
  section, starting with a ``## `` heading;
* ``changes/test-changes/<date>-<topic>.md``: its
  ``docs/ui/TEST_CHANGES.md`` section, starting with a ``## `` heading.

The release pull request runs ``release``: it moves the CHANGELOG entries
under ``## X.Y.Z (date)`` with the summary, appends the decisions and test
changes to their files (oldest file name first), deletes the files it used
and regenerates the generated listings of ``compliance/docs`` (the SUITP and
SVS test cases, the SDD components), which change with nearly every pull
request and are therefore refreshed at the release only (decision REC-4).
Usage::

    python packaging/records.py check                 # the files are well formed
    python packaging/records.py preview               # the CHANGELOG section they make
    python packaging/records.py release 2.27.0 --summary-file summary.md [--date YYYY-MM-DD]

Standard library only (the release check imports it).
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

#: The kinds of record, the folder of their files and the file they go into.
KINDS = {
    "changelog": "CHANGELOG.md",
    "decisions": "docs/DECISIONS.md",
    "test-changes": "docs/ui/TEST_CHANGES.md",
}

#: The CHANGELOG headings a change may use, in the order of a release section.
HEADINGS = ("Added", "Changed", "Fixed", "Removed", "Deprecated", "Security", "Documentation")

#: The generators whose files change with nearly every pull request; their
#: files are refreshed by the release (decision REC-4). Each takes ``--check``.
RELEASE_GENERATED = {
    "compliance/tools/build_test_specs.py": ("compliance/docs/SUITP_test_cases.md",
                                             "compliance/docs/SVS_test_cases.md"),
    "compliance/tools/build_sdd_components.py": ("compliance/docs/SDD_components.md",),
}

#: What the CHANGELOG's Unreleased section says between releases.
UNRELEASED_NOTE = ("The entries of the next release are files in [`changes/changelog/`](changes/changelog/), "
                   "one per change ([`changes/README.md`](changes/README.md)). The release puts them here.")

_NAME = re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
_UNRELEASED = re.compile(r"^## Unreleased[ \t]*\n(.*?)(?=^## )", re.MULTILINE | re.DOTALL)


class RecordError(ValueError):
    """A record file or the CHANGELOG cannot be put together."""


def folder(kind: str, root: Path = ROOT) -> Path:
    """The folder of one kind of record file."""
    if kind not in KINDS:
        raise KeyError(kind)
    return root / "changes" / kind


def files(kind: str, root: Path = ROOT) -> list[Path]:
    """The record files of one kind waiting for the release, oldest name first.
    Files whose name starts with a dot (``.gitkeep``) are not records."""
    path = folder(kind, root)
    if not path.is_dir():
        return []
    return sorted(p for p in path.iterdir() if p.is_file() and not p.name.startswith("."))


def waiting(root: Path = ROOT) -> list[str]:
    """Every record file waiting for the release, as paths relative to ``root``."""
    return [p.relative_to(root).as_posix() for kind in KINDS for p in files(kind, root)]


def changelog_parts(text: str, where: str) -> dict[str, list[str]]:
    """The entries of a CHANGELOG record (or of an Unreleased section), by
    heading. Text before the first heading must be empty."""
    parts: dict[str, list[str]] = {}
    chunks = re.split(r"^### (.*?)[ \t]*$", text, flags=re.MULTILINE)
    if chunks[0].strip():
        raise RecordError(f"{where}: text before the first '### ' heading; start with one of "
                          + ", ".join(f"'### {h}'" for h in HEADINGS) + ".")
    for heading, body in zip(chunks[1::2], chunks[2::2]):
        if heading not in HEADINGS:
            raise RecordError(f"{where}: '### {heading}' is not one of " + ", ".join(HEADINGS) + ".")
        body = body.strip()
        if not body.startswith("- "):
            raise RecordError(f"{where}: '### {heading}' needs a list of entries ('- **...**').")
        if re.search(r"^#{1,2} ", body, re.MULTILINE):
            raise RecordError(f"{where}: a CHANGELOG record has no '#' or '##' heading.")
        parts.setdefault(heading, []).append(body)
    if not parts:
        raise RecordError(f"{where}: no '### ' heading with entries.")
    return parts


def problems(root: Path = ROOT) -> list[str]:
    """What is wrong with the waiting record files (empty when all are well formed)."""
    found = []
    for kind in KINDS:
        for path in files(kind, root):
            where = path.relative_to(root).as_posix()
            if not _NAME.match(path.name):
                found.append(f"{where}: name it <YYYY-MM-DD>-<topic>.md, lower case, words joined by '-'.")
                continue
            text = path.read_text(encoding="utf-8")
            if not text.strip():
                found.append(f"{where}: empty.")
            elif kind == "changelog":
                try:
                    changelog_parts(text, where)
                except RecordError as exc:
                    found.append(str(exc))
            elif not text.lstrip().startswith("## "):
                found.append(f"{where}: start with a '## ' heading, the section's title.")
            elif re.search(r"^# ", text, re.MULTILINE):
                found.append(f"{where}: no '# ' heading; the section starts with '## '.")
    return found


def unreleased_section(changelog: str) -> str:
    """The text of the CHANGELOG's ``## Unreleased`` section (without its heading)."""
    match = _UNRELEASED.search(changelog)
    if not match:
        raise RecordError("CHANGELOG.md has no '## Unreleased' section followed by a release section.")
    return match.group(1)


def unreleased_entries(root: Path = ROOT) -> dict[str, list[str]]:
    """Every entry of the next release, by heading: the record files', then any
    written into the Unreleased section itself (the way before REC-1)."""
    entries: dict[str, list[str]] = {}
    for path in files("changelog", root):
        for heading, bodies in changelog_parts(path.read_text(encoding="utf-8"),
                                               path.relative_to(root).as_posix()).items():
            entries.setdefault(heading, []).extend(bodies)
    section = unreleased_section((root / KINDS["changelog"]).read_text(encoding="utf-8"))
    section = section.replace(UNRELEASED_NOTE, "")
    if section.strip():
        for heading, bodies in changelog_parts(section, "CHANGELOG.md Unreleased").items():
            entries.setdefault(heading, []).extend(bodies)
    return {heading: entries[heading] for heading in HEADINGS if heading in entries}


def section_text(version: str, date: str, summary: str, entries: dict[str, list[str]]) -> str:
    """A release section of the CHANGELOG: heading, summary, the entries by heading."""
    lines = [f"## {version} ({date})", "", summary.strip(), ""]
    for heading, bodies in entries.items():
        lines += [f"### {heading}", "", "\n".join(bodies), ""]
    return "\n".join(lines)


def release_changelog(changelog: str, version: str, date: str, summary: str,
                      entries: dict[str, list[str]]) -> str:
    """The CHANGELOG with the entries under ``## version (date)`` and the
    Unreleased section back to its note."""
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise RecordError(f"'{version}' is not a version X.Y.Z.")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise RecordError(f"'{date}' is not a date YYYY-MM-DD.")
    if re.search(rf"^## {re.escape(version)} ", changelog, re.MULTILINE):
        raise RecordError(f"CHANGELOG.md already has a section {version}.")
    if not summary.strip():
        raise RecordError("The release needs a summary: one or two paragraphs for the release notes.")
    if not entries:
        raise RecordError("No CHANGELOG entries are waiting: nothing to release.")
    match = _UNRELEASED.search(changelog)
    if not match:
        raise RecordError("CHANGELOG.md has no '## Unreleased' section followed by a release section.")
    new = f"## Unreleased\n\n{UNRELEASED_NOTE}\n\n" + section_text(version, date, summary, entries) + "\n"
    return changelog[:match.start()] + new + changelog[match.end():]


def appended(document: str, sections: list[str]) -> str:
    """``document`` with ``sections`` added at its end, a blank line between."""
    parts = [document.rstrip("\n")] + [s.strip("\n") for s in sections]
    return "\n\n".join(parts) + "\n"


def with_waiting(kind: str, root: Path = ROOT) -> str:
    """A record document as it will read after the release: the file and the
    waiting sections of its kind (``decisions`` or ``test-changes``). Tests
    that look for a decision read this, not the file alone."""
    if kind == "changelog":
        raise KeyError("the CHANGELOG's waiting entries are unreleased_entries()")
    document = (root / KINDS[kind]).read_text(encoding="utf-8")
    return appended(document, [p.read_text(encoding="utf-8") for p in files(kind, root)])


def stale_generated(root: Path = ROOT) -> list[str]:
    """The files of ``RELEASE_GENERATED`` that their generator would change."""
    stale = []
    for tool, outputs in RELEASE_GENERATED.items():
        command = [sys.executable, str(root / tool), "--check"]
        result = subprocess.run(command, capture_output=True, text=True, timeout=600, cwd=root)  # noqa: S603
        named = [o for o in outputs if f"{Path(o).name}: out of date" in result.stdout]
        if result.returncode and not named:  # the generator itself failed
            raise RecordError(f"{tool} --check failed: {result.stderr.strip() or result.stdout.strip()}")
        stale += named
    return stale


def release(root: Path, version: str, date: str, summary: str, regenerate: bool = True) -> list[str]:
    """Put the waiting records into their documents for ``version``; return
    the paths changed or deleted. Nothing is written if a record is malformed."""
    found = problems(root)
    if found:
        raise RecordError("\n".join(found))
    changelog_path = root / KINDS["changelog"]
    changelog = release_changelog(changelog_path.read_text(encoding="utf-8"), version, date, summary,
                                  unreleased_entries(root))
    documents = {kind: with_waiting(kind, root) for kind in ("decisions", "test-changes") if files(kind, root)}
    changelog_path.write_text(changelog, encoding="utf-8")
    changed = [KINDS["changelog"]]
    for kind, text in documents.items():
        (root / KINDS[kind]).write_text(text, encoding="utf-8")
        changed.append(KINDS[kind])
    for kind in KINDS:
        for path in files(kind, root):
            changed.append(path.relative_to(root).as_posix())
            path.unlink()
    if regenerate:
        for tool, outputs in RELEASE_GENERATED.items():
            subprocess.run([sys.executable, str(root / tool)], check=True, timeout=600, cwd=root)  # noqa: S603
            changed += list(outputs)
    return changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="check that the waiting record files are well formed")
    commands.add_parser("preview", help="print the CHANGELOG entries the waiting records make")
    rel = commands.add_parser("release", help="put the waiting records into their documents")
    rel.add_argument("version", help="the release, X.Y.Z")
    rel.add_argument("--summary-file", required=True, type=Path,
                     help="the release's summary (one or two paragraphs, Markdown)")
    rel.add_argument("--date", default=None, help="the release day (YYYY-MM-DD); default today, UTC")
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            found = problems(ROOT)
            for line in found:
                print(line)
            if not found:
                print(f"{len(waiting(ROOT))} record files waiting for the release, all well formed.")
            return 1 if found else 0
        if args.command == "preview":
            found = problems(ROOT)
            if found:
                print("\n".join(found))
                return 1
            for heading, bodies in unreleased_entries(ROOT).items():
                print(f"### {heading}\n\n" + "\n".join(bodies) + "\n")
            return 0
        date = args.date or datetime.now(timezone.utc).date().isoformat()
        changed = release(ROOT, args.version, date, args.summary_file.read_text(encoding="utf-8"))
    except RecordError as exc:
        print(exc, file=sys.stderr)
        return 1
    print("Changed: " + ", ".join(changed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
