## The Model area in the lists of every area (MWS-7, 2026-12-19)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_workspace.py::test_the_areas_and_what_they_hold` | the rail's areas without Model | Model is between Budgets and Thermal, its place in the workspace kit's rail table | slice M-2 adds the Model area (decision MWS-7); every area is still checked |
| `gui/test_primary_action.py::test_every_area_shows_its_title_in_a_header_of_one_height` | the areas seen are the ten of before, and each header says the area's rail label | `model` is in the set, and each header says the area's name (`Area.name`: its title when it has one, else its label) | the new area has its header of the same height, as the test asks of every area; its header says "Spacecraft model" and its rail button "Model" (slice W0-2's `title`), so the test reaches the header text through the name |
| `gui/test_budgets_area.py::test_the_budgets_area_follows_results_with_its_four_pages` | the areas in rail order without Model | Model between Budgets and Thermal | the new area in its rail place; Budgets is still checked after Results with Ctrl+5 |
| `gui/test_workspace_kit.py::test_the_window_shows_the_rail_in_the_table_order_without_the_workspaces_to_come` | no workspace of RAIL_AREAS on the rail; `go.model` not registered | Model on the rail and in the Go menu in its table place; the four still to come (Orbit, Attitude, Power, Comms) not registered | the window adds the Model area itself now; the rule the test checks (table order, later slots absent until added) is the same |
| `gui/test_workspace_kit.py::test_a_workspace_added_later_takes_its_place_on_the_rail_the_go_menu_and_the_palette` | the test added Power and Model with `add_workspace_area` | it adds Power, and reaches Model's page (added by the window) through `shell.page("model")`; every assertion on order, label, tooltip, Go command, palette and keys is kept | `add_workspace_area("model", ...)` a second time would register the area twice |

New: `tests/gui/test_model_workspace.py`.
