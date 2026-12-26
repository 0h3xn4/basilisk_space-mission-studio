## Template detail follow-ups (2026-12-25)

- New: `tests/test_template_claims.py::test_03_budgets_after_the_run`
  (template 03's power and propellant budgets).
- New: `tests/test_propellant_budget.py::test_a_run_without_drag_is_not_told_to_use_another_solar_activity_percentile`
  (failed before the fix).
- Template 03's golden file: the budget's disposal, residual and
  uncertainty rows, iterations and notes (docs/changes.md). Template
  46's golden file: its budget's percentile note (a run without drag).
- `tests/gui/test_design_checks_page.py::test_the_page_shows_each_check_and_its_findings`:
  template 28 now mounts its star tracker, whose rows come first in the
  field of view table, so the test finds the camera's deployed row by
  its name and configuration instead of taking row 0. The same value
  (100.0 % blocked) is checked.
- `tests/test_design_checks.py::test_a_panel_in_a_cameras_field_of_view_is_reported`:
  the camera's obstructions and row are picked by its name, as template
  28's star tracker is checked too. The same values are checked.
- `tests/test_budgets_schema.py`: template 03 joins the templates made to
  show the budgets section (TD-F-1).
- `tests/gui/test_field_editability.py`: the page `model_28` unmounts
  template 28's first sensor and first wheel (`_model_groups_and_joint`),
  so the Equipment tab's Mount button has a unit to mount, as before the
  template mounted them. The page claims the same fields.
- `tests/gui/test_model_editor.py`: `test_a_devices_mount_is_edited_and_applied_back`
  and `test_the_spacecraft_editor_keeps_the_antenna_mount_and_takes_the_devices_mounts`
  unmount template 32's `rw-x` and `imu-1` first, as the template now
  mounts them and the tests mount them. The same steps are checked.
