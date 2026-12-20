## Schema 20 Jacchia-Roberts atmosphere (JR-1, 2026-12-20)

- `tests/data/scenario_hashes.json`: recorded again, since every template
  changes on its `schema_version` line only (19 to 20). The golden files
  do not change.
- New `tests/test_jacchia_roberts.py` and its reference cases
  `tests/data/jacchia_roberts_gmat.json`. None checks less than before.
- `tests/test_scenario_schema.py::test_space_weather_rejects_unknown_atmosphere_model`:
  `jacchia_roberts` is a model now, so the refused name is `jacchia71`.
  The test checks the same refusal.
