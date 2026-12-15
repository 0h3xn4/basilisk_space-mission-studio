# Records of the next release, one file per change

A pull request writes its CHANGELOG entries, its decisions and its test
changes as **new files** in this folder. It does not edit
`CHANGELOG.md`, `docs/DECISIONS.md` or `docs/ui/TEST_CHANGES.md`. Two
pull requests that add different files never conflict. Thus a merge
into `develop` does not force the other open pull requests to merge
again. The decisions are REC-1 to REC-6 (in `decisions/` until the next
release, then in `docs/DECISIONS.md`).

| Folder | Goes into, at the release | The file holds |
|---|---|---|
| `changelog/` | `CHANGELOG.md`, under `## X.Y.Z (date)` | one or more `### Added`, `### Changed`, `### Fixed`, `### Removed`, `### Deprecated`, `### Security` or `### Documentation` headings, each with a list of entries (`- **...**`) |
| `decisions/` | the end of `docs/DECISIONS.md` | one section that starts with a `## ` heading |
| `test-changes/` | the end of `docs/ui/TEST_CHANGES.md` | one section that starts with a `## ` heading |

**File names:** `<YYYY-MM-DD>-<topic>.md`, in lower case, words joined
by `-`, for example `2026-12-15-sil-debug-mode.md`. Use the day you
write it and a topic that no other pull request uses. The release puts
the files in the order of their names, so the oldest comes first. To
change an entry before the release, edit its file.

**An example** `changelog/2026-12-15-sil-debug-mode.md`:

```markdown
### Added

- **Debug your flight software in the loop** (FSW review SW-07). ...
```

**Check the files:** `python packaging/records.py check`. The test
`tests/test_records.py` runs the same check, and fails when an entry
is written into the CHANGELOG's `## Unreleased` section directly.
`python packaging/records.py preview` prints the CHANGELOG entries of
the next release.

**At the release** (`docs/developer/releasing.md`, section 3):

```bash
python packaging/records.py release X.Y.Z --summary-file summary.md
```

It moves the CHANGELOG entries under `## X.Y.Z (today, UTC)` after the
summary. It appends the decisions and the test changes to their files
and deletes the files it used. Then it regenerates the listings
`compliance/docs/SUITP_test_cases.md`, `SVS_test_cases.md` and
`SDD_components.md`. Pull requests do not commit those listings: they
change with nearly every new test or module (decision REC-4). The
release check refuses a release while a file waits here or a listing is
out of date.

Other records are written as before, in their own files. These are
`HISTORY.md`, `docs/changes.md`, a feature's own decisions file,
`BACKLOG.md` and the compliance documents other than the three listings.
