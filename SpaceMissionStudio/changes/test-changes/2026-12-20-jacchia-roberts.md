## Schema 20 Jacchia-Roberts atmosphere (JR-1, 2026-12-20)

- `tests/data/scenario_hashes.json`: recorded again, since every template
  changes on its `schema_version` line only (19 to 20). The golden files
  do not change.
- New `tests/test_jacchia_roberts.py` and its reference cases
  `tests/data/jacchia_roberts_gmat.json`. None checks less than before.
- `tests/test_scenario_schema.py::test_space_weather_rejects_unknown_atmosphere_model`:
  `jacchia_roberts` is a model now, so the refused name is `jacchia71`.
  The test checks the same refusal.
- `tests/test_legal.py::test_every_source_file_carries_the_eupl_notice`:
  a source file that a component of `packaging/legal/components.json`
  takes under its own licence (the Jacchia-Roberts port, Apache-2.0) must
  carry that licence's SPDX notice instead of the EUPL's. Every other file
  is checked as before.
