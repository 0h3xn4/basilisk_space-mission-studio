## Records as one file per change (decisions REC-1 to REC-6, 2026-12-15)

No GUI test changed. No golden or output file changed.

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/test_release_check.py` (seven calls of `release_check.check` on a made-up tree) | `check(root, ...)` | `check(root, ..., stale=[])` | The check now also asks the generators whether the SUITP, SVS and SDD listings are current (REC-4); a made-up tree has none, so the tests say that none is stale. Every assertion is kept |
| `tests/test_release_check.py::test_a_ready_commit_passes_and_gets_the_commands_to_tag_it` | 6 checks passed | 8 checks passed | The two new checks (no record file waits, the listings are current) also pass |

Added: `tests/test_records.py` and two tests in
`tests/test_release_check.py`. They show that two branches that add
records merge without a conflict, that the release keeps every record,
and that the old way conflicted. Malformed files are named. Waiting
record files and out-of-date listings block the release.
