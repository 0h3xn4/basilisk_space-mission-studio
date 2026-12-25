## Schema 19 attitude modes and control moment gyros (ATM-1, 2026-12-20)

- `tests/data/scenario_hashes.json`: recorded again, since every template
  changes on its `schema_version` line only (17 to 18). The golden files
  do not change.
- New `tests/test_attitude_modes.py`. None checks less than before.
- `tests/gui/test_labels.py::test_the_guidance_modes_are_named_and_the_code_is_kept`:
  the FSW mode field lists the two new modes last.
- `tests/gui/test_sensor_actuator_editor.py::test_every_catalog_entry_applies_and_validates`:
  a catalogue CMG is validated as a pair with an FSW mode, as CMGs come at
  least in pairs (ATM-6).
