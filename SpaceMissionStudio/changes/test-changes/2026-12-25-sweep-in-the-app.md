## Parameter sweeps in the app (PS-9 to PS-12, 2026-12-25)

- New `tests/gui/test_sweep_gui.py` (4 tests). The page edits the
  section and counts the points, and a value that is not a number is
  not applied. The editor keeps a loaded sweep, and the **Results** area
  offers its page.
- Run in Sweep mode flies a 2 × 2 grid, and Results › Sweep shows,
  draws, exports and flies again a point. Open sweep... on a folder with
  no sweep says so. The tests fail on the old code (no Sweep page).
- `tests/gui/test_field_editability.py`: a new page `sweep` proves the
  `sweep` fields through the page's widgets, so they leave
  `NOT_IN_A_FORM`. `tests/test_feature_access.py` drops them from its
  list too. `docs/reference/feature-access.md` gives the run mode,
  **Results › Sweep** and the `sweep` command their rows, status OK.
