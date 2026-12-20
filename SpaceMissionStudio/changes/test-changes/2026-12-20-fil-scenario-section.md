## Firmware in the loop: the scenario section `firmware`, schema 17 (FS-1 to FS-9, 2026-12-20)

No test checks less than before.

- `test_prince_dormand.py::test_a_dp87_scenario_saves_and_opens_with_its_integrator`:
  the saved version is compared with `CURRENT_SCHEMA_VERSION` (at least
  16), no longer with the literal 16, as the step to 17 follows it.
- `tests/data/scenario_hashes.json`: recorded again (100 values), as at
  every schema step: each template's `schema_version` line is 17.
- `tests/gui/test_field_editability.py`: the firmware section's fields
  are on `NOT_IN_A_FORM`, with the backlog item of the Firmware tab.
- `tests/test_feature_access.py`: the firmware fields that no GUI code
  names yet are on `_WITHOUT_FORM`; the page names them.
- New: `test_fil_schema.py` (the design example read, checked and
  saved; the compact saved form; each refused value with its place;
  the attitude flight-software project; a spacecraft rename; the
  source folder; the step from 16 to 17; the copied interface facts
  and the shared `DriveParameters` class, decision FS-10).
