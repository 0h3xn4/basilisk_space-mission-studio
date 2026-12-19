## The pointing budget in the Attitude area (AW-1, 2026-12-19)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_budgets_pointing.py` | reaches the page as `window.budgets_views.pointing_page`; checks the tab names and the breadcrumb "Budgets › Pointing" | reaches it as `window.attitude_workspace.pointing_page`; the breadcrumb is "Attitude and pointing › Pointing budget" | the page moved (AW-1); every check on the page is as before |
| `gui/test_feature_access_gui.py::test_the_pointing_commands_show_the_page_and_act` | `window.current_view() is page` | `window.current_view() is window.attitude_workspace.pointing_budget_page` | the area's page is the pointing page with its spacecraft picker |
| `gui/test_field_editability.py` (`BudgetsPage`, "where" 3) | the Budgets area's tab 3 | `attitude_workspace.PointingBudgetPage`, wired to the editor the same way | the same page and fields, reached in their new place |
| `gui/test_budgets_area.py`, `gui/test_workspace.py`, `gui/test_workspace_kit.py` | the rail and the Budgets tabs without Attitude, with Pointing | Attitude after Budgets; Budgets without Pointing; the Go menu check takes the workspaces already on the rail | the new area (A-1); the WK-14 row check covers the Attitude list too |

| `gui/test_workspaces.py::test_software_holds_the_projects_and_exports_no_longer_does` | the Software area's pages are Projects, SIL runs, Control margins | Projects, SIL runs | Control margins moved to Attitude (AW-6) |

New: `tests/gui/test_attitude_workspace.py`.
