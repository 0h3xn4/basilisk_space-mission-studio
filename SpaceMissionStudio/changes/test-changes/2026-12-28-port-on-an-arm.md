## A port on an arm (2026-12-28)

- `tests/test_arm_docking.py` (new): the checks of the values, a renamed
  segment, the place of the port, the frequency with a load, the momentum
  of an arm that moves a spacecraft, the same port on the body, a boom that
  catches and lets go, a guided approach to an arm, and the scripts.
- `tests/test_arms.py`: the sum of the momentum is in two helper functions,
  so the new tests can use it. Its checks are the same.
- `tests/gui/test_docking_editor.py` and `cpp/tests/test_native_pages.py`:
  the choice **Port 1 is on** of the page **Docking**.
- `tests/gui/test_field_editability.py`: the first spacecraft of the
  docking has an arm, so that the choice has a segment.
- `tests/data/scenario_hashes.json` and the scenarios in
  `tests/data/simple_satellites/`: `schema_version` 44, and no other line
  of them changed.
