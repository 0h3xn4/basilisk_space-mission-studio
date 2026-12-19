## The attitude timeline's mode in the mode list (AT-1, 2026-12-18)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_labels.py::test_the_guidance_modes_are_named_and_the_code_is_kept` | the FSW mode field lists five labels | it lists the same five, with "Attitude timeline" before "Target pointing" | schema 13 adds the mode `attitudeTimeline` (decision AT-1); the five labels and the kept code are checked as before |
| `field_probe.py` (`Prober._combo`, `Prober.run`) | a drop-down whose choice left the form changed (its nested probes did not undo cleanly) ended the drop-down: the choices after it were never probed | after the reload the probe goes on at the next choice (`_resume`, as a table already did) | the FSW mode field has a choice after target pointing now; the probe reaches more choices than before, never fewer |
| `gui/test_display_units.py` (`_NO_UNIT`) | the list of dimensionless number fields | adds the timeline's primary and secondary axes and the fixed directions of its targets, each "a direction [-]" | new dimensionless fields, named with their reason as the test asks |
| `gui/test_field_editability.py` (`PAGES`) | no page for the attitude timeline | page `spacecraft_timeline` (template 23 on a timeline of two entries, a second station) claims `SpacecraftConfig.attitude_timeline`, `AttitudeEntryConfig`, `AttitudeTargetConfig` | every new field is proved through its widget |

New: `tests/test_attitude_timeline.py` (schema, TRIAD, rate, events,
runs against `hillPoint` and the eclipse events, references),
`tests/gui/test_attitude_timeline_editor.py` (the editor), and
`tests/test_migrations.py::test_the_step_from_12_to_13_only_sets_the_version`.

`tests/test_links.py::test_a_version_11_file_migrates_to_12_unchanged_but_its_version`
checked that the full migration ends at 12 and that 12 is the current
version. Now it checks the step 11 to 12 on its own: the step sets the
version and changes nothing else, as before. It also checks that the full
migration ends at the current version, 13 since the attitude timeline.
