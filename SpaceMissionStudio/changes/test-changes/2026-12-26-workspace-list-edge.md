## Workspace lists are measured from the area's edge (STUDY-2, 2026-12-26)

- `test_orbit_workspace.py::test_the_orbit_list_has_the_scenario_trees_rows_and_edge`
  and `test_workspace_kit.py::test_every_workspace_list_has_the_scenario_trees_rows_and_edge`
  measure each list's left edge from the area's edge, not the window's.
  Both take `app_look` again, and the scan lists them no more.
- For about 100 ms after a scenario opens, the rail shows a scroll bar
  and is 39 px wider. The Scenario tree was measured in that moment:
  85 px from the window's edge against 46 px for the other lists. Once
  the rail settles, every list is flush with the area's edge.
