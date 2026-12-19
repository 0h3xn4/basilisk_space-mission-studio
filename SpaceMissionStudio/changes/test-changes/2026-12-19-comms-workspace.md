## Comms workspace (workspaces review C-1, 2026-12-19)

The Comms area joins the rail between Budgets and Thermal (decision
WSK-3), and its header shows its full name, "Communications" (WSK-4).
These tests expect it; none checks less than before.

- `test_workspace_kit.py::test_the_window_shows_the_rail_in_the_table_order_without_the_workspaces_to_come`:
  the rail, the Go menu and the areas are the `RAIL_AREAS` entries that
  are not `later`, plus the workspaces built so far (`built`: Comms).
- `test_workspace_kit.py::test_a_workspace_added_later_takes_its_place_on_the_rail_the_go_menu_and_the_palette`:
  Spacecraft model and Power still take their places after Budgets;
  the test reads their order among the areas instead of a fixed slice,
  because Comms is on the rail already.
- `test_budgets_area.py::test_the_budgets_area_follows_results_with_its_four_pages`:
  the rail's areas include Comms.
- `test_primary_action.py::test_every_area_shows_its_title_in_a_header_of_one_height`:
  the header shows the area's full name (`Area.name`), which is its
  label for every area but Comms; Comms is in the set of areas.
