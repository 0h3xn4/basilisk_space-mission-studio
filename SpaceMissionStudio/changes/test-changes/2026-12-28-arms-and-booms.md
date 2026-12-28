## Arms and booms (2026-12-28)

- New: `tests/test_arms.py` (the checks of the settings, the motor and
  the plan by hand, the reaction on the body, the momentum, a run and its
  script) and `tests/gui/test_arms_editor.py` (the two tables).
- `tests/gui/test_field_editability.py`: the page `spacecraft_27` also
  gets an arm and a boom, and claims their fields. The cells with a
  format of their own (attached to, inertia, moves) are typed in
  `tests/gui/test_arms_editor.py` instead.
- `cpp/tests/test_native_pages.py`: the two new tables are compared with
  the Python ones, with texts for moves and an inertia.
- `tests/data/scenario_hashes.json` and the scenarios in
  `tests/data/simple_satellites/`: `schema_version` 39, and no other line
  of them changed.
