## Sun-tracking solar arrays: the scenario hash baseline (SAD-1, 2026-12-18)

| Test | Before | After | Why |
|---|---|---|---|
| `test_scenario_hashes.py::test_a_template_saves_and_hashes_as_recorded` | `tests/data/scenario_hashes.json` with every template at `schema_version` 10 | recorded again with every template at 11 (96 values); a check before writing confirmed that each saved text differs from the old one only on its `schema_version` line | the schema step to 11 (SAD-1), as at the steps to 6-10; no field a template uses changes |

New: `test_array_drive.py` (the drive's arithmetic, the schema, the
migration, the series and Explain, Basilisk runs of tracking, following
a turning hub, a held array, long runs and the build journal, and the
thermal faces), `gui/test_solar_array_drive_editor.py`.

Changed: `gui/test_detached_workers.py::test_results_overview_still_shows_its_figures`
waited until no detached worker of the whole process ran. On Windows CI a
worker that an earlier test in the same process started was still running,
and the wait timed out twice (Windows 4/5, after the shards moved). It now
waits until this page's own worker is let go, as the deletion tests do.
