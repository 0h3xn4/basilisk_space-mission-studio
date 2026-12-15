## Records as one file per change (2026-12-15)

The owner asked for faster work. Almost every pair of parallel pull
requests conflicted on the same records: `CHANGELOG.md`,
`docs/DECISIONS.md`, `docs/ui/TEST_CHANGES.md`,
`compliance/docs/SUITP_test_cases.md` and `SDD_components.md`. Thus
every merge into `develop` made each open pull request merge `develop`,
regenerate and run CI (about 50 minutes) again.

- **Decision REC-1: records are new files in `changes/`, put together
  at the release** (`changes/changelog/`, `changes/decisions/`,
  `changes/test-changes/`; `packaging/records.py release`). Why: two
  pull requests that add different files never conflict, in a local
  merge and on GitHub alike, and the documents read as before once
  released.
- **Decision REC-2: not `.gitattributes` `merge=union`.** Why: GitHub's
  pull request merge does not apply merge drivers (GitHub community
  discussion 9288), so the pull requests would still show conflicts; and
  a union merge keeps both sides of an edited line without a warning.
- **Decision REC-3: names `<YYYY-MM-DD>-<topic>.md`, put in in the order
  of their names; CHANGELOG files use the headings Added, Changed,
  Fixed, Removed, Deprecated, Security, Documentation.** The four
  Unreleased entries moved into files; the Unreleased section keeps a
  note, and `tests/test_records.py` fails when an entry is written into
  it. Why: a fixed order without a merge tool, and the release still
  takes an entry written the old way, so none is lost.
- **Decision REC-4: the SUITP and SVS test-case lists and the SDD
  component table are regenerated at the release, not in each pull
  request.** CI still runs their generators and `check_drds.py` on the
  fresh output; the release check runs their new `--check`. Why: their
  totals and line counts change with nearly every pull request. The
  baseline that is tagged is the one that must be current, as for the
  PDF editions (PDF-22). The ICD files stay current in every pull
  request: they describe interfaces that a reviewer must see, and they
  seldom change.
- **Decision REC-5: the release check refuses a release while a record
  file waits in `changes/` or a refreshed listing is out of date.** Why:
  the release pull request cannot forget a record.
- **Decision REC-6: `HISTORY.md`, `docs/changes.md`, the user manual and
  the F12 ratchet files stay shared files.** Why: their changes are the
  content of the pull request, not a record of it, and they conflict
  seldom; a pull request merges `develop` when one does.
