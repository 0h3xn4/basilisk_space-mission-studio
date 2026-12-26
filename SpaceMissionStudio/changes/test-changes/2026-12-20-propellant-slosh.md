## Schema 20 propellant slosh (SL-1, 2026-12-20)

- `tests/data/scenario_hashes.json`: recorded again, since every template
  changes on its `schema_version` line only (18 to 19). The golden files
  do not change.
- New `tests/test_slosh.py` and `tests/gui/test_slosh_editor.py`. None
  checks less than before.
- `tests/gui/test_field_editability.py`: the template 27 case adds a slosh
  mode and claims `SpacecraftConfig.slosh` and `SloshConfig`.
