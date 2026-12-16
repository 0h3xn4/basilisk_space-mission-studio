## Visual comfort and layout (audit 2026-12 VC-01 to VC-14, 2026-12-15)

Burki approved VC-06 (an error being typed shows at the field only; the Problems panel no longer opens by itself), VC-07 (a Dim theme) and VC-09 (brighter dark plot colours) on 2026-12-15. VC-10 changed the light status colours, the light link colour and the disabled text share (DECISIONS VC-4 to VC-7). These tests check the same thing as before; only what they expect follows the approved change.

| Test | Before | After |
|---|---|---|
| `gui/test_panels.py::test_an_edit_that_makes_the_scenario_invalid_opens_the_problems_panel` | renamed `..._leaves_the_problems_panel_closed`; expected the panel to open | expects the panel to stay closed while the status bar count shows the error (rule G8 changed, VC-06) |
| `gui/test_theme.py::test_both_themes_have_the_same_tokens_and_the_selected_tint` | `SELECTED_SHARE == {"light": 0.10, "dark": 0.16}` | the same plus `"dim": 0.16` (VC-07) |
| `gui/test_settings_page.py::test_the_theme_is_a_segmented_control` | segments System, Light, Dark (three checked states) | System, Light, Dark, Dim (four checked states, VC-07) |
| `gui/test_dark_theme.py::test_item_colours_follow_a_theme_change` | light `status.critical.text` `#DA2331` | `#D9053F` (VC-10) |
| `gui/test_home_palette_run.py::test_the_budgets_grids_fit_their_width` | the four Equipment grids visible at once | the list, then each lower grid on its tab (VC-13); the same checks on each |
| `gui/test_thermal_page_audit.py::test_the_sweep_table_fits_the_page_at_1280` (and its app-look variant) | with the Inspector open, the sweep table never scrolls sideways | with the Inspector open it may scroll inside itself (by 2 px in the app's look), the page never does; headings and values stay whole. Before VC-01 a hidden Timeline page's minimum squeezed the Inspector to 161 px, which made the room |
| `gui/test_panels.py::test_the_status_bar_job_does_not_widen_the_window` | the run phase at most 400 px wide | at most 480 px: a mission-sequence step such as "Step 1 of 5: Propagate until smallsat-1's next pass over berlin-gs starts" (431 px) was cut while the status bar had room (VC-12). The window still does not widen; that check is unchanged |
| `gui/test_event_timeline_widget.py::test_a_filter_shown_on_the_hidden_timeline_page_lays_the_window_out_at_once` | the filter shown on the hidden Timeline page widened the area stack at once, and the window then narrowed the Inspector | renamed `..._leaves_the_inspector_its_width`: a page's content scrolls inside it since VC-01, so its least width is at most `PAGE_SCROLL_MIN`; the test checks that the area stack stays laid out, is no wider than before and the Inspector keeps its width |
| `gui/test_workspace.py::test_the_view_analyses_and_tools_commands` | the View commands end with Theme: System, Light, Dark | the same plus Theme: Dim (VC-07) |
| `gui/test_help.py::test_the_reading_column_is_centred_and_never_wider_than_its_measure` | a 1600 px manual window on the 800 px offscreen screen | the same window on a stand-in 1920 x 1080 screen: a dialog now stays within the screen (VC-02), so the window shrank when the theme's dialog filter was active (test order) |

`tests/gui/conftest.py` gains the autouse fixture `_system_animations_on`: Reduce motion now follows the system's animation setting while unset (VC-14), and a CI runner may have animations off, which would turn toast fades off in tests that expect them. No test's assertions change.
