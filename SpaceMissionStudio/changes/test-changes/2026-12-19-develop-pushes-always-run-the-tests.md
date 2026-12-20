## Workspace key tests set Qt's active window (2026-12-19)

Windows CI on PR 529 failed twice in a row with "waitUntil timed out" at
`qtbot.waitUntil(window.isActiveWindow)` in the attitude test below.
`activateWindow` is only a request to the window system, and another
test worker's window can refuse it on Windows. The Power test had the
same failure and fix (3e1d2e6). These tests now set Qt's own active
window with `QApplication.setActiveWindow` and assert it, as
`test_keyboard_cursor.py`, `test_model_workspace.py` and
`test_power_workspace.py` do. The shortcut map checks that window, so
the key press checks the same thing. No check is removed.

- `test_attitude_workspace.py::test_the_attitude_area_is_on_the_rail_with_its_pages_and_budgets_has_no_pointing_tab`
- `test_workspace_kit.py::test_a_workspace_added_later_takes_its_place_on_the_rail_the_go_menu_and_the_palette`
- `test_orbit_workspace.py::test_the_orbit_area_sits_after_budgets_with_ctrl_shift_2_and_its_two_pages`
