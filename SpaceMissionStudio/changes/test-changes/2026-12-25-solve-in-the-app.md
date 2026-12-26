## Solving for values in the app (TG-9 to TG-12, 2026-12-25)

- New `tests/gui/test_solve_gui.py` (4 tests): the Solve page edits its
  variables and goals, an optional limit only when ticked; the editor
  keeps a loaded solve and Results offers its page; Run in Solve mode
  lists the runs, and Apply writes the burn as one edit that Undo takes
  back (Basilisk); without a solve, Apply and Export are off and say
  why.
- `tests/gui/test_field_editability.py`: a new page probe "solve"
  (template 08 with a solve and a second spacecraft) changes every field
  of the section through its widget. The solve's fields come off the
  lists of fields without a form, here and in `tests/test_feature_access.py`.
