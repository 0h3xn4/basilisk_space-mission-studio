## The Budgets area folded in (workspaces review X-1, 2026-12-20)

The Budgets area, its own window and Results › Model Analyses are gone,
so the tests that checked them check where their pages are now.

- `test_budgets_area.py`: the area tests are replaced by
  `test_the_budgets_area_is_folded_into_the_workspaces`,
  `test_the_go_menu_palette_and_breadcrumbs_name_each_budget` and
  `test_the_budgets_commands_are_off_with_no_scenario_open`. The
  propellant test is replaced by
  `test_each_budget_page_follows_its_areas_spacecraft`. The power page
  tests use `power_workspace.budget_page`; the problem test waits for
  the page to fill; `Ctrl+5` goes to the model area; the window fit test
  is renamed `test_the_window_fits_1280_by_720_with_the_equipment_list`.
- `test_breakout.py`: the views are the 3D View and Thermal; the
  geometry and button tests use Thermal (a larger rectangle, over its
  least size). `test_budgets_in_its_own_window_counts_as_shown` and
  `test_the_budgets_area_shows_in_place_in_under_50_ms` are removed with
  the area; `test_showing_an_area_asks_no_hidden_area_its_height` keeps
  the K-40 check.
- `test_home_palette_run.py::test_the_power_items_fit_beside_the_inspector`
  runs with and without the Inspector; with it, the table of the items
  may scroll sideways (decision X1-6).
- `test_power_workspace.py`: the share test is replaced by
  `test_power_budget_is_the_areas_own_page_with_the_windows_copy`.
- `test_trace_affordance.py::test_the_budget_pages_send_their_explanations`
  and `test_analysis_traces.py` use the Power area and the subject
  areas' model analyses views.
- `test_workspace_kit.py`, `test_attitude_workspace.py`,
  `test_model_workspace.py`, `test_comms_workspace.py`,
  `test_orbit_workspace.py`, `test_model_workspace_overview.py`,
  `test_settings_page.py`, `test_keyboard_walk.py`, `test_start_up.py`,
  `test_primary_action.py`, `test_feature_access_gui.py`,
  `test_workspace.py::test_the_areas_and_what_they_hold`,
  `test_shell.py::test_the_rail_follows_the_area_shown_and_keys_switch_areas`: the rail
  without Budgets, `Ctrl+5` to the model area, `go.model` for
  `go.budgets`.
