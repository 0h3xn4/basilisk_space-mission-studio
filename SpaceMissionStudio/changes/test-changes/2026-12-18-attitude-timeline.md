## The attitude timeline's mode in the mode list (AT-1, 2026-12-18)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_labels.py::test_the_guidance_modes_are_named_and_the_code_is_kept` | the FSW mode field lists five labels | it lists the same five, then "Attitude timeline" | schema 11 adds the mode `attitudeTimeline` (decision AT-1); the five labels and the kept code are checked as before |

New: `tests/test_attitude_timeline.py` (schema, TRIAD, rate, events,
runs against `hillPoint` and the eclipse events, references),
`tests/gui/test_attitude_timeline_editor.py` (the editor), and
`tests/test_migrations.py::test_the_step_from_10_to_11_only_sets_the_version`.
