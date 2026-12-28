## Deployment during a run (2026-12-28)

- `tests/test_arms.py`: the checks of the new values, the step limit with
  a latch, the momentum of an array that opens
  and latches, the swing after a latch against a hand calculation, the
  power of the cells and the script of the run. The sum of the momentum is
  now a function that two tests use.
- `tests/gui/test_arms_editor.py`: the new columns, and that the words of
  the table cover every drive.
- `tests/data/scenario_hashes.json` and the scenarios in
  `tests/data/simple_satellites/`: `schema_version` 40, and no other line
  of them changed.
