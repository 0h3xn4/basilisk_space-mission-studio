## Tests that reach the moved Equipment, Mass and Design Checks pages (MDL-1 to MDL-6, 2026-12-19)

Slice M-1 moves Budgets › Equipment and Budgets › Mass to the Spacecraft
model area (Equipment list, Mass budget) and Run › Design Checks to
Spacecraft model › Design checks; the area opens at its new Overview.
Every behaviour the tests check is kept; they reach the pages where they
are now.

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_model_workspace.py` (helper `_open_area`, `test_an_editor_moves_between_its_window_and_the_pages_with_its_edits`) | the rail button showed Parts, the area's first page | the rail button, then `show_parts()` | the area opens at Overview now (MDL-4); the editor is still made when Parts shows |
| `gui/test_model_workspace.py::test_the_area_lists_parts_and_each_tab_of_the_editor` | the list is Parts and the editor's tabs | Overview, Parts, the editor's tabs, Equipment list, Mass budget, Design checks | the pages slice M-1 adds; the editor's pages are still checked one by one |
| `gui/test_budgets_area.py` (Equipment and Mass tests, fixture `toasts`) | `window.budgets_views.equipment_page` / `.mass_page`; the toasts of `budgets_area` | `window.model_workspace.equipment_page` / `.mass_page`; the toasts of `budgets_area` and `model_workspace` | the same page objects, in the Spacecraft model area (MDL-1) |
| `gui/test_budgets_area.py::test_the_budgets_area_follows_results_with_its_four_pages` | tabs Equipment, Power, Mass, Pointing, Propellant | tabs Power, Pointing, Propellant | Equipment and Mass moved (MDL-1); Budgets is still checked after Results with Ctrl+5 |
| `gui/test_budgets_area.py::test_the_go_menu_palette_and_breadcrumbs_name_each_page` | "Go to > Budgets > Equipment" and "> Mass" | "Go to > Spacecraft model > Equipment list" and "> Mass budget" | the palette names the pages where they are |
| `gui/test_budgets_area.py::test_a_problem_shows_in_the_problems_panel_not_a_dialog`, `test_a_budget_finding_opens_the_budgets_area_of_its_spacecraft`, `test_remove_from_another_area_only_shows_the_page` | the view shown is Budgets › Equipment | the view shown is Spacecraft model › Equipment list (`equipment_list_page`, the workspace's page) | a budgets problem and Remove equipment item lead to the moved page (MDL-3) |
| `gui/test_budgets_area.py::test_copy_as_csv_on_each_page_has_the_provenance` | the three pages of `budgets_views` | Equipment and Mass from `model_workspace`, Power from `budgets_views` | Copy as CSV (`Ctrl+Shift+C`) copies the page shown in either area (MDL-3) |
| `gui/test_budgets_area.py::test_the_propellant_page_is_the_budget_widget_and_follows_the_spacecraft` | the header's picker picks the Equipment page's spacecraft | it picks the Power page's; `show_budgets(name)` picks Spacecraft model › Equipment list's | the equipment list has a picker of its own (MDL-1); the header's picker still picks Propellant's |
| `gui/test_budgets_pointing.py` (2 tests) | tabs Equipment, Power, Mass, Pointing; `budgets_views.equipment_page` | tabs Power, Pointing; `model_workspace.equipment_page` | Pointing is still after the power budget; the equipment list moved |
| `gui/test_breakout.py::test_budgets_in_its_own_window_counts_as_shown` | the detached area's Equipment page and Remove equipment item | the detached area's Power page, computed while the main window shows Scenario, and Copy as CSV acting on it | the Equipment page is no longer in the Budgets area; the rule (a detached area is shown, its commands act there) is the same |
| `gui/test_breakout.py::test_showing_an_area_asks_no_hidden_area_its_height` | the Budgets area's Equipment page (a word-wrapped note) | the Spacecraft model area's Equipment list (the same note) | the page with the note moved; K-40 is checked the same way |
| `gui/test_home_palette_run.py::test_the_budgets_grids_fit_their_width` | `views.setCurrentWidget(equipment_page)`, then `setCurrentWidget(power_page)` | `show_view` of each, as they are in two areas | the same grids are checked at the same size |
| `gui/test_field_editability.py` (`BudgetsPage`, 4 pages, the power margin test) | tabs 0 (Equipment) and 3 (Pointing) of a `BudgetsViews` | `EquipmentListPage` ("equipment") and, after the Attitude area's slice A-1, `PointingBudgetPage` ("pointing") | every field claim is still proved through its widget |
| `gui/test_primary_action.py::test_the_top_bar_run_is_the_one_accent_and_page_buttons_are_secondary` | `budgets_views.equipment_page`'s empty-state buttons | `model_workspace.equipment_page`'s | the same buttons, moved |
| `gui/test_trace_affordance.py::test_the_budgets_area_sends_its_pages_explanations` | the Budgets area passes the Mass page's explanation on | the Budgets area passes the Power page's; the Spacecraft model area passes the Mass page's | each area still sends its pages' explanations to the Trace panel |
| `gui/test_workspace.py::test_the_areas_and_what_they_hold` | Run's tabs with Design Checks | Run's tabs without it; the Spacecraft model area's Design checks page holds the widget | Design Checks moved (MDL-2) |
| `gui/test_attitude_workspace.py::test_a_pointing_budget_field_leads_to_attitude_and_other_budgets_fields_to_budgets` | another budgets field opens `budgets_views.equipment_page` | it opens `model_workspace.equipment_list_page` | the same field leads to the equipment list, which moved |
| `gui/test_attitude_workspace.py::test_the_attitude_area_is_on_the_rail_with_its_pages_and_budgets_has_no_pointing_tab` | Budgets tabs Equipment, Power, Mass, Propellant | Power, Propellant | Equipment and Mass moved (MDL-2); no Pointing tab is still checked |
| `gui/test_attitude_workspace.py::test_the_attitude_area_is_on_the_rail_with_its_pages_and_budgets_has_no_pointing_tab` (activation) | `activateWindow()`, then wait 5 s for `isActiveWindow` (timed out on Windows CI after 40 tests in the worker) | `QApplication.setActiveWindow(window)`, as `test_keyboard_cursor.py` does | the same key presses reach the same shortcuts; only how the window becomes Qt's active window changed |
| `gui/test_budgets_area.py` (the tabs test) | tabs Equipment, Power, Mass, Propellant (Pointing gone after A-1) | tabs Power, Propellant | Equipment and Mass moved (MDL-2) |

New: `tests/gui/test_model_workspace_overview.py`.
