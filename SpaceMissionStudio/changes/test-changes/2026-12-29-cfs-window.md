## 2026-12-29: cFS in the window

- `tests/gui/test_field_errors.py`, `tests/gui/test_field_editability.py` and
  `tests/test_feature_access.py`: the block `cfs` has its page in the app, so
  the entries "no form yet" of milestone M2 are gone.
- `tests/gui/test_workspace.py`: the page **NASA cFS** is in the tree of the
  Scenario area.
- `tests/gui/test_help.py`: one more bundled how-to, `cfs.md`.
- `tests/test_fsw_export.py`: a spacecraft with further pointing modes is not
  in the list of the exports to C, because the export refuses it. Template 56
  is the first one.
- `docs/reference/feature-access.md`: four more rows, and no row with the
  status "Backlog".

No test was removed.
