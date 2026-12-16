## Thermal and Software areas (decisions WS-1 to WS-7, 2026-12-15)

Burki chose the Software area (FSW review SW-10) on the review's card.
It moves the flight software out of Exports, so tests that named
Exports › Flight Software now name the new place. No assertion was
removed or weakened.

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/gui/test_workspace.py::test_the_areas_and_what_they_hold` | areas end "Exports", "Settings"; Exports tabs "All exports", "Flight Software" | areas end "Exports", "Thermal", "Software", "Settings"; Exports tab "All exports"; the two new areas' contents checked | WS-2, WS-5 |
| `tests/gui/test_shell_reachability.py` rows "Tools › Flight Software" and "Scenario › Analyses › Flight Software" | the page shown in area `reports` | in area `software` | WS-5 |
| `tests/gui/test_reports_and_settings.py::test_a_row_opens_the_view_that_makes_it` | the SIL report row opens the Flight Software page; it is Exports' current tab | it opens Software › SIL runs; the Flight Software page is Software's current page | WS-5 |
| `tests/gui/test_run_page.py::test_a_refused_sil_run_shows_its_reason_on_the_flight_software_page` | the view shown at the end is the Flight Software page | it is Software › SIL runs (the reason is checked on the same comparison panel as before) | WS-5 |
| `tests/gui/test_budgets_area.py::test_the_budgets_area_follows_results_with_its_four_pages` | the rail's area ids end at "reports" | they end "reports", "thermal", "software" (Budgets still fifth, Ctrl+5) | WS-2 |
| `tests/gui/test_primary_action.py::test_every_area_shows_its_title_in_a_header_of_one_height` | eight areas | ten areas (Thermal, Software) | WS-2 |
| `tests/gui/test_primary_action.py::test_the_breadcrumb_names_the_page_in_every_area` | "Exports › Flight Software" | "Software › Projects" | WS-5 |
| `tests/gui/test_field_editability.py` (`fsw_exports` reason text) | "Exports › Flight Software › Export..." | "Software › Projects › Export..." | text of a reason, no assertion |

Added: `tests/gui/test_workspaces.py` (8 tests; all fail before the
change). `docs/DESIGN.md`'s shortcut table has Ctrl+8 and Ctrl+9, which
`tests/gui/test_design_rules.py` checks against the registry.
