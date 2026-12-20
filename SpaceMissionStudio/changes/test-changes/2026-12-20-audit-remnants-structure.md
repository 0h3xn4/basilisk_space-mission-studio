## GUI tests reach handlers through their controls (audit 2026-12 CQ-10, 2026-12-20)

All 158 direct calls of `._on_...()` handlers in `tests/gui/` were changed to reach the handler
through its control; no assertion was weakened. `HANDLER_CALLS` in `tests/test_gui_tests_use_controls.py`
is now 0.

- Run, failure, cancel and progress callbacks (`test_main_window`, `test_run_state`,
  `test_run_identity`, `test_results_overview`, `test_run_record`, `test_stale_results_and_window_size`,
  `test_workspace`, `test_budgets_pointing`, `test_run_messages`, `test_app_shell`, `test_pipeline_view`):
  the test presses Run (`run_driver.start_run`, no thread) and emits the worker's signal. Tests that set
  the busy state, `_last_run_scenario` or `_last_run_epoch_utc` by hand now let Run set them (the
  epoch through the epoch field); a test whose editor could not run adds a valid spacecraft first.
  Monte Carlo callbacks: `run_driver.start_batch`. The chip test turns the live plot off, as the busy
  state it used had no fraction. `test_results_are_drawn_once_at_the_end_of_a_run` counts redraws after
  Run starts (Run clears the views). `test_re_run_on_the_banner_starts_a_run` counts the run the button
  starts instead of replacing `on_run`.
- The window fixtures of `test_thermal_workspace` and `test_thermal_solve_current_model` count Run.
  Each run gets a worker whose thread never starts (`run_driver.unstarted_runs`).
- Dialog OK (`_on_accept`, `_on_ok`): `controls.press_ok`.
- Buttons and actions: Reset to template, Apply catalogue entry, the generators, Edit, New from
  template, Move up/down, Duplicate, Clear report, Remove stage, Compute SSO inclination/RAAN (the
  inclination button is now kept as `OrbitICWidget.sso_inclination_button`), Browse, Open template,
  Find compilers, Generate (thermal turned on first), Open 3D model editor, Apply model, Export CSV
  and Save PNG/SVG (`trigger()` on the actions; a no-op test asserts the action is off first). The
  events export test adds a shadow entry, as Export is off without an event.
- Signals: Problems `activated`, the header and runs menus' `customContextMenuRequested`, the table's
  `clicked`, the Gantt's `activity_selected`, the catalogue's `toggled`, the run store's `loaded`, the
  Open Recent menu's `triggered`, the spacecraft list's `import_recorded`, the web view's
  `titleChanged`, the autosave timer's `timeout`, the data panel reader's `failed` (the panel starts
  its own reader, not run) and the FSW export worker's `finished_ok` (Export pressed, worker not run).
- `test_a_mission_sequence_reports_its_steps` runs the worker with a stand-in Mission Sequence engine
  that calls the step callback.

Not GUI tests (audit CQ-04): `tests/test_import_layers.py` has no known cycle left and checks the
local-import detection on a file of its own; `tests/test_solar_degradation.py` passes
`service_class` to `long_run.run_segmented`.
