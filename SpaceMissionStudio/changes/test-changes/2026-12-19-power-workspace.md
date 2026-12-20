## Power workspace (workspaces review P-1, 2026-12-19)

The Power area joins the rail between Budgets and Thermal (decision
WSK-3). These tests list the rail's areas and now expect Power among
them; none checks less than before.

- `test_budgets_area.py::test_the_budgets_area_follows_results_with_its_four_pages`:
  the rail's areas with Power after Budgets.
- `test_workspace.py::test_the_areas_and_what_they_hold`: the area labels
  with Power, and the Power area holds `window.power_workspace`.
- `test_workspace_kit.py::test_the_window_shows_the_rail_in_the_table_order_without_the_workspaces_to_come`:
  Power is on the rail and in the Go menu; the Go menu check reads the
  workspaces now on the rail.
- `test_workspace_kit.py::test_a_workspace_added_later_takes_its_place_on_the_rail_the_go_menu_and_the_palette`:
  adds only the Spacecraft model area (Power is on the rail already);
  every check of the places, keys, palette and empty state stays.
- `test_primary_action.py::test_every_area_shows_its_title_in_a_header_of_one_height`:
  the areas seen include Power.
