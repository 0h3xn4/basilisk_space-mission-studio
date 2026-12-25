## A Monte Carlo draw of any module attribute (transparency R6-19)

- `tests/test_overrides.py::test_a_scenario_without_overrides_writes_none_and_a_version_18_file_opens`
  checks that a version 18 file migrates to the current version, not to
  19, since schema 20 follows. Nothing is checked less.
- `tests/gui/test_field_editability.py`: the Monte Carlo page claims each
  dispersion field but `target`, and a new page `monte_carlo_attribute`
  shows an attribute dispersion first and claims `target`. The probe
  edits the first row's form only. Nothing is checked less.
