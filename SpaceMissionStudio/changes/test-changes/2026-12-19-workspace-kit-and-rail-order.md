## Workspace kit and rail order (workspaces review W0-2, 2026-12-19)

The owner's choice D-2 puts Thermal and Software before Timeline and
Exports, and the rail's areas now come from `gui.shell.RAIL_AREAS`
instead of `MainWindow._AREAS` (decisions WSK-1 to WSK-3). These tests
read the new table and expect the new order; none checks less than
before.

- `test_budgets_area.py::test_the_budgets_area_follows_results_with_its_four_pages`:
  the rail's areas from `shell.page_areas()`, in the new order.
- `test_workspaces.py::test_the_rail_has_thermal_and_software_before_timeline_and_exports`
  (was `..._after_exports`): Thermal and Software come before Timeline
  and Exports; their shortcuts are checked as before.
- `test_shell.py::test_the_rail_follows_the_area_shown_and_keys_switch_areas`:
  each area's shortcut and tooltip from its `RAIL_AREAS` entry, and the
  top areas still use exactly Ctrl+1 to Ctrl+9.
- `test_panels.py` (the keyboard test): presses each area's Ctrl+digit
  from `RAIL_AREAS`.
- `test_menu_bar.py::test_every_command_is_in_exactly_one_menu`: the Go
  commands of the workspaces still to come are placed in `MENUS` before
  they are registered; every registered command is still placed once.
