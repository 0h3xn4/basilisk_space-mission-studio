## Guided approach to a port (2026-12-28)

- `tests/test_approach.py` (new): the checks of the values, the path, the
  frame of a turning port, the propellant, a flight to the port, the force
  at the wait point after Clohessy and Wiltshire, a separation after it,
  the findings, and the script of a run.
- `tests/gui/test_docking_editor.py` and `cpp/tests/test_native_pages.py`:
  the group **Guided approach** of the page **Docking**.
- `tests/gui/test_field_editability.py`: the docking of the page has an
  approach, and each of its fields changes.
- `tests/data/scenario_hashes.json` and the scenarios in
  `tests/data/simple_satellites/`: `schema_version` 43, and no other line
  of them changed.
