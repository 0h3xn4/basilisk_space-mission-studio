## Orbit workspace (workspaces review O-1, 2026-12-19)

The Orbit area is on the rail from the start now (decision ORB-5). The
tests that list the rail's areas expect it between Spacecraft model and
Attitude;
none checks less than before.

- `test_workspace_kit.py::test_the_window_shows_the_rail_in_the_table_order_without_the_workspaces_to_come`:
  Orbit among the workspaces already built.
- `test_workspace_kit.py::test_a_workspace_added_later_takes_its_place_on_the_rail_the_go_menu_and_the_palette`:
  Orbit between Spacecraft model and Attitude, so Power is three places
  after Spacecraft model.
- `test_budgets_area.py::test_the_budgets_area_follows_results_with_its_four_pages`
  and `test_workspace.py::test_the_areas_and_what_they_hold`: Orbit in
  the area list; the latter also checks the area holds the workspace.
- `test_primary_action.py::test_every_area_shows_its_title_in_a_header_of_one_height`:
  the header shows the area's full name (`Area.name`, "Orbit and
  lifetime"; the label otherwise), and Orbit is among the areas.
- `test_attitude_workspace.py::test_the_attitude_area_is_on_the_rail_with_its_pages_and_budgets_has_no_pointing_tab`:
  Spacecraft model, Orbit, then Attitude after Budgets.
