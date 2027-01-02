# Test changes during the UI overhaul

The user approved (plan §9, Q1): GUI tests may change how they reach a
widget but keep every behavioural assertion; the Carbon tests are replaced
by token, contrast and font tests; non-GUI and output tests stay
unchanged. Every change to an existing test is listed here, per milestone.

## M1 Foundation

No test outside `tests/gui/` changed. No golden or output file changed.

### Replaced: the Carbon tests

| File | Before (Carbon) | Now | Assertions kept |
|---|---|---|---|
| `tests/gui/test_theme.py` | Carbon g10 hex values, the four IBM Plex `.woff` files at 10.5 pt, the hand-drawn SVG glyphs' colours | The token table against the brief (with each adjustment recorded in `docs/DECISIONS.md`), the same token names in both themes, Inter and JetBrains Mono registered from the package and Inter 13 px as the application font, no Plex or Carbon left, tabular figures, every Lucide icon present with its licence, icons following the theme, the palette and sheet set by `apply_theme`, every file the sheet references present, no Qt style sheet warning on the main window and a scenario in both themes, the Plotly template from the tokens, the categorical palette distinct and readable, `set_role` restyling a shown widget | Applying sets the palette and a sheet; Mid is readable text (the user-reported regression); applying twice is harmless; every referenced asset exists; every toolbar action has an icon; the bundled font loads and is the application font; plots and the event timeline share the series colours |
| `tests/gui/test_dark_theme.py` | 34 Carbon pairs at 4.5:1, 3:1 or 1.5:1; glyph recolouring; no light-only colour in any widget's own sheet; View > Theme "applies at the next start" | 77 token pairs per theme at WCAG 2.2 AA (`tokens.CONTRAST_PAIRS`), the contrast formula, the role palette's keys and in-place selection, the setting and System, a live switch that restyles the open main window (one sheet, no per-widget sheets, canvas, badge and plot pages in the dark tokens), View > Theme applying at once, item colours following a switch | Both themes have the same keys; every pair the app draws is readable; selecting fills the one dict; the setting is kept and System follows the platform; a dark window holds no light-only colour; badges and plot pages take the dark tokens |

**One behaviour changed on purpose:** `test_view_theme_remembers_the_choice_for_the_next_start`
asserted the message "It applies when SpaceMissionStudio next starts."
The brief requires the theme to switch live, so the test
(`test_view_theme_applies_the_choice_at_once`) now asserts that the theme
is applied at once and that the message says it is shown now.

### Changed: how a test reaches the widget

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/gui/test_design_rules.py::test_the_token_table_matches_the_theme` | Read `LIGHT`/`DARK` role keys and DESIGN.md's Carbon table | Reads every token of `theme.tokens` and DESIGN.md's token table | The table lists tokens now; still "the document's table equals the code's" |
| `tests/gui/test_design_rules.py::test_no_hard_coded_colour_outside_the_theme` | Colours in strings outside `theme.py` (top-level modules only) | `test_no_hard_coded_style_outside_the_theme`: colours, CSS sizes, weights and font families in strings, Qt colour names, and font-size, font-family and style-sheet calls in code, in every module under `gui/` outside `gui/theme/` | The brief's "no hex colour, font family or pixel size outside the theme package"; stricter than before |
| `tests/gui/test_feedback.py::test_toast_kind_selects_a_different_color` | Compared two toasts' own style sheets | Compares their `tone` property (the application sheet styles `QLabel[role="toast"][tone=...]`) | No widget has a sheet of its own any more |
| `tests/gui/test_load_scenario_widget.py::test_the_selected_templates_title_stays_readable` | The title's own sheet ended in `font-weight: 600;` | Applies the theme, then checks the title's `role` is `strong` and its font is semibold; the 4.5:1 contrast check is unchanged | Same reason |
| `tests/gui/test_template_wizard.py::test_wizard_fits_without_sideways_scrolling_with_large_fonts` | Scaled the application font's point size by 1.5 | Scales its pixel size when the font is set in pixels (the theme's 13 px), its point size otherwise | Qt reports -1 for the point size of a pixel-sized font, so the old scaling set no larger font at all |

### Wording only

- `tests/gui/test_roe_formation_editor.py`, `tests/gui/test_stale_results_and_window_size.py`:
  docstrings name the bundled font instead of IBM Plex.

### Added

- `tests/gui/conftest.py`: the `restored_theme` fixture (restores the
  application's font, palette, sheet and the light tokens after a test
  that applies a theme).

## Between M1 and M2 (release 1.1.1)

### Changed: test isolation only

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/test_autosave.py` (autouse fixture `_isolated_recovery_file`) | Pointed the recovery file at the test's `tmp_path` | Also stops the autosave timer of every main window still open in the process, before pointing the file there | pytest-qt processes Qt events after each test's set-up, so the overdue 30 s tick of a window an earlier GUI test left open wrote its scenario into this test's recovery file (`test_read_with_no_recovery_file_returns_none` failed on Windows CI, PR #89). Reproduced with a window holding template 22, as in the CI failure; no assertion changed |

## Between M1 and M2: macOS removed (2026-10-21)

### Changed: a removed feature (the user's decision, `docs/DECISIONS.md`)

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/gui/test_vizard_launcher.py::test_launch_resolves_macos_app_bundle_to_its_inner_binary` and `::test_launch_raises_a_clear_error_for_an_empty_macos_bundle` | A `.app` bundle was started through its `Contents/MacOS` binary; an empty one was refused | `test_launch_treats_an_app_bundle_path_like_any_other` and `test_launch_no_longer_inspects_an_empty_app_bundle`: either path is started as given, even with the platform reported as macOS | macOS support was removed, and with it the bundle handling: each test now checks the new behaviour for the same input |
| `tests/gui/test_vizard_launcher.py::test_download_url_for_platform_covers_all_three` | Checked the macOS, Windows and Linux downloads | `test_download_url_for_platform_covers_windows_and_linux`: Windows and Linux, and that no download is for macOS | The macOS download was removed |
| `tests/gui/test_vizard_launcher.py::test_launch_starts_the_given_executable_directly_on_non_macos` | Its name | `test_launch_starts_the_given_executable_directly_on_linux`; the body is unchanged | Name only |

### Added: a mission from scratch (2026-10-21)

- `tests/gui/test_mission_guide.py`: the Templates page's Start from
  scratch, the Orbit-only blank scenario, the guide's states, buttons and
  folding, and the Spacecraft page's empty state. No existing test
  changed.

## M2a Shell

No test outside `tests/gui/` changed. No golden or output file changed.
The menu bar, the two toolbars and the main tabs are gone; each test below
reaches the same behaviour through the action registry, the navigation
rail's areas, the top bar or the Settings area.

### Changed: how a test reaches the widget

| Test | Before | Now | Assertions kept |
|---|---|---|---|
| `test_main_window.py::test_toolbar_actions_are_all_visible` | Each command on one of the two toolbars, its button visible | Save, Run and the run mode visible in the top bar; Run, Cancel, Live plot, the Vizard commands and Check Reference Data visible in the Run area's header; New and Open as Home's own buttons; the run modes in the mode buttons' menu | Every former toolbar command is a visible button; the modes, Monte Carlo among them, are beside Run |
| `test_workspace.py::test_the_main_tabs_and_what_they_hold` | `test_the_areas_and_what_they_hold`: five main tab names, the tree with Templates and Analyses, Results' three tabs | The rail's areas; Home holds the Templates page; the tree without Templates and Analyses; Run holds End of Life, Budget and Log; Results also Compare; Timeline and Reports | Each screen is where the shell puts it; the tree's own nodes, per spacecraft and station; the side panel; a template opens the editor |
| `test_workspace.py::test_show_view_selects_every_level` | `main_tabs.currentWidget()` | `shell.current_area()` | `show_view()` reaches a page in a scroll area, a Results view and a side panel page |
| `test_workspace.py::test_the_view_analyses_and_tools_menus` | `test_the_view_analyses_and_tools_commands`: the View menu's texts; triggered menu entries | The View category's commands (plus Navigation: Icons Only and the three themes, which were a submenu); the same commands triggered from the registry | Budget, Flight Software and Reference Data open their pages; Problems opens its panel page |
| `test_workspace.py::test_the_3d_model_entry_is_on_the_main_toolbar` | `test_the_3d_model_entry_is_in_the_scenario_header`: after Live plot on the toolbar, and in the Tools menu | A visible button in the Scenario area's header, and a Tools command | The model editor's entry is visible outside the spacecraft editor |
| `test_command_palette.py::test_the_main_window_lists_its_menus_and_tabs_on_ctrl_k` | `test_the_main_window_lists_its_commands_and_areas_on_ctrl_k`: "Go to tab > Events" | "Go to > Timeline", found by typing "events" | Ctrl+K; "Run > Run" listed; the palette not listing itself; going there shows the events; templates listed |
| `test_scenario_tree.py::test_the_palette_goes_to_every_node` | "Go to tab > Scenario > ..." and "Analyses > Budget" in the tree | "Go to > Scenario > Spacecraft > my-sat" and "Go to > Run > Budget" | Every node, and the analyses, are palette entries |
| `test_tree_sections.py::test_the_palette_goes_to_a_tab` | `main_tabs.currentWidget() is editor` | The Scenario area is shown and the current view is the editor | The entry opens the spacecraft's Budget (AD10) tab |
| `test_mission_guide.py::test_the_guide_buttons_open_the_analyses_and_the_templates` | The tree's End of Life and Templates nodes | The current view is End of Life (Run) and Templates (Home) | Analyses and Worked examples open those pages |
| `test_keyboard_cursor.py::test_the_cursor_commands_are_in_the_view_menu_and_the_shortcut_list` | `test_the_cursor_commands_are_in_the_registry_and_the_shortcut_list`: View > Time Cursor's submenu; the shortcuts dialog | The Time Cursor category; Settings > Keyboard's table | Eight moves with their keys; Next Event Alt+PgDown and Clear Time Cursor Alt+Backspace listed |
| `test_help.py::test_help_menu_offers_the_manual_on_f1_and_the_shortcuts` | `test_help_offers_the_manual_on_f1_and_the_shortcuts`: the shortcuts dialog built from the menus | Settings > Keyboard's table; also checks the rail's Help button is the manual command | F1 opens the manual; Ctrl+R and F1 are listed |
| `test_design_rules.py::test_the_shortcut_table_matches_the_menus` | `test_the_shortcut_table_matches_the_registry`: every menu command with a shortcut | Every registry command with a shortcut ("Category > Command") | DESIGN.md's table equals the code's, standard keys per platform |
| `test_theme.py::test_every_toolbar_action_has_an_icon` | `test_every_command_button_has_an_icon`: every toolbar action | Every command button of the top bar and the area headers, the run-mode drop-downs aside (it passed vacuously once the toolbars were gone) | Every command button has an icon |
| `test_theme.py::test_the_style_sheet_parses_without_qt_warnings` | Walked the main tabs | Walks the rail's areas | No style sheet warning on every screen in both themes |
| `test_input_borders.py` (`_check`) | Walked every tab widget | For the main window, also walks the rail's areas, then the tab widgets of the area shown (the main tabs were one of them) | Every input of the main window, and of every dialog, has a visible border |

### Removed with the code it tested

- `gui.help_dialog.ShortcutsDialog` and `shortcut_rows`: the shortcut list
  is Settings > Keyboard, generated from the registry; the two tests that
  built the dialog now read that table (rows above).

### Added

- `tests/gui/test_shell.py`: the registry (tooltips, ids and areas, a
  view's own actions, the shortcut list's order, its window freed by
  reference count), the rail (a later area
  slotting into its place, the rail following the area shown, Ctrl+1 to
  Ctrl+6, collapsing), Home at start and the Scenario area after opening a
  template, the breadcrumbs, the save button, the top bar's commands and
  search, a long name eliding instead of widening the window, and the
  Settings area.
- `tests/gui/test_shell_reachability.py`: every row of the plan's §5.2,
  read from the plan, reachable in the shell (74 rows), and no menu bar,
  no toolbar, every command on the window.
- `tests/gui/test_command_palette.py::test_keywords_find_an_entry_by_another_name`.

## M2b Panels

No test outside `tests/gui/` changed. No golden or output file changed.
Problems moved from a list in the side panel to a table at the bottom.
Inspector and Explain are two docks instead of two tabs. The run progress
and the run chip moved from the top bar into the status bar. Each test
below reaches the same behaviour there.

### Changed: how a test reaches the widget

| Test | Before | Now | Assertions kept |
|---|---|---|---|
| `test_field_errors.py::_activate_error` (4 tests use it) | `problems.list.itemActivated.emit(problems.list.item(row))` | `problems.table.activated.emit(problems.index_of(row))` | The error's row opens its field |
| `test_field_errors.py::test_an_invalid_epoch_is_marked_at_its_field` | `problems_widget.list.item(0).text()` | `problems_widget.row_text(0)` ("Error: " and the message, as the list item read) | The first row is the epoch's error |
| `test_json_view.py::test_problems_open_the_json_page`, `test_mission_sequence_list.py::test_problems_open_the_step` | `problems.list.itemActivated.emit(problems.list.item(row))` | `problems.table.activated.emit(problems.index_of(row))` | The row opens the JSON page; the step |
| `test_workspace.py::test_problems_list_the_validation_error_and_warnings` | The side tab's text; `list.count()`, `list.item(0).text()`, `list.itemActivated` | The dock's title; `proxy.rowCount()`, `row_text(0)`, `table.activated` | "Problems (n)"; one row per problem, the error first; it opens the editor |
| `test_workspace.py::test_a_stale_model_problem_opens_the_model_editor` | `list.item(row).toolTip()`, `list.itemActivated` | `index_of(row).data(ToolTipRole)`, `table.activated` | The tooltip text; the row opens the model editor |
| `test_workspace.py::test_show_view_selects_every_level` | Problems is the side tab shown and the side dock is visible | The Problems dock is visible | `show_view` reaches a panel |
| `test_workspace.py::test_the_areas_and_what_they_hold` | The side tabs start with Inspector; the side dock holds Explain | The Inspector dock holds the inspector; the Explain dock holds Explain | Where each panel is |
| `test_workspace.py::test_the_layout_is_kept_and_reset` | After Reset Layout, Explain is the side tab shown | After Reset Layout, the Explain dock is visible | A hidden panel stays hidden in the next window; Reset Layout brings it back |
| `test_workspace.py::test_the_view_analyses_and_tools_commands` | The View commands start with "Side Panel"; View > Problems makes Problems the side tab | No "Side Panel" (the Inspector toggle replaces it, its keyword "side panel" finds it); the Problems dock is hidden, then View > Problems shows it | Every other View, Analyses and Tools command, in the same order, does what it did |
| `test_main_window.py::test_explain_tab_exists_and_shows_the_default_scenario_on_startup`, `test_explain_tab_title_counts_pre_run_warnings` | The side tab's index and text | The Explain dock's widget and title | "Explain", then "Explain (1 to check)" |
| `test_main_window.py::test_save_with_invalid_scenario_shows_error_and_does_not_write`, `test_run_with_invalid_scenario_shows_error_without_starting_worker`, `test_run_messages.py::test_an_invalid_scenario_opens_problems_at_the_field` | Problems is the side tab shown | The Problems dock is visible. It is shown in a new window, so `test_panels.py::test_a_refused_run_opens_a_hidden_problems_panel` checks that a hidden one opens | The problem is reported once and Problems opens |
| `test_run_messages.py::test_a_finished_run_says_its_name_length_and_events`, `test_a_failed_run_opens_the_log_at_its_errors`; `test_app_shell.py::test_the_chip_follows_a_finished_run`, `test_the_chip_shows_a_live_run_percentage`, `test_the_chip_shows_failed_and_cancelled_runs` | `window.top_bar.chip` | `window.run_chip` (in the status bar) | Every state and text of the chip |
| `test_shell_reachability.py`: the rows "View › Side Panel, Inspector, Explain, Problems", "Title bar (…, run state chip)", "Run progress strip", "Side **Problems**", and `_side` | The commands; the chip in the top bar; the strip above the areas; the side tab shown | The Inspector and Problems commands toggle their docks with `Ctrl+I` and `Ctrl+J`; the chip, the run job and the problem count are in the status bar; `_side` hides a panel and checks `show_view` shows it again | Every §5.2 row is reachable (74 rows) |
| `test_wheel_in_dialogs.py::test_mouse_wheel_changes_nothing[main-window]` | Wheeled over the window as shown (Home), then every tab widget | Also walks the rail's areas, as `test_input_borders.py` does since M2a; tab widgets not shown are skipped | The wheel changes no box, drop-down or tab. Before, Home's only target was the side tabs' bar, so without it the test failed its "nothing to wheel over" guard |

### Wording only

- `test_shell_reachability.py`: the comment on the validation strip says
  M4 removes it (`docs/DECISIONS.md`, M2b).

### Added

- `tests/gui/test_panels.py` (13 tests):
  - the Problems table: its columns, errors first, a heading sorting,
    the icon, Ctrl+C as TSV, the empty state;
  - the counts in the status bar and the top bar, and both opening the
    panel;
  - a refused run opening a hidden Problems panel;
  - Ctrl+J, the arrows and Enter reaching the field;
  - the run job in the status bar, with progress and Cancel, not widening
    the window and fitting a 1280 px window;
  - the inspector's two docks and Ctrl+I;
  - the layout kept per project, and after the window closes;
  - a keyboard-only walk of the shell.

## M3 Home and templates

No test outside `tests/gui/` changed. No golden or output file changed.
The Templates page's list became Home's template cards with a details
column, and the start-up dialog became a card on Home. Each test below
reaches the same behaviour there.

### Changed: how a test reaches the widget

| Test | Before | Now | Assertions kept |
|---|---|---|---|
| `test_load_scenario_widget.py::test_populates_one_item_per_bundled_template`, `test_a_malformed_template_is_skipped_not_crashed_on` | `list_widget.count()` | `len(widget.cards)` | One entry per template file; none for a malformed file |
| `test_load_scenario_widget.py::test_items_are_in_filename_order` | `list_widget.item(i).text()` | `card.name` | File-name order, from 01 |
| `test_load_scenario_widget.py::test_customize_clicked_is_independent_of_the_lists_current_selection`, `test_selecting_an_item_enables_open_and_shows_its_description`, `test_open_template_button_emits_the_matching_path`, `test_description_label_is_never_squeezed_below_its_needed_height` | `list_widget.setCurrentRow(n)` | `widget.select(n)` | The card's Customize acts on its own template; Open enabled and a description shown; Open emits the template's path; the description keeps its full height |
| `test_load_scenario_widget.py::test_double_click_opens_the_template` | `itemDoubleClicked.emit(item(2))`, first without a current row (nothing), then with one (opens) | `qtbot.mouseDClick(cards[2])` | A double-click opens that template, once; the double-clicked card is also selected (a card has no "double-click without a selection") |
| `test_load_scenario_widget.py::test_content_is_wrapped_in_a_resizable_scroll_area` | The page's only `QScrollArea` holds the description | `widget.description_scroll`, one of Home's three column scroll areas, holds it | The description is inside a resizable scroll area |
| `test_load_scenario_widget.py::test_selected_templates_title_and_description_are_visible_without_scrolling_the_tab` | `list_widget.setCurrentRow(4)`, `item(4).text()` | `select(4)`, `cards[4].name` | The selected title is in the details, near the top |
| `test_load_scenario_widget.py::test_the_selected_templates_title_stays_readable` | The selected row's title has role `strong` | The selected card's title has role `heading` (a card's title is always semibold), and the card is marked selected | 4.5:1 against the selection colour; semibold |
| `test_load_scenario_widget.py::test_left_pane_content_fits_a_default_window_without_horizontal_scrolling` | `minimumSizeHint().width() <= 560` (the Templates pane beside the old scenario tree, in a 1400 px window) | A 1280 x 720 main window with the inspector shown, the theme applied: the window keeps 1280 px and none of Home's three columns scrolls sideways | No horizontal scrolling at the default window. Home is the whole area since M2a, so the 560 px pane no longer exists |
| `test_load_scenario_widget.py::test_every_customize_button_is_inside_the_list` | `list_widget.viewport()`, `_rows` | `grid_scroll.viewport()`, `cards` | Every Customize... is inside the visible width |
| `test_wide_screen.py::test_a_template_row_keeps_its_customize_button_close` | The list at most `CONTENT_MAX_WIDTH_PX` wide; the row's Customize... within it | A card under two least card widths wide; its Customize... within the card, beside Open | On a 2560 px screen Customize... stays next to its template's title. The cards fill the width in columns instead of a 960 px column |
| `test_mission_guide.py::test_the_templates_page_offers_a_blank_scenario_first` | `page.layout().itemAt(0)` is Start from scratch | The first item of Home's first column (`start_scroll`) is Start from scratch | Start from scratch is the first choice; its button makes the blank scenario |
| `test_shell_reachability.py`, the row "`StartupFetchDialog`" | The dialog class exists; Reference Data is a command | Also: the reference-data card shows on Home with Fetch now enabled (`_reference_card`) | The row is reachable, where §5.2 puts it now |

### Added

- `tests/gui/test_home.py` (32 tests):
  - a card per template, its three lines read from the file (attitude
    mode and spacecraft count, central body and orbit, the description's
    first sentence), with examples (LEO, an eccentric orbit, GEO, Mars,
    Eros);
  - the first-sentence rule; the filter and its count; the columns
    following the width; the keyboard (one Tab stop, the arrows, Home,
    End, Enter); a card's Open; Customize from the details and from the
    window;
  - recent scenarios: the empty state, opening and saving listing a file
    first, templates not listed, the last 10, a list of one, a missing
    file marked and not opened, Delete and Clear, opening from the list;
  - the reference-data card: shown at start-up instead of a dialog, Not
    now fetching nothing, the dialog's items and defaults, Fetch now in a
    worker with its summary, nothing ticked, and the card taking only
    the height it needs;
  - the cards' text, which they paint themselves, in the new colours
    after a live theme switch.

## M4a Forms

No test outside `tests/gui/` changed. No golden or output file changed.
A form's unit moved from its label ("Duration [days]") into its number
field's suffix ("0.1000 days"), and an optional group shows only its title
while off. Each test below reaches the same value, label or button there.

### Changed: how a test reaches the widget

| Test | Before | Now | Assertions kept |
|---|---|---|---|
| `test_scenario_editor.py::_environment_labels` (used by `test_environment_form_has_labeled_rows`) | Each row's label text | Each row's label with its unit, as messages name it (the label's `sms_full_label` when the form moved the unit into the field, else its text) | Every Environment field has its own label: "Central body", "Integrator", "Dynamics task rate [s]", "Duration [days]", "Atmosphere model" |
| `test_wide_screen.py::test_list_buttons_keep_their_own_width` | Measured the dispersion list's Add on the Monte Carlo page as shown | Turns Monte Carlo on first, then measures it once shown | Add, Edit and Remove under each list are about a button's width, not a third of a wide page. With Monte Carlo off its page shows only its switch, so the list's buttons were hidden and had never been laid out (640 px, Qt's default) |
| `test_ground_station_editor.py::test_dialog_rejects_out_of_range_latitude` | `float(dialog.lat_deg.text())` | `float(dialog.lat_deg.cleanText())` (the text without the "°" suffix) | A latitude of 999 deg is kept by the box, shown as 90 and refused |

### Added

- `tests/gui/test_forms.py` (38 tests):
  - every template written back byte for byte after every page is shown,
    and every spacecraft through the spacecraft form unchanged;
  - no form label left with a unit its field can show, number fields
    right-aligned, examples of the units shown, messages still naming
    "Dry mass [kg]", the unit spellings;
  - an optional group collapsing and keeping its values, Monte Carlo off
    showing only its switch;
  - no Scenario page of any template scrolling sideways at 1280 x 720
    with the inspector shown, and none with a framed panel or a scroll
    area inside it;
  - the unsaved-changes indicator after a number edit, until saved.

## M4b Editing flow

No test outside `tests/gui/` changed. No golden or output file changed.
Explain moved from the inspector's dock to the Scenario tree's first node,
Overview, and its explanation now comes 250 ms after an edit, from a
worker. The tree's JSON node became the Form · JSON toggle. Devices and
dispersions are edited in a form under their list instead of a dialog.

### Changed: how a test reaches the widget

| Test | Before | Now | Assertions kept |
|---|---|---|---|
| `test_main_window.py::test_explain_tab_exists_and_shows_the_default_scenario_on_startup` | `window.explain_dock.widget()` and its title | The tree node holding the explainer (`window.overview_item`) and its title | Explain exists, is titled "Explain"/"Overview" with nothing to check, and shows its placeholder at start-up |
| `test_main_window.py::test_explain_tab_refreshes_on_edit`, `test_explain_tab_refreshes_on_new` | Read the explainer right after the edit | Wait for the explanation the edit asked for (`pending`), then read it | A headline and a stat tile after a valid spacecraft; the placeholder after New |
| `test_main_window.py::test_explain_tab_title_counts_pre_run_warnings` | The dock's title | The Overview node's text, after the explanation arrives | "1 to check" for template 19 moved to 2030 |
| `test_workspace.py::test_the_areas_and_what_they_hold` | `explain_dock.isAncestorOf(explainer)` | `page_tree.item_of(explainer) is overview_item` | Explain is in the window, in its own place |
| `test_workspace.py::test_the_layout_is_kept_and_reset` | `explain_dock.isVisible()` after Reset Layout | The explainer still in the tree after Reset Layout (no dock to hide) | Reset Layout brings the inspector back |
| `test_dark_theme.py::test_a_live_switch_restyles_every_open_view` | Read the explainer's badges after opening template 22, in its dock | Wait for its explanation; show Scenario › Overview before reading them | The badges are rebuilt from the dark tokens |
| `test_workspace.py::test_the_explain_badge_opens_the_model_editor` | Read the badges after opening template 28 | Wait for its explanation, then read them | The "3D model" badge opens the spacecraft's model editor |
| `test_panels.py::test_the_inspector_and_explain_are_panels_on_the_right_without_tabs` | The Explain dock on the right, without tabs | The explainer as the Overview node, without tabs | The inspector on the right, Problems at the bottom, no tabs, Ctrl+I and Ctrl+J |
| `test_panels.py::test_a_project_layout_outlives_the_window` | Hid and showed the Explain dock | Hides and shows the Problems dock | A project's layout is kept for the next window that opens it |
| `test_shell_reachability.py` rows "Side **Explain**" and "Scenario › JSON" | The Explain dock; the tree's JSON node | Scenario › Overview through View › Explain; the Form · JSON toggle in the Scenario area's header | Each row of the plan's table is reachable |
| `test_json_view.py::test_an_edit_in_the_json_applies_everywhere`, `test_problems_open_the_json_page` | `page_tree.current_page() is json_page` | `editor.json_mode` | The edit applies everywhere; Problems opens the JSON |
| `test_json_view.py::test_text_that_is_not_json_is_marked_and_blocks_the_run` | The JSON node's problem count | The toggle's JSON button, "JSON (1)" | The broken line is marked, Problems names it, the run is blocked, the fix clears it |
| `test_sensor_actuator_editor.py::test_add_via_dialog`, `test_edit_and_remove` | Filled the dialog `exec()` opened | Fill the form under the list, then apply it (`inline.flush()`) | The wheel with its spin axis is listed; Edit renames; Remove deletes |
| `test_monte_carlo_editor.py::test_dispersion_list_add_edit_remove` | Filled the dialog `exec()` opened | Fill the form under the list, then apply it | Add lists one, as one change; the edit keeps one; Remove deletes it |

### Changed: what M4b changes on purpose

| Test | Before | Now | Why |
|---|---|---|---|
| `test_workspace.py::test_the_areas_and_what_they_hold` | The tree's paths ended with "JSON" | They start with "Overview" and have no "JSON"; the toggle is in the area's header | The plan's §5 table: Explain becomes Scenario › Overview; JSON a toggle |
| `test_json_view.py::test_text_that_is_not_json_is_marked_and_blocks_the_run` | Leaving the JSON page kept the broken text | Leaving JSON mode is refused while the text does not apply; the text and its problem are kept | "A Form/JSON toggle that validates before applying" (M4's criterion) |
| `test_sensor_actuator_editor.py::test_add_via_dialog` | One change (the dialog's OK) | Two: the Add, then the form's edit | Add no longer waits for a dialog |
| `test_sensor_actuator_editor.py::test_rejects_duplicate_name_on_add` | A device added under a taken name was dropped, with a warning toast | Add gives a free name; renaming it to a taken one is not applied, and the form's banner says so; no warning toast (the Add's own aside), no box | The dialog it was dropped from is gone |
| `test_sensor_actuator_editor.py::test_add_via_dialog_shows_a_toast_and_selects_the_row` | The toast named the dialog's name | It names the name Add gave ("star_tracker-1") | The same |

### Wording only

- `test_mission_guide.py::test_the_spacecraft_page_has_an_empty_state_and_selection_bound_buttons`:
  the empty state says "Add builds one" (was "Add..."): Add opens no
  dialog now. `test_scenario_tree.py`: "Edit" in two docstrings.

### Added

- `tests/gui/test_editing_flow.py` (16 tests):
  - Overview first in the tree, View › Explain opening it, a file still
    opening on its Scenario page;
  - the explanation computed after the 250 ms wait in a worker thread,
    once for a burst of keystrokes, an overtaken one dropped, the
    placeholder at once for a scenario that does not validate, nothing
    after the window closes and no autosave either;
  - the toggle in the header, back to Form applying a waiting edit,
    refused for text that does not apply, Discard, a form problem
    leaving JSON mode;
  - a device's new kind followed, Remove and a reload dropping an edit
    not applied, a dispersion needing a spacecraft, a device edited
    inline reaching the scenario and undone, Add opening a new
    spacecraft's and station's page, with no dialog anywhere.
- `tests/gui/test_forms.py::test_the_inline_device_and_dispersion_forms_fit`.

## M5a The end of a run and its record

### Changed: how a test reaches the widget

| Test | Before | Now | Assertions kept |
|---|---|---|---|
| `test_compare_tab.py::test_runs_of_an_earlier_session_are_listed_and_read_back_when_ticked` | Read Compare right after the window was built | Shows Compare, then waits for its list (the runs are read in a worker, and Compare is refreshed when shown) | The two saved runs are listed, newest first, and read back only when ticked |
| `test_workspace.py::test_the_compare_tab_lists_runs_and_their_input_differences` | Read Compare, hidden, right after two runs | Shows Compare, then waits for its list | Both runs ticked, their input differences, Results' choice followed |

### Changed: what M5a changes on purpose

| Test | Before | Now | Why |
|---|---|---|---|
| `test_workspace.py::test_the_areas_and_what_they_hold` | The Run area's tabs: End of Life, Budget, Log | End of Life, Budget, History, Log | M5's criterion: a History of the runs |

### Added

- `tests/gui/test_run_record.py` (10 tests): a run saved in a worker and
  listed at once ("Saving..." then "Saved"), closing waiting for a save,
  Compare refreshed when shown and the results drawn once, History's
  rows (a run, a failed run and a batch, earlier runs read in a worker),
  the provenance popover and Copy, and the Log's records of a run and its
  Copy.

## M5b The Run area's controls

### Changed: how a test reaches the widget

| Test | Before | Now | Assertions kept |
|---|---|---|---|
| `test_main_window.py::test_toolbar_actions_are_all_visible` | Live plot and Vizard Configuration as buttons of the Run area's header; the header's "Single run ▾" button sharing the top bar's menu | Live plot and the Vizard options on Run › Run; the header's segmented control holding a segment per mode of the menu | Every run command is visible where it lives; the run modes are in the top bar's menu |
| `test_main_window.py::test_configure_vizard_sets_request` | Patched `VizardDialog.exec` to tick Live stream and accept | Vizard Configuration shows Run › Run; the test ticks Live stream in its form (applied as edited, no OK) | The request is set, with live stream on |
| `test_run_feedback.py::test_sil_mode_without_a_spacecraft_that_can_says_so` | Patched `ask_sil_options` (the program dialog) and checked it was not called | Patches `_launch_run` and checks no run starts | No run, and the Flight Software page is shown |
| `test_run_feedback.py::test_sil_mode_asks_for_the_program_and_runs` | Patched `ask_sil_options` to return options | Run shows Run › Run, which asks for the program; the test chooses an executable and ticks the consent there, then Run again (POSIX only: the executable bit, as `test_sil_widgets.py`) | The run starts with that spacecraft and the program chosen |
| `test_shell_reachability.py` rows "Run › Run mode", "Run › Live plot", "Run › Vizard Configuration…" | The header's mode button; the header's Live plot and Vizard buttons | The header's segmented control (its SIL segment); Run › Run's Live plot box and Vizard section | Each row's commands in the palette and its control shown in the Run area |
| `test_shell_reachability.py` row "Monte Carlo archive-folder picker" | The header's mode button | Run › Run's archive folder field and Browse..., in Monte Carlo mode | The Monte Carlo mode command, and the folder reached in the Run area |
| `test_theme.py::test_every_command_button_has_an_icon` | Exempted the top bar's and the header's mode buttons | Exempts the top bar's (the header's is gone; its segments are checkable buttons, not command buttons) | Every command button has an icon |

### Changed: what M5b changes on purpose

| Test | Before | Now | Why |
|---|---|---|---|
| `test_workspace.py::test_the_areas_and_what_they_hold` | The Run area's tabs: End of Life, Budget, History, Log | Run, End of Life, Budget, History, Log | M5's criterion: the run options inline, on a page of the Run area |

### Added

- `tests/gui/test_run_page.py` (6 tests): the segmented control and the
  run mode following each other (and the page its mode), Live plot as one
  setting on the page and in the palette, the Vizard options applied as
  edited, the Monte Carlo folder used without the picker and remembered
  per scenario, an empty folder falling back to the picker, and a SIL run
  without a confirmed program not starting and saying where to choose it.

## M6a The Overview and the plot view

### Changed: how a test reaches the widget

The plot page is loaded once and then takes each change without a reload
(M6a), so a test that waited for the page to load after a change
(`web_view.loadFinished`) now waits for the page to say the plots are
drawn (`plot_drawn`, carrying whether Plotly drew them without an error,
as `loadFinished` carried whether the page loaded). The assertions after
each wait are unchanged. The tests and fixtures (18):

| Test or fixture |
|---|
| `test_results_widget.py::test_a_page_reload_during_a_save_still_saves` |
| `test_results_widget.py::test_save_plot_as_png_writes_a_real_png_file` |
| `test_results_widget.py::test_save_plot_as_png_appends_extension_if_missing` |
| `test_results_widget.py::test_redraw_does_not_reenable_save_button_while_a_png_poll_is_in_flight` |
| `test_results_widget.py::test_save_plot_as_png_is_a_no_op_while_a_poll_is_already_in_flight` |
| `test_results_widget.py::test_save_plot_as_png_poll_state_resets_after_completion_allowing_a_later_save` |
| `test_results_widget.py::test_save_plot_as_svg_writes_a_real_svg_file` |
| `test_results_widget.py::test_save_plot_as_svg_appends_extension_if_missing` |
| `test_results_widget.py::test_save_png_and_save_svg_share_the_same_re_entrancy_guard` |
| `test_results_widget.py::test_redraw_does_not_reenable_save_svg_button_while_a_poll_is_in_flight` |
| `test_results_widget.py::test_access_timeline_renders_in_the_real_webview` |
| `test_results_widget.py::test_save_plot_default_name_is_access_timeline_in_that_view` |
| `test_results_widget.py::test_a_large_series_still_shows_when_selected` |
| `test_results_widget.py::test_plot_page_fills_the_view_without_a_scroll_bar` |
| `test_plot_workspace.py::test_the_grid_links_its_x_axes_in_the_page` |
| `test_plot_workspace.py::test_export_all_writes_every_plot_its_data_and_the_provenance` |
| `test_results_cursor.py::plot` |
| `test_results_cursor.py::test_on_a_utc_axis_the_cursor_round_trips_through_the_plotted_text` |

| Test | Before | Now | Assertions kept |
|---|---|---|---|
| `test_shell_reachability.py` row "(none)" (Results › Overview) | No check: nothing to reach before M6 | Results › Overview is shown in the Results area | The row of §5.2 is reachable |

### Changed: what M6a changes on purpose

| Test | Before | Now | Why |
|---|---|---|---|
| `test_workspace.py::test_the_areas_and_what_they_hold` | The Results area's tabs: Plots, Dashboard, Output, Compare | Overview, Plots, Dashboard, Output, Compare | M6's criterion: Overview metric cards from `engine.run_summary` |

### Added

- `tests/gui/test_plot_view.py` (5 tests): the page loaded once and each
  change (another plot, a plot added, another x axis) drawn in it; a
  figure built once until what it shows changes (the x axis, the theme);
  one construction giving the figure the earlier steps gave; the layout
  saved after the click and read back at once by another view; the
  start-up objects frozen out of full collections.
- `tests/gui/test_results_overview.py` (7 tests): the empty state's Run;
  a card per figure with its value and unit; critical only below the
  scenario's thresholds, with an icon and the words; the figures worked
  out off the GUI thread; a run shown while another is worked out wins;
  the provenance popover; a run ending shows its overview in the main
  window.

## M6b The tables and analysis views

### Changed: how a test reaches the widget

Output's and Monte Carlo's tables are a `DataTable` (a `QTableView` over a
model) instead of a `QTableWidget`; a test that read a `QTableWidget`
member reads the same thing through the table.

| Test | Before | Now | Assertions kept |
|---|---|---|---|
| `test_mission_output_widget.py::test_none_summary_clears_the_table` | `table.rowCount()` | `table.row_count()` | Rows before; none after, and the table hidden |
| `test_mission_output_widget.py::test_summary_shows_one_column_per_report_and_one_row_per_value` | `table.item(0, 0).toolTip()` | `table.cell_tooltip(0, 0)` | The first row's code name in its tooltip |
| `test_mission_output_widget.py::test_clear_empties_the_table` | `table.rowCount()` | `table.row_count()` | No rows after clear |
| `test_mission_output_widget.py::test_the_report_at_the_time_cursor_is_marked_and_a_header_click_moves_the_cursor` | `table.horizontalHeaderItem(n).font().bold()`, `table.horizontalHeader()` | `table.header_is_bold(n)`, `table.view.horizontalHeader()` | The report at the cursor in bold; a header click moves the cursor, the quantity column does not |
| `test_monte_carlo_results_widget.py::test_a_saved_batch_shows_tiles_plots_and_a_sortable_run_table` | `rowCount()`, `horizontalHeaderItem(c).text()`, `sortItems(1, ...)`, `item(r, 0).text()` | `row_count()`, `header_text(c)`, `sort_by(1, ...)`, `cell(r, 0)` | Five rows, the headers, a numeric sort by Cd |
| `test_monte_carlo_results_widget.py` (the spacecraft switch test) | `horizontalHeaderItem(columnCount() - 1).text()` | `header_text(column_count() - 1)` | The last column is the chosen spacecraft's |

The end of a run is shown in steps, one an event-loop turn (M6b). A test
that calls `_on_run_finished` or `_on_run_cancelled` directly and reads
the views at once now takes the steps first with `window.finish_run_end()`
(what a new run, clearing the views and closing do); the assertions after
it are unchanged:

| Test or helper |
|---|
| `test_main_window.py::test_run_finished_with_command_summary_shows_mission_output_tab` |
| `test_main_window.py::test_run_finished_without_command_summary_shows_results_tab` |
| `test_main_window.py::test_run_cancelled_updates_results_widget_and_status` |
| `test_main_window.py::test_run_cancelled_with_command_summary_shows_mission_output_tab` |
| `test_run_record.py::_finish_a_run` (five tests) |
| `test_stale_results_and_window_size.py::_finish_a_run` |
| `test_workspace.py::_finish_a_run` (two tests) |

Budget's three tables and Compare's three are a `DataTable` too (M6b); the
same reads, through the table:

| Test file | Before | Now | Assertions kept |
|---|---|---|---|
| `test_budget_widget.py` (four tests) | `rowCount()`, `item(r, c).text()`, `item(r, 0).font().bold()`, `selectRow(r)` | `row_count()`, `cell(r, c)`, `row_is_bold(r)`, `view.selectRow(r)` | The contributors, the worst case in bold, picking a launch date or an altitude shows its budget |
| `test_compare_tab.py` (`_row`, `_column` and four tests) | `horizontalHeaderItem(c).text()`, `columnCount()`, `item(r, c).text()`, `rowCount()`, `item(r, c).textAlignment()` | `header_text(c)`, `column_count()`, `cell(r, c)`, `row_count()`, `cell_alignment(r, c)` | The summary's deltas against the base, the inputs that differ, the events counted, numbers right-aligned |
| `test_workspace.py::test_the_compare_tab_lists_runs_and_their_input_differences` | `inputs_table.item(row, 0).text()`, `rowCount()` | `inputs_table.cell(row, 0)`, `row_count()` | The inputs that differ |

## M7 Timeline and plots

### Changed: how a test reaches the widget

The Timeline's table is a `DataTable` whose rows are made when shown and
sort themselves (M7); the tests read it through the table, and a row's
event through `row_event(row)` (it was the first cell's `UserRole`):

| Test | Before | Now | Assertions kept |
|---|---|---|---|
| `test_event_timeline_widget.py::_column` | `horizontalHeaderItem(c).text()`, `columnCount()` | `header_text(c)`, `column_count()` | The column of a heading |
| `test_event_timeline_widget.py::test_the_cursor_emits_only_when_it_moves` | `rowCount()`, `item(r, 0).data(UserRole)`, `item(1, 0).toolTip()`, `sortItems(2, ...)`, `item(0, 3).text()` | `row_count()`, `row_event(r).start_s`, `cell_tooltip(1, 0)`, `sort_by(2, ...)`, `cell(0, 3)` | Three rows earliest first, the detail on hover, durations sorted as numbers |
| `test_event_timeline_widget.py::test_kind_filters_hide_rows_in_the_table_and_the_timeline` | `rowCount()` | `row_count()` | Two rows, one lane |
| `test_event_timeline_widget.py::test_a_click_on_the_timeline_or_a_row_moves_the_shared_cursor` | `sortItems(0, ...)`, `_on_row_clicked(2, 0)` | `sort_by(0, ...)`, `_on_row_clicked(2)` | A row click moves the cursor to its event |
| `test_event_timeline_widget.py::test_no_result_shows_a_hint_and_disables_export` | `rowCount()` | `row_count()` | No rows |
| `test_event_timeline_widget.py::test_headings_carry_the_time_system_and_units_and_numbers_align_right` | `horizontalHeaderItem(2).text()`, `item(r, c).text()`, `item(r, c).textAlignment()` | `header_text(2)`, `cell(r, c)`, `cell_alignment(r, c)` | The headings, the UTC and hour texts, numbers right-aligned |
| `test_event_timeline_widget.py::test_search_and_the_station_filter_narrow_the_timeline_table_and_export` | `rowCount()` | `row_count()` | The rows each filter leaves |
| `test_event_timeline_widget.py::test_ctrl_c_copies_the_selected_rows_as_tsv_with_headings` | `table.selectRow(0)`, `setFocus()`, Ctrl+C on `table` | the same on `table.view` | The selected row as TSV with the headings |
| `test_event_timeline_widget.py::test_arrow_keys_on_the_table_move_the_cursor_and_ctrl_f_finds` | `setCurrentCell(0, 0)`, Down on `table`, `sortItems(2, ...)` | `view.setCurrentIndex(...)`, Down on `table.view`, `sort_by(2, ...)` | The rows move the cursor; a sort does not; Ctrl+F |

### Added

- `tests/gui/test_timeline_scale.py` (8 tests): 10,000 events with only
  the rows shown made; a header sorting them by value; the search
  narrowing them; merged spans a pixel and the event under the pointer;
  the UTC axis with Z, elapsed time without an epoch; zoom and pan by
  keys, Shift+wheel and a right-button drag; and an export keeping every
  sample of a line the plot thins.

## M8 Reports, exports and Settings

### Changed: how a test reaches the widget

The Reports area holds tabs (M8): **Exports**, then **Flight Software**.
The Flight Software page is reached through them:

| Test | Before | Now | Assertions kept |
|---|---|---|---|
| `test_workspace.py::test_the_areas_and_what_they_hold` | `shell.page("reports").content is window.flight_software_widget` | `shell.page("reports").content is window.reports_views`, its tabs `["Exports", "Flight Software"]` | The Reports area holds the Flight Software page |

### Changed: test isolation

- `tests/gui/conftest.py` gains an autouse fixture, `_isolated_export_log`:
  the export log (each export records when it was written, in the app's
  settings under the home directory) goes to a file outside the test's
  home. Two tests export into their home (`tmp_path`, which the root
  conftest makes the home) and list it:
  `test_plot_workspace.py::test_export_all_writes_every_plot_its_data_and_the_provenance`
  and the new `test_export_files.py`. Without the fixture they would see
  the app's settings file beside the exports. No assertion changes.

### Added

- `tests/gui/test_export_files.py` (1 test): every covered export (the
  results CSVs and provenance, the events CSV, the Mission Output CSV and
  provenance, the Monte Carlo table, the budget CSV, the `.obj` and
  `.mtl`, the SIL report) written by `scripts/make_export_references.py`
  and compared, byte for byte, with what 1.1.0 wrote
  (`tests/data/exports_1_1_0.zip`, written on Linux). On Windows, where
  files written in text mode end lines with CRLF (1.1.0's did too), the
  comparison ignores line endings; the script writes the budget's
  clipboard text as bytes, so no platform changes it.
- `tests/gui/test_reports_and_settings.py` (6 tests): Reports › Exports
  lists the twelve exports, never written at first; an export is logged
  with its UTC time and path; a row opens the view that makes it; the UI
  scale kept for the next start (and the environment's own winning);
  toasts fading unless motion is reduced; the Vizard location browsed
  and cleared.

## M9 Final pass

### Added

- `tests/gui/test_keyboard_walk.py` (8 tests): for each area (7), the
  area by its shortcut, then Tab reaches every control in it that takes
  the keyboard and never lands on a hidden widget, an exclusive group of
  buttons counting as one stop; and the Inspector names a focused control
  by what it shows, not its class name. No existing test changed.

## Release 1.3.0 preparation

- `test_reports_and_settings.py::test_toasts_fade_unless_motion_is_reduced`
  (new in M8) waited at most 650 ms for a 150 ms fade to end and 1.5 s
  for the toast to go; under a loaded full run (four workers) the fade
  took longer and the test failed once. Longer waits alone did not fix
  it (it failed again in CI with 5 s): the 600 ms toast was fully shown
  only from 150 ms to 450 ms, and a stall of more than 300 ms ran the
  fade-in's end and the fade-out's start in one pass, so the test never
  saw the toast without an effect. The first toast now shows for 3 s, the
  test also waits for the fade-out, and the waits are 2.5 s and 10 s. The
  assertions are unchanged except the added fade-out check: the toast
  fades in, the fade ends, it fades out and goes, and with reduce motion
  there is no fade. Under heavy load the test also found a bug in
  `feedback._fade`: a fade-in that ended after the fade-out began removed
  the fade-out's effect. It now removes only its own.

## After 1.3.1

- `tests/gui/conftest.py` gained a `pytest_sessionfinish` hook that
  deletes every top-level widget left over, with its web pages, before
  the test process exits. Without it, a run of the GUI tests ended in a
  segmentation fault after every test had passed: at exit the default
  web profile could go before a `QWebEngineView`'s page ("Release of
  profile requested but WebEnginePage still not deleted").
  `tests/gui/test_results_widget.py` alone crashed three runs in three
  (exit 139) and passes three in three with the hook (exit 0). Under
  xdist the crash showed as a worker that "crashed while running" its
  last test (`test_label_text.py::test_help_text_is_short_and_plain[spacecraft-07]`,
  two full runs in two on #127's branch). No test changed.

## Python 3.14 only: test cleanup (2026-10-27)

Approved by the user ("As per your recommendation") after the Phase 3
proposal. Each deleted test repeats another one exactly.

### Deleted (12)

- `test_scenario_schema.py`: `test_none_fsw_mode_is_valid`,
  `test_none_vizard_model_path_is_valid`,
  `test_monte_carlo_defaults_to_disabled_and_validates` and
  `test_mission_sequence_empty_does_not_affect_existing_validation`
  (each only `_minimal_scenario().validate()`, as
  `test_minimal_scenario_validates`);
  `test_thermal_sensor_with_no_mass_kg_set_still_validates` (as
  `test_thermal_sensor_with_required_params_validates`, which has no mass
  either).
- `test_command.py`: `test_maneuver_defaults_to_inertial_frame` and
  `test_lambert_transfer_defaults_num_revolutions_and_constraints` (the
  same command and assertion as `test_maneuver_valid` and
  `test_lambert_transfer_valid`).
- `gui/test_template_wizard.py`:
  `test_finishing_without_changes_reproduces_the_original_scenario`
  (template 03, one case of `test_every_spec_round_trips_with_no_edits`).
- `gui/test_vizard_launcher.py`:
  `test_fetch_vizard_rejects_a_response_over_the_size_cap` (contained in
  `test_a_cancelled_or_oversized_download_leaves_no_partial_file`, now
  cited by S-05 in `security_analysis.md`);
  `test_launch_omits_direct_comm_flag_when_not_given` (the app-bundle test
  asserts the same argument list).
- `test_spaceweather.py`: `test_resolve_unknown_source_raises` (the same
  path as `test_removed_sources_are_rejected_as_unknown`);
  `test_resolve_has_no_activity_level_any_more` (only that Python refuses
  an unknown keyword).

Kept although proposed: `test_launch_no_longer_inspects_an_empty_app_bundle`
is the only test that an empty `.app` is not refused.

### Changed

- `test_vizard_fuel_tank_panel.py::test_fuel_tank_panel_label_is_distinct_from_station_keepings_own_propellant_panel`
  asserted `"Fuel Tank" != "Propellant"`, two literals. It now builds the
  Vizard panels of one spacecraft with a fuel tank and station keeping,
  and checks both are there under different labels; renaming the
  station-keeping panel "Fuel Tank" makes it fail.
- The ten tests of what happens without Basilisk
  (`test_cli.py`: run, kernels-status, monte-carlo,
  generate-phasing-formation; `gui/test_main_window.py`: Run;
  `gui/test_run_worker.py`: run, live run, Monte Carlo;
  `gui/test_spacecraft_editor.py`: the phasing generator;
  `gui/test_startup_fetch_dialog.py`: the kernel fetch) were skipped
  wherever Basilisk is installed, so in CI always. They now run with
  Basilisk hidden (the `basilisk_unavailable` fixture). Running found the
  main-window test stale: it waited for a message box that U-39 replaced
  with the run's problem report; it now checks `window.run_problems`, as
  the other failed-run tests do. Same behaviour checked: one problem
  saying Basilisk is not installed, Run enabled again.
- `test_time_system.py::test_month_abbreviation_ignores_the_process_locale`
  skipped without `de_DE.UTF-8`, which no CI runner had. It tries the
  Windows names too, and CI's Linux test job generates the locale. With
  the old `strftime("%b")` it fails ("2030 MÄR 01").
- Ten tests of about a minute or more carry the new `slow` marker; CI
  runs them all.
- `tests/gui/conftest.py` gained `_closed_widgets_deleted_after_the_test`,
  an autouse fixture that runs Qt's deferred deletes after each GUI test.
  pytest-qt closes the widgets a test registered and calls
  `deleteLater()`, then only processes events, which does not delete
  them: the keyboard-walk tests' main window, web views included, lived
  on into the next test. On Python 3.14 the next test,
  `test_label_text.py`'s first case (`spacecraft-07`), crashed in its
  fixture's app-wide restyle (`apply_theme` → `setStyleSheet`), eight
  runs in eight; with the fixture, five in five pass. The same code on
  Python 3.13 (same PySide6 6.11.2, pytest-qt 4.5.0) did not crash. No
  test changed.
- `test_label_text.py::test_help_text_is_short_and_plain` and
  `test_input_borders.py::test_every_input_box_has_a_visible_border` skip
  a tab widget deleted while the dialog's tabs are walked. The main
  window's hidden label form (`spacecraft_editor.prepare_labels`, built a
  section per event-loop turn and deleted once read) was among the tab
  widgets collected first, and was deleted during the walk:
  "Internal C++ object (TabWidget) already deleted" for the main-window
  case run right after
  `test_keyboard_cursor.py::test_alt_backspace_clears_the_time_cursor_in_the_window`
  (also on `develop`, Python 3.13). The form is hidden, so no label or
  input of it was ever checked; nothing checked is left out.

## The integrator's tolerances (2026-10-28)

- `test_export_files.py::test_every_export_is_byte_identical_to_1_1_0`:
  a provenance record now holds the integrator's tolerances (audit E3).
  The two provenance files are compared without those two keys, which
  must be present; the rest of them, and every other file, is still
  1.1.0's byte for byte. The reference zip is unchanged.

## Random seeds (2026-10-28)

- `test_export_files.py`: the provenance files are also compared without
  the new `rng_seed` and `rng_seeds` keys (audit E5); the helper is
  renamed `_without_new_keys`. Every other byte is still 1.1.0's.
- Added `test_propagation_setup_dialog.py::test_the_random_seed_round_trips`.

## GUI fixes from the audit, batch 1 (2026-10-28)

- `test_messages.py::test_confirmations_name_the_object_and_the_consequence`:
  the unsaved-changes question's expected text is now "Save the changes
  to my mission first? Changes not saved cannot be recovered." (it offers
  Save, audit G6); the test still checks that it names the scenario and
  the consequence.
- Added `test_main_window.py::test_save_in_the_unsaved_changes_question_saves_then_goes_ahead`
  and, in `test_data_panel_widget.py`,
  `test_a_failed_read_in_the_child_comes_back_as_its_message` and
  `test_a_failed_read_is_shown_with_retry_and_retry_reads_again` (G10).

## The run's length with a Mission Sequence (2026-10-28)

- Added `test_scenario_editor.py::test_the_duration_says_when_the_mission_sequence_decides`
  (audit G4). No existing test changed.

## Toasts fade out every time (2026-10-28)

- Added `test_feedback.py::test_a_toast_fades_out_before_it_is_dismissed_whatever_order_its_timers_fire`.
  No existing test changed.

## Monte Carlo off, said before Run (2026-10-28)

- Added `test_main_window.py::test_the_run_page_says_monte_carlo_is_off_before_run`
  (audit G5). No existing test changed.

## Exports off the GUI thread (2026-10-28)

- `test_results_widget.py::test_export_writes_csv_files`: the export is
  written by a worker now (audit G2), so the test waits for its report
  (`qtbot.waitUntil`) before it reads the folder; what it checks is
  unchanged.
- `test_timeline_scale.py::test_an_export_keeps_every_sample_the_plot_thins`:
  the same; it waits for the export (`wait_for_export()`) before it reads
  the CSV.
- Added `test_results_widget.py::test_an_export_runs_off_the_gui_thread_with_progress_and_cancel`
  and `test_results.py::test_result_set_export_csv_reports_progress_and_can_be_stopped`.

## A Monte Carlo batch can be cancelled (2026-10-28)

- Added `test_main_window.py::test_a_running_monte_carlo_batch_can_be_cancelled_and_the_window_closed`
  and, in `test_run_worker.py`,
  `test_a_monte_carlo_batch_can_be_cancelled_keeping_the_runs_finished` (1
  and 2 threads) and `test_cancel_ends_the_processes_the_batch_started_too`
  (audit G3). No existing test changed.

## Control borders at 3:1 (2026-10-28)

- Added `test_dark_theme.py::test_fields_and_check_boxes_have_a_border_of_three_to_one`
  (audit G7). No existing test changed; `test_design_rules.py`'s token
  table check reads the new row of `docs/DESIGN.md`.

## The export test's race (2026-10-28)

| Test | Before | Now | Why |
|---|---|---|---|
| `test_results_widget.py::test_an_export_runs_off_the_gui_thread_with_progress_and_cancel` | Read "Exporting 1 of 2" as soon as the worker began its first file; opened the worker's gate only after its asserts | Waits for the label to say it (up to 10 s), then checks the same things; the gate opens in a `finally` | The progress signal is queued across threads, so the label can still say "Exporting..." when the file is begun: 6 of 64 runs failed under load (8 workers), 0 of 128 now. A failed assert also left the worker writing into the next test's event loop (`test_run_record.py` failed with the export's "already deleted" error). Same assertions |

## A Monte Carlo batch and pandas (2026-10-28)

- Added `test_run_worker.py::test_a_monte_carlo_worker_imports_pandas_on_the_thread_that_makes_it`.

## An export that outlives its view (2026-10-28)

- Added `test_results_widget.py::test_an_export_that_ends_after_its_widget_is_gone_touches_nothing`.
  No existing test changed.

## Room for results at 1280 x 720 (2026-10-28)

A new window starts without the Problems panel and, on a screen narrower
than 1600 px (the offscreen test screen is 800 px), without the
Inspector; the Inspector shows fields only (audit G8).

### Changed: a test's precondition, no assertion

| Test | Before | Now | Why |
|---|---|---|---|
| `test_panels.py::test_ctrl_i_shows_and_hides_the_inspector`, `::test_each_project_keeps_its_own_layout`, `test_workspace.py::test_the_layout_is_kept_and_reset`, `test_load_scenario_widget.py::test_left_pane_content_fits_a_default_window_without_horizontal_scrolling` | A new window had the Inspector shown | The new `wide_screen` fixture (`tests/gui/conftest.py`) sets the 1600 px limit to 0, so the window starts with the Inspector shown, as on a wide screen | Each tests something with the Inspector shown (hiding and showing it, keeping it in a layout, Reset Layout bringing it back, Home fitting beside it); the assertions are unchanged |
| `test_panels.py::test_a_keyboard_only_walk_of_the_shell` | `Ctrl+J` hid the open Problems panel, then showed it with the focus in it | Asserts it starts hidden, then `Ctrl+J` shows it with the focus in it, hides it, and shows it again with the focus in it | Problems starts hidden; the same three behaviours are checked, in the order the new start allows |

### Changed: test isolation only

| Test | Before | Now | Why |
|---|---|---|---|
| `test_forms.py` (module fixture `_shared_window`) | Its window was made before any test's home was patched, so it read and wrote the real `~/.spacemissionstudio/layout.ini`; the Inspector was shown when that file said so | The window has a home of its own (a module temporary folder) and shows the Inspector itself | CI (an empty home) failed all 31 `test_every_page_of_the_template` cases on this change, while a machine with a kept layout passed; reproduced with an empty `HOME`. The walk is at 1280 px with the Inspector shown, as its docstring says; no assertion changed |
| `test_shell_reachability.py` (module fixture `window`) | The same: the real home's layout read and written | A home of its own | The same leak; its tests passed either way; no assertion changed |

### One behaviour changed on purpose

`test_keyboard_walk.py::test_the_inspector_names_a_focused_control_by_what_it_shows`
asserted that a focused tab bar was named "Plots" (by its current tab,
never "_TabBar"). The audit asks the Inspector to show fields only, so
the test now asserts the empty state for a tab bar, and still that it is
never named "_TabBar".

### Added

- `test_panels.py::test_an_edit_that_makes_the_scenario_invalid_opens_the_problems_panel`,
  `::test_a_new_window_on_a_small_screen_starts_without_the_inspector` and
  `::test_the_inspector_shows_fields_only`: each fails on the code before
  (checked).

## Parser, look-ahead and exit codes (2026-10-29)

- Added `test_scenario_schema.py::test_json_nested_too_deeply_for_the_parser_is_a_refusal`,
  `::test_json_with_a_number_too_long_for_python_is_a_refusal`
  and `::test_no_template_however_mangled_gets_past_the_loader_as_anything_but_a_refusal`,
  `test_autosave.py::test_a_recovery_file_the_loader_would_refuse_is_ignored_not_raised`,
  and `test_cli.py::test_an_internal_error_has_its_own_status_and_names_the_log`
  and `::test_lifetime_refuses_a_look_ahead_outside_one_hundred_years` (audit R5,
  R6, R13). The engine's refusal keeps the words
  `test_lifetime.py::test_a_lookahead_that_is_not_positive_is_refused` matches.

| Test | Before | Now | Why |
|---|---|---|---|
| `test_cli.py::test_generate_phasing_formation_passes_every_request_field_through` | Its stand-in generator raised `_Captured` to stop the command, and the test expected it to leave `main` | Expects `main` to return `EXIT_INTERNAL_ERROR` (4) | `main` now reports any unexpected exception as an internal error (R13); the stand-in still stops the command, and the same request fields are asserted |

## Output folder and input limits (2026-10-29)

- Added `test_scenario_schema.py::test_a_name_longer_than_sixty_four_characters_is_refused_at_validation`,
  `::test_a_scenario_that_asks_for_too_much_is_refused` and
  `::test_a_scenario_file_larger_than_the_limit_is_refused_unread`,
  `test_constellation.py::test_more_satellites_than_a_scenario_holds_are_refused_before_any_is_made`,
  and `test_cli.py::test_run_refuses_an_output_folder_it_cannot_write_before_the_simulation`,
  `::test_a_run_into_a_used_folder_names_the_files_it_did_not_write` and
  `::test_ccsds_messages_larger_than_the_limit_are_refused_unread` (audit
  R7, R8, R9). No existing test changed.

## Temporary folders and refusals of the wrong shape (2026-10-29)

- Added `test_temp_folders.py` (5 tests) and
  `test_scenario_schema.py::test_a_file_of_the_wrong_shape_is_refused_naming_where`
  (8 cases) (audit R14 and R5's notes). Each fails on the code before
  (checked).

| Test | Before | Now | Why |
|---|---|---|---|
| `test_scenario_schema.py::test_load_scenario_rejects_an_unknown_field_naming_it` | Matched Python's `unexpected keyword argument 'bogus_field'` | Matches `unexpected field 'bogus_field'` | The refusal now names the field in its own words and says where (`spacecraft[0]: unexpected field 'bogus_field', not one this version knows`); the test still checks that the field is named |

## Regression baseline (2026-10-29)

- Added `test_golden_outputs.py`: `::test_every_template_gives_its_recorded_outputs`
  (31 cases, one per template; 03, 05, 24 and 29 marked `slow`),
  `::test_every_template_has_a_recorded_fingerprint` and
  `::test_the_comparison_holds_each_number_to_its_own_scale`,
  `::test_an_ill_conditioned_angle_is_held_to_its_floor_and_compares_modulo_two_pi`
  `::test_sensor_noise_compares_value_by_value_only_on_the_library_that_recorded_it`
  and `::test_on_another_library_numbers_are_held_to_one_percent`,
  with the helper `tests/golden_capture.py` and the data in
  `tests/golden/`; and `test_seeds.py::test_a_recorders_seed_key_reads_the_same_on_every_platform`.
  No existing test changed.

## Engine and command-line defects (2026-10-29)

- Added `test_orbit_number.py::test_a_mars_orbit_counts_its_own_turns_however_sparsely_recorded`
  (3 cases), `::test_a_run_recorded_before_the_gm_was_kept_uses_earths_for_an_earth_run`
  and `::test_a_mars_run_recorded_before_the_gm_was_kept_takes_mars_from_its_frames`
  (audit 3.1), `test_run_summary.py::test_the_delta_v_includes_the_roe_formation_controller`
  (3.5) and `::test_the_semi_major_axis_change_averages_over_the_central_bodys_own_orbit`
  (3.14), `test_long_run.py::test_a_split_run_records_the_whole_runs_provenance` (3.3),
  `test_earth_orientation.py::test_a_run_on_predicted_earth_orientation_says_so_in_its_warnings`
  (3.6), `test_scenario_checks.py::test_a_check_that_fails_says_so_instead_of_passing_silently`
  (3.11), `test_mission_engine.py::test_a_stop_epoch_across_a_leap_second_counts_it` (3.13),
  and `test_cli.py::test_a_monte_carlo_batch_with_a_failed_run_exits_3` and
  `::test_kernels_status_with_a_missing_kernel_exits_2` (3.2). Each fails on
  the code before (checked: 13 failed).

| Test | Before | Now | Why |
|---|---|---|---|
| `test_sil.py::test_the_cli_runs_sil_writes_the_report_and_gates_on_the_error` | `sil --max-error` over the limit expected exit 2 | Expects `cli.EXIT_CHECK_FAILED` (5) | 2 is a missing component or a usage error in ICD-02; a check that ran and did not pass now has its own status (audit 3.2). The same failure is asserted |
| `test_fsw_export.py::test_the_cli_exports_and_records` | `fsw-status` on a stale export expected exit 2 | Expects `cli.EXIT_CHECK_FAILED` (5) | As above |
| `test_offline.py::test_validate_and_export_a_template_offline` | `kernels-status` accepted 0 or 1 | Accepts 0 or 2 | A missing kernel is a missing component, 2 in ICD-02, not an input error (audit 3.2) |
| `test_results.py::test_result_set_export_csv_with_provenance_writes_sidecar_json` | Expected the provenance record's fields up to `series_frames` | Also expects `central_body` ("") and `central_body_mu_m3_s2` (0.0) | The record now keeps the run's central body and GM (audit 3.1); the test still checks every field the file holds |
| `tests/gui/test_export_files.py::test_every_export_is_byte_identical_to_1_1_0` | Removed the four provenance keys added since 1.1.0 before comparing | Also removes `central_body` and `central_body_mu_m3_s2`, which must be there | As above; every other byte is still compared with 1.1.0's, as for the earlier keys |

## GUI defects of the transparency audit (2026-10-29)

- Added `tests/gui/test_spacecraft_editor.py::test_unticked_control_gains_show_the_gains_the_engine_applies`
  (3.4), `tests/gui/test_monte_carlo_editor.py::test_a_new_dispersion_starts_at_the_spacecrafts_own_value_with_no_spread`
  and `::test_the_scenario_editor_gives_the_dispersions_each_spacecrafts_own_values`
  (3.7), `tests/gui/test_orbit_ic_widget.py::test_the_semi_major_axis_help_gives_the_right_altitude_and_period`
  (3.8), `test_scenario_schema.py::test_the_rf_link_docstring_describes_the_model_that_is_run`
  (3.10) and `tests/gui/test_results_widget.py::test_a_run_warning_gets_the_drift_explanation_only_when_it_is_a_drift_warning`
  (3.12). Each fails on the code before (checked).

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/gui/test_ground_station_editor.py::test_dialog_default` | A new station had a 45 dBi receive gain | 0 dBi, and the whole station equals `GroundStationConfig`'s defaults | A new station now takes the schema's defaults (audit 3.9); the other defaults (gs-1, 10 deg, 290 K) are still asserted |

## The run record (2026-10-29)

- Added `test_dependencies.py::test_a_large_file_is_hashed_once_and_its_hash_kept_until_it_changes`
  and `::test_an_installed_file_is_hashed_again_and_a_changed_one_is_warned_of`
  (Phase 2d), `test_spaceweather.py::test_the_resolution_names_the_msfc_table_only_when_the_run_needs_it`
  and `test_long_run.py::test_a_split_run_and_a_whole_run_record_the_msfc_table_they_used`
  (2d), `test_cli.py::test_run_keeps_the_scenario_as_run_and_the_file_it_came_from`
  (2a, 2b, 2f), `test_results.py::test_the_exported_provenance_lists_the_runs_warnings`
  (2f) and `tests/gui/test_main_window.py::test_a_run_from_an_unchanged_file_records_the_file_and_an_edited_one_does_not`
  (2b). Each fails on the code before (checked: 7 failed).

| Test | Before | Now | Why |
|---|---|---|---|
| `test_results.py::test_result_set_export_csv_with_provenance_writes_sidecar_json` | Expected the record's fields up to `central_body_mu_m3_s2` | Also expects `scenario_file`, `scenario_file_sha256` ("") and `run_warnings` ([]) | The record names the file run and the export lists the warnings; the test still checks every field the file holds |
| `tests/gui/test_export_files.py::test_every_export_is_byte_identical_to_1_1_0` | Removed the six provenance keys added since 1.1.0 before comparing | Also removes `scenario_file`, `scenario_file_sha256` and `run_warnings`, which must be there | As above; every other byte is still compared with 1.1.0's |

## The records of a lifetime, a budget, a batch and a SIL run (2026-10-29)

- Added `test_lifetime.py::test_a_lifetime_records_the_drag_it_used_and_the_space_weather_files_it_read`,
  `test_propellant_budget.py::test_a_budget_records_the_space_weather_files_its_drag_estimates_read`,
  `test_cli.py::test_lifetime_and_budget_write_what_they_were_computed_from`,
  `test_monte_carlo.py::test_a_batch_records_what_its_runs_share_and_where_their_seeds_are`,
  `test_sil_report.py::test_a_report_keeps_its_provenance_and_an_earlier_one_still_reads`
  and `test_sil.py::test_the_report_records_the_tool_the_scenario_and_the_run`
  (Phase 2g). Each fails on the code before (checked: 6 failed).

| Test | Before | Now | Why |
|---|---|---|---|
| `test_propellant_budget.py::test_the_disposal_burn_brings_the_lifetime_to_five_years` | Unpacked four values from `uncontrolled_reentry_delta_v` | Unpacks five; the fifth, the space-weather files read, is not checked here | The solver now also returns the files it read; the delta-V, perigee and lifetime are asserted as before |
| `tests/golden_capture.py` (`_plain`) | Captured every field of a lifetime's and a budget's result | Leaves out `data_files` | They are this computer's paths, sizes and hashes, as the run provenance's `data_files` already left out; every other field is still captured and compared |
| `tests/golden/*.json` (regression baseline) | A lifetime held no `area_m2` or `drag_coeff` | Rewritten: each lifetime gains `area_m2` and `drag_coeff` | The two new fields of `EndOfLife`; the comparison before the rewrite found no other difference |
| `tests/gui/test_export_files.py::test_every_export_is_byte_identical_to_1_1_0` | Compared the SIL report with 1.1.0's byte for byte | Removes its `provenance`, which must be there, then compares the rest byte for byte | The SIL report now records its provenance; every other byte is still 1.1.0's, as for the provenance files' new keys |

## The effective configuration (2026-10-29)

- Added `test_effective_config.py` (4 tests: the recording dictionary, the
  places recorded, a factory's values read back, and a real build of
  template 07), `test_migrations.py::test_what_loading_an_older_file_changes_is_recorded`
  and `test_cli.py::test_validate_and_run_say_what_loading_an_older_file_changed`
  (Phase 2c). Each fails on the code before (checked: 2 failed, and
  `test_effective_config.py` cannot import the module that does not exist
  there).

| Test | Before | Now | Why |
|---|---|---|---|
| `test_monte_carlo.py::test_a_batch_records_what_its_runs_share_and_where_their_seeds_are` | Passed the scenario file as a (name, SHA-256) pair | Passes the file's record, a dictionary that also holds its migrations | The file record now carries what loading changed; the same fields are asserted |
| `tests/golden/*.json` (regression baseline) | The run provenance had no effective configuration | Rewritten: each run provenance gains `effective_defaults`, `device_parameters`, `effective_config_note` and an empty `scenario_file_migrations` | The new provenance fields; the comparison found no other difference |
| `test_results.py::test_result_set_export_csv_with_provenance_writes_sidecar_json` | Expected the record's fields up to `run_warnings` | Also expects `effective_defaults`, `effective_config_note`, `device_parameters` and `scenario_file_migrations` (empty) | The new provenance fields; the test still checks every field the file holds |
| `tests/gui/test_export_files.py::test_every_export_is_byte_identical_to_1_1_0` | Removed the nine provenance keys added since 1.1.0 before comparing | Also removes the four of the effective configuration, which must be there | As above; every other byte is still compared with 1.1.0's |

## Reproduction bundles (2026-10-29)

- Added `test_reproduction.py` (5 tests: the column comparison, a folder
  that is not a bundle or whose copies changed, a bundle run again with a
  changed and a missing series caught and an edited scenario refused, a
  bundle that carries its files and reproduces with the originals gone,
  and the bundle's space weather used when this computer's differs) and
  `tests/gui/test_results_widget.py::test_the_shown_run_exports_as_a_reproduction_bundle`
  (Phase 2h). Each fails on the code before (checked:
  `test_reproduction.py` cannot import the module that does not exist
  there, and the GUI test fails the same way).

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/gui/test_reports_and_settings.py::test_every_export_is_listed_never_written_at_first` | 12 exports listed | 13, with "Reproduction bundle" | The new export is listed in Reports › Exports; every column of every row is still checked |

## The parameter registry and project configuration (2026-10-30)

- Added `test_config.py` (25 tests):
  - each parameter declared with what a reader needs, and the shipped defaults file equal to the registry;
  - a project file checked against the registry, and a scenario reading only the file it names;
  - every parameter documented on its model's page;
  - one case per budget parameter, 18, setting it and checking what it controls changes; a guard fails
    when a parameter is declared without a case;
  - the budget record's configuration.

  Also added `test_cli.py::test_assumptions_lists_the_parameters_and_a_run_records_its_configuration`
  and `tests/gui/test_scenario_editor.py::test_the_project_configuration_survives_the_editor_and_is_read_from_the_files_folder`
  (Phase 3a, 3b). Each fails on the code before (checked: the `config` package and `config_file` do not
  exist there).

| Test | Before | Now | Why |
|---|---|---|---|
| `test_cli.py::test_lifetime_and_budget_write_what_they_were_computed_from` | Read the rule `CAM_COUNT_FACTOR` from the budget record | Reads `propellant_budget.cam_count_factor`, and checks the record's `configuration` is empty | The rules are named as in the parameter registry; the value checked is the same |
| `test_reproduction.py::test_a_bundle_carries_the_files_its_scenario_refers_to` | A scenario with its own space weather and a Vizard model | Also names a project configuration file, and checks the bundle copies it and the reproduction uses the copy | The configuration file is a file the scenario refers to; everything checked before is still checked |
| `test_results.py::test_result_set_export_csv_with_provenance_writes_sidecar_json` | Expected the record's fields up to `scenario_file_migrations` | Also expects `configuration` (empty) | The new provenance field; the test still checks every field the file holds |
| `tests/gui/test_export_files.py::test_every_export_is_byte_identical_to_1_1_0` | Removed the 13 provenance keys added since 1.1.0 | Also removes `configuration`, which must be there | As above; every other byte is still compared with 1.1.0's |
| `tests/golden/*.json` (regression baseline) | The run provenance had no configuration | Rewritten: each gains `configuration` (no file, no overrides) | The new provenance field; the comparison found no other difference |

## The lifetime's rules as parameters (2026-10-30)

- Added, in `test_config.py`:
  - a case for each of the 10 lifetime parameters that act outside the GUI, setting it and checking what it
    controls changes: the decay's length and steps, the ring size, the rules' labels and verdicts, the make-up's
    samples, and the CLI's defaults;
  - `test_the_percentile_choices_are_msfcs`;
  - in `tests/gui/test_lifetime_widget.py`, `test_the_pages_defaults_are_the_configurations`, for the four GUI
    defaults.

  Each fails on the code before (checked).

| Test | Before | Now | Why |
|---|---|---|---|
| `test_cli.py::test_lifetime_drag_coefficient_defaults_to_ad10s_end_of_life_value` | The parser's default was the text "2.2" | The parser leaves it unset, and the registry's `lifetime.default_drag_coeff` is 2.2 | The default is a named parameter a project may change; it is still AD10's 2.2 |
| `test_cli.py::test_lifetime_and_budget_write_what_they_were_computed_from` | Read `REENTRY_ALTITUDE_KM` from the lifetime record | Reads `lifetime.reentry_altitude_km` from its rules | The rules are named as in the registry; the value checked is the same |
| `test_cli.py::test_assumptions_lists_the_parameters_and_a_run_records_its_configuration` | Expected the areas to be "propellant_budget" alone | Expects both areas listed | A second area is in the registry |
| `test_lifetime.py` (3 lines) | Read `ZERO_DEBRIS_YEARS`, `IADC_YEARS`, `REENTRY_ALTITUDE_KM` | Read them through `lifetime.rule()` | The constants are now parameters; the values are the same |
| `test_config.py::test_setting_a_parameter_changes_what_it_controls` (the disposal stub) | The decay stub took positional arguments only | Also takes the scenario as a keyword | `propagate_decay` now takes the scenario |

## The link's and data handling's rules as parameters (2026-10-30)

- Added:
  - in `test_config.py`, a case for each of the 5 link and data-handling parameters, setting it and checking what
    it controls changes, and is unchanged at its default: the simulated downlink's closed samples and bits sent,
    the pointing loss within and at its clamp, and the explanation's note; and
    `test_a_runs_recorded_value_is_the_one_it_had`;
  - `test_comms_pointing.py::test_link_status_cmd_out_msg_uses_the_projects_required_margin`;
  - `tests/gui/test_mission_dashboard_widget.py::test_the_link_badge_and_breakdown_use_the_projects_link_parameters`;
  - `tests/gui/test_results_overview.py::test_the_link_card_uses_the_runs_required_margin`.

  Each fails on the code before (checked).

| Test | Before | Now | Why |
|---|---|---|---|
| `test_config.py::test_every_parameter_is_documented_on_its_models_page` | Checked each area's page is linked from the index | Also checks the index names the area's parameters (`link.*`) | Two areas share one page; the index must say which parameters it covers |
| `test_comms_pointing.py::_run_comms_pointing` (helper) | Passed `rf_link` and the station to `build_comms_pointing` | Also passes `scenario` (None unless given) | For the new test; every existing call passes None, as before |
| `test_link_budget.py` (one comment) | Named `_MAX_POINTING_LOSS_DB` | Names `link.max_pointing_loss_db` | The constant is a parameter; the assertion is unchanged |

## How a run's results are read, as parameters (2026-10-30)

- Added:
  - in `test_config.py`, a case for each of the 2 results parameters read outside the GUI (the mean
    semi-major axis change, the eclipse's kind), set in a run's provenance, and
    `test_a_run_is_read_with_its_own_configuration`;
  - `tests/gui/test_mission_dashboard_widget.py::test_the_tracking_badge_uses_the_projects_converged_angle`;
  - `tests/gui/test_results_overview.py::test_the_battery_card_uses_the_runs_critical_fraction`.

  Each fails on the code before (checked).

| Test | Before | Now | Why |
|---|---|---|---|
| `test_config.py::test_every_parameter_has_a_case_that_sets_it` | A GUI case named a test in `test_lifetime_widget.py` | A GUI case names its file and test (`file::test`), and each is checked in its file | GUI cases are now in three files; every case is still required and checked |

## The dynamics' integration and run control, as parameters (2026-10-30)

- Added, in `test_config.py`: a case for each of the 6 dynamics parameters, setting it and checking what it controls
  changes (the trajectory, the re-entry checks, the conservation warning) and is unchanged at its default; and
  `test_a_runs_provenance_records_the_tolerances_it_used`. Each fails on the code before (checked).

| Test | Before | Now | Why |
|---|---|---|---|
| `test_two_body_validation.py::test_a_long_step_stays_close_to_kepler_and_records_its_tolerances` | Compared the provenance with `service.INTEGRATOR_*_TOLERANCE` | Compares it with the registry's defaults | The constants are parameters now; the values compared are the same |

## The environment's data rules, as parameters (2026-10-30)

- Added, in `test_config.py`: a case for each of the 2 parameters (the space weather past MSFC's prediction, the TLE
  age warning), set and at its default, and `test_a_repeat_longer_than_the_prediction_is_refused`. Each fails on the
  code before (checked). No existing test changed.

## One set of physical constants (2026-10-30)

- Added: `tests/test_constants.py` (4 tests): the constants against Basilisk's, the C header's definitions, every
  analysis taking the one set, and the checks' re-entry by the lifetime's parameter; and in `test_config.py` the case
  for `dynamics.reentry_altitude_km`. Each fails on the code before (checked; `spacemissionstudio.constants` does not
  exist there).

| Test | Before | Now | Why |
|---|---|---|---|
| `test_config.py::_orbit_run` (helper) | A 400 km orbit only | Takes the altitude, 400 km unless given | The re-entry altitude's case needs a lower orbit; every other case runs the same 400 km orbit (6378.1366 + 400 is exactly the earlier 6778.1366) |

## The Assumptions page (2026-10-30)

- Added:
  - `tests/gui/test_assumptions_page.py` (5 tests): the parameters at their defaults without a file; a file chosen,
    named relative to the scenario, its values in bold, "Changed values only"; a value set, written into its line,
    refused out of range, reset; a relative file of an unsaved scenario; the editor taking the page's file and values;
  - in `test_config.py`, 3 tests of `config.files.set_value`, `reset_value` and `new_file`.

  Each fails on the code before (checked).

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/gui/test_scenario_editor.py::test_the_project_configuration_survives_the_editor_and_is_read_from_the_files_folder` | Docstring: "the form has no field for config_file yet" | Docstring names Scenario › Assumptions | The page is that field now; the test's code is unchanged |
| `tests/gui/test_workspace.py::test_the_areas_and_what_they_hold` | The editor's tree ended with Monte Carlo | Ends with Assumptions | The new node; every other node is checked as before |

## The rest of the one set of constants (2026-10-30)

- Added, in `tests/test_constants.py`: `test_the_earth_turns_as_spice_turns_it`,
  `test_no_module_keeps_a_copy_of_a_constant` and
  `test_the_earth_rotation_angle_counts_the_leap_seconds_of_its_date`; and checks of g0, the speed of light, the
  ODM's GM, Explain's radii and GEO station keeping's rate in the two existing tests. Each fails on the code before
  (checked).

| Test | Before | Now | Why |
|---|---|---|---|
| `test_constants.py::test_the_constants_are_basilisks` | The Earth's rotation within 2e-6 of `orbitalMotion.OMEGA_EARTH` | Within 1e-7 | The rate is now pck00010's, 5e-8 from the binding's (the header's was 1.2e-6 from it) |
| `test_constants.py::test_the_c_header_defines_what_the_python_binding_rounds` | Checked the header's `OMEGA_EARTH` and that the set's rate equalled it | Checks the header's `EARTH_GRAV` (g0) instead; the solar flux as before | The set's rate is no longer the header's (decision in `docs/DECISIONS.md`); `test_the_earth_turns_as_spice_turns_it` checks the rate |

## The orbit controllers' rules, as parameters (2026-10-30)

- Added:
  - in `test_config.py`, a case for each of the 9 parameters (each drives the controller's own decision with a
    hand-made state, set and at its default), and `test_the_controllers_read_the_scenarios_configuration`;
  - in `test_constants.py`, `test_the_earths_triaxiality_is_the_gravity_fields`.

  Each fails on the code before (checked).

| Test | Before | Now | Why |
|---|---|---|---|
| `test_orbit_maintenance.py`: the four divergence-guard tests | Imported `_MAX_NON_CONVERGENT_CYCLES` | Read `controller.maxNonConvergentCycles` | The module constant is the parameter `orbit_control.phasing_non_convergent_cycles` now; the value and every assertion are the same |
| `test_orbit_maintenance.py::_build_non_convergent_phasing_controller` (helper) | No arguments | Takes an optional `scenario`, passed to the controller | The parameter's case in `test_config.py` builds the same controller with a configuration; the four tests call it as before |
| `test_constants.py::test_no_module_keeps_a_copy_of_a_constant` | Nine values | Also J22's and lambda22's old literals | They are constants now |
| `test_formation_keeping_regression.py`: the two sub-bit trim tests (5 cases) | Built the controller with `__new__` and set the attributes `_start_burn` read | Also set `relativeSmaTrimM` to the registry's default (25 m) | `_start_burn` reads the trim tolerance from the controller now, which `__init__` sets from `orbit_control.relative_sma_trim_m`; the value and every assertion are the same |

## The budget's calculation traces (2026-10-30)

- Added: `tests/test_trace.py` (10 tests):
  - every budget number recomputed from its trace, for each disposal;
  - the mass before each burn;
  - every input's source and parameter value;
  - a flown contributor traced to the run's series;
  - contributors given without the series;
  - the drag estimate's inputs;
  - the record and `--explain`;
  - the trace type itself.

  Each fails on the code before (checked; `engine.trace` does not exist there).

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/golden_capture.py` (the regression baseline's fingerprint) | Left out `data_files` | Also leaves out `delta_v_trace`, `propellant_trace` and `traces` | The traces restate the numbers the fingerprint records, with their inputs; `tests/test_trace.py` checks them. Every number in the baseline is compared as before |

## The lifetime's traces (2026-10-30)

- Added, in `tests/test_trace.py` (3 tests):
  - every lifetime figure recomputed from its trace, and the decay run
    again from the traced inputs;
  - a decay reaching the ground within a step re-enters (it raised);
  - the record and `lifetime --explain`.

  Each fails on the code before (checked). No existing test changed.

## The link budget's traces (2026-10-30)

- Added, in `tests/test_trace.py` (6 tests):
  - every link figure recomputed from its trace, for three antenna cases;
  - the verdict following the project's required margin;
  - the minimum-elevation range;
  - the `link-budget` command with `--explain` and `--out`, without
    Basilisk.

  Each fails on the code before (checked). No existing test changed.

## The Calculation panel (2026-10-30)

- Added, in `tests/gui/test_calculation_panel.py` (8 tests):
  - the panel: the result, equation, reference, inputs with their
    sources and notes; Open to another trace and Back; an input whose
    trace is not in the explanation is not a link; Copy; an empty
    explanation;
  - Show calculation on the Budget (the selected row, else the total),
    End of Life (the lifetime) and the Dashboard (the margin, from the
    run's range and pointing error; off without a link);
  - the main window: the panel hidden until asked for, shown by a page,
    hidden by Reset Layout, toggled from View.

  Each fails on the code before (checked; `gui.calculation_panel` does not
  exist there).

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/gui/test_workspace.py::test_the_view_analyses_and_tools_commands` | The View commands were Inspector, Explain, Problems, Reset Layout, ... | Calculation follows Explain; the test also hides the panel and shows it with View > Calculation | A new View command, View > Calculation, for the new panel. The other assertions are unchanged |

## The run summary's traces (2026-10-30)

- Added:
  - in `tests/test_trace.py` (3 tests): every headline figure recomputed
    from its trace, with each series it names one the run recorded; the
    semi-major axis change's window and means, and the GM's source for a
    run without provenance and for one that recorded a Mars GM;
    `run --explain`;
  - in `tests/gui/test_calculation_panel.py` (1 test): a Results ›
    Overview card sends its figure's trace on a click and on Enter.

  Each fails on the code before (checked).

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/golden_capture.py` (the regression baseline's fingerprint) | Left out `data_files`, `delta_v_trace`, `propellant_trace`, `traces` | Also leaves out `trace` | A headline figure's trace restates its value with its inputs; `tests/test_trace.py` checks it. Every number in the baseline is compared as before |
| `tests/gui/test_calculation_panel.py::test_the_calculation_panel_is_hidden_until_a_page_asks_for_it` | Pages: Budget | Also: Results › Overview's request shows the panel | The overview is a new source of calculations; the earlier assertions are unchanged |

## The provenance view (2026-10-30)

- Added, in `tests/gui/test_provenance_view.py` (4 tests):
  - every leaf of a full record (the engine's time scales, frames and
    transformations, seeds, data files, configuration, the warnings and a
    key no group names) is a row in its group with its value in full;
  - the window's tree, its filter (by value, by group, cleared), Copy as
    JSON and its empty state;
  - the popover's Show everything recorded, offered only with a record;
  - Results › Overview passing its run's record to the popover.

  Each fails on the code before (checked; `gui.provenance_view` does not
  exist there). No existing test changed.

## The SIL deadline test (2026-10-30)

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/test_sil_contract.py::test_timeouts_closed_links_and_flight_software_errors_end_the_run_loudly[fake_kwargs1-timeouts1-None]` | `deadline_s=0.05`, `step_s=0.3`; asserted only the first step's answer and the final failure | `deadline_s=0.2`, `step_s=0.6`; also asserts at least one dropped step (`late_replies >= 1`) before the failure | On the Windows runner under the parallel suite (#172), the first, answered step's reply took more than 0.05 s and was dropped, which is correct behaviour for a missed deadline. 0.2 s leaves a loaded runner room and stays below the 0.6 s of silence, so the case still drops steps before failing. The new assertion makes it check that. A reply delayed 0.1 s fails at the old values and passes at the new (checked) |

## The events' traces (2026-10-30)

- Added:
  - in `tests/test_trace.py` (2 tests): every event of a run with all six
    kinds found again from its trace (span, the samples either side,
    delta-V, data, elevation, sunlight with the umbra rule, every series
    named recorded); a station-keeping burn's rule, samples and delta-V,
    and a run without the series;
  - in `tests/gui/test_calculation_panel.py` (1 test): the Timeline's Show
    calculation sends the selected event's traces, the panel opens its
    delta-V from it, and the button is off without a selection or run.

## The power and data traces (2026-10-30)

- Added:
  - in `tests/test_trace.py` (3 tests): each data total read from its
    ledger series at its last sample, and the memory-full verdict;
    `run --explain` printing the data totals; the power at a cursor
    between samples, the state of charge's formula and clamp, without a
    capacity, at the run's end, and without the series;
  - in `tests/gui/test_calculation_panel.py` (1 test): the Dashboard's
    Power card sending the state of charge, net power and charge, with
    the values the card shows.

  Each fails on the code before (checked). No existing test changed.

## The mean elements' trace (2026-10-30)

- Added:
  - in `tests/test_trace.py` (3 tests): the trace's constants, bands and
    sample counts; with Basilisk, the trace's radius and J2 are the run's
    and the map with them gives the recorded mean elements in the critical
    band, the equatorial band and elsewhere; the semi-major axis change
    linking it and `explain_lines` printing it;
  - in `tests/gui/test_calculation_panel.py` (1 test): the Overview's
    semi-major axis change sending both traces, the panel opening the
    mean elements' from it.

  Each fails on the code before (checked).

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/golden_capture.py` (the regression baseline's fingerprint) | Left out `data_files`, `delta_v_trace`, `propellant_trace`, `traces`, `trace` | Also leaves out `related` | A headline figure's related traces describe how it was computed; `tests/test_trace.py` checks them. Every number in the baseline is compared as before |

## The ROE guidance's rules, as parameters (2026-10-31)

- Added, in `test_config.py`:
  - `test_setting_an_roe_guidance_rule_changes_its_decision`, a case for
    each of the 9 parameters: each drives the ROE controller's own
    decision (`_decide`, `_impulsive` or its decay estimator) with a
    hand-made state, set and at its default;
  - `test_the_roe_controller_reads_the_scenarios_configuration`: template
    29's run builds the controller with the scenario's values.

  The `_MODEL_PAGES` table and the declared-names union gain the new area
  and cases. Each new test fails on the code before (checked). No
  existing test's assertions changed.

## The plots' Export all test (2026-10-31)

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/gui/test_plot_workspace.py::test_export_all_writes_every_plot_its_data_and_the_provenance` | Waited until `provenance.json` existed, then read it | Waits until it exists and the export has ended (`widget._export_worker is None`) | The worker creates the file before it writes it; on CI (#177) the test read it empty in between. A one-second pause between creating and writing the file fails the old wait and passes the new (checked). Every assertion is as before |

## The rest of the ROE guidance's rules (2026-10-31)

- Added, in `test_config.py`: 7 cases in `_ROE_CASES` (whether a decay
  is compensated, a drift's slow end, its stop and cut-back bands, when
  its stop counts as reached, the earliest look-again, the re-plan), each
  driving `_decide` with a hand-made state, set and at its default. The
  docstring of `test_setting_an_roe_guidance_rule_changes_its_decision`
  names them.

  Each new case fails on the code before (checked). No existing
  assertion changed.

## Flight software and navigation rules (2026-10-31)

- Added:
  - in `test_config.py`, `test_setting_a_flight_software_or_navigation_parameter_changes_what_it_controls`,
    one case per parameter (8), set and at its default;
  - in `test_landmarks.py`, `test_the_focal_length_sets_no_result`.

  The `_MODEL_PAGES` table and the declared-names union gain the two
  areas and their cases. Each new case fails on the code before
  (checked); the focal-length test passes on it, as it should (it checks
  a property the code already has). No existing assertion changed.

## The pre-run checks' rules (2026-10-31)

- Added, in `test_config.py`, `test_setting_a_check_parameter_changes_what_it_flags`,
  one case per parameter (8), each on a template edited near the rule's
  threshold, set and at its default.

  The `_MODEL_PAGES` table and the declared-names union gain the area and
  its cases. Each new case fails on the code before (checked). No
  existing test changed.

## Explain's rules; the mission sequence's settings (2026-10-31)

- Added:
  - in `test_config.py`, `test_setting_an_explain_parameter_changes_what_it_says`,
    one case per parameter (4), each on a template edited near the rule,
    set and at its default;
  - in `test_lambert_transfer.py`, `test_the_convergence_tolerance_sets_no_result`:
    the delta-V applied is the same at 1e-6, 1 and 100 m/s.

  The `_MODEL_PAGES` table and the declared-names union gain the area and
  its cases. Each new case fails on the code before (checked); the
  Lambert test passes on it, as it should (it checks a property the code
  has). No existing assertion changed.

## Structured warnings: the pre-run checks (2026-10-31)

- Added `tests/test_findings.py` (6 tests): every rule complete, named by
  a check, and naming a real parameter; no plain-string warning left in
  the checks; a flagged scenario's warnings the same text, with their
  rule, value and limit, through JSON and pickling; a failing check under
  `check.not_run`; the explanation's lines; `validate --explain`.

  Each fails on the code before (checked: `engine.findings` does not
  exist there). No existing test changed: the checks' tests compare the
  warnings' text, which is the same.

## Structured warnings in the app (2026-10-31)

- Added `tests/gui/test_findings_views.py` (2 tests): the Problems
  panel's warning tooltip (its rule, values, parameter, then the hint) and
  an error's (the hint alone); Explain's notes with their rule as tooltip
  and accessible description.

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/gui/test_workspace.py::test_a_stale_model_problem_opens_the_model_editor` | The stale-model warning's tooltip equalled "Double-click to open the 3D model editor" | It starts with "rule model.stale: " and ends with that hint | The tooltip now gives the warning's rule first; the hint is still there, and the rest of the test (double-click opens the editor, OK clears the problem) is unchanged |

  Each new test fails on the code before (checked), and so does the
  changed assertion.

## Structured warnings: the run's own (2026-10-31)

- Changed `tests/test_findings.py::test_every_rule_is_used_by_a_check_and_every_check_names_a_rule`:
  it counted the rules named in `engine/scenario_checks.py` only and
  asserted they were all of `RULES`. The run's rules are named in the
  run's modules, so it now counts those too; the assertion (every rule
  used) and the check that no pre-run warning is a plain string are
  unchanged.
- Added `tests/test_run_findings.py` (5 tests): no plain-string warning
  in the run's modules, and every run rule used; the drift warning's
  value, tolerance and parameter; the Earth orientation, WMM, changed
  file and space-weather warnings' rules; `run.json` keeping the rules,
  an unknown rule and a run saved before reading back as text; `run
  --explain`'s output.
- Added `tests/gui/test_results_widget.py::test_a_run_warnings_tooltip_gives_each_warnings_rule`.

  Each new test fails on the code before (checked by stashing
  `spacemissionstudio/`). The drift explanation test of audit 3.12 is
  unchanged and passes: its warnings are plain strings.

## Structured errors: the scenario file's limits (2026-10-31)

- Changed `tests/test_findings.py::test_every_rule_is_used_by_a_check_and_every_check_names_a_rule`:
  it counted the rule ids named in the pre-run checks and the run's
  modules. The schema's limits name theirs in `schema/scenario.py` and
  `engine/constellation.py`, so it now scans every module of the package
  (but the rule table itself), and also accepts an id followed by a space
  (`"schema.monte_carlo_runs" if ...`). The assertion (every rule used)
  and the check that no pre-run warning is a plain string are unchanged.
- Added `tests/test_schema_findings.py` (10 tests): each limit refused
  with its message as before and its rule, value and limit, also in
  `validate_all`; the single-run, data-name, ROE chief and constellation
  limits; a check without a limit naming no rule; `validate --explain`.
- Added `tests/gui/test_findings_views.py::test_a_scenario_file_limit_shows_its_rule_in_problems`.

  Each new test fails on the code before (checked by stashing
  `spacemissionstudio/`).

## Computed and overridden values (2026-11-01)

- Added `tests/test_scenario_hashes.py` and its baseline
  `tests/data/scenario_hashes.json`, recorded on the code before the
  change and passing there: every template's saved text and scenario
  hash.
- Added `tests/test_value_marks.py` (24 tests): the round trip, the
  statuses, the paths, the rules, the provenance records. They fail on
  the code before (checked: `ValueMark` does not exist there).

No existing test changed.

## Computed and overridden values in the editor (2026-11-01)

- Added `tests/gui/test_value_mark_views.py` (5 tests): the Sun-synchronous
  button marks the inclination computed, with its note; an edited value
  given a reason is overridden; a cancelled reason changes nothing; the
  marks follow a rename and go with the spacecraft; a scenario with marks
  opens with its notes.
- Added `tests/test_value_marks.py::test_a_rename_carries_the_marks_and_a_removal_drops_them`.

  Each fails on the code before (checked by stashing
  `spacemissionstudio/`). No existing test changed.

## Computed and overridden values from the generators (2026-11-01)

- Added `tests/test_value_marks.py::test_the_walker_generator_marks_what_it_computed`
  and `::test_with_j2_every_osculating_element_is_marked`.
- Added `tests/gui/test_value_mark_views.py::test_the_wizard_marks_the_inclination_it_recomputes`
  and `::test_a_generated_constellation_is_marked_computed`.

  Each fails on the code before (checked by stashing
  `spacemissionstudio/`). No existing test changed: the wizard's
  round-trip test still finds an untouched template unchanged.

## What a changed computed value changes (2026-11-01)

- Added `tests/test_value_consequences.py` (7 tests): the drift at the
  Sun-synchronous inclination is the Sun's; an overridden inclination's
  drift and "Not Sun-synchronous"; a small edit "Still Sun-synchronous"
  by `explain.sso_tolerance_deg`, and not with a tighter one; a RAAN's
  local-time shift; a semi-major axis's period; any other value's
  difference; the provenance's `consequences`.
- Added `tests/gui/test_value_mark_views.py::test_the_note_says_what_an_edit_changes`.

  Each fails on the code before (checked by stashing
  `spacemissionstudio/`). No existing test changed.

## Computed and overridden values in Explain and Results (2026-11-01)

- Added `tests/test_value_consequences.py::test_explain_lists_the_values_used_in_place_of_computed_ones`
  and `tests/gui/test_results_widget.py::test_the_provenance_line_names_the_values_used_in_place_of_computed_ones`.

  Each fails on the code before (checked by stashing
  `spacemissionstudio/`). No existing test changed.

## Presets: one record per spacecraft (2026-11-01)

- Added `tests/test_preset_records.py` (8 tests): the numbers by field
  path; a record's round trip and what changed; a scenario without one
  writing none (file, provenance); malformed records refused; a rename
  and one record per spacecraft; Explain's note and the provenance.
- Added `tests/gui/test_value_mark_views.py::test_new_from_template_records_the_preset`.

  Each fails on the code before (checked by stashing
  `spacemissionstudio/`). No existing test changed.

## Selectable models (2026-11-01)

- Added `tests/test_model_registry.py` (6 tests): every model declared
  whole, with a page and tests that exist; declared once; chosen by name
  in a project file, a wrong name refused; each statistic's formula (the
  sqrt(3/2) ratio for three runs); the statistic saved, read back and
  named; the default's numbers as before.
- Added `tests/test_monte_carlo.py::test_a_batch_uses_and_records_the_statistic_its_configuration_chooses`,
  `tests/gui/test_assumptions_page.py::test_a_model_choice_names_its_models_and_is_set_by_name`
  and `tests/gui/test_monte_carlo_results_widget.py::test_the_page_names_the_statistic_of_the_spread`.
- Changed `tests/test_config.py`: `_MODEL_PAGES` maps the new area
  `monte_carlo` to its page, and `_MODEL_CASES` gives
  `monte_carlo.spread_statistic` its case (checked to exist, as the GUI
  cases are), so `test_every_parameter_is_documented_on_its_models_page`
  and `test_every_parameter_has_a_case_that_sets_it` cover it. Nothing was
  removed or loosened.

  Each fails on the code before (checked by stashing
  `spacemissionstudio/`).

## Margin policies (2026-11-02)

- Added to `tests/test_model_registry.py`: a policy sets its margins and a
  project's own value wins (with the record and a run read later); a
  model setting a value its parameter may not take, or a choice not of
  kind "model", is refused; the summary table's budget (rows, note, trace
  sources, record) and AD10's equations' note as before. `_PAGES` maps
  the new choice to its page.
- Added `tests/test_cli.py::test_assumptions_marks_the_values_a_margin_policy_sets`
  and `tests/gui/test_assumptions_page.py::test_a_margin_policy_shows_the_values_it_sets`.
- Changed `tests/test_config.py`: `_MODEL_CASES` gives
  `propellant_budget.margin_policy` its case. Nothing removed or loosened.

  Each fails on the code before (checked by stashing
  `spacemissionstudio/`).

## Shadowing bodies (2026-11-02)

- Added `tests/test_shadows.py` (3 tests): the occulters of each model and
  their product; a spacecraft 20 000 km behind the Moon (SPICE positions,
  taken directly) lit with the default and in the Moon's umbra
  throughout with every tracked body, the provenance naming the model and
  the bodies. The default's test captures the behaviour before (it would
  pass on it, but its module imports `engine.shadows`, new here); the
  others fail on the code before (checked by stashing `spacemissionstudio/`).
- Changed `tests/test_model_registry.py` (`_PAGES`) and `tests/test_config.py`
  (`_MODEL_CASES`): the new choice's page and case. Nothing removed or
  loosened.

## The tabular atmosphere (2026-11-02)

- Added `tests/test_atmosphere_tables.py` (5 tests): the scenario names
  its table only when it uses one (and an unknown table is refused); each
  table as recorded, read by Basilisk's reader, the US Standard
  Atmosphere's sea level 1.225 kg/m^3 and 288.15 K; a run at 300 km reads
  the NRLMSISE-00 profile's density, its provenance the table's file; no
  drag and the warning above 86 km; a lifetime reads the same table, with
  its warning.
- Added `tests/gui/test_propagation_setup_dialog.py::test_the_tabular_atmosphere_chooses_a_table`.
- Changed `tests/test_environment_models.py::test_no_jacchia_bowman_model_can_be_mixed_with_nrlmsise_00`:
  the refusal now names three models ("must be one of 'nrlmsise00',
  'exponential', 'tabular'"), so the text it expects names them; its
  docstring names the tabular model. It still checks that a JB-2006 or
  JB-2008 choice is refused. Nothing removed or loosened.

  Each new test fails on the code before (checked by stashing
  `spacemissionstudio/`).

## The change history (2026-11-02)

- Added `tests/test_history.py` (9 tests): the sidecar's name; each save
  records what it changed (created, edits with old and new, none for no
  change, only appended); an override carries its mark's reason and the
  marks are left out; a file that was not a scenario is recorded as
  replaced; a history that cannot be written does not lose the save; a
  damaged line is skipped and named; the author is the user name, or
  "unknown"; a command's save records itself; the app's File > Save
  records itself.

  Each fails on the code before (checked by stashing
  `spacemissionstudio/`). No existing test changed.

## The change history's author (2026-11-02)

- Added `tests/test_history.py::test_the_name_set_in_settings_is_every_saves_author`
  and `::test_settings_sets_the_author_the_app_records`.

  Each fails on the code before (checked by stashing
  `spacemissionstudio/`). No existing test changed.

## The gases' attenuation of the link, ITU-R P.676-13 (2026-11-02)

- Added `tests/test_gaseous_attenuation.py` (19 tests, one of them the
  Dashboard's row, a GUI test): Annex 1's
  specific attenuation at nine frequencies and Annex 2's slant path for
  four cases equal the ITU's validation workbook (CG-3M3J-13-ValEx, Rev
  8.3.0) to 1e-12; Part 1's interpolation, range and parsing; only the
  ITU's file is installed (its size and SHA-256), fetched from its URL,
  found when its folder moves, read by the command line; the real file,
  when installed, against the workbook's rows; no loss by default; the
  loss, its trace and the surface parameters in the margin; a missing
  file refused by the budget, the command line and a run; the post-run
  margin per sample; a run's margin (the live gate and the post-run
  series) less the loss at each recorded elevation, with the model and
  file recorded and the low-elevation warning; the Dashboard's
  Atmospheric gases row only with the model. The slant-path tests use
  the two rows of Part 1 the workbook lists, not the ITU's file.
- Changed `tests/conftest.py`: the autouse fixture points the Part 1
  folders at the test's own temporary folder, as it does the Earth
  orientation and small-body ones; a `real_itu_part1` fixture uses the
  installed file, as `real_small_body_files` does.
- Changed `tests/test_model_registry.py` (`_PAGES`) and
  `tests/test_config.py` (`_MODEL_CASES`, and `_LINK_CASES` for the three
  surface parameters): the new choice's page and cases. Nothing removed
  or loosened.

## Solar-array degradation (2026-11-02)

- Added `tests/test_solar_degradation.py` (9 tests): no model by default;
  each model's equation with the project's values and the years flown;
  the dose fit in base 10 against the paper's figures; the dose model
  refused without a dose (the model and a run); the trace's inputs; the
  module setting each panel's efficiency with the time flown before; a
  run's panel power the default's times the factor, with the series and
  the provenance; a long run's two segments carrying the time on.
- Changed `tests/test_config.py`: `_MODEL_PAGES` gives the new `power`
  area its page, `_MODEL_CASES` the new choice its case, and the new
  `_POWER_CASES` (with
  `test_setting_a_degradation_parameter_changes_what_the_panels_keep`)
  one case per parameter. Changed `tests/test_model_registry.py`
  (`_PAGES`): the choice's page. Nothing removed or loosened.

  Each new test fails on the code before (checked by stashing
  `spacemissionstudio/`).

## The History view and labelled Undo (2026-11-02)

- Added five tests to `tests/test_history.py`: the entries newest first
  and filtered by spacecraft and field; a change named for Undo's label;
  `spacemissionstudio history`; Undo and Redo labelled with the edit, the
  tooltip and the status bar (GUI); the History view listing the saves
  newest first and filtering, and the command on a scenario never saved
  (GUI). No existing test changed.

  Each new test fails on the code before (checked by stashing
  `spacemissionstudio/`).

## Plugins (2026-11-03)

- Added `tests/test_plugins.py`, 14 tests. The example plugin of
  `docs/user-manual/plugins.md`, run as the page gives it through a
  stand-in entry point, adds its parameters, rule and models; unloading
  takes them back; the records keep its parameters' values, an
  analysis's record has the plugins; its link loss is in the margin and the trace; its
  degradation is the arrays' factor; its margin policy sets its margins;
  its rule is a pre-run warning; a check that fails says so; a plugin that
  fails is left out and taken back; a choice of a plugin not installed is
  refused; `SPACEMISSIONSTUDIO_PLUGINS=0` loads none; `spacemissionstudio
  plugins` (its output is the page's); a run records the plugins and the
  model (Basilisk); the Assumptions page names them (GUI). No existing
  test changed.
## Every value with its unit (2026-11-03)

- Added `tests/gui/test_display_units.py`, 4 tests: every editor number
  field shows its unit or is a named dimensionless value or count; the
  gains carry their control laws' units (and the inertia, the anomaly);
  a field shown in another unit says what is saved, and a dispersion's
  and an assignment's fields carry their quantity's unit; the plots'
  units preference and the elapsed axis. Added one test to
  `tests/test_sil_report.py` (each signal's unit, the summary, an older
  report) and one to `tests/gui/test_sil_widgets.py` (the Unit column
  and the tile).
- Changed four expectations to the new text, nothing else in them:
  `tests/gui/test_mission_dashboard_widget.py`'s battery charge,
  "20.00 W*hr" to "20.00 Wh" (and its docstring);
  `tests/gui/test_results_widget.py`'s and `tests/gui/test_compare_tab.py`'s
  elapsed axis, "Elapsed time [hr]" and "Elapsed time [h]" to "Elapsed time
  since t0, TDB [h]"; `tests/gui/test_sil_widgets.py`'s tile, "2" to
  "2 (rw_torqueOutMsg.torque[0])", the signal named.

  Each new test fails on the code before (checked by stashing
  `spacemissionstudio/`).

## Imported values (2026-11-03)

- Added `tests/test_imports.py`, 6 tests: `ccsds-import` records the
  file, its hash and the values; a changed or missing file is a pre-run
  warning; values edited since are recorded; the records follow a
  renamed spacecraft and are saved only when there are some; a mass
  properties file is kept with its path; a run records the imports
  (Basilisk). No existing test changed.

  Each new test fails on the code before (checked by stashing
  `spacemissionstudio/`).

## Chained inputs (2026-11-03)

- Added `tests/test_chained_inputs.py`, 6 tests: the lifetime's start
  shown is the one `end_of_life` uses (Basilisk); the starting propellant
  edited before computing, and its trace (Basilisk); the budget's run
  contributors shown, scaled; a scenario changed since the run named; the
  End of Life page's panel, caution and edited propellant (GUI,
  Basilisk); the Budget page's panel (GUI). No existing test changed.

  Each new test fails on the code before (checked by stashing
  `spacemissionstudio/`).

## Open data and the Python API (2026-11-03)

- Added `tests/test_api.py`, 9 tests: the API's version and every
  function in the guide; the Basilisk-free functions; the guide's four
  examples run as written (Basilisk); runs saved, listed and compared on
  the command line (Basilisk); the space-weather download command; the
  launch-delay sweep written with its provenance (Basilisk). Added
  `tests/gui/test_open_data_exports.py`, 2 tests: the Monte Carlo table's
  provenance sidecar; the lifetime estimate exported as its record, with
  a starting propellant set by hand (Phase 8b) only when there is one
  (Basilisk).
- Added two tests to `tests/test_reproduction.py`: a vector's components
  share its scale; a bundle made on another computer (Linux,
  `tests/data/bundles/linux_two_body`) reproduces here (Basilisk).
- Changed one expectation: `tests/gui/test_reports_and_settings.py`'s
  `test_every_export_is_listed_never_written_at_first` counts 14 exports,
  not 13, and lists "Lifetime estimate", the export added.
- Changed `tests/test_cli.py`'s
  `test_lifetime_and_budget_write_what_they_were_computed_from`: it
  checked that `budget --launch-delays --out` is refused (exit 2), which
  this change ends on purpose; it now checks that the sweep's record is
  written, with the scenario file's SHA-256, the drag and re-entry
  stand-ins as for the budget before it.
- Changed `tests/gui/test_export_files.py`: the Monte Carlo table is now
  written with a provenance file beside it, which 1.1.0 did not write.
  The test checks that file on its own (there, and JSON) and still
  compares every file 1.1.0 wrote byte for byte.
- Changed `tests/golden_capture.py`: a lifetime's new `options` (the
  look-ahead, the percentile, the drag coefficient and the deorbit target
  it was computed with) are left out of the baseline, as its data files
  and traces are: they are the options the capture passed itself. No
  golden file changed.

  Each new test fails on the code before (checked by stashing
  `spacemissionstudio/`, untracked files included).

## Analyses built on the 3D model (2026-11-03)

Branch `feature/model-analyses`. No golden or output file changed: every
bundled template saves, runs and exports as before.

- Added `tests/test_model_raycast.py` (12 tests), `tests/test_model_equipment.py`
  (8 tests), `tests/test_design_checks.py` (10 tests) and
  `tests/gui/test_design_checks_page.py`.
- Changed one expectation: `tests/gui/test_reports_and_settings.py`'s
  `test_every_export_is_listed_never_written_at_first` counts 17 exports,
  not 14, and lists the three added: "Design checks", "Model analyses"
  and "Re-entry estimate".
- Changed one expectation: `tests/gui/test_workspace.py`'s Run area holds
  the new Design Checks tab after Budget.
- Changed `tests/test_config.py`: the new parameter area `analyses` maps
  to its page, `docs/models/model-analyses.md`, and its one parameter,
  `analyses.observer_sun_depression_deg`, to the test that sets it
  (`tests/test_run_analyses.py`); the area `reentry` to
  `docs/models/reentry.md` and its three parameters to
  `tests/test_reentry.py`. Nothing removed.
- Changed `tests/gui/test_home.py`: Home shows 32 template cards, not 31,
  and the filter's count reads "2 of 32" (template 32 added).
- Changed my own `tests/test_design_checks.py` test of the templates:
  template 32 raises its two findings on purpose; every other template
  none.
- Added `tests/test_template_claims.py::test_32_*` (two tests), and
  template 32's golden file and scenario hash (`tests/golden/`,
  `tests/data/scenario_hashes.json`). No other golden file or hash
  changed.
- After review: template 32's golden file re-recorded once. Array
  shading no longer casts rays in umbra, so the cells' shaded fraction
  there is 0 (it was 0.0078 at six samples); the power, which is zero in
  umbra, does not change. No other golden file changed.
- Added after review: `tests/test_reentry.py`'s tests of a part that
  cannot be built (the estimate and the design checks refuse the model)
  and of a mesh part's material read from the scenario's folder;
  `tests/test_run_analyses.py`'s test of no rays in umbra and the nearest
  sample; `tests/test_design_checks.py`'s test that an unchanged
  spacecraft is not checked again; `tests/test_disturbance_torques.py`'s
  test that a segmented run sizes the wheels on the whole run.

## The 3D model editor's Equipment and Stowed tabs (2026-11-04)

Branch `feature/model-editor-equipment`. No test removed or changed, no
golden or output file changed.

- Added to `tests/gui/test_model_editor.py`, six tests:
  - the cone geometry (apex, slant length, half-angle, a field of view
    wider than 180 deg);
  - equipment added, edited, drawn and deleted;
  - a device's mount edited and applied back;
  - a stowed pose given, shown and taken away;
  - a part rename that follows its references, and a guarded delete;
  - the spacecraft editor keeping the RF antenna's mount and taking the
    devices' mounts.

## The rest of the model in the 3D model editor (2026-11-04)

Branch `feature/model-editor-properties`. No test removed or changed, no
golden or output file changed; `docs/images/model_editor.png`
re-captured (seven tabs, the 3D view at its full height).

- Added to `tests/gui/test_model_editor.py`, four tests:
  - the part form's material, maturity and subsystem;
  - the model's own materials: values, the erosion yield's unit, a
    rename that follows its users, a delete refused while in use, and
    a library name refused;
  - a face's own properties written, with comma decimals, a value out
    of range refused, and cleared;
  - the mass budget and a box and a profile launcher envelope edited
    and validated, then taken away.

## IDM-CIC import (2026-11-04)

Branch `feature/idm-cic-design`. No test removed or changed, no golden or
output file changed; `docs/images/idm_import.png` added (the import
dialog on the synthetic model).

- Added `tests/data/idm/demosat/model.xml`: a hand-written, synthetic
  model in the IDM-CIC layout (made-up names and values, nothing from
  IDM-CIC's examples), zipped into an `.idm` at test time by
  `tests/idm_fixtures.py`.
- Added `tests/test_idm_reader.py`, eight tests: values (decimal commas,
  exponents, booleans, colours, dates); the archive (byte-order mark, any
  case, backslash names); refusals (no file, not a ZIP, no model.xml, not
  XML, a document type, another root); the object graph; all twelve
  rotation orders and both transformation orders; elements and where
  they are mounted; placement through assemblies, configurations and
  tank fillings; shape volumes against closed forms.
- Added `tests/test_idm_import.py`, nine tests: positions and the centre
  of mass against hand calculations; configurations, optional units and
  stowed poses; the merged model's mass properties; the import record and
  fields written only when set; re-import (update, keep an edit, follow a
  rename, flag what is gone, the pre-run warning); a gone mesh part kept;
  an unsupported version; names; the `idm-info` and `idm-import` commands.
- Added `tests/gui/test_idm_import_dialog.py`, four tests: the dialog's
  choices and preview; a damaged file refused; the 3D model editor's
  import and re-import, and the scenario editor keeping the record; a
  duplicated imported part made the user's own.

## The 3D model editor as a window of its own (2026-11-04)

Branch `fix/model-editor-window`. No test removed, no assertion
weakened, no golden or output file changed. The editor is now shown with
`show_window()` (not modal) and applied on its `accepted` signal, instead
of `exec()`, so three tests reach it differently:

| Test | Before | Now |
|---|---|---|
| `tests/gui/test_model_editor.py::test_the_equipment_tab_mounts_reach_the_spacecraft_editor` and the other tests of that file that open it from a spacecraft dialog | patched `ModelEditorDialog.exec` to edit, then return Accepted | patches `ModelEditorDialog.show_window` to edit, then call `accept()` (OK) |
| `tests/gui/test_scenario_tree.py::test_a_change_made_elsewhere_rebuilds_the_page` | patched `exec` to return Accepted | patches `show_window` to call `accept()` |
| `tests/gui/test_workspace.py` (`_accept_the_model_editor`, used by three tests) | patched `exec` to record the name and return Accepted | patches `show_window` to record the name and call `accept()` |

The assertions on what OK applies are unchanged.

- Added `tests/gui/test_model_editor_window.py`, eight tests: the editor
  is a top-level, non-modal window with no transient parent and
  minimise and maximise buttons, one per spacecraft; OK applies to the
  spacecraft as it is then (renamed and edited meanwhile); OK for a
  removed spacecraft keeps the window open; closing an edited editor
  asks first; File › New asks about an edited editor; a spacecraft page
  opens the same editor; a spacecraft dialog does not close under its
  open editor; nothing is written into the built-in templates' folder or
  for an unsaved scenario, and a Save As while the editor is open lets it
  write.
- Added `tests/test_vizard_battery_panel.py`: the Vizard battery panel's
  unit is Wh, and its bridge republishes a 700 Wh battery's level and
  capacity in watt-hours.
- Added `tests/test_idm_import.py::test_an_import_that_fails_changes_nothing`:
  with the meshes file refused, the import raises and leaves the
  spacecraft, its model object and the import records as they were.

## CCSDS orbit files in the app (2026-11-04)

Branch `feature/ccsds-gui`. No test removed; no golden or output file
changed. One test changed what it expects, because the app has two more
exports:

| Test | Before | Now |
|---|---|---|
| `tests/gui/test_reports_and_settings.py::test_every_export_is_listed_never_written_at_first` | 17 exports, the names listed | 19, with "Starting orbits" and "Ephemeris" (the CCSDS exports) |

Every other assertion of it is unchanged: each row filled in, none
written yet on a new machine.

- Added `tests/test_ccsds_files.py`, six tests of the module the command
  line and the app share: an OPM read as a Cartesian state at its epoch;
  an OMM read as its TLE; a message for another body, or too large,
  refused; the import record (path, SHA-256, values) in a scenario that
  validates; a TLE spacecraft's OMM that conforms; a run's OEMs skipping
  a spacecraft with no state and following the stride.
- Added `tests/gui/test_ccsds_gui.py`, ten tests: an OPM at the scenario
  epoch sets the Cartesian state; an OPM at another epoch asks, and
  Cancel changes nothing while Yes moves the epoch; an OMM sets the TLE
  and a broken file changes nothing; a spacecraft dialog hands on the
  import record under its final name; an import on a spacecraft page
  reaches the scenario (epoch, orbit, record); Export Orbits as CCSDS
  writes conforming OPMs (needs Basilisk); the check dialog lists each
  issue; the OEM options keep the 8 states the interpolation needs; the
  shown run exports a conforming OEM; Reports › Exports lists both
  exports.

## More windows of their own (2026-11-05)

On the release branch `release/2.2.0`. No test removed, no assertion
weakened, no golden or output file changed. The 3D model editor's
`show_window()` moved to `widgets.show_window()`; the editor's tests pass
unchanged.

- Added `tests/gui/test_own_windows.py`, seven tests: the user manual,
  Reference data, File › Change History, a CCSDS check, a run's full
  record and Compare's input differences each open as a top-level,
  non-modal window with no transient parent that does not keep the
  application running; the manual and a scenario's change history are
  reused, another scenario's history replaces it; the windows close with
  the main window, and a floating panel does not.

One existing test reaches the input differences differently:

| Test | Before | Now |
|---|---|---|
| `tests/gui/test_run_comparison.py::test_the_input_differences_name_the_changed_fields` | patched `QDialog.exec` to record the title of the dialog the button opened | the button's window (`input_differences_window`) is visible, titled "Input differences" and not modal, and its table names the changed field |

The assertion on the differences themselves is unchanged.

## IDM-CIC power budget (2026-11-05)

No test removed, no assertion weakened, no golden or output file changed.
Added `tests/test_idm_power.py` (11 tests) and
`tests/gui/test_idm_power_gui.py` (4 tests) on the new synthetic fixture
`tests/data/idm/powersat`.

One existing test's stand-in for the 3D model editor gained the editor's
new method:

| Test | Before | Now |
|---|---|---|
| `tests/gui/test_idm_devices_gui.py::_editor_result` | a stand-in with `model`, `devices`, `import_record` and `device_import` | also `power_import` (None: no power budget values chosen), which the spacecraft list now asks the editor for |

## IDM-CIC properties as device and battery values (2026-11-05)

No test removed, no assertion weakened, no golden or output file changed
beyond the one below. The synthetic fixture `tests/data/idm/powersat`
gained properties on five equipment (its power modes and panel are
unchanged, and `tests/test_idm_power.py` passes unchanged).

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/test_idm_devices.py::test_by_default_only_what_can_run_is_added` | a battery's reason contains "capacity is not in the file" | contains "the file has no capacity field" | The reason now also says a mapped capacity property can set the power budget's battery; the file still has no capacity field of its own |

## IDM-CIC thrusters to the 3D model (2026-11-06)

No test removed, no assertion weakened, no fixture or golden file
changed. A thruster's plume cone now gives its direction, and a thruster
is added (to the 3D model's equipment, decision IDM-32) instead of being
listed only, so four tests that checked the old behaviour now check the
new one:

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/test_idm_device_axes.py::test_the_axes_are_read_from_the_shapes` | "Thruster 2" has no model axis, no source and no angle | its axis is +z (against the plume), from "the plume cone 'Plume'", full angle 2 atan(0.1 / 0.2), starting at (0, 0, -0.3) m; the star tracker has a start and the rod none | A thruster's cone is now read as its plume; each value is worked out by hand in the docstring |
| `tests/test_idm_device_axes.py::test_the_model_s_axis_is_the_default_choice` | "Thruster 2": "+z" | "Thruster 2": "model" | Its plume cone shows its direction |
| `tests/test_idm_device_axes.py::test_a_cone_s_axis_is_read_from_a_primitive_and_from_a_mesh` | `_cone_axis` returns (vector, angle) | it returns (vector, angle, start), and each start is checked: the primitive's apex, a mesh cone's narrow end at z = 0 and at z = h | The start is where a thruster sits |
| `tests/test_idm_devices.py::test_by_default_only_what_can_run_is_added` | a thruster's reason contains "direction and thrust are not in the file" | without a plume cone it contains "no plume cone"; with one there is no reason (it is added) | A thruster is added when its direction is known; the set of devices added by default for devicesat is unchanged (its thruster has no shapes) |

## The JSON page as a code editor (2026-11-06)

No test removed, no assertion weakened, no golden or output file
changed. The JSON page's text box became a code editor whose highlighted
regions include the current line, the matched bracket and each problem's
underline, so one test that counted them now checks what they mark:

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/gui/test_json_view.py::test_text_that_is_not_json_is_marked_and_blocks_the_run` | exactly one extra selection while the text is broken, none once fixed | the error line is 2 and the one problem marked is the parser's reason ("Expecting ':' delimiter") on that line; once fixed, no error line and no such mark | The editor now also draws the current line and the matched bracket as extra selections, and underlines the error's place; the test checks the error's line and place instead of a count |

## Network use through one gateway (2026-11-09)

No test removed, no assertion weakened, no golden or output file
changed. The downloads now open their URL through `network.open_url`,
so the modules no longer import `urllib.request` themselves; the tests
that fake a download patch the same `urlopen`, by its module instead of
through each downloading module:

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/test_spaceweather.py` (9 tests), `tests/test_small_bodies.py` (2), `tests/test_gaseous_attenuation.py` (2), `tests/gui/test_vizard_launcher.py` (13) | `monkeypatch.setattr(sw.urllib.request, "urlopen", ...)` (and `sb.`, `gases.`, `vizard_launcher.`) | `monkeypatch.setattr(urllib.request, "urlopen", ...)` | The same function is replaced; only the path to it changed |
| `tests/gui/test_vizard_launcher.py::test_a_cancelled_or_oversized_download_leaves_no_partial_file` | the download folder is empty afterwards | the download folder holds nothing but `.spacemissionstudio` | The test's home folder is that folder (`conftest.py`), so the network log written there is not a partial download; no `.part` or zip file may remain, as before |

## Hash-checked installer packages (2026-11-09)

No test removed, no assertion weakened, no golden or output file
changed. The installers now install with the pins' SHA-256
(`packaging/constraints-hashes.txt`, generated from `constraints.txt`):

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/test_dependencies.py::test_the_release_constraints_pin_every_dependency_the_installers_use` | `install.sh`, `install.ps1`, `bundle_python.py` and the CI workflow name `constraints.txt` | `install.sh`, `install.ps1` and the CI workflow name `constraints.txt` (the vendored Basilisk step and CI's editable install); `install.sh`, `install.ps1` and `bundle_python.py` name `constraints-hashes.txt` | `bundle_python.py` installs from the hashed file only; the hashed file is checked against `constraints.txt` in `tests/test_hashed_installs.py`, so the check is stricter, not weaker |

## No Vizard download, and the 3D view (2026-11-09)

The Vizard download and the automatic search for Vizard are removed (AVS
Lab's build has Unity Analytics on; the user's decision), so their tests
are removed with them. No other assertion is weakened; no golden or
output file changed.

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/gui/test_vizard_launcher.py`: 19 `test_fetch_vizard_*`, `test_vizard_fetch_worker_*` and `test_a_cancelled_or_oversized_download_leaves_no_partial_file`, `test_download_url_for_platform_covers_windows_and_linux` | the download, its worker, checksum record and zip guard | removed | the code they test is removed |
| `tests/gui/test_vizard_launcher.py`: `test_search_*` (3), `test_find_returns_none_with_no_remembered_path_and_nothing_on_disk`, `test_remembered_path_that_no_longer_exists_falls_back_to_search` | Vizard found in Desktop, Downloads or home | removed; `test_nothing_is_found_unless_the_user_chose_it` and `test_a_copy_the_former_download_left_is_never_started` | the search is removed: only the user's choice is used |
| `tests/gui/test_main_window.py`: `test_fetch_vizard_with_progress_success_remembers_and_returns_the_path`, `test_fetch_vizard_with_progress_failure_shows_error_and_returns_none` | the download's progress dialog | removed; `test_the_vizard_not_found_dialog_offers_the_3d_view_and_no_download` | the download is removed |
| `tests/gui/test_main_window.py::test_locate_vizard_dismissed_returns_none` | docstring names "Download Vizard" | names "Open the 3D View" | the button's name; the assertion is unchanged |
| `tests/test_network.py::test_every_download_is_a_purpose_with_https_hosts` | the purposes include `vizard` | they do not | the purpose is removed |
| `tests/gui/test_workspace.py::test_the_areas_and_what_they_hold` | Results tabs: Overview, Plots, Dashboard, Output, Compare | 3D View after Plots | the new tab; the other tabs and their order are unchanged |

## The repository renamed (2026-11-10)

The repository is now `0h3xn4/basilisk_space-mission-studio`, and the
`.deb`'s `Homepage` and `copyright` source name it. No test removed, no
assertion weakened, no golden or output file changed:

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/test_dependencies.py::test_the_debian_copyright_file_names_each_bundled_part_and_its_licence` (the `.deb`'s `copyright` header and `control` fields) | `Source:` and `Homepage:` are `https://github.com/0h3xn4/basilisk-SpaceMissionStudio` | `https://github.com/0h3xn4/basilisk_space-mission-studio` | The repository's new address; the same fields are checked, as strictly |

## Landing page at start-up (2026-11-10)

The window now starts on Home with no scenario open (the owner's
decision): the work areas show an empty state, the scenario's commands are
disabled and no earlier run is listed until a scenario is opened, which
then lists its own earlier runs. Tests that work on a scenario now open
one first, through **New Scenario** (`on_new()`) or by opening a file;
the tests of start-up itself use a window with nothing open. No assertion
is weakened or removed, no test skipped; no golden or output file changed.
The new behaviour is tested in `tests/gui/test_landing_page.py` (8 tests).

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/gui/test_main_window.py`: the `window` fixture (every test using it) | `MainWindow(...)` as it starts | `MainWindow(...)` then `on_new()`; a new fixture `unopened_window` is the window as it starts | The tests edit, save and run a scenario: one must be open now |
| `tests/gui/test_main_window.py::test_initial_title_is_untitled` | the start-up title is "SpaceMissionStudio -- untitled" | the title after New Scenario is "SpaceMissionStudio -- untitled" (same assertion, through the fixture) | At start the title is "no scenario open" (`test_landing_page.py::test_the_window_starts_on_home_with_nothing_open`); "untitled" is a new scenario's |
| `tests/gui/test_main_window.py::test_window_starts_on_load_scenario_tab` | `window` fixture | `unopened_window` fixture | It tests start-up: the window as it starts |
| `tests/gui/test_main_window.py`: `test_choosing_a_template_with_unsaved_changes_prompts_first`, `test_choosing_a_customized_scenario_with_unsaved_changes_prompts_first`, `test_customized_scenario_that_fails_validation_shows_error_not_crash` | the window was on Home when the template was chosen, because it started there | `window.shell.show_area("home")` before the template is chosen | The fixture's New Scenario shows the Scenario area; a template is chosen on Home. The assertion (still on Home after Cancel or an error) is unchanged |
| `tests/gui/test_shell.py`: the `window` fixture | `MainWindow(...)` as it starts | `MainWindow(...)` then `on_new()`; a new fixture `unopened_window` is the window as it starts | `test_the_save_button_shows_the_save_state_and_saves` and `test_the_window_title_bar_name_elides_rather_than_widening_the_window` need a scenario |
| `tests/gui/test_shell.py`: `test_a_new_window_opens_on_home_and_a_template_opens_the_scenario`, `test_the_breadcrumbs_say_where_the_window_is` | `window` fixture | `unopened_window` fixture | They test start-up (Home, its breadcrumb) and then open a template themselves |
| `tests/gui/test_undo_history.py`: the `window` fixture | `MainWindow(...)` as it starts | then `on_new()` | Undo and Redo are disabled while no scenario is open |
| `tests/test_history.py`: `test_undo_and_redo_name_the_edit_they_change_back`, `test_the_history_view_shows_the_saves_newest_first` | the window as it starts | `window.on_new()` after it is made | Undo, Redo and Change History are disabled while no scenario is open; the rest of each test is unchanged |
| `tests/gui/test_messages.py::test_confirmations_name_the_object_and_the_consequence` | the window as it starts | `window.on_new()` after it is made | Nothing open has no unsaved changes to ask about |
| `tests/gui/test_keyboard_cursor.py::test_alt_backspace_clears_the_time_cursor_in_the_window` | the window as it starts | `window.on_new()` after it is made | Undo (whose key competes with Alt+Backspace) and Clear Time Cursor are disabled while no scenario is open |
| `tests/gui/test_command_palette.py::test_the_palette_shows_a_series_of_the_result` | the window as it starts | `window.on_new()` after it is made | The palette offers no series while no scenario is open |
| `tests/gui/test_panels.py::test_a_keyboard_only_walk_of_the_shell` | the window as it starts | `window.on_new()` first | With nothing open the Problems panel is empty, so Ctrl+J has no row to put the focus on; the walk is of a window at work |
| `tests/gui/test_compare_tab.py::test_runs_of_an_earlier_session_are_listed_and_read_back_when_ticked` | the saved runs are listed at start | the saved runs are listed once their scenario ("demo", a template saved under that name) is opened | Earlier runs come back with their scenario only (`docs/DECISIONS.md`); the rest of the test is unchanged |
| `tests/gui/test_run_record.py::test_history_lists_earlier_runs_read_in_a_worker` | the saved run is listed at start | the saved run is listed once its scenario ("yesterday", template 01 under that name) is opened | As above; the worker-thread read and the entry's fields are asserted as before |

## Vizard removed (2026-11-10)

The owner wanted no trace of Vizard left in SpaceMissionStudio: the
playback files, the live stream, starting a Vizard, the scenario's Vizard
fields, the settings, the Run page's options, the CLI's `--vizard-*`
options and the Vizard-only messages of the controllers are removed.
Tests of what was removed go with it; the other assertions of a mixed
test stay. Nothing that feeds a result changed: `tests/test_golden_outputs.py`
passes with the golden files unchanged.

Removed with the code they tested (46 test functions):

| File | Tests | What they tested |
|---|---|---|
| `tests/test_vizard.py` | 6 (7 cases) | `enable_vizard`: a station-keeping save file, the panels' storage lists kept alive, a ground station, the comms-pointing panels, trail and ground tracks, the ground station's cone |
| `tests/test_vizard_battery_panel.py` | 1 | the battery panel in watt-hours |
| `tests/test_vizard_fuel_tank_panel.py` | 5 | the fuel tank's panel and its label, a second run's settings, an unwritable save folder |
| `tests/test_vizard_labels.py` | 9 | the panels' label widths and the slant-range geometry of the access label |
| `tests/test_vizard_roe_panels.py` | 4 | an ROE follower's panels, their labels and gauge scales |
| `tests/gui/test_vizard_dialog.py` | 11 | the Vizard options form |
| `tests/gui/test_vizard_launcher.py` | 10 | the Vizard the user chose, starting it, its playback file name |
| `tests/data/vizard_station_keeping_crash_regression.json` | - | the scenario `test_vizard.py` ran |

Removed from mixed files, the rest of each file unchanged:

| Test | Why |
|---|---|
| `tests/gui/test_main_window.py`: `test_configure_vizard_sets_request`, `test_configure_vizard_cancel_leaves_request_unchanged`, the 18 `test_launch_vizard_*`, `test_locate_vizard_*`, `test_the_vizard_not_found_dialog_offers_the_3d_view_and_no_download` and `test_run_*vizard*` tests, `test_results_offer_the_last_runs_vizard_file_and_open_it`, `test_no_vizard_button_when_the_run_wrote_no_file` (24), with the helpers `_FakeVizardProcess` and `_click_message_box_button` | The Vizard options, Launch Vizard and Open in Vizard are removed |
| `tests/gui/test_reports_and_settings.py::test_the_vizard_location_is_browsed_and_cleared` and the `vizard_settings` fixture | Settings › Vizard is removed |
| `tests/gui/test_run_page.py::test_the_vizard_options_apply_as_they_are_edited` | The Run page's Vizard section is removed |
| `tests/gui/test_spacecraft_editor.py`: `test_dialog_defaults_to_no_vizard_model`, `test_dialog_builds_vizard_model_when_group_checked`, `test_dialog_vizard_model_checked_but_blank_path_is_none`, `test_dialog_round_trips_vizard_model` | The spacecraft's Vizard model page is removed |
| `tests/gui/test_input_borders.py::test_every_input_box_has_a_visible_border[vizard]` | The Vizard dialog is removed; the other dialogs are checked as before |
| `tests/test_cli.py`: `test_run_rejects_both_vizard_flags_at_once`, `test_run_parses_vizard_camera_and_orbit_line_flags`, `test_run_vizard_camera_target_defaults_to_none`, `test_run_parses_vizard_trail_and_ground_track_flags` | The `--vizard-*` options are removed |
| `tests/test_comms_pointing.py`: `test_mode_cmd_out_msg_mirrors_mode_log_in_the_1_2_vizard_convention`, `test_pointing_error_out_msg_matches_pointing_error_deg_log`, `test_link_status_cmd_out_msg_reports_no_link_without_rf_link_config`, `test_link_status_cmd_out_msg_tracks_a_real_link_budget_margin_sign`, `test_link_status_cmd_out_msg_uses_the_projects_required_margin` | The arbitrator's three messages fed only Vizard's badges; its mode and pointing-error logs, which the results read, are tested as before |
| `tests/test_orbit_maintenance.py`: `test_station_keeping_dv_budget_is_tsiolkovsky_closed_form`, `test_phasing_keeping_dv_budget_is_passed_through_from_constructor` | The delta-V budget was only the scale of a Vizard gauge |
| `tests/test_propellant_bookkeeping.py`: the three `test_total_delta_v_budget_*` | `total_delta_v_budget` only scaled that gauge and is removed; `apply_propellant_burn`, which runs the burns, is tested as before |
| `tests/test_model3d_engine.py`: `test_vizard_copy_is_written_in_vizards_axes`, `test_service_hands_vizard_the_model_next_to_the_save_file` | The Vizard copy of a 3D model is removed; the model's `.obj` export is tested as before |
| `tests/test_scenario_schema.py`: `test_blank_vizard_model_path_rejected`, `test_vizard_model_vectors_require_3_elements` (3 cases), `test_vizard_model_path_round_trips_through_json` | The fields are removed; that old files still open is tested in `tests/test_migrations.py` |

Changed:

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/gui/test_main_window.py::test_run_passes_vizard_request_to_worker` | the stored Vizard request reaches the run worker | renamed `test_run_passes_the_scenario_folder_to_worker`: the scenario file's folder reaches the worker as `model_base_dir` | The request carried that folder; it is now its own argument, so the model analyses read meshes from the same place |
| `tests/gui/test_main_window.py`: `test_run_passes_live_flag_from_action_to_worker`, `test_run_with_mission_sequence_ignores_live_flag_and_shows_mission_output` | the spy takes `vizard_request` | it takes `model_base_dir` | `RunWorker`'s signature; the assertions are unchanged |
| `tests/gui/test_main_window.py::test_toolbar_actions_are_all_visible` | Launch Vizard's button and the Run page's Vizard section are visible | not asserted | Both are removed; the other buttons are checked as before |
| `tests/gui/test_reports_and_settings.py::test_every_export_is_listed_never_written_at_first` | 19 exports, "Vizard playback" among them | 18, without it | The export is removed |
| `tests/gui/test_reports_and_settings.py::test_a_row_opens_the_view_that_makes_it` | the `vizard_file` row opens Run | no such row | As above; the four other rows are checked |
| `tests/gui/test_results_widget.py::test_the_shown_run_exports_as_a_reproduction_bundle`, `tests/test_reproduction.py::test_a_bundle_carries_the_files_its_scenario_refers_to` | the file the scenario refers to is a Vizard model | it is a 3D model's mesh (`spacecraft[sat-1].model.meshes[0]`) | The field is removed; the bundle copies a mesh the same way, and is asserted as strictly |
| `tests/gui/test_run_page.py::test_the_segmented_control_and_the_mode_follow_each_other` | the Vizard section hidden in Monte Carlo mode, shown in SIL mode | not asserted | The section is removed |
| `tests/gui/test_run_worker.py` (the fake service) | takes `vizard_request` | takes `model_base_dir` | `SimulationService`'s signature |
| `tests/gui/test_shell_reachability.py` | every row of the plan's §5.2 has a check | the four rows that name Vizard (Run › Vizard Configuration…, Run › Launch Vizard, Toolbar row 2, `VizardDialog`) are left out of both the plan's rows and the checks (`_REMOVED_SINCE`) | The plan is a record and is not edited. Check Reference Data, also in Toolbar row 2, keeps its own row and check |
| `tests/gui/test_template_wizard.py::test_every_wizard_offers_every_setting_of_its_template` | the Vizard model's settings were exempt | no exemption | The settings are removed: the check is stricter |
| `tests/gui/test_tree_sections.py`: the orbit-only tab list, `test_a_tab_node_shows_its_tab_without_a_tab_bar`, `test_a_problem_in_another_tab_moves_the_tree_there`, `test_an_edit_in_a_section_built_later_reaches_the_scenario` | the Vizard model tab, its offset field and a problem on it | Budget (AD10): its tab, `propellant_budget` and its mission duration | The tab is removed; another later-built tab is used, with the same assertions |
| `tests/gui/test_wheel_in_dialogs.py::test_mouse_wheel_changes_nothing` | every dialog but the Vizard one | every dialog | The Vizard dialog is removed |
| `tests/gui/test_workspace.py::test_the_areas_and_what_they_hold`, `tests/gui/test_landing_page.py::test_the_scenario_commands_are_disabled_until_a_scenario_is_open` | the spacecraft's "Vizard model" node; `run.vizard_config` disabled | without them | The page and the command are removed |
| `tests/test_comms_pointing.py` (`_run_comms_pointing`) | passed `rf_link`, `ground_station_config`, `scenario` and recorded the three badge messages | does not | Only the removed tests used them |
| `tests/test_constants.py::test_every_analysis_takes_the_one_set` | g0 is `total_delta_v_budget`'s default | it is `apply_propellant_burn`'s | The function is removed; the same constant is checked in the same module |
| `tests/test_orbit_maintenance.py::test_station_keeping_publishes_delta_v_message_after_update` | the delta-V message's level and capacity | renamed `test_station_keeping_burns_once_the_smoothing_window_is_full`: the cumulative delta-V is above zero | The message is removed; the burn it showed is asserted directly |
| `tests/test_orbit_maintenance.py::test_phasing_keeping_publishes_rtn_separation_and_delta_v_messages` | the three separation gauges (clamped) and the delta-V gauge, and the signed `last*Km` values | renamed `test_phasing_keeping_records_the_signed_rtn_separation`: the signed values, as before | The gauges are removed; the values the results read are asserted as before |
| `tests/test_orbit_maintenance.py::test_phasing_keeping_rtn_separation_is_unclamped_when_within_capacity` | the gauges' levels against the geometry | renamed `test_phasing_keeping_on_target_follower_reads_its_target_separation`: `lastTransverseKm`, `lastRadialKm`, `lastNormalKm` and the target against the same geometry and tolerances | As above |
| `tests/test_formation_control.py::test_no_thrust_in_eclipse_and_none_without_propellant` | the bridge is built with `dv_budget_mps=10.0` | without it | The argument fed only a Vizard gauge and is removed; the assertions are unchanged |
| `tests/test_long_run.py::test_the_vizard_view_and_phasing_keeping_are_refused` | a split run with Vizard is refused; without it allowed | renamed `test_a_plain_long_run_can_be_split`: allowed | The refusal is removed |
| `tests/test_idm_origin.py::test_moving_the_origin_moves_every_position_from_b_and_nothing_else` | the Vizard model's offset moves too | not set, not in the list of what moved | The field is removed; every other position is asserted as before |
| `tests/test_temp_folders.py`: `test_each_folder_is_named_after_its_process`, `test_a_folder_removed_at_exit_is_registered_for_it`, `test_only_the_folders_left_behind_are_removed` | Vizard's model folder kind | the icons' and the model view's kinds | The kind is removed; the same rules are checked on kinds that remain |
| Docstrings of `tests/test_formation.py`, `tests/test_mtb_dipole_result_series.py`, `tests/test_orbit_maintenance_j2_regression.py`, `tests/test_series_names.py`, `tests/test_template_claims.py`, `tests/test_run_page.py`, `tests/gui/test_spacecraft_editor.py`, `tests/gui/test_reports_and_settings.py`, `tests/test_model3d_engine.py`, `tests/test_reproduction.py` | named Vizard | do not | Text only |

Added:

- `tests/test_migrations.py`: `test_a_file_with_the_retired_fields_opens_and_says_what_was_dropped`
  (template 28 with the five retired fields opens as the template, each
  field is in the file's record as removed, and the file saved again has
  none), `test_the_retired_fields_are_dropped_after_the_version_steps`
  (a schema 1 file), `test_a_stored_run_record_with_the_retired_fields_still_opens`
  (the v4 bundle's `scenario_as_run.json`, from the file and from its dict).
- `tests/test_cli.py::test_run_rejects_the_removed_vizard_flags` (6
  cases): `run` refuses each former option with argparse's usage error.
- `tests/gui/test_main_window.py::test_nothing_in_the_window_names_vizard`:
  no command, action, object name, text or tooltip of the window.
- `tests/test_model3d_engine.py::test_the_model_analyses_read_meshes_from_the_folder_given`:
  the folder given to `SimulationService`, else the scenario file's.

Golden and output files: `tests/data/scenario_hashes.json` re-recorded
for all 32 templates (their files lose the retired fields; templates 01,
04, 06, 10, 11, 15 and 28 also their descriptions' Vizard sentences). No
golden output file changed.

## The 3D View as a renderer (2026-11-10)

Results › 3D View is now drawn by three.js instead of plotly.js
(`docs/DECISIONS.md`). Tests that read the plotly page's traces now read
the page's state (`MV.state()`), and the payload test reads the new data
format; every behaviour asserted before is still asserted (empty state,
the run drawn, playback and the cursor both ways, Follow at true size with
its axes from the attitude, colours from the theme). Two assertions
changed with the behaviour, as the owner's request for a renderer asks:
Follow no longer hides the Earth and the paths, and the payload no longer
carries the colours (they come from `MV.setStyle`). No test was skipped or
removed. New: 9 tests in `tests/gui/test_mission_view.py` (textures,
overlay time, Earth-fixed view, two instrument views, the Show menu,
station line of sight, reduced quality, theme change) and 6 in
`tests/test_scene3d.py`; 3 more paths in the `.deb` copyright test.

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/gui/test_mission_view.py::test_the_run_is_drawn_in_the_app_s_own_page` | the plotly page holds 3 + 3 + 4 traces; the page is a local file | the page's state: ready, 300 frames, Whole orbit, the spacecraft with path, trail, axes, arrows, enlarged; the Moon; WebGL 2; the page is the package's `mission_view.html`; the View list starts Whole orbit, Follow, Earth-fixed; slider, speed and note as before | No plotly traces any more; the same things are checked in the new page |
| `tests/gui/test_mission_view.py::test_following_a_spacecraft_shows_it_at_true_size_with_its_axes` | Follow: the Earth's and the path's traces hidden, the axis trace shown, x_B about -x_N at half an orbit | Follow: the spacecraft at the origin (within 1e-9 km, on four frames), scale 1, axes shown, x_B about -x_N (same tolerance), the origin at its position, the overlay's altitude and speed | A renderer shows the Earth behind the followed spacecraft (the floating origin keeps it precise); the axis direction is asserted as before |
| `tests/gui/test_mission_view.py::test_the_payload_takes_its_colours_from_the_theme` | renamed `test_the_page_data_and_style_come_from_the_scene_and_the_theme`; `scene_payload(scene, mode)["style"]` holds `bg.surface` and the Earth colour scale; the albedo grid 37 x 73 | `scene_payload(scene)` holds positions in km (same assertion), corner normals and linear colours, the stations' line of sight, the epoch; `mission_view_style(mode)` holds the categorical palette, the axis colours, the accent and caution for cones and the theme's surfaces and text, in both themes | The style is sent apart from the scene (a theme change restyles without reloading); the Earth is a texture, not an albedo mesh |
| `tests/gui/test_mission_view.py::test_without_a_run_the_view_says_what_to_do` | the play button and slider disabled | also the new Show button | One more control |
| `tests/gui/test_mission_view.py::test_the_run_is_drawn_in_the_app_s_own_page` (page path) | the page's local path compared as a string | compared as a `Path` | On Windows Qt gives the path with `/`, `str(PAGE)` has `\\`: the same file; found by the Windows CI job |
| `tests/gui/test_theme.py::test_every_icon_the_app_uses_is_bundled_with_its_licence` | the toolbar and step icons and the style sheet's glyphs | also every icon the GUI code names with `icon("...")` | Stricter: the Vizard removal deleted `sliders-horizontal.svg`, which the 3D View's Show button still used, and no test noticed (the button had no icon); the icon is restored |

## A menu bar again (2026-11-12)

The window has a menu bar again (`gui/menu_bar.py`), from the action
registry; the owner asked for one. One test asserted its absence. New:
`tests/gui/test_menu_bar.py` (14 tests: the menus, every command in one
menu, the items' state, Edit > Settings, hiding the menu bar, Open
Recent, the drop-down lists, optional reference files). No test was
skipped or removed.

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/gui/test_shell_reachability.py::test_the_menu_bar_is_gone_and_every_command_is_on_the_window` | renamed `test_the_menu_bar_holds_the_commands_and_every_command_is_on_the_window`; the window had no menu bar, or an empty one | the menu bar holds File, Edit, View, Go, Run, Tools, Help; no toolbar, and every command's action is on the window, as before | The menu bar is back by the owner's request; the shortcuts must still work with it hidden, so the window check stays |
| `tests/gui/test_workspace.py::test_the_view_analyses_and_tools_commands` | the View commands' labels, in order | the same, with "Menu Bar" before "Reset Layout" | A new View command, View > Menu Bar |
| `tests/gui/test_design_rules.py::test_the_shortcut_table_matches_the_registry` | unchanged | unchanged; `docs/DESIGN.md`'s table gained Edit > Settings... (`Ctrl+,`) | A new command with a shortcut |

## The orbit-type switch as tables (2026-11-12)

`OrbitSwitchDialog` and `ask_orbit_switch` take the orbits (`OrbitIC`)
instead of their one-line descriptions, and show each as a table of
values. Two tests changed how they hand the orbits over; every assertion
is kept. New: `test_the_question_shows_each_orbit_as_a_table_of_values`
and `tests/gui/test_readable_values.py` (4 tests).

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/gui/test_orbit_switch.py` (the `answer` fixture) | recorded the strings it was asked with | records `describe_orbit` of the orbits it is asked with, the same strings | The question now receives the orbits |
| `tests/gui/test_orbit_switch.py::test_switching_to_a_tle_says_why_it_is_not_converted` | the converted orbit was `""` | it is `None` | No conversion is no orbit, not an empty text |
| `tests/gui/test_orbit_switch.py::test_the_question_offers_convert_only_when_there_is_a_conversion` | the dialog made with strings ("a ...", "r ...") | made with an orbit of classical elements and the converted Cartesian state | The dialog's arguments are orbits |

## Calm by default (2026-11-12)

Home puts the Inspector, Calculation and Problems panels aside, card
buttons show on the card picked or pointed at, a card's description
folds, and the status bar shows only what needs attention. Tests that
assumed the panels on Home or every status entry shown now leave Home, or
turn on View > Status Bar: All Details, before they look; every check is
kept. New tests are in `tests/gui/test_calm_home.py`.

| Test | Before | Now | Why |
|---|---|---|---|
| `test_panels.py::test_a_new_window_on_a_small_screen_starts_without_the_inspector` | checked the Inspector on Home | checks it in the Scenario area | Home puts the panels aside |
| `test_panels.py::test_ctrl_i_shows_and_hides_the_inspector` | started on Home | starts in the Scenario area | the same |
| `test_panels.py::test_a_keyboard_only_walk_of_the_shell` | the Problems table and every status entry in Home's Tab order | All Details on; the Problems table not in Home's Tab order | the same; the status entries are shown with All Details |
| `test_load_scenario_widget.py::test_left_pane_content_fits_a_default_window_without_horizontal_scrolling` | the Inspector shown on Home | not shown on Home; the page still fits 1280 px | the same |
| `test_shell_reachability.py` rows "Status bar items" and "Run › Check Reference Data" | the entry shown | shown with All Details | entries that need no attention are shown with All Details |
| `test_home.py::test_a_selected_card_is_marked_and_the_details_follow` | "What to look at" in the description text | a folded part titled "What to look at" | the details fold the headed parts |
| `test_workspace.py::test_the_view_analyses_and_tools_commands` | the View commands | the same with "Status Bar: All Details" | a new View command |

## Notes as lists, the remaining values as sheets (2026-11-15)

Notes, warnings and findings became a `NoteList`, whose `text()` gives
the same lines as before, so the tests reading them are unchanged. Three
sentences of numbers became sheets; the tests that read the sentence now
read the value from the sheet, and every check is kept. New tests are in
`tests/gui/test_readable_values.py`.

| Test | Before | Now | Why |
|---|---|---|---|
| `test_budget_widget.py::test_the_budget_tab_shows_the_table` | `totals_label` starts with "Total: " | `totals_sheet` has a delta-V and a propellant value | the totals are a sheet |
| `test_design_checks_page.py::test_the_page_shows_each_check_and_its_findings` | "launch 300.00 kg" in `mass_label` | `mass_sheet`'s "= Launch mass" is "300.00" | the mass sum is a sheet under its table |
| `test_model_analyses_pages.py::test_the_model_analyses_tab_shows_a_runs_analyses` | "Momentum" in `summary_label` | `momentum_table` is shown, its first row "Needed ..." with x, y, z | the momentum per axis is a table |

## System Budget Studio merge, phase 1 (Budgets area)

The Budgets area comes after Results in the navigation rail (`Ctrl+5`;
Timeline and Reports move to `Ctrl+6` and `Ctrl+7`, decision B-11). The
Budget tab of the Run area moved to it as **Propellant**. The tests below
changed only as far as this move needs: the expected area list, tab
list, breadcrumb, palette label and `Ctrl+N`. Every behavioural
assertion is kept; none is removed or weakened. No test outside
`tests/gui/` changed, and no golden file. The rows of
`docs/ui/UI_OVERHAUL_PLAN.md` §5.2 are a record and are not edited; the
Budgets area's own reachability is tested in
`tests/gui/test_budgets_area.py` (new, 23 tests).

| Test | Before | Now | Why |
|---|---|---|---|
| `test_workspace.py::test_the_areas_and_what_they_hold` | areas Home, Scenario, Run, Results, Timeline, Reports, Settings; Run tabs Run, End of Life, Budget, Design Checks, Thermal, Plan, History, Log | areas with Budgets after Results; Run tabs without Budget; the docstring names the Budgets area | the Budget tab moved to the Budgets area, owner decision Q3, 2026-11-17 |
| `test_shell.py::test_the_breadcrumbs_say_where_the_window_is` | `show_view(budget_widget)` gives "Run › Budget" | it gives "Budgets › Propellant"; the docstring names Budgets | the same |
| `test_shell.py::test_the_rail_follows_the_area_shown_and_keys_switch_areas` | docstring "Ctrl+1 to Ctrl+6 ... the six top areas" | "Ctrl+1 to Ctrl+7 ... the seven top areas"; the loop over `_AREAS` is unchanged | the same (wording only) |
| `test_keyboard_walk.py::test_tab_reaches_every_control_of_the_area` | areas home to reports with Timeline `Ctrl+5`, Reports `Ctrl+6` | Budgets added as a case (`Ctrl+5`); Timeline `Ctrl+6`, Reports `Ctrl+7` | the same; B-11 sets the keys |
| `test_scenario_tree.py::test_the_palette_goes_to_every_node` | "Go to > Run > Budget" in the palette | "Go to > Budgets > Propellant" | the same |
| `test_shell_reachability.py` rows "**Analyses** › End of Life, Budget" and "Scenario › Analyses › End of Life, Budget" | `_shown(w, w.budget_widget, "run")` | `_shown(w, w.budget_widget, "budgets")` | the same; the plan's row texts are unchanged |
| `test_panels.py::test_a_keyboard_only_walk_of_the_shell` | docstring "Ctrl+1 to Ctrl+6 reach the areas" | "Ctrl+1 to Ctrl+7"; the loop over `_AREAS` is unchanged | the same (wording only) |

## UI audit B3: empty states

While a list shows its empty state, the list's own Add and the buttons
that need a row are hidden (`widgets.EmptyStack.hide_while_empty`). One
existing test changed how it reaches a widget; no assertion is removed
or weakened. The new tests are in `tests/gui/test_empty_states.py`.

| Test | Before | Now | Why |
|---|---|---|---|
| `test_wide_screen.py::test_list_buttons_keep_their_own_width` | measured the ground station list's Add with no station | gives the list one station first and waits until Add is visible; the assertion (`width() < 200`) is unchanged | an empty list now shows its empty state and hides its own Add, and a hidden button is never laid out (the Windows job read Qt's default 640 px). With a station the button is shown and measured as before |

## UI audit B2: one primary action, stable headers

The owner's batch B2 changes three behaviours that existing tests
asserted: the empty states' and placeholders' buttons are no longer the
accent (UI-03), the top bar's Save always reads "Save" (UI-36), and Run
is disabled while the scenario has an error (UI-55). The tests below
assert the new behaviour as strictly as the old, or give the scenario a
spacecraft first so that Run can start; every other assertion is kept.
No test outside `tests/gui/` changed, and no golden file. The new tests
are in `tests/gui/test_primary_action.py`.

**Behaviour changed on purpose (UI-03, UI-36):**

| Test | Before | Now | Why |
|---|---|---|---|
| `test_breakout.py::test_detach_and_attach_keep_the_same_3d_view_its_page_and_its_state` | Bring Back's `variant` is `"primary"` | it is not `"primary"` | the top bar's Run is the view's one accent (UI-03) |
| `test_budgets_area.py::test_a_spacecraft_without_a_section_offers_to_add_one` | Add Budgets Section's `variant` is `"primary"` | it is not `"primary"` | the same |
| `test_run_record.py::test_history_lists_a_run_with_its_status_mode_and_duration` | the History empty state's Run is `"primary"` | it is not `"primary"` | the same |
| `test_shell.py::test_the_save_button_shows_the_save_state_and_saves` | Save reads "Not saved yet", then "Save" after an edit | Save reads "Save" both times; `TopBar.save_state` is "Not saved yet", then "Unsaved changes"; the click is unchanged | Save always says Save; the state is the subtitle's, with its icon (UI-36) |

**How the test reaches a scenario that can run (UI-55):** a blank
scenario (New) has an error ("scenario needs at least one spacecraft"),
so Run is now disabled for it. These tests check that Run is enabled
again after a run, or after New; they now give the blank scenario one
spacecraft first, as `test_main_window.py::_add_valid_spacecraft`
already did for other tests. The assertions are unchanged.

| Test | Before | Now |
|---|---|---|
| `test_main_window.py::test_run_finished_exception_still_stops_busy_indicator`, `test_run_cancelled_exception_still_stops_busy_indicator`, `test_run_finished_stops_busy_indicator_and_reenables_actions`, `test_run_failed_stops_busy_indicator_and_reenables_actions`, `test_monte_carlo_finished_stops_busy_indicator_and_reenables_actions`, `test_monte_carlo_failed_stops_busy_indicator_and_reenables_actions`, `test_run_cancelled_updates_results_widget_and_status` | the blank scenario of the `window` fixture | `_add_valid_spacecraft(window)` before `_start_busy` |
| `test_menu_bar.py::test_menu_items_follow_their_commands_state` | after New, Run is enabled | after New and one spacecraft, Run is enabled; the docstring says why |
| `test_landing_page.py::test_new_scenario_opens_one_and_enables_its_commands` | `run.run` among the commands enabled after New | the other commands as before; then, after one spacecraft, `run.run` is enabled |
| `test_panels.py::test_a_keyboard_only_walk_of_the_shell` | the Tab walk after New | one spacecraft before the Tab walk, so Run is enabled and in the Tab order; the walk and its checks are unchanged |

## UI audit B5: value sheets instead of sentences

The owner's batch B5 removes three things that existing tests read: the
footer under the scenario editor (`validation_label`,
`plausibility_label`; UI-09), the run warnings' note on Results › Plots
(`warnings_label`; UI-37) and three sentences of numbers (the control
gains' legend, the inputs from the last run and the IDM-CIC preview;
UI-14). The tests below now reach the same information where it is
shown now: the editor's problem rows (`problem_rows()`, what the
Problems panel lists), the Problems panel itself, the run's Problems
rows (`ResultsWidget.run_warning_rows()`), and the value sheets. Each
asserts what it asserted before, as strictly. One test asserts the new
behaviour of UI-20, and the shell's reachability check of the removed
strip now checks that it is gone, as the plan says. Outside `tests/gui/`
only the two GUI tests of `tests/test_chained_inputs.py` changed. No
golden file changed. The new tests are in `tests/gui/test_value_sheets.py`
and `tests/test_value_rows.py`.

**How the test reaches the editor's verdict (UI-09):** the footer said
"✓ valid", or "⚠" and the first error (with "(and n more: see
Problems)"). The tests read the error rows the Problems panel shows.

| Test | Before | Now |
|---|---|---|
| `test_scenario_editor.py::test_default_state_is_invalid_with_no_spacecraft` | "⚠" and "spacecraft" in the footer | an error row, and "spacecraft" in the first one (`_errors`, a helper of the file) |
| `test_scenario_editor.py::test_full_round_trip_matches_loaded_scenario` | "✓" in the footer | no error row |
| `test_scenario_editor.py::test_live_validation_reacts_to_bad_edit` | "✓", then "⚠" and "Name must not be empty" in the footer | no error row, then an error row whose shown text has "Name must not be empty"; the field's mark as before |
| `test_scenario_editor.py::test_a_scenario_loaded_is_validated_once_with_every_field_in` | "✓" in the footer | no error row |
| `test_scenario_templates_gui.py::test_template_round_trips_through_scenario_editor_widget` | "✓" in the footer | no error row; the failure message lists the errors |
| `test_field_errors.py::test_an_invalid_epoch_is_marked_at_its_field` | "scenario.epoch_utc" not in the footer | not in the Problems panel's first row (the row the test reads already) |
| `test_out_of_range.py::test_a_waiting_form_problem_no_longer_hides_the_others` | "(and 1 more: see Problems)" in the footer | exactly two error rows |
| `test_plausibility_checks.py::test_the_editor_shows_the_warnings_while_editing` | "✓" in the footer; the footer's warning list shown, with "below Earth's surface" | no error row; a warning row with "below Earth's surface"; the docstring says where |
| `test_shell_reachability.py::test_every_row_is_reachable_in_the_shell` (row "Validation strip under the editor") | the strip shown in the Scenario area | the strip is gone (no `validation_label`, no `plausibility_label`) and the Problems command is in the palette, as the plan's row says ("Removed; the Problems panel holds it") |

**How the test reaches a run's warnings (UI-37):** they are rows of the
Problems panel now; `run_warning_rows()` gives them with their tooltip.

| Test | Before | Now |
|---|---|---|
| `test_results_widget.py::test_a_run_warning_gets_the_drift_explanation_only_when_it_is_a_drift_warning` | the note shown, its tooltip "" ; then the drift explanation in its tooltip | the warning's row, its tooltip ""; then the drift explanation in its row's tooltip |
| `test_results_widget.py::test_a_run_warnings_tooltip_gives_each_warnings_rule` | the note's text "⚠ reentry\n⚠ drift"; its tooltip split in two rules | the rows' texts [reentry, drift]; each row's tooltip its rule; the rule assertions unchanged |
| `test_stale_results_and_window_size.py::test_the_window_fits_1280_by_720_with_provenance_and_warning_lines` | the provenance line and the warning note shown; each at most two lines high | the provenance line shown and the run warning in its rows; the provenance line at most two lines high; the window's 1280 x 720 assertions unchanged. The warning note is gone, so its own height is not measured |

**How the test reaches the values (UI-14):**

| Test | Before | Now |
|---|---|---|
| `test_spacecraft_editor.py::test_unticked_control_gains_show_the_gains_the_engine_applies` | "K 0.03889, P 0.3333" in the legend's text | the sheet's "Attitude gain K" is "0.03889" and "Rate gain P" "0.3333"; the 160-character limit on its text is kept |
| `test_chained_inputs.py::test_the_end_of_life_page_shows_the_chain_and_takes_the_edited_propellant` | the form row's label text "0.1 kg" | `value_text("fuel tank's propellant")`, the sheet's value and unit, "0.1 kg" |
| `test_chained_inputs.py::test_the_budget_page_shows_what_the_last_run_gives` | "Run length" among the form's labels | among the sheet's names (`names()`) |
| `test_idm_import_dialog.py::test_the_dialog_previews_the_import_and_offers_the_file_s_choices` | "38.7 kg imported", then "45.7 kg imported" in the preview's text | the sheet's "Mass imported" is "38.7" with "kg", then "45.7" |

**Behaviour changed on purpose (UI-20):**

| Test | Before | Now | Why |
|---|---|---|---|
| `test_results_overview.py::test_each_figure_is_a_card_with_its_value_and_unit` | the cards' figures are `run_summary.summarize(result)` | they are `run_summary.overview_figures(result)`: the same figures with the orbit's period and altitude after the run length | Results › Overview adds the orbit's cards (UI-20); `summarize` itself is unchanged |

## UI audit B4: labels instead of identifiers

The owner's batch B4 shows labels where the window showed codes (UI-08,
UI-19), an en dash where it wrote "--" (UI-34), units in their display
form (UI-35) and the Reference data window as a `DataTable` (UI-49).
Sixteen existing GUI test files changed. Most reach the same widget
another way: a combo box's or list item's code is now its data, not its
text, and the reference data table is a `DataTable`. Each asserts what
it asserted before, as strictly. The others assert the new words of
UI-34, UI-35 and UI-49, as the defects ask. No test outside
`tests/gui/` changed. No golden file changed. The new tests are in
`tests/gui/test_labels.py` and `tests/test_gui_strings.py`.

**How the test reaches the code (UI-08):** the Kind, central body and
third-body fields show labels ("Star tracker", "Mars barycentre") and
keep the code as the item's data.

| Test | Before | Now |
|---|---|---|
| `test_sensor_actuator_editor.py` (17 tests: the Kind field) | `kind_combo.findText("star_tracker")`, `kind_combo.setCurrentText(kind)` | `kind_combo.findData("star_tracker")`, `setCurrentIndex(kind_combo.findData(kind))` |
| `test_editing_flow.py::test_a_devices_new_kind_has_its_fields_followed` | `form.kind_combo.findText("reaction_wheel")` | `form.kind_combo.findData("reaction_wheel")` |
| `test_input_borders.py::_dialogs` (the device dialogs) | `dialog.kind_combo.findText(kind)` | `dialog.kind_combo.findData(kind)`; the mission sequence's Kind is unchanged |
| `test_propagation_setup_dialog.py` (4 tests) | `central_body_combo.setCurrentText("mars barycenter")`; the third bodies' `item(i).text()` | `setCurrentIndex(central_body_combo.findData("mars barycenter"))`; `item(i).data(Qt.UserRole)` (`_CODE`) |
| `test_small_body_editors.py::test_the_gravity_form_offers_eros_and_its_shapes_gravity` | as above, with "eros" and "earth" | as above |

**How the test reaches the Assumptions table (UI-19):** the first column
names the parameter and the area; the page keeps each row's parameter
(`_names`) and area (`_areas`).

| Test | Before | Now |
|---|---|---|
| `test_assumptions_page.py::test_without_a_file_every_parameter_shows_its_default` | the area row's text is "propellant_budget" | the area row's area is "propellant_budget" (`_areas`), and its text "Propellant budget" |
| `test_assumptions_page.py::test_a_file_chosen_is_named_relative_to_the_scenario_and_its_values_shown` | the shown rows' first cells are the area and the parameter's codes | the shown rows' area and parameter (`_areas`, `_names`) are those codes |

**How the test reaches the reference data table (UI-49):** a
`DataTable`, not a `QTableWidget`.

| Test | Before | Now |
|---|---|---|
| `test_data_panel_widget.py::test_the_table_lists_every_file_with_status_dates_source_and_checksum` | `table.rowCount()`, `item(r, c).text()`, `item(r, c).toolTip()`; the first four cells "space weather", "SW-All.txt", "out of date", the dates | `row_count()`, `cell(r, c)`, `cell_tooltip(r, c)`; the first four cells "Space weather", "SW-All.txt", "Out of date", the dates (the words of UI-49) |
| `test_data_panel_widget.py::test_only_the_source_column_stretches` | `table.horizontalHeader()`, `columnCount()` | `table.view.horizontalHeader()`, `column_count()` |
| `test_menu_bar.py::test_the_dialog_and_the_status_bar_do_not_count_optional_files` | `table.item(1, 2).text() == NOT_DOWNLOADED` | `table.cell(1, 2) == status_text(NOT_DOWNLOADED) == "Not downloaded"` |

**Behaviour changed on purpose (UI-34, UI-35):**

| Test | Before | Now | Why |
|---|---|---|---|
| `test_landing_page.py` (4 tests), `test_main_window.py::test_initial_title_is_untitled` | "SpaceMissionStudio -- untitled" | "SpaceMissionStudio – untitled" | UI-34: an en dash, not "--" |
| `test_mission_dashboard_widget.py` (2 tests) | a figure the run does not give is "--" | "–" | UI-34 |
| `test_value_mark_views.py` (3 tests) | "Edited (computed 97.59 deg)", "Value used: 97.59 deg" | "Edited (computed 97.59°)", "Value used: 97.59°" | UI-35: the note's values carry their unit through `units.suffix` |
| `test_home.py::test_a_cards_type_and_orbit` (8 cases) | "Earth · 400 km circular · i 97.0 deg" | "... · i 97.0°" | UI-35 |
| `test_data_handling_editor.py::test_each_pattern_shows_only_its_own_controls` | "half-power beamwidth 120 deg" | "half-power beamwidth 120°" | UI-35 |
| `test_idm_power_gui.py::test_the_dialog_offers_the_system_modes_and_the_panel_sides` | "0.96 m^2, 1 panel(s)" | "0.96 m², 1 panel(s)" | UI-35 |
| `test_idm_properties_gui.py::test_the_battery_follows_the_mapping_and_an_earlier_one_is_shown` | "85 W*h", "85000 W*h" | "85 Wh", "85000 Wh" | UI-35 |

## 2.12.0 windows and views

### PR-1: thermal results (decisions T-40 to T-42)

Run › Thermal is a set of tabs now (T-41), and the 3D model tab makes its
web view the first time the tab is shown, not when a solve ends (the
"Never freeze" rule: a web view is made lazily). Every control keeps its
name, and `tables[key]` stays a `(section, DataTable)` pair, so the tests
reach the page as before. One test changed how it reaches the 3D model:
it selects that tab first. Every behavioural assertion is kept; none is
removed or weakened. No test outside `tests/gui/` changed, and no golden
file. The new tests are in `tests/gui/test_thermal_views.py` (17) and
`tests/test_thermal_plot_style.py` (6).

| Test | Before | Now | Why |
|---|---|---|---|
| `test_thermal_pages.py::test_run_thermal_solves_shows_and_saves` | read `widget.model_view` right after the solve | selects the tab first, `widget.tabs.setCurrentWidget(widget.model_page)`, then reads `widget.model_view`; the assertions after it are unchanged | the web view is made when its tab is shown (T-41) |

### PR-2: breakout windows (decision "Breakout windows", B-26)

Results › 3D View, Run › Thermal and the Budgets area can open in a window
of their own (`gui/breakout.py`). A view keeps its parent and its tab or
slot while it is docked, and every view starts docked, so the tests reach
every widget as before: `window.run_views.widget(index) is
window.thermal_widget` and `window.shell.page("budgets").content is
window.budgets_views` still hold. The View menu, the palette and the
shortcut table get the new commands (DESIGN.md has the `Ctrl+Shift+D`
row), so `test_menu_bar.py`, `test_shell_reachability.py` and
`test_design_rules.py` pass unchanged. The new commands' category is
"Own Windows" (their submenu), not "View", so the list of View commands
that `test_workspace.py::test_the_view_analyses_and_tools_commands` pins
stays as it is. No existing test changed, and no
golden file. The new tests are in `tests/gui/test_breakout.py` (19).

After the first CI run, one test of this PR changed (its own test, not an
older one): the window's geometry is no longer written to `layout.ini` by
a worker when the view comes back, because `QSettings.sync` keeps the
interpreter lock and stopped the GUI thread (CI measured one move at
146 ms, so `test_detach_and_attach_take_under_50_ms_on_the_gui_thread`
failed; that test is unchanged).

| Test | Before | Now | Why |
|---|---|---|---|
| `test_breakout.py::test_the_geometry_is_kept_per_view_and_used_again` | after `attach`, waited for the worker and read the key from `layout.ini` | after `attach`, reads `breakouts.saved_geometry` and asserts that the file has no key yet; after quit it asserts the file and the key, as before; "used again" and "read at start" are unchanged | no move writes the file now (decision "Breakout windows", geometry) |
| `test_breakout.py::test_a_window_saved_on_a_screen_that_is_gone_opens_on_the_main_window`, `test_on_wayland_only_the_size_is_used` | the window's size equal to the saved size | equal to the saved size enlarged to the view's `minimumSizeHint()` | on Windows the Thermal view's minimum is 714 px wide, more than the saved 620 or 630 px; a window is never smaller than its content |
| `test_breakout.py::_lose_context` (both recovery tests) | took the context away at once | waits for a live context first, and returns the recoveries counted so far; the tests wait for one more recovery than that, not for exactly one | Windows CI's GPU process loses and restores contexts by itself, and a lost context has no `WEBGL_lose_context` |
| `test_breakout.py::test_the_3d_view_recovers_a_webgl_context_never_given_back` | lost, then one recovery | also: while lost (the page's timer held), a new frame changes the overlay's time; the recovery assertions are unchanged | the frame loop draws the overlay without a context now (HISTORY, "Windows CI") |
| `test_breakout.py::_lose_context` and the recovery tests' own steps (second Windows round) | ran the test's JavaScript directly | run it through `_try_js`, which returns `"ok"` or the error's text; each step asserts `"ok"` | a step that throws (a context already lost by the GPU process) showed only as `Script error. (:0)` among the page's errors; now it fails with its own message |

Also: before they read the overlay's time, the two recovery tests wait until the page has drawn the frame (`MV.dirty` false). The overlay follows `MV.frame` on the next animation frame, and on the Windows runner the test read it before that frame (it saw frame 0's time).

New in the second round: `test_breakout.py::test_the_3d_view_tries_again_while_no_new_context_can_start` (the first new context is refused; the second try draws, with no error).

| `test_breakout.py::test_detach_and_attach_take_under_50_ms_on_the_gui_thread` | every move under 50 ms | every move under 50 ms, or under twice the view's own show time (hidden and shown in place, measured in the test) plus 10 ms where that is larger; the failure message lists the slowest move, the limit and the show time per view | the Windows runner takes 50 to 81 ms to move the Budgets area because it takes about as long to show it at all (here: 9 ms to show, 10 ms to move); the move adds nothing, which is what the test guards. On Linux the limit stays 50 ms for every view, and a 60 ms stall in `attach` still fails it for all three views |
| `test_breakout.py::test_detach_and_attach_take_under_50_ms_on_the_gui_thread` (release 2.12.0 CI) | the moves timed with every earlier object in the collector's full collections | the objects that exist before the moves leave the full collections first (`app.freeze_start_up_objects`, as the app does after start-up), and come back after the test (`gc.unfreeze`); the limits are unchanged | in the Linux job of the 2.12.0 release PR one attach of Budgets took 60 ms: a full collection fell in it. In the test process a full collection walks the objects of every earlier test (45 to 70 ms on this machine); the app moves its start-up objects out of them (UI overhaul M6a), so the test now measures the move as the app has it |
| `test_breakout.py::test_detach_and_attach_take_under_50_ms_on_the_gui_thread` (UI audit B5 CI) | a view failed when one of its six moves reached its limit | a view that reaches its limit is timed once more (its show and its six moves) and fails only when it reaches the limit again; the failure message gives both timings. The limits are unchanged | CI runs the suite on as many workers as the runner has processors, and the wall clock also counts the time another worker holds the processor. In the Windows job of #287 one Budgets attach took 54.5 ms (limit 50) and, in the same run, one 3D View move took 47.8 ms while its other five took 5 to 9 ms. B5 did not change the Budgets area's moves. A move that is slow in itself is slow both times |

### PR-3: ground tracks, stations and the live map (decision "Ground tracks, stations and the live map")

Results › 3D View gets a **Globe | Map | Both** control and the 2D map
(`gui/ground_map_widget.py`), which can open in its own window (view id
"map"). The 3D View keeps its tab and its widgets, and the globe is
shown at start, so the tests reach it as before. The live run's feed is
drained by `gui/live_scene.LiveScene`; `test_mission_view.py`,
`test_live_run_3d.py` and `test_breakout.py`'s live test pass unchanged
through it. Three test lines in two files changed; no assertion is
removed or weakened. No test outside `tests/gui/` changed, and no golden
file. The new tests are in `tests/gui/test_ground_map.py` (22 tests, 32 cases).

| Test | Before | Now | Why |
|---|---|---|---|
| `test_mission_view.py::test_the_show_menu_switches_what_is_drawn_and_remembers_it` | `assert not view.toggle_actions["groundTrack"].isChecked()` | `assert view.toggle_actions["groundTrack"].isChecked()`; the rest unchanged | The ground track is on by default (the owner's answer to Q1, design note section 10). Turning it off, and that being kept, is tested in `test_ground_map.py::test_the_ground_track_is_on_by_default_flown_solid_and_to_come_dashed` and by this test's other toggles |
| `test_breakout.py::test_every_view_opens_docked_with_its_button_and_no_window_opens_by_itself` | `breakouts.ids() == list(_VIEWS)`; `(button,) = view.findChildren(BreakoutButton)` | `== list(_VIEWS) + ["map"]`; the button found among the view's children by its `view_id` | The map is one more registered view (Q3), and its own button is inside the 3D View: how the test reaches the 3D View's button changed, not what it checks |
| `test_breakout.py::test_the_commands_are_in_the_view_menu_the_palette_and_the_shortcut_list` | View > Own Windows lists the three views' commands | lists `view.window.map` too, at the end | The same: one more registered view |
| `test_ground_map.py::test_tracks_and_rings_survive_a_lost_webgl_context` (a test of this PR) | took the context away at once and waited for exactly one recovery | waits for a live context first, then for one recovery more than before; its own JavaScript steps run through `_try_js` (as PR-2's); the assertions on the kept objects are unchanged | Windows CI's GPU process loses and restores contexts by itself, as in PR-2's recovery tests |

## UI audit B6: one form grid and page inset

The owner's batch B6 gives every page one inset (UI-16), one label
column per page and fields at their widths (UI-26), renames the Scenario
area's first node General (UI-52), fits the tree (UI-18), gives disabled
inputs a reason (UI-42), and rebuilds the thermal editor's tables and
tabs (UI-13). Five existing GUI test files changed. Two reach the same
widget another way: the General node by its new name, and the thermal
tables through their model/view API instead of `QTableWidget`'s. Each
asserts what it asserted before, as strictly. Three assert the node's
new name, as UI-52 asks. No test outside
`tests/gui/` changed. No golden file changed. The new tests are in
`tests/gui/test_form_grid.py`.

**How the test reaches the widget:**

| Test | Before | Now |
|---|---|---|
| `test_shell_reachability.py::test_every_row_is_reachable_in_the_shell[Scenario › Scenario, Environment, ...]` | `_tree(w, "Scenario")` | `_tree(w, "General")`; the row's name is the plan's, unchanged |
| `test_thermal_pages.py::test_the_group_round_trips_the_section_exactly` | `group.tables["nodes"].rowCount()` | `group.tables["nodes"].row_count()` |
| `test_thermal_pages.py::test_a_cell_that_does_not_read_names_its_place` | `nodes.item(1, column).setText("0")` | `nodes.set_cell(1, column, "0")` (as an edit in the cell does: the model's `setData`) |
| `test_thermal_pages.py::test_the_conductance_button_shows_the_selected_conductors_value` | `table.setCurrentCell(table.rowCount() - 1, 0)` | `table.set_current_row(table.row_count() - 1)` |

**Behaviour changed on purpose (UI-52):**

| Test | Before | Now | Why |
|---|---|---|---|
| `test_workspace.py::test_the_areas_and_what_they_hold` | the tree's paths start "Overview", "Scenario", "Environment" | "Overview", "General", "Environment" | UI-52: the node is General |
| `test_scenario_tree.py::test_a_scenario_problem_counts_on_its_node` | the node reads "Scenario (1)", then "Scenario" | "General (1)", then "General" | UI-52 |
| `test_editing_flow.py::test_the_toggle_is_in_the_scenario_areas_header` | back in Form mode the breadcrumb reads "Scenario › Scenario" | "Scenario › General" | UI-52 |

## UI audit B7: Settings page controls and keyboard table

The owner's batch B7 makes the Settings page's commands and the area
headers' commands look like controls (UI-11) and makes Settings ›
Keyboard a `DataTable` (UI-33). Three existing GUI tests changed. Each
reaches the shortcut table through the `DataTable` API instead of
`QTableWidget`'s, and asserts what it asserted before, as strictly. No
test outside `tests/gui/` changed. No golden file changed. The new
tests are in `tests/gui/test_settings_page.py`.

**How the test reaches the widget:**

| Test | Before | Now |
|---|---|---|
| `test_keyboard_cursor.py::test_the_cursor_commands_are_in_the_registry_and_the_shortcut_list` | `table.item(r, 1).text()`, `table.item(r, 2).text()`, `table.rowCount()` | `table.cell(r, 1)`, `table.cell(r, 2)`, `table.row_count()` |
| `test_help.py::test_help_offers_the_manual_on_f1_and_the_shortcuts` | `table.item(r, 2).text()`, `table.rowCount()` | `table.cell(r, 2)`, `table.row_count()` |
| `test_shell_reachability.py::test_every_row_is_reachable_in_the_shell` (the ShortcutsDialog row, its check `_shortcuts_in_settings`) | `shortcuts_table.rowCount()` | `shortcuts_table.row_count()` |

The tests that read `settings_page.buttons[...].defaultAction()` are
unchanged: the new controls give their action through `defaultAction()`
as the tool buttons did.

## UI audit B8: top bar, panels, status bar and toasts

The owner's batch B8 moves the top bar above the panels (UI-06), keeps
the status bar's text whole (UI-09), gives the panels their own title
bars (UI-39), keeps toasts off controls and panels (UI-54) and narrows
the Inspector (UI-56). From the B7 review it hides the status bar's
scenario chips while no scenario is open. Four existing GUI tests
changed, and one test's docstring. No test outside `tests/gui/` changed.
No golden file changed. The new tests are in
`tests/gui/test_shell_chrome.py`.

**How the test reaches the widget:**

| Test | Before | Now | Why |
|---|---|---|---|
| `test_wide_screen.py::test_forms_stay_at_a_readable_width` | the Environment and spacecraft forms' own width is at most `CONTENT_MAX_WIDTH_PX` | the width of the form inside their scroll areas (`_form_width`) is at most `CONTENT_MAX_WIDTH_PX`, as strictly | UI-56: the scroll areas take the page's width, so their scroll bars sit at its edge; the form inside keeps the cap |
| `test_panels.py::test_a_run_is_a_job_in_the_status_bar_with_progress_and_cancel` | the run's job and chip, with no scenario open | the same assertions, with template 01 open first | B8: the run state chip shows only while a scenario is open |
| `test_calm_home.py::test_the_status_bar_shows_what_needs_attention` | the problem count shows, with no scenario open | the same assertions, with template 01 open first | B8: the problem count shows only while a scenario is open |

**A value changed with the layout:**

| Test | Before | Now | Why |
|---|---|---|---|
| `test_landing_page.py::test_the_window_size_is_kept_but_not_the_scenario` | the window is resized to 560 px high, and the next window opens 560 px high | 640 px, both | UI-06: the top bar is above the rail now, not beside it, so the window's least height grew by the top bar's (46 px): 592 px with a scenario open at the offscreen screen. The test still checks that the height is kept exactly. |

**A docstring only:** `test_panels.py::test_a_new_window_on_a_small_screen_starts_without_the_inspector`
named the old limit, 1600 px; it names 1440 px now. The test reads the
limit from `main_window._INSPECTOR_MIN_SCREEN_PX`, so its code is
unchanged.

## UI audit B9: one table style, no cut headings

B9 fits Reports › Exports to its width (UI-27), names the reference data
kinds from Basilisk's registry (UI-49), gives the Problems panel and the
other tables the DataTable look, keeps every thermal heading whole and
names the Flight Software card's pointing mode. The new tests are in
`tests/gui/test_tables.py`. No golden file changed.

One existing test changed:

| Test | Change | Reason |
|---|---|---|
| `tests/gui/test_form_grid.py::test_the_thermal_editor_fits_the_page` | It asked that no thermal table is wider than its viewport. It now asks that a table is wider only when the sum of its heading widths is wider than the viewport. The page must still never scroll sideways. | B9's rule says a heading is never cut, so a table whose headings alone do not fit scrolls itself. Heading widths depend on the platform's fonts. On Windows CI one table needed 892 px for its headings in an 850 px viewport, so the old check failed there while the B9 rule held. The new check asks for the B9 rule on every platform. |

## UI audit B10: distinct series colours and display units in plots

The owner's batch B10 gives the plots a categorical palette whose first
six colours differ in every pair (UI-12), names the Plot units choice
for what it does, and writes axis units as the window does. Three
existing GUI tests changed. No test outside `tests/gui/` changed. No
golden file changed. The new tests are in `tests/gui/test_plot_units.py`,
`tests/gui/test_theme.py`, `tests/gui/test_lifetime_widget.py` and
`tests/gui/test_thermal_views.py`.

A first version of this batch showed position in km and changed four
more tests for it. The review reverted that change (the owner's rule
keeps position in metres), and those four tests are again as on
develop: `test_results_widget.py::test_position_series_plots_in_raw_meters`,
`test_plot_workspace.py::test_the_readout_follows_the_cursor_and_the_pointer`
and the two `test_mission_output_widget.py` tests with position rows.

**A text changed with the unit's spelling:**

| Test | Before | Now | Why |
|---|---|---|---|
| `test_results_widget.py::test_mean_orbital_element_series_is_plotted_and_labeled_distinctly_from_osculating` | axis title "Inclination [deg]" | "Inclination [°]" | B10: axis titles write the unit as the window does (`units.axis_title`); the values are unchanged |

**How the test reaches the value:**

| Test | Before | Now | Why |
|---|---|---|---|
| `test_ground_map.py::test_the_map_style_comes_from_the_theme` | `style["crafts"] == categorical(mode)` | `style["crafts"] == depicted()`; the docstring says so | B10: the map draws spacecraft on the Earth's image in both themes, so it takes the dark steps |
| `test_mission_view.py::test_the_page_data_and_style_come_from_the_scene_and_the_theme` | `style["crafts"] == categorical(mode)` | `style["crafts"] == depicted()` | B10: the 3D View draws spacecraft on black space in both themes |

**Unchanged and still passing:** `test_theme.py::test_the_categorical_palette_is_distinct_and_readable`
(3:1, the status distance, the neighbour distance),
`test_results_widget.py::test_series_colors_palette_is_8_distinct_valid_hex_colors`
and `test_settings_page.py::test_the_settings_forms_share_one_label_column`
(the new Plot units name shows whole) pass as they are.

## UI audit B12: Home, command palette, run pages, log and dialogs

B12 fixes UI-23, UI-31, UI-32, UI-38, UI-40, UI-48 and UI-50, wraps the
text of Reports › Exports and fits the Budgets grids. The new tests are in
`tests/gui/test_home_palette_run.py` and one in
`tests/test_service_run_live.py`. No golden file changed.

**How a test reaches a widget or an entry changed:**

| Test | Before | Now | Why |
|---|---|---|---|
| `test_home.py::test_a_cards_open_button_opens_that_template` | clicks the card's Open button | double-clicks the card, its Open now | UI-38: a card has no buttons; a double-click or Enter opens it, as before |
| `test_home.py::test_customize_opens_the_wizard_from_the_window` | clicks the card's Customize... | selects the card, clicks the details' Customize and open... | UI-38: the details hold the one Customize |
| `test_load_scenario_widget.py::_customize_button` (the helper of four tests) | the card's button with the accessible name "Customize: <name>" | selects the template's card and returns the details' Customize and open... | UI-38, as above. The four tests assert what they did: the button is enabled for every template with a wizard, and it emits the customized template on accept and nothing on cancel |
| `test_command_palette.py::test_enter_runs_the_highlighted_command_and_skips_disabled_ones` | the row's text starts "Run > Run Simulation" | "Run › Run Simulation" | UI-40: the palette shows a path with "›"; the entry's label (its key) keeps ">", and the test still checks it |
| `test_run_page.py::test_sil_without_a_program_says_what_to_do` | the toast names "Run > Run" | "Run › Run" | UI-23: the window writes a path with "›" |
| `test_main_window.py::test_about_dialog_shows_version_and_basilisk_status` | patches `QMessageBox.about` and reads its text | reads the text of the About window (`AboutDialog.text`) | UI-48: About is a window of the app, not a message box; the same three facts are checked |
| `test_dialogs_fit_the_screen.py::_FACTORIES` | no entry for About | `about_dialog.AboutDialog` | A new dialog class gets an entry (the test's own rule) |

**A test of a removed feature changed to the feature that replaces it:**

| Test | Before | Now | Why |
|---|---|---|---|
| `test_calm_home.py::test_a_card_shows_its_title_and_kind_and_its_buttons_when_picked`, now `..._and_is_marked_when_picked` | the card picked shows its Open and Customize..., the others do not | the card has no buttons, and the card picked is marked selected, one at a time | UI-38: the hidden buttons kept their room on every card (the blank lower third) and repeated the details' buttons. The title-and-kind half of the test is unchanged |
| `test_load_scenario_widget.py::test_customize_clicked_is_independent_of_the_lists_current_selection` | the card's own Customize... works whatever card is selected | the details' Customize and open... acts on the card selected last, whatever was selected before | UI-38. The test still selects template 01 first and checks that template 18 is customized |
| `test_load_scenario_widget.py::test_every_customize_button_is_inside_the_list` | every card's Customize... is inside the grid's width | every card is inside the grid's width, and the details' Customize and open... inside the details | UI-38. The grid still has to follow the narrower window |
| `test_wide_screen.py::test_a_template_row_keeps_its_customize_button_close` | at 2560 px a card's Customize... sits within the card, beside Open | a card is still under two least card widths wide, and Customize and open... sits beside Open template within the details | UI-38. On a wide screen the Customize command stays next to the template it acts on |

**A rule changed, so an assertion changed:**

| Test | Before | Now | Why |
|---|---|---|---|
| `test_tables.py::test_the_exports_fit_the_page_with_every_heading_whole` | every row is `ROW_HEIGHT`; with the Inspector some cells are elided (whole on hover) | every row is at least `ROW_HEIGHT`; no cell is elided, with the Inspector open or closed | B9 review, carried into B12: the text columns of Exports wrap and the rows grow, so every entry reads whole without hover. The new rule is stricter on elision; the row height follows the wrap |

## UI audit B11: thermal page values, studies and header

B11 puts Run › Thermal's values in tables (UI-07), gives Heat flows'
table the room (UI-21), chooses a study's parameter by its label and
says why Monte Carlo... is off (UI-30), and makes the header one Save...
menu, a findings chip and a Show in Problems button (UI-44). The new
tests are in `tests/gui/test_thermal_page_audit.py`. No golden file and
no thermal export changed.

Two existing tests changed:

**How the test reaches the control:**

| Test | Before | Now | Why |
|---|---|---|---|
| `test_thermal_views.py::test_the_page_is_tabs_that_fit_1280_by_720` | `save_svg_button` and `save_png_button` are shown above the tabs | `save_svg_action` and `save_png_action` are in the menu of `save_button`, which is shown above the tabs | UI-44: the two buttons are entries of the one Save... menu |
| `test_thermal_views.py::test_the_page_is_tabs_that_fit_1280_by_720` | the Studies tab shows `sweep_path` | it shows `sweep_parameter` | UI-30: the parameter is a list; the path field shows only for "Other parameter, by its path" |
| `test_thermal_pages.py::test_run_thermal_solves_shows_and_saves` | `sweep_path.setText("faces[battery].emissivity")` | `choose_parameter("faces[battery].emissivity")` (the list's entry for that path) | UI-30 |

**A text changed with the defect's fix:**

| Test | Before | Now | Why |
|---|---|---|---|
| `test_thermal_pages.py::test_run_thermal_solves_shows_and_saves` | the status line starts "Solved nominal: periodic after" and holds "Beta angle over the run:" | the status line is "Solved 3 cases."; the Notes tab's solution table lists nominal, hot and cold, nominal "Periodic"; the beta angle sheet has a value | UI-07: the status line was a sentence of every case's start and the beta angle; they are a value table and a value sheet now |
| `test_thermal_pages.py::test_run_thermal_solves_shows_and_saves` | the study line starts "Sweep of faces[battery]" | it starts "Sweep of Face battery: emissivity" | UI-30: the line names the parameter by its label |

The test still checks every value it checked before: the summary's
rows, the cases, the plots, the files written, the sweep's and the
sensitivity's rows and the Monte Carlo.

## Release 2.13.0: the space weather refreshed

The bundled CelesTrak file of 2026-11-19 has observations to 2026-11-18.
One existing GUI test changed. Its inventory fixture names the bundled
space-weather file with the date range the real file gives, because the
Reference data window shows the bundled file's own range in that row.

**The pinned data:**

| Test | Before | Now | Why |
|---|---|---|---|
| `test_labels.py::test_the_reference_data_window_has_no_sideways_scroll_at_1280_by_720` (via the `_INVENTORY` fixture) | the space-weather row covers "1957-10-01 to 2041-10-31 (observed to 2026-11-14)" | "... (observed to 2026-11-18)" | the refreshed file's last observed day; the assertion is unchanged |

The three tests in `tests/test_spaceweather.py` that pin the shipped
file's raw lines read the new lines, as at the 2.8.0 refresh.

## Release 2.13.0: layout items read through the helpers

A Python `itemAt()` or `itemAtPosition()` call on a layout left the
item's wrapper registered after Qt deleted the item, and a later object
could get it (HISTORY.md, "2.13.0: stale layout item wrappers"). These
tests read layout items with `gui.widgets.layout_item_widget`,
`layout_item_widgets` or `read_layout_item` now. Each reads the same
item as before; no assertion changed.

| Test (file) | Before | Now |
|---|---|---|
| `test_field_errors.py` | `form.itemAt(1, FieldRole).widget()` | `layout_item_widget(form, 1, FieldRole)` |
| `test_frame_tags.py` (`_form_labels`) | `form.itemAt(row, LabelRole)` | `layout_item_widget(form, row, LabelRole)` |
| `test_main_window.py` | `_tiles_row.itemAt(i).widget()` | `layout_item_widgets(_tiles_row)` |
| `test_mission_guide.py` | `layout.itemAt(0).widget()` | `layout_item_widget(layout, 0)` |
| `test_monte_carlo_results_widget.py` | `tiles_row.itemAt(i).widget()` | `layout_item_widgets(tiles_row)` |
| `test_readable_values.py` | `grid.itemAtPosition(r, c).widget()` | `layout_item_widget(grid, r, c)` |
| `test_scenario_editor.py` (labels helper) | `form.itemAt(row, LabelRole)` | `layout_item_widget(form, row, LabelRole)` |
| `test_shell.py` | `top.itemAt(i).widget()` | `layout_item_widgets(top)` |
| `test_sil_widgets.py` (two tests) | `tiles_row.itemAt(i).widget()` | `layout_item_widgets(tiles_row)` |
| `test_stale_results_and_window_size.py` | `layout.itemAt(index).minimumSize()` | `read_layout_item(layout, lambda item: item.minimumSize(), index)` |
| `test_thermal_page_audit.py` | `layout.itemAt(i).minimumSize()`, `.widget()` | `read_layout_item(...)` for each |

Added: `tests/gui/test_layout_items.py` (4 tests).

## 2.13.1: small window fixes

Three existing GUI tests changed. Two pin text that the fixes change on
purpose. One docstring said that a table scrolls; a new test now asks
that it does not.

| Test | Before | Now | Why |
|---|---|---|---|
| `test_thermal_pages.py::test_table_headings_carry_their_units` | `heading("energy_wh") == "Energy [W·h]"` | `== "Energy [Wh]"` | the window writes an energy in watt-hours "Wh", as the other energy columns do (B4, UI-35) |
| `test_thermal_page_audit.py::test_studies_choose_a_parameter_by_its_label` | the sweep's heading 1 is `"bus min\n[°C]"` | it is `"bus\nmin [°C]"` | the node's name over its extreme and unit, so the sweep fits at 1280 px; the user's name is still as it is |
| `test_home_palette_run.py::test_the_budgets_grids_fit_their_width` (docstring only) | "the power table of the items, twelve columns, scrolls inside itself" with the Inspector open | a grid can scroll inside itself; Budgets › Power is checked by the new test | the items table now fits beside the Inspector; no assertion changed |

Added:
- `test_thermal_page_audit.py`: `test_each_solution_column_has_one_number_of_significant_figures`,
  `test_the_heater_energy_heading_writes_its_unit_as_the_other_energy_columns`,
  `test_the_heaters_table_writes_the_energy_in_wh`,
  `test_the_sweep_table_fits_the_page_at_1280` (Inspector open and closed);
- `test_home_palette_run.py::test_the_power_items_fit_beside_the_inspector`;
- `test_home.py::test_no_card_shows_a_double_hyphen_as_a_dash`.

Each new test failed before its fix.

## 2.13.1: garbage collected on the GUI thread (SRelD K-44)

No existing test changed. `tests/gui/conftest.py` gained one autouse
fixture, `_garbage_collected_on_the_gui_thread`. For each test marked
`requires_gui` it turns Python's automatic garbage collection off and
collects on the GUI thread (`gui.background_threads.install`, as the app
does from its start). After the test it gives the automatic collection
back (`uninstall`), so the tests without a window run as before.

Why: a collection that a worker thread started (a CSV export, the
start-up warm-ups, a run) destroyed widgets that earlier tests had
dropped, in that worker, while the GUI thread used them. CI showed a
segmentation fault in
`test_results_widget.py::test_an_export_runs_off_the_gui_thread_with_progress_and_cancel`
(Linux) and an access violation in `_SpaceWeatherWarmUp` (Windows).

Added: `tests/gui/test_background_threads.py` (9 tests).

## Monte Carlo phase A, part 1: outcomes, crashed runs, requirements (2026-11-21)

One GUI test changed only by how it reaches a widget, and three tests
outside `tests/gui/` changed; none is weakened. Each change follows the
new scenario schema version, a new model or a new dialog class, as the
step to schema version 5 (B-01) did.

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/test_migrations.py::test_the_step_from_4_to_5_only_sets_the_version` | `migrate()` of a version 4 file gives version 5, and 5 is `CURRENT_SCHEMA_VERSION` | the step itself (`MIGRATIONS[4]`) gives 5, and `migrate()` gives `CURRENT_SCHEMA_VERSION` (now 6); the other assertions (no change recorded, the file opens as the template) are as before | the current version is 6; the step from 4 to 5 is checked as before, and stricter: on its own |
| `tests/test_model_registry.py` (its `_PAGES` table) | five choices | six: `monte_carlo.probability_bound`, on `docs/models/monte-carlo-statistics.md` | the table lists every choice; `test_every_model_is_declared_with_what_a_reader_needs` checks the new model with every rule it checks the others with |
| `tests/gui/test_dialogs_fit_the_screen.py` (its `_FACTORIES` table) | no entry for `monte_carlo_editor._RequirementEditorDialog` | an entry that builds it for one spacecraft and a new requirement | `test_every_dialog_class_is_checked` asks for an entry for every dialog class; the new form is then checked to fit a 1280 x 720 screen like the others |
| `tests/test_config.py` (its `_MODEL_CASES` table) | no case for `monte_carlo.probability_bound` | `test_monte_carlo_requirements.py::test_a_batch_reads_its_bound_and_refuses_one_it_does_not_know` | every parameter needs a case that sets it (`test_every_parameter_has_a_case_that_sets_it`) |

Added: `tests/test_monte_carlo_requirements.py` (12 tests, 44 with their
parameters); in `tests/test_monte_carlo.py` 5 tests, in
`tests/test_monte_carlo_results.py` 2, in `tests/test_scenario_schema.py`
4 (13 with parameters), in `tests/test_migrations.py` 1, in
`tests/test_cli.py` 2 (3 with parameters), in
`tests/gui/test_monte_carlo_editor.py` 4 and in
`tests/gui/test_monte_carlo_results_widget.py` 4.

## 2.14.1: small fixes (2026-11-22)

One existing GUI test is replaced, because the behaviour it asked for is
changed on purpose (BACKLOG, "Import pandas off the GUI thread"). The
hazard it guarded is now tested directly.

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/gui/test_run_worker.py::test_a_monte_carlo_worker_imports_pandas_on_the_thread_that_makes_it` | making a `MonteCarloWorker` imports pandas (on the GUI thread) | replaced by `test_a_plot_built_while_a_worker_imports_pandas_waits_for_the_import`: a Results figure built and serialized while another thread imports pandas comes out whole; and by `test_the_first_batch_or_case_start_keeps_the_gui_thread_under_50_ms`: the worker imports pandas itself | the import moved into the worker (design rule 6, 258 to 271 ms before); the race that the old test guarded (plotly on a half-made pandas) is now checked as it happens, not through where the import runs |

Added:
- `tests/gui/test_run_worker.py`: the two tests above (the first with
  `batch` and `case`) and `test_a_worker_imports_pandas_with_the_first_imports_lock_held`;
- `tests/gui/test_teardown_signals.py` (4 tests, 6 with their
  parameters);
- `tests/test_retry_download.py` (6 tests).

Each test that checks a fix failed before it: the 50 ms test (258.2
and 271.0 ms), the plot built during the import (with the wait removed),
the three teardown cases and the rule against direct connections, and the
test of the workflows' download lines. The others test the new functions
(`import_pandas`, `connect_while_alive`, `retry_download.py`).

## Monte Carlo phase B, part 1: batch seed, thermal node limits, small fixes (2026-11-23)

Two GUI tests and two tests outside `tests/gui/` changed; none is
weakened (decision MC-25). The two GUI changes follow the plan's item B8
(a field renamed, a tile that shows a count), the other two the new
scenario schema version, as phase A's step to 6 did.

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/gui/test_display_units.py::test_every_number_field_shows_its_unit` (its `_NO_UNIT` table) | the run-count field "Thread count", "a count" | the same field as "Processes", "a count"; and the new field "Batch seed", "a seed" | the field is renamed (B8); the new seed field has no unit, like "Random seed"; every other field is checked as before |
| `tests/gui/test_monte_carlo_results_widget.py::test_a_saved_batch_shows_tiles_plots_and_a_sortable_run_table` | the "Failed" tile reads "5" (the number of the one failed run) | it reads "1" (how many failed) | B8: the tile shows a count, the numbers go to its tooltip and the Runs table; `test_the_failed_tile_counts_and_the_table_lists_the_crashed_runs` checks both |
| `tests/test_migrations.py::test_the_step_from_5_to_6_only_sets_the_version` | `migrate()` of a version 5 file gives 6, and 6 is `CURRENT_SCHEMA_VERSION` | the step itself (`MIGRATIONS[5]`, already checked) gives 6, and `migrate()` gives `CURRENT_SCHEMA_VERSION` (now 7); the other assertions are as before | the current version is 7; as phase A changed the step from 4 to 5 |
| `tests/test_scenario_schema.py::test_a_requirement_has_its_fields_and_round_trips` | the saved version is `CURRENT_SCHEMA_VERSION` and 6 | the saved version is `CURRENT_SCHEMA_VERSION` and 7 | the current version is 7 |

Strengthened: `tests/test_template_claims.py::test_34_the_wings_turn_with_the_run_and_the_monte_carlo_finds_a_warm_battery`
also checks that the batch's node limits count the 4 warm runs, and
`tests/test_thermal_studies.py::test_the_api_and_the_command_line_reach_the_studies`
that the command line prints the node limits table.

Added: in `tests/test_monte_carlo.py` 3 tests (the seed's state, two
seeds and one seed twice with one and two processes, a seeded case run
again), in `tests/test_monte_carlo_requirements.py` 3, in
`tests/test_monte_carlo_results.py` 2, in `tests/test_scenario_schema.py`
3 (7 with parameters), in `tests/test_migrations.py` 2, in
`tests/test_thermal_studies.py` 1, in
`tests/gui/test_monte_carlo_editor.py` 2 and in
`tests/gui/test_monte_carlo_results_widget.py` 2.

## The Budgets area shows quickly (SRelD K-40, 2026-11-23)

One existing GUI test gets its stricter limit back, as the backlog item
asks. Nothing is weakened.

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/gui/test_breakout.py::test_detach_and_attach_take_under_50_ms_on_the_gui_thread` | a move under 50 ms, or, for a view slow to show in place, under twice its show time plus 10 ms | every move under 50 ms | the Budgets area no longer makes Qt ask every area's page for its height (K-40), so its show takes about 1 ms on Linux (8 to 11 ms before; 50 to 81 ms on the Windows runner) |

Added in `tests/gui/test_breakout.py`:
- `test_the_budgets_area_shows_in_place_in_under_50_ms`: the area hidden
  and shown in place, the median of five, under 50 ms;
- `test_showing_an_area_asks_no_hidden_area_its_height`: a probe in the
  hidden Home area is never asked its height for a width while the
  Budgets area shows.

The probe test failed before the fix (asked 2 times) and passes after.

## A hidden area that becomes wider lays the window out again (2.14.2, 2026-11-23)

No existing test changes. Added in `tests/gui/test_shell.py`:
`test_a_hidden_area_that_becomes_wider_widens_the_area_stack_at_once`.
A widget in the hidden Timeline page of a bare shell becomes 200 px
wider; with no other change, the area stack must become as wide as its
new minimum. It fails before the fix (the stack keeps its old width) and
passes after.

## The Home details' buttons wrap (2026-11-23)

No existing test changed. New:
`tests/gui/test_load_scenario_widget.py::test_the_details_buttons_go_one_above_the_other_when_they_do_not_fit`
(with the largest font at which each button fits the column alone but
not both side by side, both stay whole and inside the details column,
Customize and open... below Open template). It failed before the
fix and passes after.

## Monte Carlo plot pages written off the GUI thread (2026-11-23)

| Test | Before | After | Why |
|---|---|---|---|
| `test_monte_carlo_results_widget.py::test_the_plots_of_a_batch_of_100000_runs_are_made_within_50_ms`, now `..._take_under_50_ms_of_the_gui_thread` | timed figure, JSON and page on the calling thread, best of three under 50 ms | times `InsightPlot.show_figure` (the figure on the GUI thread, the page started in the worker), best of three under 50 ms; checks the page written (over 1 MB), shown, and the older pages removed | the JSON, the page and its file moved to a worker (`docs/DECISIONS.md`, "Monte Carlo plot pages written off the GUI thread"); the limit is unchanged and the test checks more |

## A cancelled Monte Carlo batch leaves no process (2026-11-23)

No existing test or fixture changed. One test is new:
`tests/gui/test_run_worker.py::test_a_cancelled_batch_leaves_no_process_that_its_pool_started_late`
(`docs/DECISIONS.md`, "A cancelled Monte Carlo batch leaves no process").

## The GUI thread outranks the 3D View's software drawing (SRelD K-40, 2026-11-24)

No existing test changed; the move test
`test_detach_and_attach_take_under_50_ms_on_the_gui_thread` keeps its
plain 50 ms limit and reaches the views as before. Added:
- `tests/gui/test_breakout.py::test_no_thread_that_draws_the_3d_view_outranks_the_gui_thread`:
  twelve moves of the 3D View, with time for the page to draw; every
  thread of the process that used 50 ms of processor time or more meanwhile
  has at most the GUI thread's priority (Windows: `GetThreadPriority`;
  Linux: minus the nice value; skipped elsewhere). It fails without the
  fix (on Linux as root: the GPU thread and the four `llvmpipe` threads
  at 8, the GUI thread at 0).
- `tests/gui/test_breakout.py::test_the_3d_view_draws_each_new_size_of_its_page_once`:
  after each of four moves the page's frames, recorded by a wrapper of
  `MV.render`, end at the canvas's size and never repeat a size. It fails
  without the fix (`768x553, 768x553, 989x553, 989x553`).
- `tests/gui/test_background_threads.py::test_install_gives_the_gui_thread_the_priority_of_chromium_s_drawing_threads`:
  `install()` raises the GUI thread's priority (on Linux its nice value
  where allowed), a worker started from it takes the same, and
  `uninstall()` gives back the thread's own.

## Monte Carlo phase C, item 1: the atmospheric density dispersion (2026-11-24)

No GUI test reaches a widget another way. Three tests pin the schema
version; their pins moved with the step 7 to 8 (decision MC-40):

| Test | Before | After | Why |
|---|---|---|---|
| `tests/test_scenario_schema.py::test_a_requirement_has_its_fields_and_round_trips` | `CURRENT_SCHEMA_VERSION == 7` | `== 8` | the schema is at version 8 |
| `tests/test_scenario_schema.py::test_the_batch_seed_is_optional_and_saved_only_when_set` | a saved seed at `schema_version` 7 | at 8 | the same |
| `tests/test_migrations.py::test_the_step_from_6_to_7_only_sets_the_version` | the migrated file ends at `7 == CURRENT_SCHEMA_VERSION` | ends at `CURRENT_SCHEMA_VERSION` ("and the steps after it") | as the step from 5 to 6 already does; the step itself is still checked to give 7 |

New tests:
- `tests/gui/test_monte_carlo_editor.py`:
  `test_the_density_scale_has_no_spacecraft_and_starts_at_the_models_own_density`
  and `test_a_saved_density_scale_shows_as_saved_and_a_negative_bound_is_refused`.
- `tests/test_monte_carlo.py`:
  `test_a_drawn_density_scale_reaches_the_drag_of_the_run` (scale 2 gives
  twice the decay of scale 1 on a 300 km orbit),
  `test_the_density_that_drag_reads_is_the_models_times_the_scale` (each
  of the three atmosphere models),
  `test_a_negative_density_scale_fails_the_run_with_a_message`,
  `test_a_uniform_density_scale_with_equal_bounds_gives_that_scale`,
  `test_a_density_scale_without_an_atmosphere_is_refused_by_the_engine_too`
  and
  `test_a_seeded_batch_draws_the_same_density_scales_again_and_its_cases_run_again`
  (the batch seed, the Runs table, its CSV, the report, Run This Case).
- `tests/test_scenario_schema.py`: the density scale validates with each
  model and round-trips; a badly formed one is refused naming the field;
  one that would change nothing is refused.
- `tests/test_migrations.py`: `test_the_step_from_7_to_8_only_sets_the_version`
  and `test_a_version_8_file_is_refused_by_a_build_that_reads_version_7`.

## Monte Carlo workers report through a relay (2026-11-24)

No existing test changed. Added:
`tests/gui/test_monte_carlo_results_widget.py::test_a_view_deleted_while_its_workers_run_gets_no_late_result`
(the Statistics plot, the statistics' computer and the report writer
deleted while their workers run; the late results are dropped). It does
not reproduce the Windows failure on Linux; see `HISTORY.md`.

## The pointing error budget, scope B (2026-11-24)

The budgets section's own version steps from 1 to 2 (PE-17), and the
Budgets area gains a Pointing tab after Mass (PE-1, the owner's answer
5). Three existing tests and one fixture follow; no assertion is
weakened:

| Test or fixture | Before | After | Why |
|---|---|---|---|
| `tests/gui/test_budgets_area.py::test_the_budgets_area_follows_results_with_its_four_pages` | tabs `Equipment, Power, Mass, Propellant` | tabs `Equipment, Power, Mass, Pointing, Propellant` | the owner's place for the new tab; the test still checks the whole list and its order |
| `tests/test_budgets_schema.py::test_a_minimal_section_is_only_its_version` | `{"version": 1}` saves as itself | `{"version": 2}` saves as itself | the current version; a version 1 section is now migrated (tested in `tests/test_pointing_budget_schema.py`) |
| `tests/test_budgets_schema.py::test_each_rule_refuses_bad_input_and_names_it` (the version case) | version 2 refused | version 3 refused | 2 is now the version read; the next one is refused by name, as before |
| `tests/budgets_fixtures.py` (`SECTION`) | `"version": 1` | `"version": 2` | the fixture is a current section, so its round trip stays byte for byte; `tests/data/budgets/sbs_microsat_250kg_clean.json` stays at version 1 and is now also a migration case |

New: `tests/test_pointing_budget.py` (the selection table cell by cell
with hand cases, the sum, the probability factor and the margin, the
line of sight, the window shares against a direct search, "TBD", the
unit conversion, the scenario's sensors, the command line and the API),
`tests/test_pointing_budget_schema.py` (round trip, the migration, each
validation rule, a section with only a pointing budget) and
`tests/gui/test_budgets_pointing.py` (the tab, its empty states, edits
into the scenario with save and undo, the result's status icons and
words, Add Scenario Sensors, Copy as CSV, names, both themes, 1280 x 720
and the 50 ms limit). Each fails without the change.

## A Monte Carlo plot page that Windows holds is deleted later (2026-11-24)

| Test | Before | After | Why |
|---|---|---|---|
| `tests/gui/test_monte_carlo_results_widget.py::test_the_plots_of_a_batch_of_100000_runs_take_under_50_ms_of_the_gui_thread` | the older pages gone at once after the newest is shown | waits up to 10 s until only the newest page is left | on Windows the web view can still hold the page shown before; it is now deleted on a retry (`docs/DECISIONS.md`, same title). The assertion (only the newest page left) is unchanged |

New: `test_a_page_the_web_view_still_holds_is_deleted_a_little_later`
(fails without the retry).

## A uniform dispersion with equal bounds (MC-41, 2026-11-24)

No existing test changed. Added to `tests/test_monte_carlo.py`:
`test_a_uniform_dispersion_with_equal_bounds_gives_that_value` (four
cases) and `test_a_batch_with_an_untouched_new_dry_mass_dispersion_runs`.

## The owner confirmed Q1 to Q8 (2026-11-24)

Wording only: the docstrings of `test_cli.py::test_monte_carlo_exits_5_when_a_requirement_is_not_shown_met`,
`test_monte_carlo.py::test_a_case_of_a_changed_scenario_is_refused_with_both_hashes` and
`test_monte_carlo_requirements.py::test_a_crashed_run_counts_as_not_met_and_is_shown_apart`
say "confirmed" instead of "provisional". No assertion changed.

## Templates for every feature, batch A: templates 39 to 42 (2026-11-24)

No GUI test reaches a widget another way. Two tests pin the number of
templates; only that number changed (decision TPL-A4):

| Test | Before | After | Why |
|---|---|---|---|
| `tests/gui/test_home.py::test_every_template_has_a_card_with_its_type_orbit_and_first_sentence` | `len(files) == 37` | `== 41` | four templates added |
| `tests/gui/test_home.py::test_the_filter_narrows_the_cards_and_says_how_many` | "4 of 37", 37 cards | "4 of 41", 41 cards | the same; the four Monte Carlo cards are unchanged |
| `tests/test_monte_carlo_statistics.py::test_no_template_has_a_false_finding` | `len(paths) == 37` | `== 41` | the same |

One test helper changed: `tests/golden_capture.py` compares a
`navigation_error.` series like a `sensor.` one on another C++ standard
library (decision TPL-A3). No existing template has such a series, so no
existing comparison changes.

New tests:
- `tests/test_template_claims.py`:
  `test_39_each_orbit_input_flies_the_orbit_it_states`,
  `test_40_the_thruster_raises_the_orbit_against_drag_and_spends_what_the_rocket_equation_says`,
  `test_41_velocity_pointing_stays_within_what_the_navigation_errors_imply`
  and `test_42_the_tabular_atmosphere_decays_otherwise_than_nrlmsise_00`.
- `tests/test_golden_outputs.py`:
  `test_a_navigation_error_compares_value_by_value_only_on_the_library_that_recorded_it`.
- The tests that run every template now run the four new ones too (their
  golden files and hashes are new).

## Template 38: the Budgets area (2026-11-24)

Decision TB-8. Three tests pin the number of templates. Each changes only
that count. One test pinned that no template has a budgets section; it
now names template 38 as the exception (last row). No GUI test reaches a
widget another way.

| Test | Before | After | Why |
|---|---|---|---|
| `tests/gui/test_home.py::test_every_template_has_a_card_with_its_type_orbit_and_first_sentence` | `len(files) == 41` (develop, with templates 39 to 42) | `== 42` | template 38 is new |
| `tests/gui/test_home.py::test_the_filter_narrows_the_cards_and_says_how_many` | "4 of 41"; 41 cards and "41" | "4 of 42"; 42 cards and "42" | template 38 is new; its text does not match "monte carlo", so the filter still shows 4 |
| `tests/test_monte_carlo_statistics.py::test_no_template_has_a_false_finding` | `len(paths) == 41` | `== 42` | template 38 is new |
| `tests/test_budgets_schema.py::test_a_scenario_without_budgets_saves_as_before` | every template has no `budgets` section | template 38 is named in `_TEMPLATES_WITH_A_SECTION` and must have a section; every other template is checked as before; every template still saves byte for byte | template 38 is made to show the section (TB-6); not a count, so the owner may want to confirm it |

New tests:
- `tests/test_template_claims.py`:
  `test_38_the_power_mass_and_pointing_budgets_are_complete` (every
  number of the section has its example source and no placeholder; the
  power per system mode, the duty-cycle average, the mass totals and the
  three pointing requirements, with the functions of the Power, Mass and
  Pointing pages and the `budgets` command) and
  `test_38_the_propellant_budget_fits_the_tank` (slow: the propellant
  total, with the function of the Propellant page and the `budget`
  command).
- Template 38 joins every test that walks the templates (the golden
  file, the hashes, the wizard, the forms, the descriptions).

## Templates in categories (2026-11-24)

Home shows the template cards in groups by category (decisions TC-1 to
TC-4). One existing test changed how it reaches the cards; what it
checks is the same.

| Test | Before | After | Why |
|---|---|---|---|
| `tests/gui/test_home.py::test_the_keyboard_reaches_the_cards_once_and_moves_with_the_arrows` | the cards by `home.cards` (file order); the card under the second one as `home.cards[1 + columns]` | the cards by `home.grid.cards` (the order shown); the card under the second one found on the screen (`_card_below`: the next row of cards, the same column, or that row's last card when it is shorter) | `home.cards` stays in file order (`select(0)` is still template 01); the first card shown is now 22, and with headings between the groups a row down is no longer "index + columns". The test still checks one Tab stop, Right, Down by a row, End, Home and Enter |

New tests:
- `tests/test_template_catalog.py`: every template file has exactly one
  catalog entry (a new file without one fails with "add it to
  `catalog.py`"), every entry names a file that is there, the folder
  holds only scenarios, the categories' titles and lines, the order and
  groups with a file that has no entry, the README's catalog and the
  User Manual's "Which template next?" table against `catalog.py`.
- `tests/gui/test_home_categories.py`: the headings in catalog order
  with each group's cards under its heading; the category list; the two
  filters combined; the count against the folder; the empty state and
  its action; a template opened from a group (Enter, Open template,
  double-click, and Open template in the window); Up and Down across a
  heading; the command palette's template entries in catalog order with
  their category.

## Templates for every feature, batch B: templates 43 to 47 (2026-11-24)

No GUI test reaches a widget another way. The tests that pin the number
of templates changed only that number, and the Home filter test the set
of cards its words match (decision TPL-B7):

| Test | Before | After | Why |
|---|---|---|---|
| `tests/gui/test_home.py::test_every_template_has_a_card_with_its_type_orbit_and_first_sentence` | `len(files) == 42` | `== 47` | templates 43 to 47 are new |
| `tests/gui/test_home.py::test_the_filter_narrows_the_cards_and_says_how_many` | the cards 09, 25, 34, 37; "4 of 42"; 42 cards and "42" | the cards 09, 25, 34, 37, 44; "5 of 47"; 47 cards and "47" | template 44 is a Monte Carlo template, so "monte carlo" also finds it |
| `tests/test_monte_carlo_statistics.py::test_no_template_has_a_false_finding` | `len(paths) == 42` | `== 47` | templates 43 to 47 are new; 44's five dispersions have no false finding |

One test helper changed: `tests/golden_capture.py` runs a template's
Mission Sequence with `allow_scripts=True` (decision TPL-B4). No
template before 46 has a script block, so no existing comparison
changes.

New tests in `tests/test_template_claims.py`:
`test_43_the_model_gives_the_mass_properties_of_its_cylinders_spheres_and_mesh`,
`test_44_the_density_scale_sets_the_decay_and_every_case_turns_onto_the_sun` (slow),
`test_45_the_conservative_sun_decays_the_orbit_faster_over_a_chained_run` (slow),
`test_46_the_sequence_fires_in_a_loop_until_420_km_and_the_script_reports_the_orbit`
and `test_47_each_faulty_sensor_reports_its_fault_and_the_attitude_is_the_same`.
The tests that run every template now run the five new ones too (their
golden files and hashes are new).

## The 3D View's resize test waits for the new size (2026-11-24)

On CI's Windows runner (#331, commit `b978847`, job 138824780184) the
3D View had not drawn its new size 500 ms after the view moved back
into the window: the last frame was 980x553, the page 1171x465. The
test waited a fixed 500 ms. The same test passed on the commit before,
and no code of the 3D View changed.

| Test | Before | After | Why |
|---|---|---|---|
| `tests/gui/test_breakout.py::test_the_3d_view_draws_each_new_size_of_its_page_once` | after each move, a fixed wait of 500 ms, then the frames drawn | after each move, wait until the last frame drawn has the page's size (at most 5 s), then 500 ms more, then the frames drawn | A loaded runner draws later. The test still checks that the new size is drawn and that no two frames in a row have the same size; the 500 ms after the new frame still catches the second frame of the same size (K-40) |

## The pointing page's timing test takes the best of five (2026-11-25)

On CI's Linux runner the test failed twice on code that passes: the
median of five computations was 52.5 ms (`develop` at `67ccf4d`, run
45500836193, first attempt) and 54.5 ms (#335, job 138904643737), with
single steps from 23 to 61 ms. On the development machine the steps take
about 15 and 12 ms.

| Test | Before | After | Why |
|---|---|---|---|
| `tests/gui/test_budgets_pointing.py::test_the_page_shows_a_large_budget_in_steps_under_50_ms` | the median of five under 50 ms, for the tables and for the result | the best of five under 50 ms, for each | The runner's other work decides the slower steps. The other 50 ms tests of the GUI thread already take the best of their runs, "so a busy test machine does not decide it" (`test_monte_carlo_results_widget.py`, the plots of 100 000 runs). The limit stays 50 ms (design rule 6), the budget stays 12 requirements and 30 contributors, and each step is still computed from nothing |

## Feature access (2026-11-24)

No existing test changed how it reaches a widget, and none changed what
it checks.

The GUI tests' guard against blocking dialogs (`tests/gui/conftest.py`,
`_no_blocking_dialogs`) now also replaces `QInputDialog`'s getters
(`getItem`, `getText`, `getMultiLineText`, `getInt`, `getDouble`), as it
replaces `QMessageBox`'s and `QFileDialog`'s: one opened during a test
fails the test with its name instead of hanging the suite (decision
FA-8). The tests that drive one replace it themselves, which takes
precedence, as before.

New tests:
- `tests/test_feature_access.py`: every command-line command and flag
  has its row on `docs/reference/feature-access.md`; every link and named
  test there exists; the summary counts the rows; every scenario field is
  named in the GUI code or listed with its reason.
- `tests/gui/test_feature_access_gui.py`: every command is in the palette
  and runs from it; the palette's pages, settings and exports open; the
  page names every command with its keys; the pointing commands, the
  Tools › Scenario commands, the File exports and the run views' empty
  states end to end; a long palette entry neither scrolls the list
  sideways nor hides the keys (FA-10).

## The command line's features in the app (2026-11-29)

One existing test changed, as decision FA-9 allowed: Reports › Exports
has one more row, "Run comparison" (decision FA-11).

| Test | Before | After | Why |
|---|---|---|---|
| `tests/gui/test_reports_and_settings.py::test_every_export_is_listed_never_written_at_first` | `len(EXPORTS) == 23`; the set of the 22 export names | `len(EXPORTS) == 24`; the same set and "Run comparison" | The new row of `compare --out` (FA-9, FA-11). The test lists every row's name, so the new name is in its set; the headings, the "never" and the non-empty cells are checked as before |

No other test changed how it reaches a widget or what it checks.

New tests:
- `tests/gui/test_cli_features_gui.py`: Export JSON... writes the bytes of
  `compare --out`, and File › Export Run Comparison... and the Exports row
  open Compare; Scenario › Environment names the file
  `spaceweather-resolve` names, with its days and notes; the Link Budget
  at a Geometry window gives `link-budget`'s figures, verdict and
  `--explain` traces, with a range given and from the orbit, and opens
  from the Dashboard's What if...; Reproduce a Bundle... prints
  `reproduce`'s lines, compares the two runs, refuses a folder that is
  not a bundle, cancels, and runs script blocks only after the dialog.
- `tests/test_feature_access.py::test_every_command_line_command_has_a_path_in_the_app_or_a_reason`:
  a command without a path in the app fails unless it is in the backlog
  or on the owner's CLI-only list, with its reason (FA-15).

## A gyroscope's angle error from the time between attitude fixes (2026-11-30)

The budgets section's own version steps from 2 to 3 (PE-22). The tests
and the fixture that pin the version follow; no assertion is weakened
and no GUI test reaches a widget another way:

| Test or fixture | Before | After | Why |
|---|---|---|---|
| `tests/test_pointing_budget_schema.py::test_the_version_is_2`, now `test_the_version_is_3` | `BUDGETS_VERSION == 2`, one step | `BUDGETS_VERSION == 3`, the steps 1 to 2 and 2 to 3 | the current version; the steps are listed whole, as before |
| `tests/test_pointing_budget_schema.py::test_a_version_1_section_opens_as_version_2_with_nothing_else_changed`, now `..._opens_at_the_current_version_...` | opens and saves as version 2 | opens and saves as version 3 | a version 1 section now takes both steps; the rest of the section is compared whole, as before |
| `tests/test_pointing_budget_schema.py::test_the_subsection_round_trips_and_saves_only_what_it_sets`, `test_the_older_sbs_example_still_opens` | version 2 | version 3 | the current version |
| `tests/test_pointing_budget_schema.py::test_migrate_section_steps_only_known_versions` | 1 and 2 give 2; 3 is left | 1, 2 and 3 give 3; 4 is left | the current version; an unknown version is still left for validation |
| `tests/test_pointing_budget_schema.py::test_a_newer_section_is_refused_by_name` | version 3 refused, "it reads 2" | version 4 refused, "it reads 3" | the next version is refused by name, as before |
| `tests/test_budgets_schema.py::test_a_minimal_section_is_only_its_version` | `{"version": 2}` | `{"version": 3}` | the current version |
| `tests/test_budgets_schema.py::test_each_rule_refuses_bad_input_and_names_it` (the version case) | version 3 refused | version 4 refused | the next version |
| `tests/budgets_fixtures.py` (`SECTION`) | `"version": 2` | `"version": 3` | the fixture is a current section, so its round trip stays byte for byte |

`tests/test_scenario_hashes.py` reads the two hashes of template 38
recorded again (`docs/changes.md`, 2026-11-30).

New tests: the rule with a hand case, a time that is TBD or not given,
and a gyroscope without a rate noise (`tests/test_pointing_budget.py`);
the field's round trip, its refusals and the migration from 2
(`tests/test_pointing_budget_schema.py`); the two fields of Budgets ›
Pointing into the scenario and Add Scenario Sensors with them
(`tests/gui/test_budgets_pointing.py`).

## The dialog guard's inner tests are window tests (2026-11-30)

On CI (#344, job 141605485512) the inner pytest run of the dialog-guard
test crashed: Python's garbage collector ran in the 3D View's space
weather warm-up thread while the figure warm-up thread worked
("Garbage-collecting", a segmentation fault; SRelD K-44). The copied
`tests/gui/conftest.py` collects garbage on the GUI thread only for a
test marked `requires_gui`, and the inner tests had no mark.

| Test | Before | After | Why |
|---|---|---|---|
| `tests/gui/test_dialog_guard.py::test_dialogs_fail_the_test_instead_of_hanging_the_suite` | the three inner tests without a mark | the inner tests marked `requires_gui`, as the suite's window tests are | The copied conftest then installs the same guard as for every window test. A check run with the copied conftest showed the automatic collector off in a marked test and on in an unmarked one. The test checks the same three outcomes |

## App texts that name the right place (2026-11-30)

Two existing tests changed their expected string only, as the hard rules
allow: the text they check changed, and each checks the same thing as
before (decision DOC-48).

| Test | Before | After | Why |
|---|---|---|---|
| `tests/gui/test_ccsds_gui.py::test_reports_exports_lists_the_ccsds_files` | `made_in == "Tools › Export Orbits as CCSDS..."` | `made_in == "File › Export Orbits as CCSDS..."` | The Exports row now names the menu that has the item. The docstring of `test_export_orbits_writes_a_conforming_opm_per_spacecraft` names the same path |
| `tests/test_offline.py::test_a_run_with_a_support_file_missing_stops_instead_of_downloading` | `match="Reference data dialog"` | `match="Reference data window"` | The message names the window as the term list does |

No test changed how it reaches a widget.

## How was this computed? (2026-12-01)

One existing test changed its expected list only (decisions TR-21, TR-22).

| Test | Before | After | Why |
|---|---|---|---|
| `tests/gui/test_workspace.py::test_the_view_analyses_and_tools_commands` | the View commands' labels, in order | the same, with "How Was This Computed?" after "Calculation" | A new View command, View > How Was This Computed? (`Ctrl+Shift+I`) |

No test changed how it reaches a widget.

## Four small fixes (2026-12-02)

One existing test changed its expected string only, as the hard rules
allow: the text it checks changed, and it checks the same thing as
before (decision DOC-49).

| Test | Before | After | Why |
|---|---|---|---|
| `tests/gui/test_data_panel_widget.py::test_a_failed_read_is_shown_with_retry_and_retry_reads_again` | `"Reference data: open the Reference data dialog"` | `"Reference data: open the Reference data window (Tools › Reference Data...)"` | The tooltip names the window and its menu item, as the term list does |

No test changed how it reaches a widget.

## The Trace panel: header, equation, inputs (2026-12-07)

Three existing tests changed how they reach a widget (slice TR-R1a-11,
decision TR-24). The panel shows the same facts in value sheets, so
each test reads them there. No assertion was dropped.

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/gui/test_calculation_panel.py::test_the_panel_shows_a_trace_and_opens_the_numbers_it_is_built_from` | the text of `panel.value_labels`, one label per input ("dV = 100 [m/s]   delta-V") | the rows of `panel.inputs_sheet` and `panel.intermediates_sheet` (("delta-V (dV)", "100", "m/s")): the same name, symbol, value and unit | The inputs are a `ValueSheet` |
| the same test | `panel.notes_label.text() == "Note: one burn"`; `panel.notes_label.isHidden()` | `panel.notes_list.text() == "- one burn"`; `panel.notes_list.isHidden()` | The notes are a `NoteList` |
| `tests/gui/test_trace_affordance.py::test_the_panel_shows_the_catalogue_entry_the_model_and_the_code` | the entry's title, its model page, the model and the code in `panel.catalogue_label` | the title in `panel.equation_title_label`, the model page in the tooltip of `panel.model_page_button`, the model and the code in `panel.header_sheet` | The header and the equation are parts of their own |

## How was this computed?: the icon (2026-12-07)

One existing test changed its expected string only (slice TR-R1a-14,
decision TR-28): the text it checks changed, and it checks the same
thing as before.

| Test | Before | After | Why |
|---|---|---|---|
| `tests/gui/test_calculation_panel.py::test_a_results_overview_card_shows_how_its_figure_was_computed` | `card.toolTip() == "Show how this was computed"` | `card.toolTip() == "Click: how this was computed"` | The design's tooltip for the cards (section 7) |

No test changed how it reaches a widget.

## The Calculation panel is the Trace panel (2026-12-07)

Two existing tests reach the panel by its name, and the name changed
(slice TR-R1a-26, decisions TR-22 and TR-40): View › Calculation is
View › Trace, and the dock's title is "Trace". Each checks the same
thing as before.

| Test | Before | After | Why |
|---|---|---|---|
| `tests/gui/test_shell_chrome.py` (the dock title bars' buttons) | `(window.calculation_dock, "Calculation", "")` | `(window.calculation_dock, "Trace", "")` | The dock's new title, in its buttons' names |
| `tests/gui/test_workspace.py::test_the_view_analyses_and_tools_commands` | the View commands list "Calculation"; `trigger("View", "Calculation")` | "Trace"; `trigger("View", "Trace")` | The command's new label |

## trace.json and the calculation report from the app (2026-12-07)

Two existing tests list one more item (slices TR-R1a-24 and -25,
decisions TR-38 and TR-39): **Export all** writes `trace.json` too, and
Reports › Exports lists the calculation report. Each test checks every
item it checked before, and the new one.

| Test | Before | After | Why |
|---|---|---|---|
| `tests/gui/test_plot_workspace.py::test_export_all_writes_every_plot_its_data_and_the_provenance` | the folder holds the two images, the two CSV files and `provenance.json` | the same files and `trace.json` | Export all writes how the run's numbers were computed (ICD 5.3.3.11) |
| `tests/gui/test_reports_and_settings.py::test_every_export_is_listed_never_written_at_first` | 24 exports listed | 25, with "Calculation report" (slice TR-R1a-25, decision TR-39) | The new export is listed in Reports › Exports; every column of every row is still checked |

No test changed how it reaches a widget.

## Release 2.20.0: the space weather refreshed (2026-12-06)

The bundled CelesTrak file of 2026-12-06 has observations to 2026-12-05.
One existing GUI test changed, as at the 2.13.0 refresh. Its inventory
fixture names the bundled space-weather file with the date range of the
real file, because the Reference data window shows the bundled file's
own range in that row.

| Test | Before | After | Why |
|---|---|---|---|
| `test_labels.py::test_the_reference_data_window_has_no_sideways_scroll_at_1280_by_720` (via the `_INVENTORY` fixture) | the space-weather row covers "1957-10-01 to 2041-10-31 (observed to 2026-11-18)" | "... (observed to 2026-12-05)" | The last observed day of the refreshed file; the assertion is unchanged |

Four tests in `tests/test_spaceweather.py` read the new lines of the
shipped file. Three pin its raw lines, as at the 2.13.0 refresh. NOAA
revised its monthly forecast, so the January 2030 value is 76.5 sfu (it
was 76.6), and the mean observed Ap is 12.82 (it was 12.83). The fourth,
`test_a_celestrak_csv_with_forecast_rows_reads_like_the_text_file`,
takes its day of the daily forecast on 2026-12-20, because 2026-11-20 is
now an observed day. No test changed how it reaches a widget.

## NASA MSFC's December 2026 prediction (2026-12-07)

The bundled MSFC prediction is now `dec2026f10-prd.txt` (SRelD K-55,
decision SW-1). One existing GUI test changed. Its inventory fixture
names the bundled prediction, as the Reference data window does.

| Test | Before | After | Why |
|---|---|---|---|
| `test_labels.py::test_the_reference_data_window_has_no_sideways_scroll_at_1280_by_720` (via the `_INVENTORY` fixture) | the solar-activity prediction row names `nov2026f10-prd.txt` | `dec2026f10-prd.txt` | The name of the bundled file; the assertion is unchanged |

Four tests in `tests/test_spaceweather.py` and one in
`tests/test_template_claims.py` read the values of the new file: January
2030 at the 50th percentile is 74.0 sfu and Ap 10.8 (it was 74.1 and
11.3), at the 95th 78.7 sfu and Ap 15.5 (it was 78.7 and 15.9); June 2027
is 103.9 sfu (it was 104.3); the table starts in June 2026 (it started in
May) and has 185 months (it had 186). No test changed how it reaches a
widget.

One golden-file tolerance changed (decision SW-5). Template 33's wheel
speeds moved by 1.19e-6 of their scale on the Linux CI runner, against
1e-6 allowed; the development machine gives the stored output exactly.

| Test | Before | After | Why |
|---|---|---|---|
| `test_golden_outputs.py::test_every_template_gives_its_recorded_outputs[33_microsat_thermal]` (via `AMPLIFIED_SERIES` in `golden_capture.py`) | template 33's wheel speeds held to 1e-6 of their scale | 1e-5, as template 27's | Last-bit difference between two Linux builds; every other series of template 33 keeps 1e-6 |
| `test_golden_outputs.py::test_only_the_named_amplified_series_gets_a_wider_tolerance` | checks templates 27 and 07 | also checks that template 33 allows 4e-6 and still catches 2e-4 | Covers the new entry |

## Release 2.21.0: the space weather refreshed (2026-12-07)

The bundled CelesTrak file of 2026-12-07 has observations to 2026-12-06.
One existing GUI test changed, as at the 2.20.0 refresh. Its inventory
fixture names the bundled space-weather file with the date range of the
real file, because the Reference data window shows the bundled file's
own range in that row.

| Test | Before | After | Why |
|---|---|---|---|
| `test_labels.py::test_the_reference_data_window_has_no_sideways_scroll_at_1280_by_720` (via the `_INVENTORY` fixture) | the space-weather row covers "1957-10-01 to 2041-10-31 (observed to 2026-12-05)" | "... (observed to 2026-12-06)" | The last observed day of the refreshed file; the assertion is unchanged |

Two tests in `tests/test_spaceweather.py` read the new lines of the
shipped file. They pin its raw lines, as at the 2.20.0 refresh: the
update time, the last observed day (2026-12-06: Ap 6, F10.7 136.2 sfu)
and the first day of the daily forecast (2026-12-07). The January 2030
value (76.5 sfu) and the mean observed Ap (12.82) do not change. The
docstring of `test_noaa_fills_only_the_months_before_msfc_starts` names
the new file and its last day of the daily forecast (2027-01-20); its
assertions do not change. No test changed how it reaches a widget.

## Release 2.21.0: two failures of the local PDF tests (2026-12-07)

CI skips the tests of `tests/test_pdf_docs.py` that build a PDF, because
it has no pandoc. On the release's code, two of them failed locally, on
`develop` too. One test helper changed; no assertion changed.

| Test | Before | After | Why |
|---|---|---|---|
| `test_pdf_docs.py::test_the_pdf_edition[user-manual]` (via the helper `_pdf_objects`) | each compressed stream decompressed as the pattern found it | a stream that does not decompress is tried again with a last byte 0x0A | qpdf writes `endstream` right after the data. When the compressed data ends with 0x0A, the pattern's optional line break took that byte, so two object streams of the User Manual did not decompress, and 92 of its bookmarks were not found. The check of each bookmark is unchanged |

The other failure, `test_every_section_of_the_icd_is_in_the_pdf`, is
fixed in the ICD, not in the test. Its heading "5.3.1.4 Project file
(`.smsproj`)" printed as "Project file ( .smsproj )", because a code
span has padding. The heading is now "5.3.1.4 Project file (.smsproj)".
No test changed how it reaches a widget.

## Monte Carlo phase C, MC-C1a: maneuver execution errors (2026-12-07)

No GUI test reaches a widget another way. Four tests pin the schema
version; their pins moved with the step 8 to 9 (decision MC-43), as at
the step 7 to 8 (MC-40):

| Test | Before | After | Why |
|---|---|---|---|
| `tests/test_scenario_schema.py::test_a_density_scale_has_no_spacecraft_validates_with_each_atmosphere_model_and_round_trips` | `CURRENT_SCHEMA_VERSION == 8` | `== 9` | the schema is at version 9 |
| `tests/test_scenario_schema.py::test_a_requirement_has_its_fields_and_round_trips` | `CURRENT_SCHEMA_VERSION == 8` | `== 9` | the same |
| `tests/test_scenario_schema.py::test_the_batch_seed_is_optional_and_saved_only_when_set` | a saved seed at `schema_version` 8 | at 9 | the same |
| `tests/test_migrations.py::test_the_step_from_7_to_8_only_sets_the_version` | the migrated file ends at `8 == CURRENT_SCHEMA_VERSION` | ends at `CURRENT_SCHEMA_VERSION` | as the steps from 5 and 6 already do; the step itself is still checked to give 8 |

New tests:
- `tests/gui/test_monte_carlo_editor.py`:
  `test_a_burn_error_names_its_spacecraft_starts_at_no_error_and_shows_its_unit`.
- `tests/test_monte_carlo.py`:
  `test_the_burn_errors_turn_and_scale_the_commanded_delta_v`,
  `test_a_normal_magnitude_error_does_not_turn_a_burn_round`,
  `test_a_drawn_magnitude_error_reaches_the_burn_of_the_run` (+10 % flies
  as an 11 m/s burn),
  `test_the_burn_errors_reach_a_lambert_transfer`,
  `test_a_seeded_batch_draws_the_same_burn_errors_again_and_its_cases_run_again`
  (the batch seed, the Runs table, the report, Run This Case) and
  `test_a_burn_error_without_a_burn_is_refused_by_the_engine_too`.
- `tests/test_scenario_schema.py`: a burn error validates and
  round-trips; a badly formed one is refused naming the field; one that
  would change nothing is refused.
- `tests/test_migrations.py`: `test_the_step_from_8_to_9_only_sets_the_version`
  and `test_a_version_9_file_is_refused_by_a_build_that_reads_version_8`.

## Monte Carlo phase C, MC-C1b: thruster force and misalignment (2026-12-07)

No existing test changed. New tests:
- `tests/test_monte_carlo.py`:
  `test_the_drawn_thruster_errors_reach_the_thrusters_that_fly`,
  `test_a_seeded_batch_draws_the_same_thruster_errors_again_and_they_change_the_attitude`
  and `test_a_thruster_error_without_thrusters_that_fly_is_refused_by_the_engine_too`.
- `tests/test_scenario_schema.py`: a thruster error validates and
  round-trips; a badly formed one is refused naming the field; one that
  would change nothing is refused.
- `tests/gui/test_monte_carlo_editor.py`:
  `test_a_thruster_error_starts_at_no_error_and_shows_its_unit`.

## Monte Carlo phase C, MC-C1c: reaction-wheel friction and torque bias (2026-12-07)

No existing test changed. New tests:
- `tests/test_monte_carlo.py`:
  `test_the_drawn_wheel_friction_and_bias_reach_the_wheels`,
  `test_a_seeded_batch_draws_the_same_wheel_errors_again_and_they_change_the_wheels`
  and `test_a_batch_without_a_wheel_bias_builds_no_bias_module`.
- `tests/test_scenario_schema.py`: a wheel error validates and
  round-trips; a badly formed one, or one that would change nothing, is
  refused.
- `tests/gui/test_monte_carlo_editor.py`:
  `test_a_wheel_error_starts_at_no_error_and_shows_its_unit`.

## Monte Carlo phase C, MC-C1d: propellant load and centre of mass (2026-12-07)

No existing test changed. New tests:
- `tests/test_monte_carlo.py`:
  `test_a_drawn_propellant_load_is_the_tanks_starting_mass`,
  `test_a_drawn_centre_of_mass_is_added_to_the_configured_one_and_changes_the_attitude`
  and `test_a_propellant_draw_without_a_tank_is_refused_by_the_engine_too`.
- `tests/test_scenario_schema.py`: a propellant load validates and
  round-trips, one outside the tank or without a tank that flies is
  refused; a centre-of-mass spread validates, round-trips and needs
  attitude.
- `tests/gui/test_monte_carlo_editor.py`:
  `test_a_propellant_load_starts_at_the_tanks_own_load`.

## Monte Carlo phase C, MC-C2: custom outcomes (2026-12-07)

No existing test changed. New tests:
- `tests/test_monte_carlo_results.py`:
  `test_a_series_reduces_to_the_known_number` (five reductions),
  `test_a_series_that_cannot_reduce_says_why` and
  `test_a_runs_custom_outcomes_are_its_series_reduced_and_reach_the_table_and_requirements`.
- `tests/test_monte_carlo.py`:
  `test_a_batch_keeps_its_custom_outcomes_and_judges_a_requirement_on_them`.
- `tests/test_scenario_schema.py`: a custom outcome validates and
  round-trips, a badly formed one is refused, a requirement on another
  spacecraft's outcome is refused.
- `tests/gui/test_monte_carlo_editor.py`:
  `test_a_requirement_on_a_custom_outcome_keeps_it`.

## Monte Carlo phase C: custom outcomes on the Monte Carlo page (2026-12-07)

- `tests/gui/test_field_editability.py`: the `monte_carlo` page also
  claims `MonteCarloOutcomeConfig`, the record of its new Custom
  outcomes list. A claim added; no check weakened.
- New tests in `tests/gui/test_monte_carlo_editor.py`:
  `test_the_group_keeps_the_custom_outcomes_and_offers_them_to_a_requirement`
  and `test_a_custom_outcome_is_added_edited_and_removed_through_its_form`.

## Monte Carlo phase C, MC-C3: convergence and more cases (2026-12-07)

No existing test changed. New tests:
- `tests/test_monte_carlo_statistics.py`:
  `test_the_running_estimate_and_bound_follow_the_cases_in_order`,
  `test_the_runs_to_show_a_requirement_met_are_the_fewest_with_the_bound_below`
  and `test_the_convergence_table_gives_quarters_and_the_runs_needed`.
- `tests/test_monte_carlo.py`:
  `test_added_cases_draw_what_a_bigger_batch_draws` (with and without a
  batch seed) and
  `test_cases_are_added_only_to_a_batch_of_the_same_scenario`.
- `tests/test_cli.py`:
  `test_add_cases_with_flags_that_do_not_go_with_it_is_a_usage_error`
  and `test_add_cases_grows_the_batch_and_prints_the_convergence`.

## Monte Carlo phase C, MC-C4: envelopes over time (2026-12-07)

No existing test changed. New tests:
- `tests/test_monte_carlo_results.py`:
  `test_the_envelope_is_the_runs_percentiles_at_each_sample`.
- `tests/gui/test_monte_carlo_results_widget.py`:
  `test_a_thermal_batch_offers_the_runs_percentile_envelope`.

## Monte Carlo phase C, MC-C5a: other sampling, engine (2026-12-07)

No existing test changed. New tests in `tests/test_monte_carlo.py`:
`test_a_latin_hypercube_puts_one_run_in_each_stratum_of_each_dimension`,
`test_only_one_number_uniform_and_normal_dispersions_are_designed`,
`test_a_latin_hypercube_batch_covers_each_stratum_once` (with and
without a batch seed) and
`test_a_designed_normal_dispersion_falls_once_in_each_fifth_of_its_distribution`.

## Monte Carlo phase C, MC-C5b: other sampling, schema and app (2026-12-07)

No existing test changed. New tests:
- `tests/test_migrations.py`:
  `test_monte_carlo_sampling_is_random_in_an_older_file_and_kept_when_set`.
- `tests/test_monte_carlo.py`: `test_the_scenarios_sampling_is_the_batchs`.
- `tests/gui/test_monte_carlo_editor.py`:
  `test_the_sampling_is_chosen_on_the_page_and_kept`.
The field editability test covers the new field through the page's
claim of `MonteCarloConfig`.

## Custom outcomes form: the dialog screen check (2026-12-07)

- `tests/gui/test_dialogs_fit_the_screen.py`: the registry of dialog
  classes also builds `monte_carlo_editor._OutcomeEditorDialog`, the
  form of the Custom outcomes list (commit `04e85b7`). An entry added;
  the check is the same for it as for every other dialog.

## Transparency R1a done: the backlog tests and a help key (2026-12-07)

All slices of R1a are in "Done", so "Next release" holds no R1a slice.
Two tests of `tests/test_transparency_records.py` took an R1a slice as
given; they now take the first release that still has slices.

| Test | Before | After | Why |
|---|---|---|---|
| `test_transparency_records.py::test_every_release_is_in_the_backlog_as_slices_of_at_most_8_hours` | the releases under "Next release" were R1a to R6 | they are the last releases of R1a to R6, in order; a release with all slices done leaves the list | R1a is done; the order and the slice checks stay |
| `test_transparency_records.py::test_the_transparency_slices_come_after_every_other_item` | found the first `TR-R1a-` slice | finds the first `TR-R…` slice still to do | Same reason; every other check stays |

`MainWindow.HOW_COMPUTES` was the repository path
`docs/models/how-spacemissionstudio-computes.md`, which
`test_value_rows.py::test_the_window_names_the_manual_not_a_file_of_the_repository`
(UI-43) refuses in window code. The path is now
`engine.equations.HOW_COMPUTES_DOCS`, beside the catalogue's other model
pages, and the window imports it; the test is unchanged.

## Run › Thermal's sweep headings in three lines (2.22.0, 2026-12-08)

The sweep table still scrolled sideways beside the Inspector at 1280 px
in the app's look on Windows CI (#384, job 147203400365): its headings
need about 9 % more width there than on Linux. Each heading is now the
node's name over its extreme over its unit, so a column is as wide as
the node's name (`docs/DECISIONS.md`, "The sweep's headings in three
lines").

| Test | Before | After | Why |
|---|---|---|---|
| `test_thermal_page_audit.py::test_studies_choose_a_parameter_by_its_label` | the sweep's heading 1 is `"bus\nmin [°C]"` | it is `"bus\nmin\n[°C]"` | the new heading; the user's name is still as it is |
| `test_thermal_page_audit.py::test_the_sweep_table_fits_the_page_at_1280` | the wait for no sideways scroll ended in pytest-qt's `TimeoutError` | it ends in a failure that names the widths measured (`_sweep_widths`: the columns' least and whole widths, the view's room, the page, the Inspector, the window) | a failure on a CI runner explains itself; the check, its condition and its 3 s are the same |

## The status bar's room for a message (2026-12-08)

The UI-09 test passed or failed by the order of the tests in a process:
the status bar shows its entries that need attention only once the
window's first read of the reference data is shown, and for the first
window of a process a worker does that read (`docs/DECISIONS.md`, "The
status bar's room for a message, and when its entries show").

| Test | Before | After | Why |
|---|---|---|---|
| `test_shell_chrome.py::test_a_reported_path_is_not_clipped_in_the_status_bar` | measured the bar as it was when the test started | waits first until the window shows its read of the reference data (`_wait_for_the_status_entries`) | the bar has the same entries whatever ran before; every assertion is the same |

New: `test_a_reported_path_is_not_clipped_with_every_status_entry_shown`
(View › Status Bar: All Details, so the rules between entries show on
every machine).

Both tests check the text against the first entry's left edge less
8 px (`<= room - _MESSAGE_INSET`), not against the edge (`< room`).
`QStatusBar` draws a message from x = 6 to 2 px left of that entry. This
checks more, not less. On Windows CI (#393) the new test failed even
`< room`, by a tie (183 px of text, 183 px of room). Without the second
fix the new check fails locally too (`502 <= 509 - 8`).

## Release 2.23.0: the space weather refreshed (2026-12-08)

The bundled CelesTrak file of 2026-12-08 has observations to 2026-12-07.
One existing GUI test changed, as at the 2.21.0 refresh. Its inventory
fixture names the bundled space-weather file with the date range of the
real file, because the Reference data window shows the bundled file's
own range in that row.

| Test | Before | After | Why |
|---|---|---|---|
| `test_labels.py::test_the_reference_data_window_has_no_sideways_scroll_at_1280_by_720` (via the `_INVENTORY` fixture) | the space-weather row covers "1957-10-01 to 2041-10-31 (observed to 2026-12-06)" | "... (observed to 2026-12-07)" | The last observed day of the refreshed file; the assertion is unchanged |

Two tests in `tests/test_spaceweather.py` read the new lines of the
shipped file. They pin its raw lines, as at the 2.21.0 refresh: the
update time, the last observed day (2026-12-07: Ap 8, F10.7 124.8 sfu)
and the first day of the daily forecast (2026-12-08). The January 2030
value (76.5 sfu) and the mean observed Ap (12.82) do not change. The
docstring of `test_noaa_fills_only_the_months_before_msfc_starts` names
the new file and its last day of the daily forecast (2027-01-21); its
assertions do not change. No test changed how it reaches a widget.

## Test shards: a Ctrl key left held between tests (2026-12-09)

The test shards (decision CI-3) put
`test_event_timeline_widget.py::test_ctrl_c_copies_the_selected_rows_as_tsv_with_headings`
and `test_field_editability.py` into one worker process. After the
Ctrl+C click, `QApplication.keyboardModifiers()` stayed at Ctrl. Qt reads
it in `setCurrentIndex`, so the next test toggled the row it picked
instead of picking it, and Remove for `RoeFormationConfig.targets`
stayed disabled. No test changed. A new autouse fixture in
`tests/gui/conftest.py`, `_no_modifier_key_held_after_the_test`, releases
a held modifier after each GUI test, as a user lets go of the key. No
test changed how it reaches a widget, and no assertion changed.

In the same pull request, `test (2/2)` crashed a worker in the teardown
of the `restored_theme` fixture, after
`test_theme.py::test_the_style_sheet_parses_without_qt_warnings`, with
QtWebEngine threads alive (K-44; the same test crashed on Windows for
2.23.0). That teardown restyles the whole app before
`_closed_widgets_deleted_after_the_test` deletes the closed widgets, so
the restyle could reach a closed web view. `restored_theme` now deletes
the closed widgets first. No test changed.

## The best of three for the timing limits (2026-12-09)

The owner approved this change on 2026-12-09 (decision TEST-1). It
changes how some tests measure time, not how they reach a widget. Design
rule 6 ("nothing over about 50 ms on the GUI thread") stays the
requirement, and each limit is unchanged. On a busy shared CI runner,
one slow sample does not show that the action itself is slow: for
example,
`test_budgets_pointing.py::test_the_errors_measured_from_the_last_run_stand_beside_the_budget`
measured 52.5 ms against 50 ms on the Windows runner and stopped a
release. An action that is slow in itself is slow every time.

The new helper `tests/timing.py` (`best_of(action, runs=3, before=None,
after=None)`) times `runs` calls of the action and gives the shortest
time in seconds. `before` puts back the state that the action starts
from, and `after` waits for the work that the action starts in a
worker. Neither is timed. Each functional assertion after the timing is
unchanged.

| Test | Before | After |
|---|---|---|
| `tests/gui/test_budgets_pointing.py::test_the_errors_measured_from_the_last_run_stand_beside_the_budget` | one sample of `set_last_run` and `_compute`, < 50 ms | the best of 3 with the same run, < 50 ms |
| `tests/gui/test_budgets_pointing.py::test_the_page_shows_a_large_budget_in_steps_under_50_ms` | its own loop: the best of 5 for the tables and for the result, each < 50 ms | the same best of 5 through `best_of(..., runs=5)`; the cache is cleared before each call, as before |
| `tests/gui/test_thermal_views.py::test_choosing_a_node_and_resizing_leave_the_gui_thread_free` | one sample per step (node, case, node, resize), the slowest < 50 ms | each step the best of 3, each time from the state before the step; the slowest step < 50 ms |
| `tests/gui/test_thermal_views.py::test_temperatures_on_the_3d_view_leave_the_gui_thread_free` | one sample per step, the slowest < 50 ms | each cursor move (from the first frame) and the play tick (from the same time) the best of 3; the choice of the case stays one sample, because a second choice makes the colour table again and the test checks that it is made once off the GUI thread |
| `tests/gui/test_ground_map.py::test_the_map_s_own_paint_is_quick` | one paint per frame; median < 10 ms and slowest < 50 ms | each frame painted 3 times, its best time counts; the same median and slowest limits |
| `tests/gui/test_monte_carlo_results_widget.py::test_the_plots_of_a_batch_of_100000_runs_take_under_50_ms_of_the_gui_thread` | its own loop: the best of 3, < 50 ms | the same best of 3 through `best_of` |
| `tests/gui/test_monte_carlo_results_widget.py::test_the_report_has_the_views_numbers_and_is_written_off_the_gui_thread` | one sample of `export_report`, < 50 ms | the best of 3 exports to the same file, each one written before the next, < 50 ms |
| `tests/gui/test_run_worker.py::test_the_first_batch_or_case_start_keeps_the_gui_thread_under_50_ms` | one fresh process, < 50 ms | three fresh processes, the best < 50 ms; each process must still import pandas in the worker (the first start happens once per process, so `best_of` cannot repeat it in one process) |
| `tests/test_scenario_checks.py::test_every_template_is_checked_quickly_and_none_is_flagged` (not a GUI test) | one check per template, < 0.5 s | the best of 3 per template, < 0.5 s; the warnings of the last check are the ones checked |

Not changed:

- `tests/gui/test_breakout.py::test_detach_and_attach_take_under_50_ms_on_the_gui_thread`
  already has its own guard: a view over the limit is timed again and
  fails only when the slowest of its three moves is over the limit again.
  This checks more than the best of three. Its docstring now says so.
- `tests/gui/test_breakout.py::test_the_budgets_area_shows_in_place_in_under_50_ms`
  uses the median of five. A median does not let one slow sample decide.
- The generous end-to-end limits stay as they are, because none is known
  to fail: `tests/gui/test_live_run_3d.py` (20 s),
  `tests/test_propellant_budget.py` (20 s),
  `tests/test_monte_carlo_statistics.py` (10 s) and `tests/test_command.py`
  (1 s, a refusal that comes at once instead of building a huge value).

## TR-R2-13: Run › Pipeline (2026-12-09)

Run › Pipeline is a new tab of the Run area, after Plan (decision
TR-100). One existing GUI test names the Run area's tabs in order; it
now names Pipeline too. Its other assertions do not change.

| Test | Before | After | Why |
|---|---|---|---|
| `test_workspace.py::test_the_areas_and_what_they_hold` | Run's tabs: Run, End of Life, Design Checks, Thermal, Plan, History, Log | Run, End of Life, Design Checks, Thermal, Plan, Pipeline, History, Log | The new page; the test checks one more tab, not less |

## Timing tests run alone; crashed workers report (audit 2026-12 CQ-01, CQ-07, 2026-12-11)

No assertion, limit or measurement changed (decision TEST-2). Twelve
tests that compare an action's time with a limit carry the new marker
`timing` (registered in `tests/conftest.py`); CI runs them alone in one
process after the parallel suite, in each shard:

- `tests/gui/test_breakout.py`: `test_detach_and_attach_take_under_50_ms_on_the_gui_thread`,
  `test_the_budgets_area_shows_in_place_in_under_50_ms`;
- `tests/gui/test_budgets_pointing.py`: `test_the_page_shows_a_large_budget_in_steps_under_50_ms`,
  `test_the_errors_measured_from_the_last_run_stand_beside_the_budget`;
- `tests/gui/test_ground_map.py`: `test_the_map_s_own_paint_is_quick`;
- `tests/gui/test_monte_carlo_results_widget.py`:
  `test_the_plots_of_a_batch_of_100000_runs_take_under_50_ms_of_the_gui_thread`,
  `test_the_report_has_the_views_numbers_and_is_written_off_the_gui_thread`;
- `tests/gui/test_pipeline_view.py`: `test_1000_spacecraft_stay_responsive`;
- `tests/gui/test_thermal_views.py`: `test_choosing_a_node_and_resizing_leave_the_gui_thread_free`,
  `test_temperatures_on_the_3d_view_leave_the_gui_thread_free`;
- `tests/test_scenario_checks.py`: `test_every_template_is_checked_quickly_and_none_is_flagged`;
- `tests/test_monte_carlo_statistics.py`: `test_a_large_batch_is_worked_out_in_seconds_at_most`.

`tests/conftest.py` has a new option `--repeat N` (each test N times in
one process; default 1, no change) for the nightly crash loop.
`tests/crash_evidence.py` (used only with `SMS_CRASH_EVIDENCE_DIR`)
installs a Qt message handler that passes every message on unchanged
and keeps a fatal one (decision K44-4).

Added (no existing test changed): `tests/gui/test_thermal_views.py`,
`test_a_page_deleted_while_its_plot_worker_runs_does_not_end_the_process`
and `test_a_page_deleted_while_it_solves_does_not_end_the_process`
(decision K44-9). Their wait for the worker's end now reads
`background_threads._DETACHED`. Added: `tests/gui/test_background_threads.py`,
`test_a_detached_worker_outlives_the_widget_that_started_it` (decision
K44-10).

## Audit 2026-12, fix thread F1: three levels of warning (2026-12-11)

The owner chose three levels of warning for the Problems panel (HF-12):
Results affected, Warning and Note. A perigee below the surface is now
"Results affected" (`engine.findings.NOT_FLYABLE_RULES`), and so is a
re-entry of a run (`RESULTS_AFFECTED_RULES`). Two GUI tests named the
level of one of these, and two counted warnings; they now name or
count the new levels. Their other assertions do not change.

| Test | Before | After | Why |
|---|---|---|---|
| `test_value_sheets.py::test_the_editor_has_no_footer_and_problems_lists_its_warnings` | severity "Warning" | severity "Results affected" | HF-12: the level of `orbit.perigee_below_surface` |
| `test_value_sheets.py::test_a_run_warning_lives_in_problems_not_on_the_plots_page` | severity "Warning" | severity "Results affected" | HF-12: the level of `run.reentry_stopped` |
| `test_panels.py::test_an_edit_that_makes_the_scenario_invalid_opens_the_problems_panel` | template 22's one warning: the count says "1 warning" | the panel lists it as a "Note" and the count says "No problems" | HF-12: the count leaves notes out; the panel still does not open for it |
| `test_home_palette_run.py::test_problems_list_the_warnings_with_an_error_errors_first` | counts the "Warning" rows | counts the rows that are not "Error" | HF-12: `earth_orientation.none` is a "Note" now; every warning must still be listed |

The non-GUI test `tests/test_cli.py::test_validate_prints_the_plausibility_warnings`
also changed (HF-01 decision (b)): a perigee below the ground is now an
error of `validate` (exit status 5, the new test
`test_validate_fails_an_initial_state_that_cannot_be_flown`), so the
test shows a WARNING with status 0 with a perigee that re-enters within
an orbit instead.

## The last pages' workers detached (audit 2026-12 CQ-01, decision K44-11, 2026-12-12)

No existing test changed. Added: `tests/gui/test_detached_workers.py`,
ten tests. Seven hold a worker of Results › Overview, the re-entry
section, End of Life, Design Checks, Budgets, Plan or the main window's
project export at a gate (`monkeypatch` of the worker's `run`, or a
Plan job that waits), check that the worker has no parent and is held
by `background_threads.start_detached`, delete the page and let the
worker end. Three check that the live page still gets its result
(Results › Overview's figures, the re-entry section's failure text,
the Plan page's `done`).

## Style sheets put back through one helper (audit 2026-12 CQ-01, decision K44-12, 2026-12-12)

No assertion changed. The teardowns that put the app's style sheet back
call `theme.set_app_style_sheet(qapp, sheet)` instead of
`qapp.setStyleSheet(sheet)`: it clears the sheet first, as
`apply_theme` does. Setting one sheet straight over another made Qt
re-polish widgets that were already deleted (the K-44 crash in
`restored_theme`). Changed fixtures: `tests/gui/conftest.py`
(`restored_theme`, `app_look`), and one fixture each in
`test_forms.py`, `test_home_palette_run.py`, `test_form_grid.py`,
`test_label_text.py`, `test_settings_page.py`, `test_tables.py`,
`test_roe_formation_editor.py`, `test_shell_chrome.py`,
`test_stale_results_and_window_size.py` and `test_input_borders.py`.
Added: `tests/gui/test_style_sheet_swap.py` (two tests).

## Audit 2026-12, fix thread F6: validation and integrator accuracy (2026-12-12)

Added (no existing test changed): `tests/test_validation_integrators.py`
(SIM-01, SIM-02, SIM-10, SIM-11; 18 of its 28 cases fail on develop
before the fix), two tests in `tests/gui/test_propagation_setup_dialog.py`
(the notes under Integrator and Record every), and the case
`checks.long_step_rk2_s` in `tests/test_config.py::_CHECK_CASES`.

Changed, for the two new provenance keys (`record_interval_s`,
`effective_record_interval_s`; SIM-10, additive), no other assertion:

| Test | Before | After | Why |
|---|---|---|---|
| `tests/test_results.py::test_result_set_export_csv_with_provenance_writes_sidecar_json` | the exact provenance record | the same, with the two keys (None) | the record holds every provenance field |
| `tests/gui/test_export_files.py::_NEW_PROVENANCE_KEYS` | 14 keys added since 1.1.0 | 16 | keys added since 1.1.0 are removed before the byte comparison |
| `tests/golden/*` (the regression baseline) | provenance without the keys | with them | rewritten with `scripts/update_golden_outputs.py --write`; only the two new keys differ (`docs/changes.md`, 2026-12-12) |

## Audit 2026-12, fix thread F8: angles, frames and the LTAN helper (2026-12-12)

The owner decided HF-09, SIM-03, SIM-07 and HF-13 as recommended; SIM-12
is display only (`docs/DECISIONS.md`, F8-1 to F8-6). Seven existing tests
asserted the old values or labels; each now asserts the new one, and
their other assertions do not change.

| Test | Before | After | Why |
|---|---|---|---|
| `test_orbit_design.py::test_raan_for_ltan_at_noon_matches_known_sun_right_ascension` | at a 12:00 LTAN the RAAN is the true Sun's RA at the 2030 equinoxes and solstice, within 0.25 deg | replaced by `test_raan_for_ltan_at_noon_is_the_mean_suns_right_ascension_in_j2000`: the mean Sun's RA in J2000 from SPICE (ITRF93) on three dates, within 0.01 deg | SIM-03: LTAN is mean solar time; the old reference was the true Sun |
| `test_value_rows.py::test_the_overview_adds_the_period_and_the_altitudes`, `::test_an_elliptical_orbit_gives_the_lowest_and_highest_altitude` | labels "Altitude", "Lowest altitude" | "... above equatorial radius" | HF-13 |
| `gui/test_value_sheets.py::test_the_overview_has_the_orbit_cards_one_height_and_wh` | third card "Altitude" | "Altitude above equatorial radius" (the cards still have one height) | HF-13 |
| `test_monte_carlo_requirements.py::test_the_outcomes_are_the_run_summarys_figures` | the Monte Carlo outcome titles equal the cards' labels | equal once the cards' " above equatorial radius" is left out | HF-13: the cards say it; the outcome titles head the columns of a batch's exported tables, so they stay as they are (no file change) |
| `test_scene3d.py::test_the_scene_carries_what_the_page_draws` | an equatorial J2000 orbit's ground track at latitude 0 within 1e-9 deg; elevation from `body_rotation_rad` | within 0.2 deg (the J2000 equator is 0.17 deg from the Earth's in 2030); elevation from `body_dcm_FN` | SIM-12: the track is in the run's Earth-fixed frame |
| `gui/test_mission_view.py::test_a_live_run_is_drawn_as_it_is_computed` | the globe's rotation is the Earth rotation angle; the Sun is the Almanac's | both from `scene3d.earth_fixed_frames` | SIM-12 |

## The compiler-search Cancel test no longer depends on launch speed (2026-12-13)

`test_fil_compilers.py::test_a_search_can_be_cancelled_and_reports_each_step`
failed on Windows (`platforms (windows-latest, 2/3)`, on develop and on
PRs #437 and #438): its Cancel said yes as soon as "Identifying" was
reported, but a running compiler is asked about Cancel every
`CANCEL_POLL_S` (0.1 s), and the fake compiler's Python launcher often
takes longer than that on a Windows runner, so the search stopped
during `--version`. Cancel now says yes only once both identification
calls were made, and the test asks every 1 ms, so it would fail the old
way on every platform. Assertions unchanged: the two steps reported,
`--version` and `-dumpmachine` called, no probe.

## Fix thread F12: three flaky tests fixed at their cause (audit 2026-12, 2026-12-13)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_run_worker.py::test_a_monte_carlo_batch_can_be_cancelled_keeping_the_runs_finished` | cancel once `finished_cases` counts a run file | cancel once a run file's whole gzip stream reads back (`_written_runs`); assertions unchanged | a file is there before Basilisk has written it; a cancel then left no complete run (CI 2026-12-12), decision F12-2 |
| `test_crash_evidence.py::test_a_qt_fatal_error_leaves_its_message_the_stacks_and_a_report_in_the_log` | the probe destroyed its running `QThread` with `del` | the probe waits until `run()` has started, then `shiboken6.delete`; assertions unchanged | `del` lost the race with `run()` and the probe passed, decision F12-3 |
| `test_build_journal.py::test_every_attribute_that_a_template_s_build_sets_has_a_journal_entry` | its coverage children had no time limit | 300 s per child; assertions unchanged | a hung child held a Windows shard 75 minutes, decision F12-1 |
| `gui/test_readable_values.py::test_a_dialog_grows_to_fit_its_wrapped_text` | its `themed` fixture called `apply_theme` on whatever style an earlier test left | the fixture clears the sheet (`set_app_style_sheet`) before `apply_theme`, so the theme goes on `AppStyle` again; check moved to a helper, assertions unchanged; new test `test_a_dialog_grows_after_an_earlier_test_left_the_theme_sheet_set` | with the theme's sheet left set and plain Fusion under it, `apply_theme` kept that style, no dialog grew and `waitUntil` timed out (Windows crash-loop workflow, job 151343499722, 2026-12-14), decision F12-11 |
| `gui/test_style_sheet_swap.py::test_a_sheet_put_back_after_a_theme_switch_does_not_crash` | its child process ended through normal interpreter exit | the child prints `restyled`, then ends with `TerminateProcess` on Windows (`os._exit` elsewhere); the test checks `restyled` first, then exit code 0; docstring added | on Windows, Qt WebEngine's exit teardown crashed at times after the restyle had passed (access violation on CrBrowserMain, no Python frame; SIL stress job 151391700981, 2026-12-14). With `app.setStyleSheet` in place of the helper the child still crashes (checked on Linux), decision F12-13 |

## UI consistency and comfort (audit 2026-12, fix thread F11, 2026-12-13)

The F11 fixes change labels, one control and a few displayed units by
decision (`docs/DECISIONS.md`, F11-1 to F11-9). The existing tests below
asserted the old text or reached the removed control; each now asserts
the new behaviour. No other assertion changed. Docstrings and comments
that named "Reports ›" now name "Exports ›" (about 20 files, text only).

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_app_shell.py` (three detail-label tests) | "Unchanged · from template 22 · not run yet" | "Unchanged · not run yet · from template 22" | HF-17: state before source |
| `gui/test_calm_home.py` | the frames label is hidden in the calm status bar | it is visible | HF-17 |
| `gui/test_home.py` fetch-card test | the card closes after a fetch with a failure; the toast lists "Support-data kernels: 2/2 available." | the card stays and shows the failure; the toast starts with the failure ("Reference data: ...") | UX-07 |
| `gui/test_main_window.py`, `gui/test_shell_reachability.py`, `gui/test_landing_page.py` | reach `window.run_mode_control` (the Run area's segmented control) | reach `window.run_mode_button` (the top bar's selector); assert no selector in the Run header | UX-12: the control is removed |
| `gui/test_run_page.py::test_the_segmented_control_and_the_mode_follow_each_other` | clicks segments | replaced by `test_the_mode_is_chosen_in_one_place_and_the_page_follows`: the top bar's menu sets the mode, the page names it | UX-12 |
| `gui/test_workspace.py`, `gui/test_form_grid.py` | "Reports › Exports", tab "Exports" | "Exports › All exports", tab "All exports" | UX-12 |
| `gui/test_out_of_range.py` | `form.alt_m`, "is 12000 in the file", "-500 to 9000" | `form.alt_km`, "is 12 in the file", "-0.5 to 9" | HF-14: the height shows in km |
| `gui/test_sensor_actuator_editor.py` | "rad/s" suffix, set 1e-4 | "°/s" suffix, set 0.01, the file gets `radians(0.01)` | HF-14 |
| `gui/test_display_units.py` | the omega tooltip and the no-unit label list | the new labels (the Basilisk names in the tooltip) | HF-14 |
| `gui/test_reports_and_settings.py` | `apply_ui_scale` sets only `QT_SCALE_FACTOR` | it also sets the setting marker | HF-18 |
| `gui/test_results_widget.py::test_wrapping_angle_breaks_its_line_instead_of_drawing_a_vertical_jump` | (no title check) | adds: the axis title is "True anomaly [°] (0 to 360)" | HF-09 |
| `gui/test_frame_tags.py::test_spacecraft_editor_vector_inputs_name_their_frame` | finds the attitude and rate rows by labels starting "sigma_BN", "omega_BN_B" | by "Initial attitude", "Initial body rate"; the frame assertions are the same | HF-14: the labels name the quantity; the Basilisk names moved to the tooltips |
| `gui/test_field_editability.py` case `budgets_add` | proves "Add budgets" on template 23 | on template 22 | UX-18: template 23 now has budgets, so it cannot show adding them |
| `test_budgets_schema.py::test_a_scenario_without_budgets_saves_as_before` | only template 38 has a budgets section | templates 38 and 23 | UX-18 |
| `test_budgets_mass_and_findings.py::test_no_template_gives_a_budget_finding_or_an_equipment_list_line` | no template has an "equipment list" mass line | none but template 23, whose equipment list is its budget and adds up to its dry mass (150 kg); the no-finding check is the same for all | UX-18 |

## Windows timing tests hardened (F12 follow-up, 2026-12-14)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_stale_analyses.py` (all six) | waited 60 or 120 s for the analysis worker, End of Life until an estimate appeared | waits up to 300 s; End of Life waits for the worker to end, then requires an estimate and shows the page's message; assertions unchanged | template 22's lifetime missed 120 s once on a loaded Windows runner (job 151646494297), decision F12-17 |
| `gui/test_style_sheet_swap.py::test_a_sheet_put_back_after_a_theme_switch_does_not_crash` | a timeout showed only the command | the child dumps its stacks every 60 s; a timeout shows its output and stacks; limit and assertions unchanged | it timed out once at 300 s without output (job 151606535070), decision F12-18 |
| `gui/test_pipeline_view.py::test_1000_spacecraft_stay_responsive` | unchanged | unchanged; the crash-loop and SIL stress workflows now run it alone (`-n 0`) after the parallel run | it measured 51 to 58 ms against 50 ms beside other workers, decision F12-16 |
| `gui/test_breakout.py::test_a_live_run_goes_on_in_the_3d_view_s_own_window` | the run went at 1000× real time (8.6 s) from the start | 10× until the page is ready, 100× until LIVE is seen, then as fast as possible; assertions unchanged | on a loaded runner the run ended before the LIVE check (job 151796176536), decision F12-19 |

## Structure refactors (audit 2026-12 CQ-08, fix thread F13, 2026-12-14)

`MainWindow`'s methods moved, unchanged, into five mixins (`gui/main_window_layout.py`, `main_window_exports.py`, `main_window_document.py`, `main_window_run_views.py`, `main_window_run.py`) and its module constants and helpers into `gui/main_window_support.py`. A test that replaces a module name now replaces it in the module that uses it; what it checks is the same.

| Test | Before | After | Why |
|---|---|---|---|
| `gui/conftest.py::wide_screen`, `gui/test_panels.py` | patch `main_window._INSPECTOR_MIN_SCREEN_PX` | patch `main_window_layout._INSPECTOR_MIN_SCREEN_PX` | the Inspector check moved to the layout mixin |
| `gui/test_main_window.py` (three log-hint tests) | patch `main_window.get_log_file_path` | patch `main_window_support.get_log_file_path` | `_with_log_file_hint` moved there |
| `gui/test_run_state.py::blocking_worker` | patch `main_window.RunWorker` | patch `main_window_run.RunWorker` | `_launch_run` moved to the run mixin |
| `gui/test_run_messages.py`, `gui/test_run_page.py`, `gui/test_monte_carlo_results_widget.py` | patch `main_window.show_toast` / `events_summary` | patch them in `main_window_run` | the run's end and refusals moved to the run mixin |
| `test_history.py` | patch `main_window.report` | patch `main_window_document.report` | `_save_to` moved to the document mixin |
| `gui/test_run_record.py` (pin and pruned-runs toasts) | patch `main_window.show_toast` | patch `main_window_run_views.show_toast` | Run › History's pin and prune handlers moved to the run-views mixin |

### Through the control, not the handler (audit 2026-12 CQ-10, fix thread F13, 2026-12-14)

A test that called a list's Add or Remove handler directly stayed green
if the button was no longer connected. These tests now click the button
(`add_button.click()`, `remove_button.click()`), which is connected to the
same handler, so they also check that it is. What each test checks after
the click is unchanged. `tests/test_gui_tests_use_controls.py` counts the
direct handler calls left in `tests/gui/` (160) and fails if the number
goes up.

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_sensor_actuator_editor.py` (3 tests) | `widget._on_add()`, `widget._on_remove()` | `widget.add_button.click()`, `widget.remove_button.click()` | reach the handler through its button (CQ-10) |
| `gui/test_editing_flow.py` (5 tests) | `widget._on_add()`, `widget._on_remove()`, `devices._on_add()` | the same widgets' `add_button.click()`, `remove_button.click()` | as above |
| `gui/test_labels.py::test_a_device_added_is_named_by_its_code_and_listed_by_its_label` | `widget._on_add()` | `widget.add_button.click()` | as above |
| `gui/test_mission_sequence_editor.py` (2 tests) | `widget._on_remove()` | `widget.remove_button.click()` | as above |
| `gui/test_monte_carlo_editor.py` (6 tests) | `widget._on_add()`, `widget._on_remove()`, `widget.requirement_list._on_add()` | the same widgets' `add_button.click()`, `remove_button.click()` | as above |
| `gui/test_spacecraft_editor.py` (3 list tests) | `lw._on_add()`, `lw._on_remove()` | `lw.add_button.click()`, `lw.remove_button.click()` | as above |
| `gui/test_ground_station_editor.py` (2 tests) | `lw._on_add()`, `lw._on_remove()` | `lw.add_button.click()`, `lw.remove_button.click()` | as above |

### One duration format (audit 2026-12 CQ-12, fix thread F13, 2026-12-14)

Burki chose one format for every length of time shown: the largest unit and the next one down ("1 h 30 min", DECISIONS SR-10). These tests check the same thing as before; only the text they expect follows the new format.

| Test | Before | After |
|---|---|---|
| `test_scenario_explainer.py::test_duration_tile_uses_a_readable_unit` | "14.4 min", "2.25 h" | "14 min 24 s", "2 h 15 min" |
| `test_scenario_explainer.py`, `test_scenario_checks.py` (pass lines) | "first at 10 min for 8 min", "at 8.2 h of a 12.0 h run" | "first at 10 min 30 s for 7 min 30 s", "at 8 h 11 min of a 12 h run" |
| `test_scenario_checks.py::test_a_mission_sequence_sets_the_run_length_overview_reports` | "58 min + 2 event or condition stops", "2.25 h" | "57 min 36 s + 2 event or condition stops", "2 h 15 min" |
| `test_scenario_checks.py::test_a_late_first_pass_and_no_pass_at_all_are_both_flagged` | "the first comes at 8.2 h", "the 2 days after it" | "the first comes at 8 h 11 min", "the 2 d after it" |
| `test_findings.py` (2 tests), `gui/test_findings_views.py` (1 test) | "the first pass only comes at 8.2 h of a 12.0 h run" | "the first pass only comes at 8 h 11 min of a 12 h run" |
| `test_navigation_error.py::test_a_segmented_run_warns_that_navigation_errors_restart` | "about 3 min" | "about 2 min 44 s" |
| `gui/test_mission_sequence_editor.py` (2 tests), `gui/test_mission_sequence_list.py` (3 cases) | "Propagate for 1 day", "1.5 days", "2.5 days" | "Propagate for 1 d", "1 d 12 h", "2 d 12 h" |
| `gui/test_mission_output_widget.py` (2 tests) | "checkpoint 100 s", "Before burn 2.4 h", "After burn 14.4 h" | "checkpoint 1 min 40 s", "Before burn 2 h 24 min", "After burn 14 h 24 min" |
| `gui/test_run_record.py::test_a_runs_provenance_opens_in_a_popover_and_rows_copy` | "12.5 s" | "13 s" |
| `gui/test_app_shell.py::test_the_chip_follows_a_finished_run` | "done in 1 min 05 s" | "done in 1 min 5 s" |
| `gui/test_scenario_editor.py::test_the_duration_says_when_the_mission_sequence_decides` | "58 min + 2 event ...", "is: 12.0 h." | "57 min 36 s + 2 event ...", "is: 12 h." |

### Stock 3D models for every scenario (decisions MDL-1 to MDL-3, 2026-12-15)

Every template, a new spacecraft, the presets and the examples now carry a 3D model. Tests that relied on a spacecraft without a model take the model off where the cube or the typed fields are what they check; the others expect the model's values.

| Test | Before | After | Why |
|---|---|---|---|
| `test_scenario_hashes.py` (41 templates) | recorded hashes | new hashes in `tests/data/scenario_hashes.json` | the template files changed on purpose |
| `budgets_fixtures.scenario_data`, `test_budgets_mass_and_findings.py::test_the_mass_traces_name_the_fields_and_traces_they_use` | template 22 as it was | template 22 without its model | the equipment list or the dry mass stands alone, as before |
| `test_budgets_mass_and_findings.py::test_no_template_gives_a_budget_finding_or_an_equipment_list_line` | "template 23 has no 3D model" | its model's parts carry no mass | docstring only; the assertions are unchanged |
| `gui/test_mission_view.py` (`_run`), `test_scene3d.py::test_a_run_is_placed_from_its_own_series`, `test_thermal_plot_style.py`, `test_thermal_geometry.py::test_generation_needs_a_model`, `test_idm_thrusters.py::test_a_spacecraft_without_a_model_cannot_take_a_thruster` | template 01 or 06 as it was | its model taken off | they check the 1 m cube or a spacecraft without a model |
| `test_scene3d.py::test_the_scene_carries_what_the_page_draws` | 12 face colours | one per triangle of the model | the model's faces |
| `gui/test_workspace.py` (2 tests), `gui/test_model_editor_window.py` (2 tests) | the spacecraft has no model before, and none after Undo or Discard | it has template 22's model before, and that one after | the stock model is the starting state |
| `gui/test_json_editor.py::test_the_scenario_s_problem_is_marked_at_its_value` | the one mark that names `dry_mass_kg` | the error mark that names it | the model's "model.stale" warning names it too |
| `gui/test_spacecraft_editor.py` (2 tests), `gui/test_value_sheets.py::test_the_control_gains_are_a_value_sheet` | inertia 10 kg·m² diagonal, K 0.03889, P 0.3333 | the stock model's inertia (mean 13.99), K 0.0544, P 0.4663 | a new spacecraft starts with the model |
| `gui/test_field_editability.py` (page `spacecraft_23`) | template 23 | template 23 without its model | the mass, inertia and facets are typed in on that page |
| `test_monte_carlo.py` (`_template_07_with`) | template 07 | template 07 with its model's facets off | drag and SRP coefficients can only be dispersed on the sphere |

### SIL refusals and signal names (review FSW-UX, slices SW-01 and SW-05, 2026-12-15)

Burki chose the review's wave 1 (2026-12-15). Two texts the tests read
changed with it: the largest residual's tile puts the signal on a line
of its own (FSW-UX-12), and the refusal without a program names the
field to use instead of "Run › Run", the page the user is on
(FSW-UX-04). The tests check the same things; only the text they expect
follows the new wording.

| Test | Before | After |
|---|---|---|
| `gui/test_sil_widgets.py::test_the_comparison_panel_shows_the_numbers_and_saves_the_report` | tile text "2 (rw_torqueOutMsg.torque[0])" | tile texts "2" and "rw_torqueOutMsg.torque[0]" |
| `gui/test_sil_widgets.py::test_the_comparison_table_shows_each_signals_unit` | tile text "2 Nm (rw_torqueOutMsg.torque[0])" | tile texts "2 Nm" and "rw_torqueOutMsg.torque[0]" |
| `gui/test_run_page.py::test_sil_without_a_program_says_what_to_do` | toast contains "Run › Run" | toast contains "Browse..." |
| `test_feature_access.py` (`_WITHOUT_FORM`) | lists `FswExportRecord.exported_utc` | not listed | the SIL panel now names the export's time (FSW-UX-17); the test says a field the GUI names comes off the list |

## The thermal editor shows what the solver uses (thermal review R4, 2026-12-15)

The **Conductance** button and its label are gone: the conductors table's
read-only column **G used [W/K]** shows the same value and how for every
row (`docs/DECISIONS.md` TE-5). The test reads the value there; what it
checks (the strap's 0.1367 W/K from 410 W/(m K) × 1e-4 m² / 0.3 m) is the
same. The "Select a conductor." message has no counterpart: no selection
is needed.

| Test | Before | After |
|---|---|---|
| `gui/test_thermal_pages.py::test_the_conductance_button_shows_the_selected_conductors_value` | select the strap row, `group._on_conductance()`, read `group.conductance_label` | `group.refresh_computed()`, read the strap row's cell of the `=conductance` column (`table.model_.computed`) |
| `gui/test_field_editability.py::test_a_thermal_cell_offers_its_choices` | the faces' Radiator column by its index, 7 | by its name, `faces.column("radiator")`: the α used and ε used columns come before it |
| `field_probe.py` (`_table`, used by `test_each_field_a_page_claims_is_changed_through_its_widget`) | a cell editor that is not a combo, spin, line or check box is "not probed" | a composite editor with `set_text`/`text` (the range picker, TE-6) is probed with a range one degree narrower (`ranges_near`); the field still changes through the editor a user gets |

## Records as one file per change (decisions REC-1 to REC-6, 2026-12-15)

No GUI test changed. No golden or output file changed.

| Test | Before | Now | Why |
|---|---|---|---|
| `tests/test_release_check.py` (seven calls of `release_check.check` on a made-up tree) | `check(root, ...)` | `check(root, ..., stale=[])` | The check now also asks the generators whether the SUITP, SVS and SDD listings are current (REC-4); a made-up tree has none, so the tests say that none is stale. Every assertion is kept |
| `tests/test_release_check.py::test_a_ready_commit_passes_and_gets_the_commands_to_tag_it` | 6 checks passed | 8 checks passed | The two new checks (no record file waits, the listings are current) also pass |

Added: `tests/test_records.py` and two tests in
`tests/test_release_check.py`. They show that two branches that add
records merge without a conflict, that the release keeps every record,
and that the old way conflicted. Malformed files are named. Waiting
record files and out-of-date listings block the release.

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

## Thermal model section (thermal review TH-02, 2026-12-15)

The thermal editor moved from the 3D model section to a section of its
own, "Thermal model" (DECISIONS TF-1). These tests check the same thing
as before; only the way they reach the editor, or the list of sections
they expect, changes.

| Test | Before | After |
|---|---|---|
| `gui/test_form_grid.py::test_the_thermal_editor_fits_the_page` | opened "Spacecraft > microsat-1 > 3D model" | opens "Spacecraft > microsat-1 > Thermal model" |
| `gui/test_tables.py` (the thermal editor's tables) | opened "Spacecraft > microsat-1 > 3D model" | opens "Spacecraft > microsat-1 > Thermal model" |
| `gui/test_tree_sections.py::test_a_spacecraft_has_a_node_per_tab_of_its_mode` | orbit-only sections without "Thermal model" | with "Thermal model" after "3D model" |
| `gui/test_workspace.py::test_the_areas_and_what_they_hold` | spacecraft sections without "Thermal model"; Results tabs without "Thermal" | with "Thermal model" after "3D model"; "Thermal" before "Compare" (TF-3) |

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

## A layout test independent of an earlier themed test (2026-12-16)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_sensor_actuator_editor.py::test_normalize_goes_under_the_boxes_when_the_line_has_no_room` | sized the dialog as shown | `theme.dialogs.room` patched to None, and the dialog 1500 px tall | after a test that applied the theme, `keep_on_screen` held the dialog to the 800 px offscreen screen (row 440 px, not 557 px), and a scroll bar took 10 px from the form; the row's own behaviour is checked as before |

## Detailed templates, wave 1 (2026-12-16)

- `tests/test_spacecraft_templates.py::test_sun_safe_presets_put_array_sensor_and_sun_axis_on_the_same_face`
  builds the presets with `detailed=False`: it checks the bus that
  templates 27 and 33 to 36 still fly (three wheels, three rods). The new
  `test_detailed_presets_carry_the_flight_detail` checks the presets as
  offered (decision TD-W1-1).
- `tests/test_template_claims.py`: template 07's claim test checks the
  new 35 W eclipse draw (about 20 Wh) instead of the 12 W one; template
  23's checks its new wheel speeds ("up to ~250 RPM").
- `tests/test_scenario_templates.py::test_the_complete_starter_has_budgets`
  expects 16 equipment items in template 23 (was 14): the six sun
  sensors and four wheels are now listed as such, and a magnetometer and
  a GNSS receiver were added. The mass sum check is unchanged.
- `tests/test_preset_records.py::test_the_numbers_of_a_record_by_field_names`
  expects the ESPA preset's star tracker noise of 8 arcsec (was 5): the
  presets now take the ASTRO APS datasheet value from the device catalog.
- `tests/test_navigation_error.py`: its `_template` helper clears the
  navigation errors template 07 now flies before it adds a test's own.
  The tests keep comparing the true attitude with their errors.
- `tests/test_monte_carlo.py`: the wheel friction and bias tests expect
  four wheels in template 07, so eight drawn values instead of six.
- `tests/gui/test_spacecraft_editor.py::test_every_spacecraft_preset_is_valid_in_an_orbit_only_scenario`
  is unchanged. It failed because the editor kept a preset's navigation
  errors in an orbit-only scenario; the editor now clears them there, as
  it clears comms pointing.
- `tests/gui/test_template_wizard.py::test_reaction_wheel_max_momentum_applies_to_every_wheel_uniformly`
  expects template 07's four wheels to take the typed momentum.
- `tests/test_effective_config.py::test_a_run_records_the_defaults_it_applied_and_its_wheels_values`
  removes the typed field of view from one of 07's sun sensors first.
  The SS200 now types its datasheet 110 deg, and the test still checks
  that an untyped field records the 90 deg default.
- `tests/gui/test_spacecraft_editor.py::test_list_widget_new_from_template`
  expects the 150 kg preset's four wheels and checks that its navigation
  errors survive the editor's OK.
- `tests/test_operations_attitude_resources.py::test_the_slew_model_of_the_template_spacecraft`
  expects the pyramid's torque and momentum about the weakest body axis:
  4/sqrt(3) of one wheel, so 0.115 N*m and 13.9 N*m*s.
- `tests/test_long_run.py::test_wheels_attitude_and_battery_carry_on_across_segments`
  clears the preset's navigation errors. They restart at each segment, as
  the run warns, and this test checks the state the run carries on.
- `tests/test_operations_schema.py::test_planned_spacecraft_settings_are_checked_against_the_spacecraft`
  also clears the preset's navigation errors when it takes the attitude
  control away, so the check it tests is the one that fails.
- `tests/golden_capture.py`: templates 07, 23 and 26 compare their
  attitude-driven outputs by count only on another standard library
  (`NAVIGATION_STEERED`, decision TD-W1-6). Template 23's wheel speeds
  are held to 1e-5 (`AMPLIFIED_SERIES`). The new
  `test_a_template_steered_by_large_navigation_errors_compares_its_attitude_by_shape_on_another_library`
  checks the rule. It still catches an orbit change, and a template not
  listed is still held to its tolerance.
- The same templates' run-summary figures are held to 1 % on another
  library: Windows moved 26's lowest link margin by 7.8e-5 of itself.
  The same test checks this, and that Linux still holds them to 1e-6.

## Detailed templates, wave 2 (2026-12-16)

- `tests/test_template_claims.py::test_04_two_stations_see_the_constellation_about_33_times_a_day`
  is new. It checks 04's new stations: about 33 passes a day at each, a
  satellite in view about a fifth of the day, the longest wait about 3 h.
- `tests/test_template_claims.py::test_41_velocity_pointing_stays_within_what_the_navigation_errors_imply`
  expects 41's six sun sensors among its sensor kinds. It no longer
  requires a zero Sun-heading error: the error is there, and velocity
  pointing does not use it. Its bounds are unchanged and still derived
  from the template's own errors.
- `tests/test_build_journal.py::test_each_random_model_records_its_seed_and_where_it_comes_from`
  expects a seed for 41's sun sensors too, now that it carries six.
- `tests/test_budgets_schema.py`: template 26 joins the templates made
  to show a budgets section.
- `tests/golden_capture.py`: templates 35 and 36 join `NAVIGATION_STEERED`
  (decision TD-W1-6). They fly 26's spacecraft with its navigation
  errors, so their attitude-driven outputs are compared by count only on
  another standard library.

## Detailed templates, wave 3 (2026-12-16)

- `tests/test_template_claims.py::test_23_and_26_thermal_models_keep_every_unit_within_its_limits`
  is new (slow). It solves 23's and 26's thermal models and checks the
  ranges their descriptions give, with no case outside a limit and the
  heaters off.
- `tests/test_run_summary.py::test_a_bodys_ephemeris_is_not_a_spacecraft`
  is new. It fails before decision TD-W3-4: the recorded Sun and Earth
  made a single spacecraft's figures carry its name.
- `tests/test_golden_outputs.py::test_a_steered_template_holds_its_thermal_numbers_to_one_percent_or_a_floor_on_another_library`
  is new. It checks decision TD-W3-3, and that template 33 keeps the
  default tolerance.
- `tests/golden_capture.py`: `STEERED_THERMAL_FLOOR` (0.05) and the rule
  that uses it (decision TD-W3-3).
- `tests/gui/test_typing_errors.py`: template 23 now opens with one
  warning (its thermal model's shaded faces). The problem count is read
  as "an error among the counts", not as text ending in "error". The
  cleared-name test tells the editor the user is still typing, as the
  pause test does. On the offscreen platform the window loses its
  activation about a second after opening, and 23's thermal checks now
  take that long.
- `tests/gui/test_field_editability.py::test_an_optional_groups_tick_is_applied`
  takes template 23's thermal section off first. That model takes the
  avionics' heat from the power budget's bus load. Without the budget it
  is refused, which is not what the test is about.
- `tests/test_schema_findings.py::test_the_other_limits_name_their_rules`
  takes template 26's thermal section off before renaming its camera.
  Its thermal model names the camera, and that reference was refused
  first.
- `tests/gui/test_field_editability.py`: the spacecraft_23 page takes 23's
  thermal model off with its 3D model, whose parts it names. The
  spacecraft_26 page takes 26's thermal model off, so that removing the
  camera is not refused as a broken reference.
- `tests/test_operations_schema.py::test_planned_spacecraft_settings_are_checked_against_the_spacecraft`
  takes the planned spacecraft's thermal model off with its power budget.
  The model takes the bus load's heat, and that reference was refused
  first.

## Template 48 added: the template counts (2026-12-16)

Template 48 (a detailed thermal model) is the 48th template. The tests
that count the templates or filter the Home cards count it. No test
checks less than before.

| Test | Before | After | Why |
|---|---|---|---|
| `test_monte_carlo_statistics.py::test_no_template_has_a_false_finding` | 47 templates | 48 | the new template |
| `gui/test_home.py::test_every_template_has_a_card_with_its_type_orbit_and_first_sentence` | 47 cards | 48 | the new template |
| `gui/test_home.py::test_the_filter_narrows_the_cards_and_says_how_many` | "monte carlo" shows 09, 25, 34, 37, 44 ("5 of 47"); cleared, 47 | adds 48 ("6 of 48"); cleared, 48 | template 48's description names its Monte Carlo |
| `test_schema_fields.py::test_used_by_gives_a_field_s_module_attributes_and_those_of_the_objects_above_it` | the hub's mass set in 46 templates | 47 | the new template (31 stays left out of the field usage) |
| `test_golden_outputs.py` | `_SLOW` without 48 | with 48 | its thermal analysis sizes the heaters (about 4 min) |

New: `test_template_claims.py::test_48_the_detailed_thermal_model_ages_warm_and_safe_mode_runs_cold`
(slow), `tests/golden/48_eo_detailed_thermal.json`, and template 48's
hashes in `tests/data/scenario_hashes.json`.

## Home screen review (2026-12-16)

Burki approved the review's changes on 2026-12-16 (decisions HOME-1 to HOME-8). These tests check the same thing as before; only how they reach the widget, or what they expect, follows the approved change. New tests are in `gui/test_home_start.py`.

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_main_window.py::test_check_autosave_recovery_user_accepts_restores_and_marks_dirty` | answered the modal box with Open | clicks the Recovered work card's **Restore** | HOME-5: the offer is a card on Home |
| `gui/test_main_window.py::test_check_autosave_recovery_user_declines_clears_file_and_leaves_editor_untouched` | answered the modal box with Discard | clicks the card's **Discard** | HOME-5 |
| `gui/test_landing_page.py::test_a_template_and_a_restored_autosave_open_a_scenario` | answered the modal box with Open | clicks the card's **Restore** | HOME-5 |
| `gui/test_mission_guide.py::test_the_templates_page_offers_a_blank_scenario_first` | Start from scratch was the Start column's first item | the start card (Continue or Start here) comes before New blank scenario | HOME-1 |
| `gui/test_primary_action.py::test_home_has_its_own_primary_only_while_nothing_is_open` | Home's accent was Open template | Home's accent is the start card's button | HOME-2 |
| `gui/test_settings_page.py::test_the_settings_forms_share_one_label_column` | two visible choice boxes | three (Layout › At start), each checked the same way and reset after | HOME-6 |
| `gui/test_home.py::test_the_start_up_question_is_a_card_on_home_not_a_dialog` | the card showed at every start; waited 5 s | `reference_data.needs_attention` patched to True (a file is missing); waits up to 60 s for the files' read | HOME-4: the card asks only when a file needs it, after the read in its worker. `gui/test_home_start.py` checks that it stays hidden when nothing needs it |

## The style-sheet swap child is stopped by the test (2026-12-16)

On Windows CI on 2026-12-16 `develop` (`e47e549`, run 49775130863) and
PR #470 (run 49777652313) failed in the same test after its child had
printed its result: one child hung in its own exit until the 300 s
limit, the other stopped with an access violation at its own
`TerminateProcess` call (the F12-13 exit). The check itself had passed
both times. The test checks the same thing as before.

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_style_sheet_swap.py::test_a_sheet_put_back_after_a_theme_switch_does_not_crash` | the child ended itself with `TerminateProcess` (`os._exit` elsewhere) after `restyled`; the test needed `restyled` and exit code 0 | the child prints `restyled` and waits; the test reads its output and stops it on `restyled` (`tests/marker_child.py`). A child that ends or crashes before `restyled`, or hangs before it for 300 s, fails as before, with its exit code and standard error | how the child exits after its check is not what the test checks, and on Windows that exit hung or crashed. With `app.setStyleSheet(before)` in place of the helper, the test still fails (exit code -11, Linux, 2026-12-16) |
| `test_marker_child.py` (new, 6 tests) | - | the helper with plain Python children: a child that hangs after its marker passes at once (the old way reaches its time limit on it); a crash after the marker is not checked; an exit before the marker, or no marker, fails with the reason | runs the Windows failure modes on every platform |

## The release guard's steps run against a stand-in gh (2026-12-16)

| Test | Before | After | Why |
|---|---|---|---|
| `test_release_guard.py::test_the_workflow_only_reads_the_repository_and_writes_issues` | the issue step ran on every event but pull requests | it also needs `steps.issues.outputs.on == 'true'` and has `continue-on-error` | GUARD-6: the issue is written only where Issues are on, and never decides the run |
| `test_release_guard.py`, four new tests (`test_with_issues_off_...`, `test_with_issues_on_...`, `test_when_github_cannot_say_...`) | none | the workflow's steps after the check run in bash `-eo pipefail` as GitHub runs them, with `if` and `continue-on-error`, against a stand-in `gh` that answers HTTP 410 under `/issues` when Issues are off | the failure of 2026-12-16 happened in the workflow's shell, which no test ran; they skip on Windows and without `bash` and `jq` |

## UXP-8 sentence-case command names

The tests that compare a command's label, a menu entry, a palette entry, a button text or a manual line with an expected text expect the new sentence-case name (decision UXP-8); what they check is unchanged. Files: `tests/gui/test_breakout.py`, `test_budgets_area.py`, `test_budgets_pointing.py`, `test_ccsds_gui.py`, `test_cli_features_gui.py`, `test_command_palette.py`, `test_detached_workers.py`, `test_feature_access_gui.py`, `test_field_editability.py` (a docstring), `test_ground_map.py`, `test_help.py`, `test_home_palette_run.py`, `test_home_start.py`, `test_keyboard_cursor.py`, `test_landing_page.py`, `test_menu_bar.py`, `test_monte_carlo_results_widget.py`, `test_operations_form.py`, `test_own_windows.py`, `test_panels.py`, `test_primary_action.py`, `test_project_file_gui.py`, `test_run_feedback.py`, `test_settings_page.py`, `test_shell.py`, `test_shell_chrome.py`, `test_shell_reachability.py`, `test_thermal_findable.py`, `test_thermal_solve_current_model.py` ("Edit thermal model"), `test_trace_affordance.py`, `test_workspace.py`, `test_workspaces.py`; `tests/test_cli.py`, `test_monte_carlo.py`, `test_release_notes.py` (docstrings and the "Help › **PDF documents**" line).

## UX/UI review decisions (2026-12): Plots Export menu, plasma scale

- `tests/gui/test_plots_exports_epoch.py`: `save_png_button` and `save_svg_button` are menu actions now (UXP-5), so the tests call `.trigger()` instead of `.click()` (6 places).
- `tests/gui/test_stale_results_and_window_size.py`: checks that the new `export_menu_button` shows, where it checked the `export_button` it replaced.
- `tests/gui/test_ccsds_gui.py`, `test_results_widget.py`, `test_feature_access_gui.py`: the menu path in an expected Exports page entry and in docstrings reads "Results › Plots › Export... › Export all › ...".
- `tests/test_thermal_plot_style.py`: `test_the_temperature_scale_is_plotly_s_rdbu_reversed` is `test_the_temperature_scale_is_plotly_s_plasma` and compares with Plotly's "Plasma" (UXP-6).
- `tests/gui/test_plot_workspace.py::test_the_toolbar_is_one_row_when_the_pane_is_wide`: the narrow pane is 480 px, not 700 px. With one Export... button the toolbar fits one row at 700 px, which is the point of UXP-5; the test still checks that it flows onto a second row when the pane is narrow.

## UX/UI polish (2026-12): spacing tokens

- `tests/gui/test_design_rules.py`: new `test_layout_gaps_come_from_the_spacing_tokens` (no bare pixel number in `setSpacing`, `setHorizontalSpacing`, `setVerticalSpacing`, `setContentsMargins` or `addSpacing` outside `gui/theme/`; 0 is allowed) and `test_every_spacing_token_is_on_the_grid` (every `SPACE` and `FORM_SPACING` value is a multiple of 4 px). No existing test changed.

## Visual sweep (audit 2026-12 VS-01 to VS-17, 2026-12-16)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_facet_editor.py::test_table_keeps_every_digit` | the area cell's text `1.1929350596345136` | `1.19293505963`; the facet still reads back exactly | a cell shows 12 significant digits and saves the exact value (VS-02, DECISIONS VS-2) |

## Two Windows test races found at the 2.27.0 release (2026-12-16)

CI on the 2.27.0 merge (`7fb5fe2`) needed two re-runs. Each failed attempt stopped on one Windows test that had passed on the same tree in the pull request. Neither test checks less than before.

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_own_windows.py::test_the_input_differences_are_a_window_of_their_own` | set a stand-in run (`SimpleNamespace(number=1)`) at once | waits for the window's list of earlier runs (`run_history.wait_loaded()`) first | the list is read in a worker; its result came after the stand-in and passed it to `set_runs`, which reads a real run's `name` (AttributeError). Reproduced by emitting `run_history.loaded` after the stand-in |
| `test_build_journal.py` coverage child (`_in_child`), used by `test_a_read_that_runs_on_is_left_out_like_a_crash` and the coverage tests | a child that stopped before its first read failed the test | a child that crashes before its first read starts again once; a second crash, or an exit that is not a crash, fails as before, now with its exit code | the child stopped while it compiled a module in its imports, which blames no path. New test `test_a_crash_before_the_first_read_starts_the_child_again_once` fails without the change |

## Meshed thermal models (TM-01 to TM-09, 2026-12-17)

New: `tests/test_thermal_mesh.py` (elements, edges, contacts, a meshed
bar against `Q dx / (k t W)`, sparse against dense, a very conductive
shell against the lumped node, couplings on elements, version 5, the
generator, face entries, exchange refused), `tests/gui/test_thermal_map.py`
(bands, legend, colours, the 3D tab, its 50 ms budget, a lumped case
face by face) and `tests/gui/test_thermal_mesh_editor.py` (the Nodes
table's mesh columns, Generate always meshed, TM-09).

Changed, because templates 33, 34 and 48 are meshed now (TM-07) and the
section has a version 5:

- `tests/test_thermal_schema.py`: the refused version is 6 (5 is read
  now).
- `tests/test_thermal_radiation.py`, `tests/test_thermal_margins.py`,
  `tests/test_thermal_case_matrix.py`: `_raw()` and the `run_33` fixture
  take template 33 as it was, lumped (meshes removed, version 1): these
  tests are about the lumped section's versions, margins, flown cases and
  ray-traced exchange (which refuses a meshed model). Their checks are
  unchanged.
- `tests/test_thermal_margins.py::test_every_template_still_saves_its_thermal_section_as_version_1`:
  the three meshed templates save as version 5; every template still
  has no margins, which is what the test is about (TW-04).
- `tests/test_thermal_studies.py`: the `prepared` fixture is lumped as
  before; the sweep test also runs on the meshed template
  (`prepared_meshed`, the same run). No check is weaker.
- `tests/gui/test_field_editability.py`: template 33's page claims the
  new `ThermalNodeConfig.mesh` and `ThermalMeshConfig`; the probe changes
  each through the Nodes table's cells.
- `tests/test_golden_outputs.py`: templates 33 and 34 join `_SLOW`
  (about 2 min each now that they are meshed); 48's note gives its new
  time. Their fingerprints are checked as before wherever slow tests run
  (CI).
- `tests/test_thermal_analysis.py`: `_scenario()` builds its lumped
  model with `thermal.generate.generate(sc)` instead of
  `api.thermal_model(scenario)`, which always meshes now (TM-09). The
  model and every check are unchanged.

## 3D model editor groups (slice S12, 2026-12-17)

No check is weaker. The field tests learn the new fields, as for every new field.

- `tests/gui/test_field_editability.py`: the `model_28` page also claims `SpacecraftModelConfig.groups`, `ModelPartConfig.group` and the fields of `ModelGroupConfig`. The probe changes them through the Groups tab and the part form's **Group** choice. A new set-up `_model_groups` gives template 28's model two groups first, so the tab's **In group** choice has another group to choose.
- `tests/gui/test_field_paths.py`: two new `COUPLED` entries. A renamed group is renamed where a part or a group names it. A part put in a group keeps its stowed pose where it is, so its stowed position and rotation change with its `group`.

## Monte Carlo plot page retry: the test says when the retry runs (2026-12-17)

- `tests/gui/test_monte_carlo_results_widget.py`,
  `test_a_page_the_web_view_still_holds_is_deleted_a_little_later`:
  the nightly Windows stress run 50010521031 (develop a2e834f) failed
  with `plot._stale == [first]` found `[]`. On the slow runner the
  250 ms retry timer of `InsightPlot` (`_RETRY_MS`) fired before the
  test checked, so the page was already deleted. The test now sets the
  timer's interval to one hour right after it makes the plot, checks
  that the first delete failed and that the retry timer is active, then
  sets the interval to 0 and starts the timer, and waits until only the
  newest page is left and nothing waits for a retry. The timer itself
  still runs the retry, so the test still proves that the timer is
  connected to `_remove_stale`. The app does not change.
- Evidence: with `_RETRY_MS = 0` (a slow runner, made certain) the old
  test failed 3 times in 3 runs with the CI message; the new test passed
  15 times in 15 runs with it and 15 in 15 without it. With
  `_remove_stale` replaced by a function that does nothing, the new test
  fails. No check was removed and no check is weaker.

## Thermal model generation dialog (TG-01, 2026-12-17)

New: `tests/test_thermal_generate_options.py` (the generator's choices:
no choice, a part left out, parts sharing a node, a part's mesh,
material and coating, the contact coefficient and switches) and
`tests/gui/test_thermal_generate_dialog.py` (the preview follows the
choices, Generate waits for it, a bad number names its cell, the typed
coefficient, the preview drawn within 50 ms).

Changed, only in how they reach the widget (Generate now opens a
dialog):

- `tests/gui/test_thermal_pages.py::test_generate_fills_the_tables_from_the_3d_model_and_keeps_the_rest`
  and `tests/gui/test_thermal_mesh_editor.py::test_generate_always_meshes`:
  after Generate they wait for the dialog's preview and accept it. The
  first no longer patches the "Replace the thermal model?" question,
  which the dialog's text replaces. Their checks are unchanged.
- `tests/gui/test_dialogs_fit_the_screen.py`: the new dialog is in
  `_FACTORIES`.

## Thermal section version 2 (thermal review R5, 2026-12-17)

- `tests/test_thermal_schema.py::test_each_rule_names_what_is_wrong`: the
  case "a newer section version is refused" uses version 5, not 2, since
  this version reads 2 (decision TW-01), 3 with the case matrix (TW-06)
  and 4 with ray-traced radiation (TW-10). The rule and its message are the
  same; the test is not weakened. `tests/test_thermal_margins.py` also
  checks the refusal of `THERMAL_VERSION + 1`.

## Thermal wave 2 fields in the field probe (thermal review R5, R6, R8, 2026-12-17)

- `tests/gui/test_field_editability.py`: the page of template 33 claims
  the new records `ThermalMarginsConfig` and `ThermalRadiationConfig`,
  and its mutation `_thermal_wave2` (which still adds the radiative link
  of `_radiative_link`) puts values in the cells the template leaves
  blank: the cases' flight fields, the margins and the radiation
  options. The probe then changes each of them through its widget.
  `ThermalConfig.margins` and `ThermalConfig.radiation` are on
  `NOT_IN_A_FORM`: they are optional records that the Solver page writes
  only when a value differs from the defaults, and the reason names the
  GUI tests that check this. No claim was removed and no check is
  weaker.

## The meshed solver stays off the BLAS thread pool (TM-10, 2026-12-18)

New in `tests/test_thermal_mesh.py`:
`test_the_kept_inverse_stays_off_the_blas_thread_pool` (a 186-node solve
with a kept inverse, `np.linalg.inv`, `solve`, `cholesky`, `lstsq` and
`pinv` switched off; it failed before the fix) and
`test_the_gauss_jordan_inverse_matches_the_exact_inverse`
(`sparse.spd_inverse` against `np.linalg.inv`).

Changed: `tests/gui/test_thermal_map.py`: the 50 ms budget of the meshed
map moved out of `test_the_3d_tab_shows_each_element_in_its_band` into
its own `test_the_meshed_map_is_made_within_the_gui_threads_50_ms`,
marked `timing`, so CI runs it alone (audit CQ-07). It failed at 63 ms in
the parallel tier of this PR's CI with every worker busy; the budget is
unchanged.

## Generate dialog test waits until the dialog is idle (K44-14, 2026-12-18)

- `tests/gui/test_thermal_pages.py::test_generate_fills_the_tables_from_the_3d_model_and_keeps_the_rest`
  waits until Generate is enabled and the dialog is not busy
  (`dialog.busy()`), not only until Generate is enabled, before it
  accepts the preview. No check was removed or weakened.
- New: `tests/gui/test_collection_on_the_gui_thread.py` (no
  `requires_gui` mark on purpose) and
  `test_thermal_generate_dialog.py::test_closing_starts_and_shows_no_preview_after_it`.
  All four tests failed before decision K44-14.

## Attitude control sizing and margin tools (2026-12-18)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_workspaces.py::test_software_holds_the_projects_and_exports_no_longer_does` | the Software area's pages are Projects, SIL runs | Projects, SIL runs, Control margins | the new page (decision ACT-8) |
| `test_run_analyses.py::_again` (helper) | no check for the sizing equations | computes `analyses.secular_torque`, `analyses.cyclic_momentum`, `analyses.secular_dipole`, `analyses.wheel_momentum_needed` and `analyses.time_between_dumps` again from their inputs | the sizing traces (decision ACT-9); the helper fails on an equation it does not know |
| `gui/test_analysis_traces.py::NOT_TRACED` | no Model analyses entry | "Weakest field of the run" of the torque-rod sheet, with its reason | the field is read from the run, not computed; the dipole's trace names it (decision ACT-9) |
| `test_chained_inputs.py::test_the_end_of_life_page_shows_the_chain_and_takes_the_edited_propellant` | stubbed `_LifetimeWorker.start`, so the worker stayed in `gui.background_threads` as running for the rest of the process | stubs `lifetime_widget.start_detached` | with the new tests the shards changed and `test_detached_workers::test_results_overview_still_shows_its_figures` ran after it in the same process and waited for a worker that never runs |
| `gui/test_model_editor_forms_undo.py::test_the_part_form_keeps_its_columns_while_the_equipment_tab_is_open` | measured the form in whatever style and font earlier tests of the worker left | takes the `app_look` fixture | with the shards moved, Windows showed a sideways scroll bar in that order, twice (it was seen once before, in the CI speed-up's first run) |
| `gui/test_thermal_solve_monitor.py::test_a_solve_shows_the_monitor_not_press_solve_and_cancel_stops_it` | the cancelled outcome's clock had to be 0:00 | any time under ten seconds (0:0N) | the clock is wall time; a loaded Windows runner took a second |

New: `test_control_gains_response.py`, `test_loop_margin.py`,
`test_control_margins.py`, `test_actuator_sizing.py`,
`test_cli_control_margins.py`, `gui/test_attitude_control_tools.py`.

## The attitude timeline's mode in the mode list (AT-1, 2026-12-18)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_labels.py::test_the_guidance_modes_are_named_and_the_code_is_kept` | the FSW mode field lists five labels | it lists the same five, with "Attitude timeline" before "Target pointing" | schema 13 adds the mode `attitudeTimeline` (decision AT-1); the five labels and the kept code are checked as before |
| `field_probe.py` (`Prober._combo`, `Prober.run`) | a drop-down whose choice left the form changed (its nested probes did not undo cleanly) ended the drop-down: the choices after it were never probed | after the reload the probe goes on at the next choice (`_resume`, as a table already did) | the FSW mode field has a choice after target pointing now; the probe reaches more choices than before, never fewer |
| `gui/test_display_units.py` (`_NO_UNIT`) | the list of dimensionless number fields | adds the timeline's primary and secondary axes and the fixed directions of its targets, each "a direction [-]" | new dimensionless fields, named with their reason as the test asks |
| `gui/test_field_editability.py` (`PAGES`) | no page for the attitude timeline | page `spacecraft_timeline` (template 23 on a timeline of two entries, a second station) claims `SpacecraftConfig.attitude_timeline`, `AttitudeEntryConfig`, `AttitudeTargetConfig` | every new field is proved through its widget |

New: `tests/test_attitude_timeline.py` (schema, TRIAD, rate, events,
runs against `hillPoint` and the eclipse events, references),
`tests/gui/test_attitude_timeline_editor.py` (the editor), and
`tests/test_migrations.py::test_the_step_from_12_to_13_only_sets_the_version`.

`tests/test_links.py::test_a_version_11_file_migrates_to_12_unchanged_but_its_version`
checked that the full migration ends at 12 and that 12 is the current
version. Now it checks the step 11 to 12 on its own: the step sets the
version and changes nothing else, as before. It also checks that the full
migration ends at the current version, 13 since the attitude timeline.

## CI test shards by measured time (CI-5, 2026-12-18)

| Test | Before | After | Why |
|---|---|---|---|
| `test_shards.py::test_each_test_is_in_exactly_one_shard` | `shard_of` gives each node ID one shard of 1 to 4 | `test_each_test_is_in_exactly_one_shard_whatever_the_order`: `shards.split` gives each node ID one shard of 1 to 6, none empty, the same for any order of the IDs | the split is made from measured times now (CI-5); `shard_of` is gone |
| `test_shards.py::test_the_shards_of_a_run_split_its_tests_without_overlap_or_loss` | 2 shards disjoint, union the whole run | 2 and 3 shards, disjoint and complete | checks more |
| `test_template_claims.py::test_34_the_wings_turn_with_the_run_and_the_monte_carlo_keeps_the_battery_in_range` | one test: the run, the three cases, the 20-run Monte Carlo, then the 20 runs solved again and compared | two tests with the same checks: `test_34_the_wings_turn_with_the_run_and_every_case_keeps_the_battery_in_range` (run and cases) and `test_34_the_hot_case_monte_carlo_keeps_the_battery_under_its_limit_and_repeats_by_seed` (Monte Carlo); the repeat solves the first two runs again (`sweeps.monte_carlo` with `runs=2`) and compares them with the first two rows | the draws are made in run order from the seed, so two runs check the same thing, and the full check is `test_thermal_studies.py`'s; 25 min in one test before, 11 and 5 min side by side after (decision CI-5) |
| `gui/test_trace_affordance.py::test_ctrl_shift_i_explains_the_focused_card_and_go_to_opens_a_parameter` | `card.setFocus()`, then waits for the focus | makes the window active first (`qtbot.waitActive`), then gives the card the focus; a failure names the active window, focus widget, popup and modal | the focus goes only to a widget of the active window; develop run 50335094449 found the window not active once (5 s timeout) |

New: `test_shards.py::test_the_shards_end_near_the_same_total`,
`test_the_long_tests_start_first_and_the_rest_keep_their_order`,
`test_a_group_split_on_its_own_reaches_every_shard`,
`test_the_durations_file_lists_both_platforms_from_a_second_up`,
`test_a_run_records_each_tests_seconds`;
`test_crash_evidence.py::test_a_failed_test_is_reported_with_the_tests_its_process_ran_before_it`;
`gui/test_dialogs_fit_the_screen.py::test_a_dialog_fits_after_an_earlier_test_left_a_sheet_over_plain_fusion`.

## Links between two terminals (XL-1, 2026-12-18)

| Test | Before | After | Why |
|---|---|---|---|
| `test_schema_fields.py::test_used_by_gives_a_field_s_module_attributes_and_those_of_the_objects_above_it` | the hub mass is set in 47 templates | in 48 templates | template 49 is new and sets it too |
| `gui/test_home.py::test_every_template_has_a_card_with_its_type_orbit_and_first_sentence` | 48 template files | 49 | template 49 is new |
| `gui/test_home.py` (the filter test) | "6 of 48", then 48 cards | "6 of 49", then 49 cards | template 49 is new; "monte carlo" still finds the same six |
| `test_monte_carlo_statistics.py::test_no_template_has_a_false_finding` | 48 templates | 49 | template 49 is new |
| `gui/test_workspace.py::test_the_areas_and_what_they_hold` | the Scenario tree's pages without Links | "Links" after the ground stations | the new Links page |
| `gui/test_dialogs_fit_the_screen.py` (`_FACTORIES`) | no entry for `link_editor.LinkEditorDialog` | an entry that opens template 49's first link | every dialog class needs one (`test_every_dialog_class_is_checked`) |
| `test_array_drive.py::test_the_step_to_11_only_sets_the_version` | a version 10 file migrates to version 11 | to `CURRENT_SCHEMA_VERSION` (12 now), the rest unchanged | `migrate` walks every step; links are schema 12 |
| `gui/test_field_editability.py` | `EditorPage` knows no Links page; no page claims `LinkConfig` | `EditorPage` reaches `editor.links_page` as "links"; the new page "links" (template 49) claims `Scenario.links` and every `LinkConfig` field | the new fields need a form row (`test_every_field_has_a_page_or_a_reason`) |

New: `tests/test_links.py` (the light time against its closed form, the
Doppler shift, range and range rate on straight-line motion, the margin
against the link budget's equation, blocking by the central body, the
grazing altitude and the Moon, a ground end's pass, missing series, the
series names, the long-run data volume, validation, the schema 11 to 12
migration, references and renames) and `tests/gui/test_link_editor.py`
(every link field has a widget, template 49's links round-trip through
the editor, editing, adding and removing a link, renaming a spacecraft).

## Libration-point orbits: the fourth orbit type and frame R (2026-12-18)

- `tests/gui/test_orbit_switch.py::test_the_type_is_a_segmented_control`
  expects four buttons: "Libration point" follows the three it listed.
- `tests/test_frames.py::test_every_frame_has_a_unique_name_mnemonic_and_origin`
  expects frame R in the definitions, and
  `test_frame_rotations_are_orthonormal_and_right_handed` expects the
  fourth orbit type and checks that frame R's axes are a proper rotation.
  Nothing these tests checked before is checked less.
- Template 50 (`50_sun_earth_l2_halo_orbit.json`) joins every
  all-template test. New: its golden fingerprints
  `tests/golden/50_sun_earth_l2_halo_orbit.json` and, over its whole
  120 days, `tests/golden/long/50_sun_earth_l2_halo_orbit.json`
  (`golden_capture.LONG_SPANS` gains it), its entry in
  `tests/data/scenario_hashes.json`, and
  `tests/test_template_claims.py::test_50_halo_orbit_holds_for_three_months_then_drifts_away`.
  No other template's fingerprint or hash changes.
- `tests/test_config.py::_CHECK_CASES` gains
  `checks.long_step_libration_s` (template 50 at its 600 s step is flagged
  with the limit at 300 s).
- Template counts move from 49 to 50 with template 50:
  `tests/gui/test_home.py` (the cards and the filter's "6 of 50"),
  `tests/test_monte_carlo_statistics.py::test_no_template_has_a_false_finding`
  and `tests/test_schema_fields.py::test_used_by_gives_a_field_s_module_attributes_and_those_of_the_objects_above_it`
  (49 templates set the dry mass). Nothing checked before is checked less.
- `tests/gui/test_home_categories.py`: "Deep space and navigation" now
  holds three templates ("3 of 50"), and its first card, the one
  `test_opening_a_template_from_a_group_opens_its_file` opens, is
  template 50.
- `tests/gui/test_orbit_switch.py::test_the_type_is_a_segmented_control`
  expects the TLE button's short label "TLE" (decision LP-12).
- `tests/gui/test_json_editor.py::test_f12_goes_to_the_definition_and_ctrl_period_fixes`:
  Ctrl+. on a misspelt orbit type offers the four types, closest first
  ("libration_point" is second for "clasical"), and
  `test_typing_a_value_offers_its_choices_and_enter_inserts_one` lists
  the four orbit types the completer offers.
- `tests/test_json_refactor.py::test_a_value_that_is_not_a_choice_or_a_name_is_fixed`:
  the same four quick fixes, closest first.
- `tests/gui/test_field_editability.py::PAGES` gains `spacecraft_50`: the
  six `orbit.libration_*` fields, changed through their widgets on
  template 50's spacecraft page.
- Schema version 14: every template's `schema_version` line and so
  `tests/data/scenario_hashes.json` (100 values) are recorded again; no
  golden file of templates 01 to 49 changes.
- New `tests/test_libration_scenario.py::test_the_step_from_13_to_14_only_sets_the_version`.
- `tests/gui/test_calculation_panel.py::test_the_panel_fits_the_inspectors_width`
  takes the `app_look` fixture, so it measures the panel in the app's own
  theme (as `gui/app.py` sets it). The new tests of this change moved the
  test into a Windows worker where it was the first GUI test. There it
  measured Qt's native Windows look: 472 px wide against 340 px. CI run
  50418968487 failed so twice (`platforms (windows-latest, 5/5)`). The
  assertions are unchanged; the pattern is the one PR #384 set for layout
  tests.

## One Thermal workspace (thermal coherence review S2, 2026-12-18)

The owner's choice of slice S2 changes where three commands go and the
names of the Thermal area's pages (decisions TCW-1 and TCW-3). These
tests now expect that; none checks less than before.

- `test_workspaces.py::test_thermal_lists_each_spacecrafts_model_and_edits_it_in_the_scenario`:
  the list's titles are `thermal_workspace.PAGES`; Edit thermal model
  opens Thermal › Model with the spacecraft form's editor, not the
  Scenario area.
- `test_workspaces.py::test_thermal_analysis_is_the_shared_page_with_its_tabs_in_the_list`:
  the Results node lists the tabs but Studies; Studies is reached by its
  own node, and the breadcrumb reads "Thermal › Studies".
- `test_thermal_findable.py::test_the_palette_finds_the_thermal_model_before_the_templates`:
  the palette's entry opens Thermal › Model with the spacecraft form's
  editor.
- `test_thermal_findable.py::test_results_shows_the_thermal_page_too`:
  `show_thermal_results()` shows the page in Thermal › Results.
- `test_thermal_solve_current_model.py::test_the_window_feeds_the_editors_scenario_and_the_empty_page_buttons`:
  the empty page's Edit thermal model shows the spacecraft's editor in
  Thermal › Model.

## Results › Relative Motion (I42-13, 2026-12-18)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_reports_and_settings.py::test_every_export_is_listed_never_written_at_first` | 25 exports, the names without "Relative motion" | 26 exports, "Relative motion" among the names | the new export Results › Relative Motion › Save CSV... is listed on Exports › All exports, as every export is |

New: `test_relative_motion.py` (the Hill frame, Clohessy-Wiltshire,
`rv2hill`, keep-out passes, resampling, a real template 05 run) and
`gui/test_relative_motion_widget.py` (pair, views, keep-out setting,
time cursor, Save CSV, empty state, the tab after the 3D View).

## Sun-tracking solar arrays: the scenario hash baseline (SAD-1, 2026-12-18)

| Test | Before | After | Why |
|---|---|---|---|
| `test_scenario_hashes.py::test_a_template_saves_and_hashes_as_recorded` | `tests/data/scenario_hashes.json` with every template at `schema_version` 10 | recorded again with every template at 11 (96 values); a check before writing confirmed that each saved text differs from the old one only on its `schema_version` line | the schema step to 11 (SAD-1), as at the steps to 6-10; no field a template uses changes |

New: `test_array_drive.py` (the drive's arithmetic, the schema, the
migration, the series and Explain, Basilisk runs of tracking, following
a turning hub, a held array, long runs and the build journal, and the
thermal faces), `gui/test_solar_array_drive_editor.py`.

Changed: `gui/test_detached_workers.py::test_results_overview_still_shows_its_figures`
waited until no detached worker of the whole process ran. On Windows CI a
worker that an earlier test in the same process started was still running,
and the wait timed out twice (Windows 4/5, after the shards moved). It now
waits until this page's own worker is let go, as the deletion tests do.

## Thermal mesh workbench (MW-01 to MW-05, 2026-12-18)

| Test | Before | After | Why |
|---|---|---|---|
| `test_thermal_mesh.py::test_version_5_holds_the_mesh_and_lumped_sections_keep_their_version` | `THERMAL_VERSION == 5` | `THERMAL_VERSION >= 5` | the section version is 6 now (MW-01); the test's own checks (a mesh saves as version 5) are unchanged |
| `test_thermal_schema.py::test_each_rule_names_what_is_wrong` | version 6 is refused as newer | version 7 is refused as newer | version 6 is read now (MW-01) |
| `gui/test_field_editability.py` `NOT_IN_A_FORM` | - | the fields of `ThermalConfig.generation`, `ThermalGenerationConfig` and `ThermalGenerationPartConfig`, with their reason | new fields, set by the Generate dialog's Keep these choices, not by a form |

New: `test_thermal_mesh_workbench.py` (engine and format, 18 tests) and
`gui/test_thermal_mesh_tab.py` (the Mesh tab and the kept Generate
choices, 8 tests).

## Thermal Solve monitor (thermal coherence review S1, 2026-12-18)

No existing test changed. New: `tests/test_thermal_progress.py` (the
engine's events, bit-identical temperatures with a monitor, quiet
heater sizing, Cancel, `on_case` and `on_failure`) and
`tests/gui/test_thermal_solve_monitor.py` (the monitor's table, chart,
estimate and log; the page shows the monitor during a solve, Cancel,
picking cases, and a real solve case by case).

## The Model area in the lists of every area (MWS-7, 2026-12-19)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_workspace.py::test_the_areas_and_what_they_hold` | the rail's areas without Model | Model is between Budgets and Thermal, its place in the workspace kit's rail table | slice M-2 adds the Model area (decision MWS-7); every area is still checked |
| `gui/test_primary_action.py::test_every_area_shows_its_title_in_a_header_of_one_height` | the areas seen are the ten of before, and each header says the area's rail label | `model` is in the set, and each header says the area's name (`Area.name`: its title when it has one, else its label) | the new area has its header of the same height, as the test asks of every area; its header says "Spacecraft model" and its rail button "Model" (slice W0-2's `title`), so the test reaches the header text through the name |
| `gui/test_budgets_area.py::test_the_budgets_area_follows_results_with_its_four_pages` | the areas in rail order without Model | Model between Budgets and Thermal | the new area in its rail place; Budgets is still checked after Results with Ctrl+5 |
| `gui/test_workspace_kit.py::test_the_window_shows_the_rail_in_the_table_order_without_the_workspaces_to_come` | no workspace of RAIL_AREAS on the rail; `go.model` not registered | Model on the rail and in the Go menu in its table place; the four still to come (Orbit, Attitude, Power, Comms) not registered | the window adds the Model area itself now; the rule the test checks (table order, later slots absent until added) is the same |
| `gui/test_workspace_kit.py::test_a_workspace_added_later_takes_its_place_on_the_rail_the_go_menu_and_the_palette` | the test added Power and Model with `add_workspace_area` | it adds Power, and reaches Model's page (added by the window) through `shell.page("model")`; every assertion on order, label, tooltip, Go command, palette and keys is kept | `add_workspace_area("model", ...)` a second time would register the area twice |

New: `tests/gui/test_model_workspace.py`.

## Overview orbit cards skip a body's ephemeris (2026-12-19)

No existing test changed. New:
`tests/test_run_summary.py::test_a_bodys_ephemeris_gets_no_orbit_figures_on_the_overview`
(red before the fix: altitude cards for `ephemeris.earth`, `.moon` and
`.sun`).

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
- `test_workspace.py::test_the_areas_and_what_they_hold`: the rail's
  areas in the new order.
- `test_form_grid.py::test_every_page_of_every_area_starts_its_content_at_one_inset`:
  a workspace's list is flush now, as the Scenario tree, so the test
  measures each page of the list (as it does the Scenario tree's pages),
  not the whole area. This found Software › SIL runs 96 px too low,
  fixed in this change.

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

## The pointing budget in the Attitude area (AW-1, 2026-12-19)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_budgets_pointing.py` | reaches the page as `window.budgets_views.pointing_page`; checks the tab names and the breadcrumb "Budgets › Pointing" | reaches it as `window.attitude_workspace.pointing_page`; the breadcrumb is "Attitude and pointing › Pointing budget" | the page moved (AW-1); every check on the page is as before |
| `gui/test_feature_access_gui.py::test_the_pointing_commands_show_the_page_and_act` | `window.current_view() is page` | `window.current_view() is window.attitude_workspace.pointing_budget_page` | the area's page is the pointing page with its spacecraft picker |
| `gui/test_field_editability.py` (`BudgetsPage`, "where" 3) | the Budgets area's tab 3 | `attitude_workspace.PointingBudgetPage`, wired to the editor the same way | the same page and fields, reached in their new place |
| `gui/test_budgets_area.py`, `gui/test_workspace.py`, `gui/test_workspace_kit.py` | the rail and the Budgets tabs without Attitude, with Pointing | Attitude after Budgets; Budgets without Pointing; the Go menu check takes the workspaces already on the rail | the new area (A-1); the WK-14 row check covers the Attitude list too |

| `gui/test_workspaces.py::test_software_holds_the_projects_and_exports_no_longer_does` | the Software area's pages are Projects, SIL runs, Control margins | Projects, SIL runs | Control margins moved to Attitude (AW-6) |

New: `tests/gui/test_attitude_workspace.py`.

## Workspace key tests set Qt's active window (2026-12-19)

Windows CI on PR 529 failed twice at
`qtbot.waitUntil(window.isActiveWindow)` in the attitude workspace test.
e07d646 fixed that test the same way. Two more tests waited the same way.

`activateWindow` is only a request to the window system, and another
test worker's window can refuse it on Windows. The Power test had the
same failure and fix (3e1d2e6). These tests now set Qt's own active
window with `QApplication.setActiveWindow` and assert it, as
`test_keyboard_cursor.py`, `test_model_workspace.py` and
`test_power_workspace.py` do. The shortcut map checks that window, so
the key press checks the same thing. No check is removed.

- `test_workspace_kit.py::test_a_workspace_added_later_takes_its_place_on_the_rail_the_go_menu_and_the_palette`
- `test_orbit_workspace.py::test_the_orbit_area_sits_after_budgets_with_ctrl_shift_2_and_its_two_pages`

## Gains from bandwidth and damping (GD-1, 2026-12-19)

Schema version 15 and the new design group on the spacecraft form.
None checks less than before.

- `test_libration_scenario.py::test_the_step_from_13_to_14_only_sets_the_version`:
  the migrated version equals `CURRENT_SCHEMA_VERSION`, no longer also
  the literal 14 (the step from 13 to 14 itself is still checked to give
  14).
- `test_field_editability.py`: a new page `spacecraft_gain_design`
  (template 23's spacecraft with a design) claims
  `SpacecraftConfig.control_design` and `ControlDesignConfig`.
- `test_field_paths.py`: two `COUPLED` entries. A design field and the
  design's tick change `control_params.K` and `.P` (the design works them
  out), and with a design on, the inertia changes them too.
- `tests/data/scenario_hashes.json`: recorded again (100 values), as at
  every schema step: each template's `schema_version` line changed.
- `test_display_units.py`: `_NO_UNIT` names the design's **Damping
  ratio**, a value without a unit, with its reason.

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
| `gui/test_power_workspace.py::test_the_buttons_lead_to_the_power_fields_and_the_equipment_list`, `::test_power_modes_says_when_there_is_no_equipment_list` | Edit equipment list shows `budgets_views.equipment_page` (area "budgets", the Budgets picker) | it shows `model_workspace.equipment_list_page` (area "model", the page's own picker) | the same button leads to the equipment list of the same spacecraft, which moved |
| `gui/test_budgets_area.py` (the tabs test) | tabs Equipment, Power, Mass, Propellant (Pointing gone after A-1) | tabs Power, Propellant | Equipment and Mass moved (MDL-2) |

New: `tests/gui/test_model_workspace_overview.py`.

## Monte Carlo cancel test: an empty run file is not a written run (2026-12-19)

`test_run_worker.py::test_a_monte_carlo_batch_can_be_cancelled_keeping_the_runs_finished[2]`
failed on Windows (develop 3c31c87, CI run 50527406624): the batch was
cancelled, but no run was finished and no summary was written. The test
cancels once `_written_runs` sees one complete run file. Basilisk's
controller opens a run file, then pickles into it; until the file is
closed, the gzip header and the data wait in the writer's buffer, so the
file is empty. Python's gzip reads an empty file as an empty stream
without an error, so `_written_runs` counted the empty file as complete
and the test cancelled before any run was written. Reproduced by holding
every run file open and empty for 1 s after it is created (a throwaway
`sitecustomize`, not committed): cancelled with 0 runs and no summary,
with 1 and 2 threads; with this change, 1 and 2 runs and a summary.

- `_written_runs` counts a file only when its gzip stream reads back
  completely and holds at least one byte. No app code changes.
- `test_a_run_file_still_being_written_is_not_counted_as_written` now
  also checks the just-opened, still empty file: it is there for
  `finished_cases` but not written (fails with the old count). Its other
  checks are unchanged.

## Orbit workspace (workspaces review O-1, 2026-12-19)

The Orbit area is on the rail from the start now (decision ORB-5). The
tests that list the rail's areas expect it between Spacecraft model and
Attitude;
none checks less than before.

- `test_workspace_kit.py::test_the_window_shows_the_rail_in_the_table_order_without_the_workspaces_to_come`:
  Orbit among the workspaces already built.
- `test_workspace_kit.py::test_a_workspace_added_later_takes_its_place_on_the_rail_the_go_menu_and_the_palette`:
  Orbit between Spacecraft model and Attitude, so Power is three places
  after Spacecraft model.
- `test_budgets_area.py::test_the_budgets_area_follows_results_with_its_four_pages`
  and `test_workspace.py::test_the_areas_and_what_they_hold`: Orbit in
  the area list; the latter also checks the area holds the workspace.
- `test_primary_action.py::test_every_area_shows_its_title_in_a_header_of_one_height`:
  the header shows the area's full name (`Area.name`, "Orbit and
  lifetime"; the label otherwise), and Orbit is among the areas.
- `test_attitude_workspace.py::test_the_attitude_area_is_on_the_rail_with_its_pages_and_budgets_has_no_pointing_tab`:
  Spacecraft model, Orbit, then Attitude after Budgets.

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

## The spacecraft form cut by subject (2026-12-19)

Each change is how the test reaches a section: the section has a new
name (decision SF-1). No check is weakened.

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_tree_sections.py` (all) | the sections "Orbit / mass", "Sensors / actuators", "Attitude control", "Power / propulsion / link budget", "Budget (AD10)" | Orbit, Orbit control and propulsion, Mass and drag, Attitude, Sensors and actuators, Navigation, Power, Communications; the first pending section after Orbit is Mass and drag | the new sections and build order (SF-1) |
| `gui/test_workspace.py::test_the_areas_and_what_they_hold` tree paths | five sections of an orbit-only spacecraft | its eight sections | the new sections |
| `gui/test_shell_reachability.py` row "Spacecraft › Budget (AD10) inputs" | the node "Budget (AD10)" | the node "Orbit control and propulsion" | the inputs' new section (the row's text is the 1.3.0 plan's) |
| `gui/test_forms.py`, `gui/test_wide_screen.py` | "Sensors / actuators" | "Sensors and actuators" | renamed section |
| `gui/test_typing_errors.py::_name_field` | the node ending "Orbit / mass" | the node ending " > Orbit" | renamed section (SF-3) |
| `gui/test_scenario_tree.py` | "Attitude control" shown only in full attitude | "Attitude" | renamed section |
| `tests/data/scenario_hashes.json` (data of `test_scenario_hashes.py`) | the hashes of templates 07, 23, 26 and 27 | recorded again (8 values) | their descriptions name the new sections (SF-10) |
| `test_place_names.py::_OLD_NAMES` | three old dialog names | also the old section names | stale places are found (SF-6) |
| `gui/test_attitude_workspace.py::test_open_pointing_budget_and_edit_attitude_control_go_where_they_say` | breadcrumb ends `› Attitude control` | ends `› Attitude` | the guidance mode is in the Attitude section (W0-1) |
| `gui/test_trace_navigation.py::test_a_field_of_the_spacecraft_the_trace_is_about_gets_the_focus` | Go to `dry_mass_kg` of follower-1 | Go to `drag_area_m2`, and the box is on | follower-1's 3D model gives its dry mass, so that box is off; it was focused only because Orbit / mass was built before the 3D model section locked it |
| `gui/test_model_editor.py::test_hand_written_products_of_inertia_survive_a_re_edit` | products label visible on the first section | shows Mass and drag first | the inertia is in Mass and drag, no longer on the first section |
| `gui/test_power_workspace.py::test_the_buttons_lead_to_the_power_fields_and_the_equipment_list` | breadcrumb ends `› Power / propulsion / link budget` | ends `› Power` | the power system is in the Power section (W0-1) |

New: `gui/test_form_subject_sections.py`;
`test_place_names.py::test_no_template_description_names_an_old_place`.

## 3D view tools and new part masses (S4-9 to S4-15, 2026-12-20)

- `tests/gui/test_model_editor.py::test_adding_shapes_builds_the_model_and_the_view` and `tests/gui/test_readable_values.py::test_the_3d_model_editor_shows_mass_properties_as_tables`: new parts now start at 0 kg (decision S4-9), so both tests give the prism 80 kg and the panel 6 kg, the old default masses, before they read the same 86 kg total and inertia. What they check is unchanged.
- New `tests/gui/test_model_editor.py::test_a_new_part_starts_without_mass_and_says_so` and `tests/gui/test_model_view_tools.py` (section, grid spacing, labels, handles, Larger view, a click on a handle in the page).

## Monte Carlo "Later" items MC-L1 to MC-L3 (2026-12-20)

- `tests/test_monte_carlo_results.py`: `test_result_set_has_per_run_series_and_the_spread` lists the four new `_envelope` series of an orbit batch. New `test_an_orbit_batch_has_envelopes_of_its_altitude_and_offsets` (MC-54).
- `tests/gui/test_monte_carlo_editor.py`: new `test_a_custom_outcome_picks_its_series_from_what_the_spacecraft_records` and `test_the_scenario_editor_offers_the_series_of_its_spacecraft_to_a_custom_outcome` (MC-57). The outcome form's field is `series_combo` (was `series_edit`).
- `tests/gui/test_monte_carlo_results_widget.py`: new `test_add_cases_asks_how_many_and_offers_what_the_requirements_need`, `test_the_requirements_tab_plots_a_requirements_estimate_and_bound_against_the_cases` and, with Basilisk, `test_the_main_window_adds_cases_to_the_batch_shown_or_says_why_not` (MC-55, MC-56).
- `tests/gui/test_run_worker.py`: new `test_the_monte_carlo_worker_adds_cases_to_a_batch_or_leaves_it_as_it_was` (Basilisk; adds a case, then cancels an addition).
- `tests/test_monte_carlo.py`: new `test_the_windows_check_of_added_cases_agrees_with_add_cases_and_an_added_case_runs_again`. It fails on the old code: an added case was refused by Run this case.

## Orbit workspace, wave 3 (workspaces review O-2 to O-4, 2026-12-20)

End of Life and the propellant budget moved to the Orbit area (decision
ORB-6) and Edit orbit stays in the area (ORB-10). None checks less than
before.

- `test_budgets_area.py::test_the_budgets_area_follows_results_with_its_four_pages`
  is `test_the_budgets_area_follows_results_with_its_power_page`: Budgets
  has Power only, and Analyses › Budget opens Orbit › Delta-V and
  propellant.
- `test_budgets_area.py::test_the_go_menu_palette_and_breadcrumbs_name_each_page`:
  the palette has Go to > Orbit > Delta-V and propellant, not Go to >
  Budgets > Propellant.
- `test_budgets_area.py::test_the_exports_page_says_where_the_propellant_budget_is_copied`
  and `test_shell.py::test_the_breadcrumbs_say_where_the_window_is`: the
  new place, "Orbit › Delta-V and propellant" (the breadcrumb starts
  with the area's title, "Orbit and lifetime").
- `test_orbit_workspace.py::test_the_overview_buttons_open_the_orbit_the_estimates_and_monte_carlo`:
  Edit orbit shows Orbit › Orbit with the spacecraft's own form section;
  Open lifetime and Open propellant budget stay in the Orbit area.
- `test_orbit_workspace.py::test_the_orbit_area_sits_after_budgets_with_ctrl_shift_2_and_its_two_pages`
  is `..._and_its_pages`: the list has the seven pages, and Results
  has its Plots and Events nodes.
- `test_form_grid.py`: the docstrings name Orbit › Lifetime and disposal.
- `test_workspace.py::test_the_areas_and_what_they_hold` (Run's
  tabs) and `test_show_view_selects_every_level`: End of Life is no
  longer a Run tab; show_view reaches the lifetime page in the Orbit
  area.
- `test_attitude_workspace.py::test_the_attitude_area_is_on_the_rail_with_its_pages_and_budgets_has_no_pointing_tab`:
  Budgets has Power only (Propellant moved to Orbit, ORB-6).

## Pipeline graph test: measured in the app's look (2026-12-20)

`test_pipeline_view.py::test_graph_shows_the_lane_graph_in_place_of_the_table`
failed on the Windows runner (platforms 3/5 of PR 533, twice): a module's
class read "MrpFeed…k · FSW" instead of "MrpFeedback · FSW". The graph
elides that text to its box in the app's caption font (Inter). The bundled
fonts are registered only when the theme is applied. In a worker where no
earlier test applied it, Qt drew the text in a system font. The Windows
runner has no Inter, and the fallback was too wide for the box.

The 40 tests each failing worker ran before it (listed in the CI log)
include none that applies the theme; develop passed with another order.
The Windows fallback font itself could not be checked here (no Windows
machine). On Linux, with the system's Inter hidden from fontconfig, the
test's font resolved to DejaVu Sans without the theme and to Inter with it.

- The test now takes `app_look` (the app's theme, restored afterwards), as
  the other tests that measure text do.
- New check in it: the class text's font resolves to the bundled UI font.
  It fails without `app_look` when the system has no Inter. Its other
  checks are unchanged.
- No app code changes.

## Plot views in other frames (PF-1 to PF-6, 2026-12-20)

New tests only; no existing test changed. `tests/test_plot_frames.py`
(the ECEF and RTN transforms, the fast Earth-fixed frame against ERFA's
`c2t06a`, the CSV frame line and the plot titles) and
`tests/gui/test_plot_frame_choice.py` (the Frame choice on the plots,
the readout and Why this value?).

## Prince-Dormand 8(7) integrator, schema 16 (LRI-1 to LRI-6, 2026-12-20)

No test checks less than before.

- `test_libration_scenario.py::test_the_step_from_13_to_14_only_sets_the_version`:
  the migrated version is compared with `CURRENT_SCHEMA_VERSION`, no
  longer also with the literal 14, as the step to 15 follows it. The
  step 13 -> 14 is still checked to set 14 and change nothing else.
- `tests/data/scenario_hashes.json`: recorded again (100 values), as at
  every schema step: each template's `schema_version` line is 15.
- `test_config.py`: `_orbit_run` takes the integrator and the step
  (defaults as before: rkf45, 60 s); new cases for the three new
  parameters.
- New: `test_prince_dormand.py` (the table, the scenario rules, the
  migration, Kepler at 600 s and 1800 s, a perturbed LEO run against a
  short step, the mid-step environment built for dp87 only, the
  provenance, a run over one segment).

## Reproduction cancel test: the run waits at its first checkpoint for Cancel (2026-12-20)

`test_cli_features_gui.py::test_cancel_stops_the_reproduction_and_keeps_nothing`
failed whenever it ran after `tests/gui/test_shell_chrome.py` in the same
process, and passed alone. Nothing leaked from that file broke Cancel. The
test pressed Run › Cancel run when the progress strip said "Building",
which the worker sends as a queued signal. Basilisk holds the interpreter
while it runs a chunk. The first chunk (the simulation's set-up) took
about 0.6 s, so the window handled "Building" only after it.

The rest of the 0.1-day run then took about 10 ms, and Cancel landed
before the end only when the window answered within that time. Alone, it
answered 6 ms before the end. After `test_shell_chrome.py` (more windows
and widgets still alive, more events to handle) it answered 60 ms after
the end, and the run was kept. Measured with timestamps on the worker's
steps and a native stack dump (py-spy) of the window's thread. That
thread was waiting for the interpreter during the run.

- The test now waits in the run's first progress call (on the worker
  thread) until the window has pressed Cancel, for at most 60 s. The run
  checks for Cancel right after each chunk's progress
  (`SimulationService.run_live`), so it still stops at a real checkpoint
  through the real command. Its checks are unchanged.
- New `test_cancel_stops_the_reproduction_when_the_window_answers_late`
  keeps the window busy for 2 s once the run's worker has started, longer
  than the whole run. Without the wait it failed 3 of 3 times; with it,
  it passes.
- No app code changes.

## Mid-step eclipse and density for rkf45 (MSE-4, 2026-12-20)

- `tests/test_prince_dormand.py`: `test_dp87_and_rkf78_at_long_steps_stay_close_to_a_short_step` becomes `test_the_adaptive_integrators_stay_close_to_a_short_step`. It also runs rkf45 at 10 s, which must be within 0.5 m of the reference over two days (measured 0.06 m; 2.2 m before, so it fails on the old code). `test_dp87_and_rkf78_build_the_mid_step_environment` becomes `test_the_adaptive_integrators_build_the_mid_step_environment`: rkf45 now has the mid-step state, and rk2 is checked to have none.
- `tests/test_solar_degradation.py`: `test_a_run_degrades_the_panels_by_the_model` (an rkf45 run) scales each power sample by the degradation factor half a step after it, not a full step: with rkf45 the eclipse now reads the state at mid-step (MSE-2). It fails with the full step.
- No golden output changes: no template uses rkf45.

## Mid-step eclipse and density for rkf78 (MSE-1, MSE-2, 2026-12-20)

- `tests/test_prince_dormand.py`: `test_dp87_at_300_s_stays_closer_to_a_short_step_than_rkf78_at_60_s` becomes `test_dp87_and_rkf78_at_long_steps_stay_close_to_a_short_step`. rkf78 at 60 s must now be within 1 m of the 10 s reference over two days (measured 0.16 m; 13.9 m before, so it fails on the old code), and dp87 at 300 s within 20 m (7.3 m). `test_only_dp87_builds_the_mid_step_environment` becomes `test_dp87_and_rkf78_build_the_mid_step_environment`: rkf78 now has the mid-step state, and rkf45 is checked to have none.
- `tests/test_state_timing.py`: new `test_mid_step_samples_shift_half_a_step_and_keep_the_initial_state`. The sunlight and density tests (templates 06 and 28, both rkf78) expect the last sample half a step before the last position, not a full step. Their check against the fine run is unchanged, and it passes. The sunlight run is 0.12 days instead of 0.05: at a 10 s step, one of the first orbit's penumbra edges now has no sample, and the test needs two.
- `tests/golden/`: every rkf78 template recorded again (`scripts/update_golden_outputs.py --write`); the values that moved are in `docs/changes.md`.
- `tests/golden_capture.py`: template 34 gets a cross-platform tolerance of 2e-4, as template 23 has. Its torque rods solve the same ill-conditioned field-rod system (Basilisk prints "no convergence in 30 svdcmp iterations"). With the new baseline, one wheel-speed sample near 0.06 rad/s differed by 2.36e-5 of its scale on Windows, beyond the default 1e-5. Linux still compares it exactly.
- `engine/pipeline.py` `PREFIXED_DEVICES` gains `midStepState_`, so `test_every_module_of_a_template_has_an_owner_or_is_shared` finds the module's spacecraft.
- `tests/test_build_journal.py`: the coverage child reads a model's `RNGSeed` only where the model has one; the mid-step model has none (decision MSE-3).

## The ICD contents are read wherever they start (2026-12-25)

- `tests/test_pdf_docs.py`: the helper `_contents` reads the contents from the page where they start. It stopped at page 7. The change record of the ICD grew by the 2.31.0 row, so its contents are now on pages 7 and 8. The checks of `test_the_contents_page_numbers_are_the_pages_of_the_headings` are the same.

## Schema 19 attitude modes and control moment gyros (ATM-1, 2026-12-20)

- `tests/data/scenario_hashes.json`: recorded again, since every template
  changes on its `schema_version` line only (17 to 18). The golden files
  do not change.
- New `tests/test_attitude_modes.py`. None checks less than before.
- `tests/gui/test_labels.py::test_the_guidance_modes_are_named_and_the_code_is_kept`:
  the FSW mode field lists the two new modes last.
- `tests/gui/test_sensor_actuator_editor.py::test_every_catalog_entry_applies_and_validates`:
  a catalogue CMG is validated as a pair with an FSW mode, as CMGs come at
  least in pairs (ATM-6).

## Attitude workspace, wave 3 (workspaces review A-2 to A-4, 2026-12-20)

The Attitude list has the new pages and Edit attitude control stays in
the area (decision AW-10). None checks less than before.

- `test_attitude_workspace.py::test_the_attitude_area_is_on_the_rail_with_its_pages_and_budgets_has_no_pointing_tab`:
  the eight pages; Budgets has Power only (Propellant moved to Orbit,
  ORB-6).
- `test_attitude_workspace.py::test_open_pointing_budget_and_edit_attitude_control_go_where_they_say`:
  Edit attitude control shows Attitude › Attitude for the spacecraft
  picked.

## GUI tests reach handlers through their controls (audit 2026-12 CQ-10, 2026-12-20)

All 158 direct calls of `._on_...()` handlers in `tests/gui/` were changed to reach the handler
through its control; no assertion was weakened. `HANDLER_CALLS` in `tests/test_gui_tests_use_controls.py`
is now 0.

- Run, failure, cancel and progress callbacks (`test_main_window`, `test_run_state`,
  `test_run_identity`, `test_results_overview`, `test_run_record`, `test_stale_results_and_window_size`,
  `test_workspace`, `test_budgets_pointing`, `test_run_messages`, `test_app_shell`, `test_pipeline_view`):
  the test presses Run (`run_driver.start_run`, no thread) and emits the worker's signal. Tests that set
  the busy state, `_last_run_scenario` or `_last_run_epoch_utc` by hand now let Run set them (the
  epoch through the epoch field); a test whose editor could not run adds a valid spacecraft first.
  Monte Carlo callbacks: `run_driver.start_batch`. The chip test turns the live plot off, as the busy
  state it used had no fraction. `test_results_are_drawn_once_at_the_end_of_a_run` counts redraws after
  Run starts (Run clears the views). `test_re_run_on_the_banner_starts_a_run` counts the run the button
  starts instead of replacing `on_run`.
- The window fixtures of `test_thermal_workspace` and `test_thermal_solve_current_model` count Run.
  Each run gets a worker whose thread never starts (`run_driver.unstarted_runs`).
- Dialog OK (`_on_accept`, `_on_ok`): `controls.press_ok`.
- Buttons and actions: Reset to template, Apply catalogue entry, the generators, Edit, New from
  template, Move up/down, Duplicate, Clear report, Remove stage, Compute SSO inclination/RAAN (the
  inclination button is now kept as `OrbitICWidget.sso_inclination_button`), Browse, Open template,
  Find compilers, Generate (thermal turned on first), Open 3D model editor, Apply model, Export CSV
  and Save PNG/SVG (`trigger()` on the actions; a no-op test asserts the action is off first). The
  events export test adds a shadow entry, as Export is off without an event.
- Signals: Problems `activated`, the header and runs menus' `customContextMenuRequested`, the table's
  `clicked`, the Gantt's `activity_selected`, the catalogue's `toggled`, the run store's `loaded`, the
  Open Recent menu's `triggered`, the spacecraft list's `import_recorded`, the web view's
  `titleChanged`, the autosave timer's `timeout`, the data panel reader's `failed` (the panel starts
  its own reader, not run) and the FSW export worker's `finished_ok` (Export pressed, worker not run).
- `test_a_mission_sequence_reports_its_steps` runs the worker with a stand-in Mission Sequence engine
  that calls the step callback.

Not GUI tests (audit CQ-04): `tests/test_import_layers.py` has no known cycle left and checks the
local-import detection on a file of its own; `tests/test_solar_degradation.py` passes
`service_class` to `long_run.run_segmented`.

## Monte Carlo run files: owner check (AR-7, 2026-12-20)

- `tests/test_monte_carlo.py`: new `test_a_run_file_another_account_could_have_written_is_never_unpickled` (POSIX only), three cases: a run file owned by another account (the test changes `os.getuid` in `engine.monte_carlo`), one writable by every account, and a link. Each holds a pickle that would leave a marker file; the marker must not appear and the case must count as failed. It fails on the old code (the payload ran in all three).

## Orbit elements on the central body's equator (EF-1 to EF-5, 2026-12-20)

- New `tests/test_body_frames.py` (10 tests): the schema's body list
  matches the pole table; frame E is orthonormal with z on the pole and
  x on the node; the pole read through SPICE is pck00010's at J2000 for
  Mars, Eros and the Moon, and the Moon's moves over ten years; the
  field is validated and written only when set; a polar Mars orbit on
  Mars' equator has its normal square to Mars' pole; converting between
  planes keeps the state; a run reports its elements in E and the
  provenance says so; a Monte Carlo spread is drawn around the E
  elements. They fail on the old code (no `element_frame`).
- `tests/gui/test_orbit_ic_widget.py`: the frame-note test becomes
  `test_the_frame_note_says_what_the_elements_are_measured_from_around_another_body`
  (the note now names Element plane); new
  `test_switching_the_element_plane_converts_the_elements_and_keeps_the_orbit`.
- `tests/data/scenario_hashes.json` recorded again: the templates move
  to `schema_version` 28, nothing else in them changes.
- `tests/gui/test_field_editability.py`: `orbit.element_frame` joins
  `NOT_IN_A_FORM`, with the test that drives Element plane. A switch
  converts the other elements, so the strict one-field probe cannot
  claim it. `docs/reference/feature-access.md` gives the same reason
  and the field counts of today.
- `tests/test_osculating_elements.py`: the bare service of
  `test_live_extraction_computes_each_sample_once_and_matches_a_full_pass`
  gets a scenario with no spacecraft record. The element series now ask
  the scenario for the spacecraft's element plane; with none, they stay
  EME2000, as before.

## The Budgets area folded in (workspaces review X-1, 2026-12-20)

The Budgets area, its own window and Results › Model Analyses are gone,
so the tests that checked them check where their pages are now.

- `test_budgets_area.py`: the area tests are replaced by
  `test_the_budgets_area_is_folded_into_the_workspaces`,
  `test_the_go_menu_palette_and_breadcrumbs_name_each_budget` and
  `test_the_budgets_commands_are_off_with_no_scenario_open`. The
  propellant test is replaced by
  `test_each_budget_page_follows_its_areas_spacecraft`. The power page
  tests use `power_workspace.budget_page`; the problem test waits for
  the page to fill; `Ctrl+5` goes to the model area; the window fit test
  is renamed `test_the_window_fits_1280_by_720_with_the_equipment_list`.
- `test_breakout.py`: the views are the 3D View and Thermal; the
  geometry and button tests use Thermal (a larger rectangle, over its
  least size). `test_budgets_in_its_own_window_counts_as_shown` and
  `test_the_budgets_area_shows_in_place_in_under_50_ms` are removed with
  the area; `test_showing_an_area_asks_no_hidden_area_its_height` keeps
  the K-40 check.
- `test_home_palette_run.py::test_the_power_items_fit_beside_the_inspector`
  runs with and without the Inspector; with it, the table of the items
  may scroll sideways (decision X1-6).
- `test_power_workspace.py`: the share test is replaced by
  `test_power_budget_is_the_areas_own_page_with_the_windows_copy`.
- `test_trace_affordance.py::test_the_budget_pages_send_their_explanations`
  and `test_analysis_traces.py` use the Power area and the subject
  areas' model analyses views.
- `test_workspace_kit.py`, `test_attitude_workspace.py`,
  `test_model_workspace.py`, `test_comms_workspace.py`,
  `test_orbit_workspace.py`, `test_model_workspace_overview.py`,
  `test_settings_page.py`, `test_keyboard_walk.py`, `test_start_up.py`,
  `test_primary_action.py`, `test_feature_access_gui.py`,
  `test_workspace.py::test_the_areas_and_what_they_hold`,
  `test_shell.py::test_the_rail_follows_the_area_shown_and_keys_switch_areas`: the rail
  without Budgets, `Ctrl+5` to the model area, `go.model` for
  `go.budgets`.

## Comms workspace, wave 3 (workspaces review C-2, C-3, 2026-12-20)

Edit radio and data stays in the area (decision CW-4) and the link
budget's hint names the new page. None checks less than before.

- `test_comms_workspace.py::test_the_comms_area_is_on_the_rail_with_its_four_pages`
  is now `test_the_comms_area_is_on_the_rail_with_its_pages` (six pages,
  from `PAGES`).
- `test_comms_workspace.py::test_edit_radio_and_data_opens_the_rf_link_of_the_spacecraft`
  is now `test_edit_radio_and_data_opens_the_radio_page_of_the_spacecraft`:
  the page and its borrowed Communications section, where it checked the
  Scenario form's frequency field.
- `test_comms_workspace.py::test_the_link_budget_is_a_page_of_comms_that_the_tools_command_opens`:
  the hint names Comms › Results › Link margins, where it named Results ›
  Plots.

## The dynamics model on the Environment page (DM-1 to DM-5, 2026-12-20)

New tests only; no existing test changed. `tests/gui/test_dynamics_model.py`
(tolerances shown and written, the force model and its Go to, Explain's
force table), two in `tests/test_scenario_explainer.py` (force terms,
the never-modelled list) and one in `tests/test_config.py` (every
default line reads back once uncommented; small floats written with
their point).

## Firmware in the loop: the wheel bench (FB15-1 to FB15-6, 2026-12-20)

No test checks less than before.

- New: `test_fil_bench.py`, with a C firmware built in the test. It
  checks a torque command against `u t / Js` from Basilisk's wheel, the
  encoder and the count, and a speed loop. It checks the bus, the
  frozen command count and the current sensor's seed. A crash and a
  hang are errors, and a good run follows them. It also checks a
  deadline and a program for another device.

## Firmware in the loop: cases, metrics and the standard wheel cases (FM-1 to FM-8, FL-1 to FL-6, 2026-12-20)

No test checks less than before.

- `tests/test_writing_style.py`: the new model page is in group 4.
- New: `test_fil_metrics.py` checks each metric on series with known
  answers, the catalogue entries, the profile and the verdicts.
- New: `test_fil_rw_cases.py`. The reference firmware passes RW-01 to
  RW-11, and the broken one fails RW-03, RW-08 and RW-10. It also
  checks a missing program and the same series bit for bit.

## Firmware in the loop: the command line (FC-1 to FC-8, 2026-12-20)

No test checks less than before.

- New: `test_cli_fil.py`. `fil build` prints the key, the program and
  its hash, and reuses the build. `fil test` writes the evidence, and a
  failed case gives status 5. `--expect-sources` refuses changed code
  before it compiles. `fil report` prints a report and writes its page.

- The refusals: an unknown project, device or case, a scenario without
  a project, and no compiler (status 2).

## The SIL pipe link (slice FIL-06, 2026-12-20)

- `tests/test_sil.py::test_the_exported_flight_software_in_the_loop_reproduces_the_simulation_exactly`
  gets one more case, template 06 over the pipe link. The three cases
  over sockets are unchanged. No test is weakened.

## Firmware in the loop: the report and the evidence (FR-1 to FR-7, 2026-12-20)

No test checks less than before.

- New: `test_fil_report.py`. The reference firmware's cases give one
  verdict row and one trace per criterion. A case whose program is
  missing is an error with no series. The evidence folder holds the
  files of design section 9.5, and each CSV file has a row per step.
  The HTML page fetches nothing and runs nothing. A file of another
  format or a newer version is refused, and the plots keep a one-step
  spike.

## Firmware in the loop: the scenario section `firmware`, schema 23 (FWS-1 to FWS-9, 2026-12-20)

No test checks less than before.

- `tests/data/scenario_hashes.json`: recorded again (100 values), as at
  every schema step: each template's `schema_version` line is 23.
- `tests/gui/test_field_editability.py`: the firmware section's fields
  are on `NOT_IN_A_FORM`, with the backlog item of the Firmware tab.
- `tests/test_feature_access.py`: the firmware fields that no GUI code
  names yet are on `_WITHOUT_FORM`; the page names them.
- New: `test_fil_schema.py` (the design example read, checked and
  saved; the compact saved form; each refused value with its place;
  the attitude flight-software project; a spacecraft rename; the
  source folder; the step from 22 to 23; the copied interface facts
  and the shared `DriveParameters` class, decision FWS-10).

## Device interfaces (slices FIL-12 to FIL-14, 2026-12-20)

- New golden text `tests/data/fil/reaction_wheel_v1/*.txt`: the
  generated files of the wheel interface, version 1. Regenerate them
  only on purpose, with `python tests/test_fil_interfaces.py`.

## Schema 21 Jacchia-Roberts atmosphere (JR-1, 2026-12-20)

- `tests/data/scenario_hashes.json`: recorded again, since every template
  changes on its `schema_version` line only (19 to 20). The golden files
  do not change.
- New `tests/test_jacchia_roberts.py` and its reference cases
  `tests/data/jacchia_roberts_gmat.json`. None checks less than before.
- `tests/test_scenario_schema.py::test_space_weather_rejects_unknown_atmosphere_model`:
  `jacchia_roberts` is a model now, so the refused name is `jacchia71`.
  The test checks the same refusal.
- `tests/test_legal.py::test_every_source_file_carries_the_eupl_notice`:
  a source file that a component of `packaging/legal/components.json`
  takes under its own licence (the Jacchia-Roberts port, Apache-2.0) must
  carry that licence's SPDX notice instead of the EUPL's. Every other file
  is checked as before.

## Libration-point orbits: L3 to L5, Lissajous orbits and the rotating-frame view (2026-12-20)

- New `tests/test_libration_points_and_lissajous.py` (LP-15 to LP-17) and `tests/gui/test_libration_view_widget.py` (LP-18).
- `tests/gui/test_orbit_ic_widget.py`: new `test_a_point_offers_only_its_families_and_a_lissajous_orbit_shows_its_own_fields`.
- `tests/test_libration_scenario.py`: `test_invalid_libration_fields_are_refused` uses "L6" and "vertical" as the unknown point and family (L3 and "lissajous" are valid now). New `test_a_lissajous_or_l4_run_starts_on_its_three_body_orbit` (Basilisk) and `test_the_step_from_16_to_17_only_sets_the_version`.
- `tests/test_prince_dormand.py`: `test_a_dp87_scenario_saves_and_opens_with_its_integrator` checks the saved version is the current one (at least 16), not 16 itself.
- `tests/data/scenario_hashes.json`: recorded again for schema version 24 (100 values, the `schema_version` line only).

## glTF for STK (GS-1 to GS-6, 2026-12-20)

- New `tests/test_gltf_stk.py` (node tree, articulation stages and initial angle, attach points, solar panel groups, command line) and a new test in `tests/gui/test_model_editor_joints.py` (the editor writes glTF for STK).

## Joints in the 3D model (ART-1 to ART-9, 2026-12-20)

- New `tests/test_model_joints.py` (placements, nesting, stowed, file format, refusals, renames) and `tests/gui/test_model_editor_joints.py` (Joints tab, solar array line, Deploy slider, undo).
- `tests/data/scenario_hashes.json`: every template's saved text and scenario hash recorded again; the only change in the templates is `schema_version` 16 to 17 (decision ART-9).
- `tests/gui/test_field_editability.py`: page `model_28` adds a joint (`_model_groups_and_joint`) and claims `SpacecraftModelConfig.joints` and `ModelJointConfig`; a joint's `groups` (Groups menu) and `solar_array` (Solar array menu) are listed in `NOT_IN_A_FORM` with the joint tests that drive them. New test `test_the_groups_menu_adds_and_takes_away_a_carried_group`.
- `tests/gui/test_field_paths.py`: `COUPLED` lets a part rename also rename `model.joints[i].parts[j]`, and a group rename `model.joints[i].groups[j]` (a joint names them, like a face or a pose).
- `tests/test_prince_dormand.py::test_a_dp87_scenario_saves_and_opens_with_its_integrator`: a saved dp87 scenario is checked against `CURRENT_SCHEMA_VERSION` (and at least 16, which dp87 needs) instead of the literal 16, as `tests/test_migrations.py` does; schema 17 is written now.

## Spacecraft model workspace, wave 3 (workspaces review M-3, M-4, 2026-12-20)

The list has two more pages. None checks less than before.

- `test_model_workspace.py::test_the_area_lists_parts_and_each_tab_of_the_editor`
  and `test_model_workspace_overview.py::test_equipment_list_mass_budget_and_design_checks_moved_in`:
  the list has Mass and drag before Equipment list and Results last.

## Pointing error budget scope D (2026-12-20)

- `tests/test_pointing_budget.py`: new `test_the_temporal_index_over_a_batch_is_the_worst_runs_own_value`, `test_the_ensemble_and_mixed_indices_over_a_batch`, `test_crashed_runs_count_as_not_meeting_and_a_run_without_the_series_is_not_judged`, `test_a_batch_index_without_its_inputs_says_why`, `test_the_batch_indices_of_a_spacecraft_round_trip_through_the_summary` and `test_a_run_keeps_its_errors_strided_to_the_summarys_samples` (PE-38 to PE-41).
- `tests/test_budgets_import_and_cli.py`: new `test_the_budgets_command_prints_the_pointing_errors_over_a_monte_carlo_batch` (PE-42).
- `tests/gui/test_budgets_pointing.py`: new `test_the_errors_over_the_monte_carlo_batch_shown_stand_beside_the_budget` (PE-43).
- `tests/test_monte_carlo.py`: new `test_a_batch_with_a_pointing_budget_keeps_each_runs_attitude_error_and_added_cases_join_it` (Basilisk; PE-38).

## Power workspace, wave 3 (workspaces review P-2 to P-4, 2026-12-20)

Edit power system stays in the area (decision PWR-10). None checks less
than before.

- `test_power_workspace.py::test_the_buttons_lead_to_the_power_fields_and_the_equipment_list`
  is now `test_the_buttons_lead_to_the_power_system_and_the_equipment_list`:
  Edit power system shows Power › Power system with the spacecraft's
  Power section, where it checked the Scenario area's breadcrumb.

## Schema 20 propellant slosh (SL-1, 2026-12-20)

- `tests/data/scenario_hashes.json`: recorded again, since every template
  changes on its `schema_version` line only (18 to 19). The golden files
  do not change.
- New `tests/test_slosh.py` and `tests/gui/test_slosh_editor.py`. None
  checks less than before.
- `tests/gui/test_field_editability.py`: the template 27 case adds a slosh
  mode and claims `SpacecraftConfig.slosh` and `SloshConfig`.

## Schema 18 sensors and blinding drift (SEN-1, 2026-12-20)

- `tests/gui/test_field_editability.py`: the spacecraft form's page lists
  the new field `NavigationErrorConfig.blinded_drift_deg_h` (its
  **Drift while blinded** box). It checks one field more.
- `tests/test_prince_dormand.py::test_a_dp87_scenario_saves_and_opens_with_its_integrator`
  compares the saved version with `CURRENT_SCHEMA_VERSION` instead of 16,
  as the other schema steps' tests do.
- `tests/test_device_catalog.py`: Switzerland is a European country of
  manufacture. None checks less than before.
- `tests/gui/test_labels.py` and `tests/test_json_assist.py` list the
  three new sensor kinds among the choices. They check three choices more.
- `tests/test_sensor_models.py`: each test has a docstring (rule C-9).

## Stale mark in OEM and CSV exports (DEC-11546, 2026-12-20)

- `tests/test_output_provenance.py`: new `test_an_oem_and_a_csv_of_a_run_older_than_the_editor_say_so`. A run marked older than the editor gets the STALE line first in its OEM COMMENT lines, its CSV comments and a written CSV file; with no mark or a True mark it gets none. It fails on the old code (no `STALE_LINE`, no line in the OEM).

## Task rates (TR-R4-04 to TR-R4-09)

- `tests/test_prince_dormand.py::test_a_dp87_scenario_saves_and_opens_with_its_integrator`:
  the saved file's version is compared with `CURRENT_SCHEMA_VERSION`
  (at least 16) instead of the literal 16, as the schema steps 13 to 15
  did for their tests: schema 27 saves every file as 27.
- New: `tests/test_task_rates.py` (the rules, the schema step, the tasks
  and their models, an equal-rate run bit for bit, a run with rates, the
  export, SIL rate, digest, margins and link margin),
  `tests/gui/test_dynamics_fields.py` (the two fields).
- `tests/data/scenario_hashes.json`: every template's saved text and
  scenario hash, for the version 27 they now carry.
- New: `tests/test_gravity_order.py` (rule, saving, coefficients, a
  run at the full order bit for bit, Explain's words) and a gravity order
  test in `tests/gui/test_dynamics_fields.py`.
- `tests/test_atmosphere_tables.py::test_the_scenario_names_its_table_only_when_it_uses_one`:
  `ATMOSPHERE_TABLES` is compared with the published tables plus `user`
  (decision AT-1), which has no published file. The published tables
  are checked as before.
- New: `tests/test_user_atmosphere.py` (the table reader and its
  refusals, the rules, saving only when used, a published table copied
  as your own run bit for bit, the warning above your table, the
  constant density at two altitudes, the lifetime, Explain's words) and
  an atmosphere test in `tests/gui/test_dynamics_fields.py`.
- `tests/gui/test_display_units.py`: the gravity field's **Order** joins
  the number fields that have no unit, beside **Degree/order**: it is a
  count (decision GO-1). Every other field still needs its unit.
- `tests/gui/test_field_editability.py`: a page `general_own_table`
  (template 23 on a table of your own) proves `atmosphere_table` and
  `atmosphere_table_file`; the `general` page claims the other space
  weather fields. Without a file, a scenario that picks the table
  `user` is not valid, so no widget could pick it from another table.
  Both fields are still proven through their widgets.

## Time-varying loads and heater control (TL-01, 2026-12-20)

- `tests/test_thermal_schema.py`: `test_each_rule_names_what_is_wrong` refuses section version 9 instead of 8, because version 8 is now read (decision TL-01). The rule and its message are unchanged.

## Thermal network exchange (NX-01, 2026-12-20)

- `tests/gui/test_thermal_page_audit.py`: `test_one_save_entry_point_writes_the_same_files` lists the new fourth item of the **Save...** menu, **Thermal network for other tools...** (decision NX-01). The three items it checked and the files they write are unchanged.

## Named parameters and goal seek (GS-01, 2026-12-20)

- `tests/test_thermal_schema.py`: `test_each_rule_names_what_is_wrong` refuses section version 10 instead of 9, because version 9 is now read (decision GS-01). The rule and its message are unchanged.

## Thermal tie-ins (TT-01, 2026-12-20)

- `tests/test_thermal_schema.py`: `test_each_rule_names_what_is_wrong` refuses section version 8 instead of 7, because version 7 is now read (decision TT-01). The rule and its message are unchanged.

## Solar arrays turning in the 3D view (2026-12-25)

- `tests/test_scene3d.py`: three new tests (the parts and angles of each driven array of template 51; the turned corners about the hinge with the bus left in place; the notes for an array with no joint and an angle not recorded) (SAD-11).
- `tests/gui/test_mission_view.py`: one new test (the page turns template 51's wings to the frame's recorded drive angle and tip, as `engine.scene3d.turned_vertices` does).
- `tests/data/scenario_hashes.json`: template 51 recorded again (its model's two joints, a description line, and the preset's Sun-safe `sHatBdyCmd` left out of its `fsw_params`: `hillPoint` does not use it, and `tests/gui/test_template_recreatability.py` found it left to the JSON box; the run and golden file do not change).

## Solar array drive follow-ups (2026-12-25)

- `tests/test_array_drive.py`: twelve new tests (end stops: the goal and the long way round, and a run that waits at the stop; the second axis's tip and a two-axis run that faces the Sun; the drive's power off the battery; the tip over long-run segments; the schema 26 fields, checks and compact saving; the build journal; the thermal faces with the tip) (SAD-8 to SAD-10).
- `tests/test_array_drive.py::test_the_drives_cover_the_schema_choices`: the drives are now three ("sun_tracking_two_axis" added). Nothing is loosened.
- `tests/gui/test_solar_array_drive_editor.py`: one new test (stops, two-axis drive and drive power round-trip in the table; bad stops named with the row).
- `tests/data/scenario_hashes.json`: recorded again for schema version 26 (each template's version line), and template 51 added.
- Template 51 (Sun-tracking solar arrays): `tests/test_template_claims.py::test_51_sun_tracking_arrays_do_what_the_description_says` and `tests/golden/51_sun_tracking_solar_arrays.json` are new. The template counts go from 50 to 51 in `tests/gui/test_home.py` and `tests/test_monte_carlo_statistics.py`, and the templates with a dry mass from 49 to 50 in `tests/test_schema_fields.py`.
- `tests/gui/test_field_editability.py`: template 27's page puts its arrays on drives (`_tracking_arrays`: end stops and drive power on the first, two axes on the second), so the new drive cells are values a cell can change. The page claims the same fields as before.
- `spacemissionstudio/engine/lineage.py` gains the rules of the drive series (`drive_angle`, `sun_angle`, `drive_elevation`), which `tests/test_lineage.py` asks of template 51, the first template with a drive.
- `tests/golden_capture.py`: template 51's `mtb_dipole_commanded` and `rw_speeds` join `AMPLIFIED_SERIES` (1e-5 of scale, as templates 23, 27 and 33's wheel speeds). Its torque rods solve the same ill-conditioned field-rod system as 23's and 33's: on one Linux CI run they moved by up to 3.58e-6 and 1.04e-6 of their scale, while the recording machine and an earlier CI run matched within 1e-6.
- `tests/gui/test_field_editability.py`: template 27's page puts its arrays on drives and adds develop's propellant slosh mode (`_tracking_arrays_and_slosh`), so both sets of cells are claimed.
- `tests/test_script_export.py`: one new test (template 51's drives made from their arrays and wired to their effectors; the check finds every module). `test_every_template_has_every_module_in_its_calls` failed on template 51 before.

## Two-body drift tolerance by integrator (DEC-11445, 2026-12-25)

- `tests/test_results.py`: new `test_an_adaptive_integrator_gets_the_fine_tolerance_and_a_fixed_step_one_the_blow_up_one` and `test_a_small_drift_and_its_tolerance_read_as_numbers_not_as_zero_percent`. Both fail on the old code.
- `tests/test_config.py`: `_DYNAMICS_CASES` has a case for `dynamics.conservation_tolerance_fixed_step` (an rk2 run at a 1 s step).

## Crosslink follow-ups (2026-12-25)

- `tests/test_links.py`: five new tests (a body-fixed antenna's pointing loss at 0, 15 and 90 deg; store-and-forward totals; the forwarding order and the store over a long run; the schema 25 checks and compact saving; link contacts as events with their trace) (XL-7 to XL-9).
- `tests/golden/49_relay_crosslinks_and_doppler.json`: nine link contact events (docs/changes.md, 2026-12-25).
- `tests/data/scenario_hashes.json`: recorded again for schema version 25 (each template's version line).
- `tests/test_trace.py::test_every_event_is_found_again_from_its_trace`: the made-up run also has a link contact, so it again has an event of every kind. Nothing is loosened.
- `tests/gui/test_link_editor.py::test_every_link_field_has_a_widget`: a boresight's components are edited by one widget each (`field[i]`), so the check compares field names without the index. Every field still needs a widget.

## Schema 22 facet shadowing (FS-2, 2026-12-25)

- `tests/data/scenario_hashes.json`: recorded again, since every template
  changes on its `schema_version` line only (20 to 21). The golden files
  do not change.
- New `tests/test_facet_shadowing.py` and
  `tests/gui/test_facet_shadowing_editor.py`. None checks less than
  before.

## The faceted radiation pressure's own solar flux (SIM-14, 2026-12-25)

- New `tests/test_srp_flux.py` (4 tests): a black 1 m² plate at 1 AU
  feels 1368 W/m² over c in the faceted SRP; a cannonball of 1 m² with
  a reflection coefficient of 1 feels 1361 W/m²; a 1 m² panel of
  efficiency 1 makes 1361 W; the run record names the flux of each
  model (templates 26 and 03). Two of them fail on the old code.
- `tests/test_build_journal.py`: template 26's flux must be 1368 W/m²,
  not only above 1300.

## Firmware 32-bit build (slice FIL-40)

- New `test_fil_word_size.py`: zig's 32-bit targets, the `-m32` flags,
  the build key that changes only for a 32-bit build, and MSVC's
  refusal. Also the lines that name a case and a criterion whose
  verdicts differ.
- New in it, with zig and Basilisk: the test firmware
  `tests/data/fil/rw_long_time` passes RW-02 in the 64-bit build. It
  fails it in the 32-bit one, and the reference firmware passes both.
- New `test_fil_fixed_point.py`: the names that do floating point and
  the undefined names of an object. With zig: float code on a Cortex-M0+
  calls helpers and has two conversions, and Q15 integer code passes.
  `fil size --fixed-point` fails the reference firmware with status 5.

## Firmware in the loop: phase 1 acceptance (slice FIL-25)

- New `tests/gui/test_firmware_end_to_end.py`: New Firmware Test...
  adds a wheel project for the reference firmware. Run Firmware Tests
  builds it and passes every standard bench case. Export Evidence...
  writes the folder, and its report reads back.
- New in `test_fil_report.py`: each line's name in a plot has its x in
  full, with no `dx`, and clears the time axis's first label.
- `test_firmware_end_to_end.py` and the reference-firmware tests of the
  magnetorquer, thruster, sensor and power interfaces leave out the
  dropped steps of RW-11 and of their own cases. These count the host's
  missed deadlines on a busy CI runner, not the firmware's, as RW-11 in
  `test_fil_rw_cases.py` already did. The step time is still checked. A
  failing verdict is now named in the message of the failed assertion.

## Firmware in the loop: the attitude flight software built in the app (FA8-1 to FA8-6, 2026-12-25)

No test checks less than before.

- New: `test_fil_attitude.py`. Template 06 with a folder that wraps the
  exported modules flies with zero residuals and every signal written.
  The build leaves the folder as it was and is reused. The adapter part
  equals the export's files.
- The export's adapter template builds with a project's default flags,
  and the app's files give no finding. `fil build` prints the `sil`
  command, and `fil test` and `--device` are refused.
- New in `gui/test_sil_widgets.py`: a program the app built runs
  without the tick. With another hash in its record, or outside the
  app's folder, it needs the tick again.

## Firmware in the loop: inputs as bus frames (slice FIL-43)

- New `test_fil_frames.py`: each bus's frames round trip and match the
  byte layouts of their standards. Broken frames are refused, one test
  per rule. The generated C decoder agrees with the Python one.
- With a compiler, the power reference firmware passes PWR-04 over each
  bus and with its own parser. A parser that refuses every frame makes
  it fail. `fil test` runs a project with a space packet bus.
- New in it: a project's bus is checked and saved without its defaults.
- `test_sil_contract.py`: version 2 round trips, a version 2 session,
  and a version 1 program refused where a variable port is needed. The
  refusal of an unknown version now uses version 3.
- `test_sil_transport.py`: a C program with variable ports speaks
  version 2 and moves their lengths. A simulation that expects fixed
  ports refuses it.

## Firmware in the loop: the closed loop (FCL-1 to FCL-9, 2026-12-25)

No test checks less than before.

- New: `test_fil_closed_loop.py`, first the parts without a run. The
  run copy and its refusal of a step that does not divide. The angle
  and estimate helpers. Setups that cannot fly.
- `test_fil_closed_loop.py`, the runs. The reference run equals a plain
  run bit for bit. The reference firmware on four wheels passes RW-12,
  with a new command every ten device steps. At a 1 s step its command
  timeout acts. A program built for another wheel ends the case with
  the reason.
- `test_fil_closed_loop.py`: the exported attitude program and the
  firmware on four wheels fly in one SIL run, each at its own period.
- `test_cli_fil.py`: `fil test` builds a second wheel and passes RW-12.
  `sil --wheel-firmware` builds the wheel and flies both.

## Firmware in the loop: the bundled compiler spike (FC3-1 to FC3-3, 2026-12-25)

No test changes: the slice is a measurement. The script
`scripts/fil_compiler_spike.py` repeats it on any computer.

## Firmware in the loop: data handling on Basilisk's store (slice FIL-35)

- New `test_fil_data_handling.py`: the interface's signals and sizes,
  the ledger's rule, and a bit flip in an integer input. Basilisk's
  store fills at the instruments' rates and the link empties it; the
  ledger follows it.
- With a compiler, the reference firmware passes DHS-01 to DHS-06, one
  test each, and deletes the least important partition to keep the
  camera's data. A firmware that keeps everything fails the cases that
  say so.
- New in it: a data handling project is checked against its
  spacecraft, and the wizard offers the data handling. `fil test` runs
  two cases and writes the report.
- `test_fil_interfaces.py`: the layout, ICD and stub tests also run for
  the data handling.

## Firmware fault injection (slice FIL-42)

- New `test_fil_faults.py`: bit flips of integers and floats, and
  encoder faults that hold or zero the readings. Also a current bias,
  friction that never reverses the wheel, and the schema's refusals.
- Changed in `test_fil_rw_cases.py`: the library has RW-13 to RW-16,
  and the reference firmware passes them. New: on the bench, a stuck
  encoder holds its readings and a seized wheel stands still. A bias
  moves the measured current, and a bit flip corrupts one command.

## Firmware in the loop: the Firmware page (FT-1 to FT-9, 2026-12-25)

No test checks less than before.

- New: `gui/test_firmware_page.py`. The empty state, the Source tab with
  each file's hash, and a relative folder before the save. Build then
  Run Tests with the report, its plot, Export Evidence... and Open
  Report.... The attitude project without bench cases, and a report that
  cannot be read.
- `gui/test_workspaces.py`: Software has three pages, and the palette's
  Firmware commands show the page. A scenario opened in the window shows
  its project on the page.
- New in `gui/test_scenario_editor.py`: the firmware section survives
  the editor. It failed before the fix.
- `test_feature_access.py`: seven firmware fields came off the list of
  fields without a form field, since the page names them. `fil build`,
  `fil test` and `fil report` are OK rows now.

## Firmware in the loop: the New Firmware Test wizard (FW-1 to FW-7, 2026-12-25)

No test checks less than before.

- New: `test_fil_starter.py`. The choices of template 07 and none for
  template 01. Starter files keep a file there, and a second write
  changes nothing. Ids of their own and a relative folder. The wheel
  starter builds without a warning, and the attitude starter builds.
- New: `gui/test_firmware_wizard.py`. The steps go in order and Create
  gives the project. A wrong entry name is refused, and the attitude
  entry fields are off. A scenario with nothing to test says so. The
  window adds the project and Undo takes it back.
- Changed: `gui/test_dialogs_fit_the_screen.py` checks the wizard on a
  small screen. `gui/test_feature_access_gui.py` reads the `software.`
  command ids, and the feature-access page names the firmware commands.
  The Tools menu holds them, as `gui/test_menu_bar.py` asks.

## Firmware in the loop: heater control on the thermal model (slice FIL-34)

- New `test_fil_heater.py`: the interface's signals and sizes. Stepped
  period by period, the plant gives the thermal solver's own answer,
  and the Sun loads a lit face's node with flux times absorptance times
  area.
- With a compiler, the reference firmware passes HTR-01 to HTR-08, one
  test each, and hands a broken heater's demand to its twin. A plain
  thermostat fails the cases that say so.
- New in it: a thermal model that cannot be built ends the case with
  its reason. A heater project is checked against its spacecraft, and
  the wizard offers the heater control. `fil test` runs two cases and
  writes the report.
- `test_fil_interfaces.py`: the layout, ICD and stub tests also run for
  the heater control.

## Firmware in the loop: the compiler in the installers (slice FIL-22)

- New `test_bundle_zig.py`: the Linux cut keeps musl and the kernel
  headers and drops glibc, and the Windows cut keeps MinGW-w64 alone.
  `NOTICES.txt` holds each licence text, a changed wheel is refused and
  the pins are zig 0.17.1's. The installers and workflows carry and
  check the compiler.
- New in it, with Basilisk and zig: the installed check builds the
  reference firmware and passes RW-01 and RW-02.
- New in `test_fil_compilers.py`: zig's probe with an empty cache says
  it is the first use.

## Firmware in the loop: the magnetorquer (slice FIL-30)

- New `test_fil_magnetorquer.py`: the interface's signals and sizes, the
  coil plant in PWM and current mode, the rods from the scenario, and the
  `dipole_max` scale. With a compiler, the reference firmware passes
  MTB-01 to MTB-09 and a naive driver fails MTB-06 to MTB-08. The torque
  is `MtbEffector`'s dipole cross field, and a wheel scale or a fault is
  an error.
- New in it: a rods project is checked against its spacecraft and its
  coil. Its saved form leaves out the coil's defaults, and the wizard
  offers the rods. `fil test` runs two cases on template 23's rods and
  writes the report with the rods and their plots.
- New in it: the rods' faults change what the firmware reads but not the
  truth. The reference firmware finds an open coil and the naive driver
  misses it. A dispersed rods' case runs its Monte Carlo, and the faults
  are checked against the device.
- `test_fil_schema.py`: a wheel case refuses the rods' faults.
- `test_fil_interfaces.py`: the layout, ICD and stub tests also run for
  the magnetorquer. The padding test checks both headers on 32-bit,
  64-bit and Cortex-M4 targets.
- `test_fil_schema.py`: the copied inputs list each array element.

## Firmware in the loop: Monte Carlo of bench cases (FMC-1 to FMC-6, 2026-12-25)

No test checks less than before.

- New: `test_fil_monte_carlo.py`. The draws follow the seed and stay in
  their bounds. The bit-for-bit check leaves out the host's timing. The
  reference firmware passes every run, with statistics and no finding. A
  firmware whose step counter survives a reset is found. The report
  carries the runs, draws and statistics.
- New data: `tests/data/fil/rw_static_state/rw_firmware.c`, the
  reference firmware with that one fault.

## Firmware in the loop: battery and solar charge control (slice FIL-33)

- New `test_fil_power.py`: the interface's signals and sizes, the
  cells' voltages and the bus's currents. The panel's power and the
  stored energy are Basilisk's.
- With a compiler, the reference firmware passes PWR-01 to PWR-08 and
  holds the highest cell at its limit while the current tapers. A
  firmware without control fails the cases that say so.
- New in it: a power project is checked against its spacecraft, and the
  wizard offers the power control. `fil test` runs two cases and writes
  the report.
- `test_fil_interfaces.py`: the layout, ICD and stub tests also run for
  the magnetometer, the IMU, the star tracker and the power control.

## Firmware in the loop: the sensor bench and the Sun sensors (slice FIL-32)

- New `test_fil_sun_sensor.py`: the truth turns exactly at the body
  rate, the sensors' faults act on the readings, and the cells come from
  the scenario. A sensor case refuses an actuator's scale. The
  interface has the design's signals and no padding.
- With a compiler, the reference firmware passes CSS-01 to CSS-07 and
  agrees with `cssWlsEst` on the tumble. A naive firmware fails the
  cases that say so, and a dispersed case runs its Monte Carlo.
- New in it: a Sun sensor project is checked against its spacecraft,
  and the wizard offers the cells. `fil test` runs two cases on
  template 23's cells and writes the report.
- `test_fil_interfaces.py`: the layout, ICD and stub tests also run for
  the Sun sensors, and the padding test checks their header.
- New `test_fil_magnetometer.py`: the interface's signals and sizes, a
  bit flip of a signed count and a fault on one axis. The counts follow
  Basilisk's magnetometer, and a sensor case refuses an actuator's
  scale.
- With a compiler, the reference firmware passes TAM-01 to TAM-07, and
  a firmware without calibration or checks fails the cases that say so.
  The mount and the offset reach the firmware.
- New in it: a magnetometer project is checked against its spacecraft,
  and the wizard offers the magnetometer by name. `fil test` runs two
  cases and writes the report.
- `test_fil_sun_sensor.py`: a sensor project "reads" its sensors.
- New `test_fil_imu.py`: the interface's signals and sizes, and the
  velocity change of a step. The counts follow Basilisk's IMU. With a
  compiler, the reference firmware passes IMU-01 to IMU-07, and a
  firmware without calibration or checks fails the cases that say so.
- New in it: the stale bit waits for the configured steps, and an IMU
  project is checked against its spacecraft. The wizard offers the IMU,
  `fil test` writes its report, and a dispersed bias is calibrated out.
- New `test_fil_star_tracker.py`: the interface's signals and sizes,
  the angle between attitudes and the frames from Basilisk's tracker.
  With a compiler, the reference firmware links with the maths library,
  as a project's build does, and passes ST-01 to ST-07. A firmware without the mount or checks
  fails the cases that say so.
- New in it: a tight jump limit flags each step, and a star tracker
  project is checked against its spacecraft. The wizard offers the
  tracker, and `fil test` writes its report.

## Firmware step-time budget (slice FIL-41)

- New `test_fil_budget.py`: the target step time is the host's times
  the scale, and overruns count the steps over the period. RW-11 has
  the budget criterion, and both metrics are in the catalogue. Section
  sizes are read from the host's ELF objects. Where zig is found,
  `fil size` measures the reference firmware on two microcontrollers
  and gates on `--max-flash`.

## Firmware in the loop: the thruster valves (slice FIL-31)

- New `test_fil_thrusters.py`: the interface's signals and sizes, the
  valve's delays, a short pulse, a low bus and a stuck valve. It also
  checks the drivers' rounding, the thrusters from the scenario and the
  scales.
  With a compiler, the reference firmware passes THR-01 to THR-11 and a
  naive driver fails the cases that say so. The impulse, force and
  torque come from Basilisk's thrust, and another device's scale or
  fault is an error.
- New in it: a stuck valve's switch tells the truth, and a dispersed
  case runs its Monte Carlo. A thruster project is checked against its
  spacecraft and its valve, its saved form leaves out the valve's
  defaults, and the wizard offers the thrusters. `fil test` runs two
  cases on template 11's thrusters and writes the report.
- `test_fil_interfaces.py`: the layout, ICD and stub tests also run for
  the thruster valves, and the padding test checks their header.
- `test_fil_magnetorquer.py` and `test_feature_access.py`: a bench
  fault's `rod` is now `unit`.

## Firmware in the loop: the transparency hooks (FT23-1 to FT23-5, 2026-12-25)

No test checks less than before.

- `test_fil_closed_loop.py`: the closed-loop run's record has the
  firmware block, and the firmware's series name the program by its
  SHA-256.
- `test_fil_monte_carlo.py`: a run record without firmware has no
  firmware block.
- `test_fil_closed_loop.py`: the closed-loop run's journal names the
  encoder's counts as the plant field and a drive default as the
  default. Its pipeline record marks the firmware as an external
  program, in JSON, text and DOT.

## Libration station keeping (2026-12-25)

- New `tests/test_libration_station_keeping.py` (LP-19 to LP-22).
- `tests/gui/test_field_editability.py`: the page `spacecraft_50` also claims `OrbitIC.libration_y_amplitude_km`, `OrbitIC.libration_z_phase_deg` (schema 24, decision LP-17), `SpacecraftConfig.libration_station_keeping` and `LibrationStationKeepingConfig`. Only claims are added; no check changes.
- `tests/test_config.py`: cases for the three `libration_station_keeping.*` parameters (the controller's burn interval, prediction horizon and step) and the area's models page. Only cases are added.

## Optical properties per face for meshes (OP-1 to OP-5, 2026-12-25)

- New `tests/test_mesh_face_optics.py` (direction groups, a face property and an excluded direction on a mesh part, thermal's face material, the mesh template's facets unchanged) and `tests/gui/test_model_face_optics.py` (the per-face table and tick boxes of a mesh part, the optics column).

## Freed objects that share an id (2026-12-25)

- New `tests/test_pipeline.py::test_the_snapshot_keeps_every_connection_when_freed_objects_share_an_id`
  gives every object the same id in Basilisk's message walk. Template 01
  must still have both connections and only the epoch input unresolved
  (decision PG-1). It failed before the fix with no connection at all.
  `tests/test_cli.py::test_pipeline_prints_the_modules_in_execution_order_as_text`
  failed this way in CI twice in one shard of PR #549.

## Project material library (ML-06, 2026-12-25)

- `tests/test_thermal_schema.py`: `test_each_rule_names_what_is_wrong` refuses section version 11 instead of 10, because version 10 is now read (decision ML-06). The rule and its message are unchanged.
- `tests/gui/test_dialogs_fit_the_screen.py`: `_FACTORIES` gets an entry for the new `MaterialLibraryDialog`, as `test_every_dialog_class_is_checked` asks for each new dialog. No check changes.

## Proximity operations follow-ups (2026-12-25)

- `tests/test_relative_motion.py`: three new tests (approach ellipsoid and corridor; the two-impulse plan against the Clohessy-Wiltshire solution and its refusals; a plan from a run flown on two-body orbits) (PX-9, PX-10).
- `tests/test_events.py`: a new test for close approaches, their trace and `missing_kinds` (PX-11, PX-12).
- `tests/gui/test_relative_motion_widget.py`: two new tests (the approach zones as view settings, the rendezvous plan from the cursor).
- `tests/test_trace.py::test_every_event_is_found_again_from_its_trace`: the made-up run also has two spacecraft passing 400 m apart, so it has an event of every kind again, and the closest range is recomputed from its trace. Nothing is loosened.
- `tests/golden/04_walker_constellation.json`, `21_disturbance_torques.json`, `40_continuous_low_thrust.json`, `47_sensor_faults.json`: one close approach event each (docs/changes.md, 2026-12-25).
- `tests/test_config.py`: a case for `results.proximity_event_range_m` (the close approaches of two spacecraft passing 300 m apart). Only a case is added.

## rkf45's own tolerance (RKT-1, 2026-12-25)

- `tests/test_prince_dormand.py`: `test_the_adaptive_integrators_stay_close_to_a_short_step` also runs rkf45 at 60 s, which must be within 1 m of the reference over two days (measured 0.05 m; 13.0 m at 1e-10, so it fails on the old code). New `test_an_rkf45_run_takes_its_own_tolerances`: the provenance and the build journal name the rkf45 parameters, and rkf78's parameter leaves an rkf45 run alone.
- `tests/test_config.py`: the cases for `dynamics.integrator_relative_tolerance` and `dynamics.integrator_absolute_tolerance` now run rkf78 at a 600 s step (they ran rkf45, which no longer reads them; at 60 s one rkf78 substep meets either tolerance). New cases for the two rkf45 parameters run rkf45 at 60 s.

## Shell chrome tests: each starts with no toast of an earlier one (2026-12-25)

`test_shell_chrome.py::test_the_new_scenario_toast_covers_no_guide_link`
timed out in its 2 s wait on loaded machines, and passed alone. It
failed on develop eae4f41 (test 4/4), in PR 545's CI and in a local full
suite. It was not the
load. The module's tests share one window, and a toast stays for 2.6 s
or more. In CI's order, the status bar test had reported an export: a
toast 166 px tall, with its long path. The fixture had also opened a
scenario twice.

With the new toast, the stack of four found no place free of the page's
controls. So it stayed at the bottom, as designed, until the older ones
went. In that run a column of the page's guide was 1 px wider, which moved
Go to Ground stations under the stack. The CI worker's last 40 tests and
the toast test, run in that order, failed every time. Narrowed to the
templates editor test, the status bar test and the toast test. A toast
shown alone moves off the button as the app intends.

- The `window` fixture hides the toasts still showing on the module's
  window before each test. The toast test itself is unchanged.
- New `test_a_test_starts_with_no_toast_of_an_earlier_one` leaves the
  export report showing and checks that the fixture gives a window with
  no toast. It fails without the change.
- No app code changes.

## SIL boundary faults (slice SW-14)

- New in `test_fil_schema.py`: a fault saves without its defaults and
  needs no criterion. Unknown kinds, bad signals and values a fault
  cannot use are refused.
- New in `test_sil.py`: on template 07, a bias acts from its start, and
  dropped steps are not sent. A stuck command changes the flight while
  the residuals stay 0, and noise repeats with its seed. Frozen, delayed
  and dropped inputs change the answers. A fault on a port the run lacks
  stops before the program starts.

## SIL debug telemetry (slice SW-12)

- New in `test_sil.py`: template 07's exported flight software sends two
  debug values each step. The run keeps both as series with the step
  times and a cleaned name. The answers stay exact, the Program output
  has no debug lines, and the values plot in the Flight software group.
  The report's JSON reads them back.
- New in `test_sil_contract.py`: the parser reads the debug lines,
  counts broken ones and keeps to its limits.

## SIL real-time pacing (idea I42-23)

- New in `test_sil_contract.py`: the pacer waits for each step's time on
  a fake clock and counts a late step.
- New in `test_sil.py`: `sil --pace 30` holds a 60 s run of template 07
  to about 2 s, with exact answers. The report and the summary give the
  pace, and a pace of 0 is refused.
- Changed in `gui/test_sil_widgets.py`: the form's Pace reaches the run
  options.

## SIL requirement criteria (slice SW-11)

- New in `test_fil_schema.py`: SIL criteria read, save in their compact
  form and follow a rename. Signals, metrics and scales of the bench are
  refused, as are an unknown spacecraft, an empty list and a second
  entry.
- New in `test_sil.py`: the criteria judge a run of template 07. The
  pointing error matches the guidance message, the report keeps the
  verdicts, and a failed criterion gives exit status 5.
- New in `gui/test_sil_widgets.py`: the verdict table shows the overall
  verdict and one row per criterion above the tabs, and hides without
  criteria.

## SIL test API and CI outputs (slice SW-13)

- New `test_junit.py`: the XML counts each outcome and keeps each
  message. Characters XML cannot hold are left out, and the summary has
  the verdict, the counts and one row per case.
- New in `test_sil.py`: `run_until` stops at its time, and the checks
  hold or name the sample that broke them. `sil --tests` writes JUnit
  and a summary with a passed, a failed and a broken test, and exits 5.
- Changed in `test_cli_fil.py`: the failing case is a JUnit failure and
  a summary row.
- New in `test_sil.py`: the app's run worker runs a test file on the
  finished run and keeps each verdict; a file that cannot load is one
  error, and the run stands.
- New in `gui/test_sil_widgets.py`: a test file on the SIL form needs
  its own tick, and the comparison lists the checks' verdicts.

## Template detail follow-ups (2026-12-25)

- New: `tests/test_template_claims.py::test_03_budgets_after_the_run`
  (template 03's power and propellant budgets).
- New: `tests/test_propellant_budget.py::test_a_run_without_drag_is_not_told_to_use_another_solar_activity_percentile`
  (failed before the fix).
- Template 03's golden file: the budget's disposal, residual and
  uncertainty rows, iterations and notes (docs/changes.md). Template
  46's golden file: its budget's percentile note (a run without drag).
- `tests/gui/test_design_checks_page.py::test_the_page_shows_each_check_and_its_findings`:
  template 28 now mounts its star tracker, whose rows come first in the
  field of view table, so the test finds the camera's deployed row by
  its name and configuration instead of taking row 0. The same value
  (100.0 % blocked) is checked.
- `tests/test_design_checks.py::test_a_panel_in_a_cameras_field_of_view_is_reported`:
  the camera's obstructions and row are picked by its name, as template
  28's star tracker is checked too. The same values are checked.
- `tests/test_budgets_schema.py`: template 03 joins the templates made to
  show the budgets section (TD-F-1).
- `tests/gui/test_field_editability.py`: the page `model_28` unmounts
  template 28's first sensor and first wheel (`_model_groups_and_joint`),
  so the Equipment tab's Mount button has a unit to mount, as before the
  template mounted them. The page claims the same fields.
- `tests/gui/test_model_editor.py`: `test_a_devices_mount_is_edited_and_applied_back`
  and `test_the_spacecraft_editor_keeps_the_antenna_mount_and_takes_the_devices_mounts`
  unmount template 32's `rw-x` and `imu-1` first, as the template now
  mounts them and the tests mount them. The same steps are checked.

## Element moves and Nastran meshes (EE-01, 2026-12-25)

- `tests/test_thermal_schema.py`: `test_each_rule_names_what_is_wrong` refuses section version 12 instead of 11, because version 11 is now read (decision EE-01). The rule and its message are unchanged.

## Trapped radiation belts (2026-12-25)

- New: `tests/test_magnetic_shell.py`, `tests/test_radiation_belts.py`,
  `tests/test_trapped_radiation.py` and
  `tests/gui/test_radiation_belts_page.py`.
- `tests/conftest.py` keeps the user's downloaded AE8 maps out of every
  test. The fixture `real_ae8` gives them to the tests that check the real
  maps. Those tests skip when the maps are not on the computer, as in CI:
  the files must not be in the repository (decision RAD-3).
- `tests/test_network.py` and `tests/test_writing_style.py` list the new
  download and the new model page.

## The error of a field shows when the user leaves it (2026-12-25)

- `tests/gui/test_typing_errors.py::test_leaving_the_field_shows_the_error_at_once`
  failed once in CI (PR #555): the banner was there before the test left
  the field. On the offscreen platform the window can lose its activation,
  and a slow computer can reach the end of the pause of one second first.
  Both show the banner, as they must. The test now keeps the user in the
  field until it moves the focus, as the two tests before it do. It still
  fails when leaving the field does not show the error.

## Views from the 42 review (VW-1, 2026-12-25)

- `tests/test_feature_access.py`: the page has two rows more, File ›
  Open ephemeris as run and the `snapshot` command. The counts are 227
  OK and 246 in all.
- New: `tests/test_external_run.py`, `tests/gui/test_open_ephemeris_gui.py`
  and six tests in `tests/gui/test_mission_view.py`.
- `tests/golden/` of templates 07, 23, 26, 35, 36 and 41: written again;
  each gains the two on-board estimate series and nothing else changes
  (docs/changes.md, 2026-12-25).

## Wheel jitter follow-ups (2026-12-25)

- `tests/test_wheel_jitter.py`: five new tests (the swing with flexible arrays against the rigid spacecraft, the resonance, the antiresonance and the hinged panels; without a speed the hub's swing with a note; a harmonic's swing over its ratio squared; harmonic contributors and report rows; bad harmonics refused and kept out of the wheel factory) (WJ-9, WJ-10).

## GUI size tests in the app's own look (STUDY-2, 2026-12-26)

- 58 GUI tests in 32 files take `app_look`: each one that compares a
  width, a height or a line count with a limit. Among them is
  `test_template_wizard.py::test_a_hint_goes_under_its_field_rather_than_wrap_to_many_lines`,
  which failed on develop's Windows 3/5 shard on fa7022d (4.5 lines
  against 2.6 at 1000 px).
- Before, these tests measured the font and style that earlier tests in
  the worker had left. With Qt's own Windows style and another font
  left in place, 5 of them failed locally; with `app_look` none does.
- Left out: three tests that only check a height above 0, and the Sky
  View test, which checks a pixel's colour.
- New: `tests/test_gui_size_tests_use_app_look.py` finds each GUI test
  that compares a size with a limit. It fails for one without
  `app_look`, so a new one cannot slip in.

## Thermal page sizes in the app's own look (STUDY-1, 2026-12-26)

- `tests/gui/test_breakout.py`: the Thermal page width test and the
  geometry test take `app_look`. The width limit stays 680 px, and on
  Windows it is 740 px, the width of the geometry test's window. The
  geometry test's rectangles are 560 px and 580 px high, over the page's
  least height (486 px on Linux).
- `tests/gui/test_thermal_views.py`: the screen plot test takes
  `app_look`. Its copy that only added `app_look`
  (`test_the_screen_plots_are_made_at_the_view_s_size_in_the_app_s_look`)
  is removed.
- Before, these tests measured the font and style that earlier tests in
  the worker had left. That gave 739 px on Linux and 914 px on Windows
  for a page of 641 px (develop run on f8bbff7, PR #565, PR #540).

## GUI fit tests in the app's own look (STUDY-2, 2026-12-26)

- The scan in `tests/test_gui_size_tests_use_app_look.py` finds more
  checks: a scroll bar with room to scroll and a text that is cut. It
  also finds them in a helper the test calls.
- 10 more GUI tests take `app_look`. Among them is
  `test_thermal_page_audit.py::test_the_sweep_table_fits_the_page_at_1280`,
  which failed on Windows 4/5 on PR #559's head 24a551c. The run page
  was 1091 px wide at its least there, so it scrolled sideways.
- `test_the_sweep_table_fits_beside_the_inspector_in_the_app_s_look` is
  removed. It only called the test above with `app_look`, which that
  test now takes itself.
- Left out: the two tests that check that a workspace list lines up
  with the Scenario tree. They compare the lists with each other, not
  with a limit.

## The style sheet test shows one main window at a time (2026-12-26)

- `tests/gui/test_theme.py::test_the_style_sheet_parses_without_qt_warnings`
  closes and deletes the light window before it builds the dark one. The
  checks stay the same.
- Before, the test dropped the light window with its Qt half alive. When
  the garbage collector freed that window, Qt still called its slots, and
  the test failed with "Slot 'MainWindow::' not found". This happened on
  PR #568 (Linux) and PR #569 (Windows).
- A forced collection after the second window is built gives the error
  every time with the old test (3 of 3 runs), and never with the new one
  (2 of 2 runs). The app has one main window and keeps it until it ends.

## Planetary ephemeris DE440 (TR-R4-14 to TR-R4-16)

- `tests/test_network.py::test_every_download_is_a_purpose_with_https_hosts`:
  the set of purposes has `planetary_ephemeris`, and DE440's URL is
  checked against its hosts. Every earlier purpose is checked as before.
- `tests/data/scenario_hashes.json`: every template's saved text and
  scenario hash, for the version 30 they now carry.
- New: `tests/test_ephemerides.py` (download, refusals, import, the
  recorded file, the field and its step, the span message, Explain,
  Reference data, a missing file, a run that reads the installed file in
  place of DE430 bit for bit with a stand-in, the command line) and an
  Ephemeris test in `tests/gui/test_dynamics_fields.py`.

## A selectable model in place (TR-R4-20)

- New: `tests/gui/test_model_choice.py` (a choice written and set back to
  the default, the field without a configuration file, the three pages
  reading and writing their choice).

## A Monte Carlo draw of any module attribute (transparency R6-19)

- `tests/test_overrides.py::test_a_scenario_without_overrides_writes_none_and_a_version_31_file_opens`
  checks that a version 31 file migrates to the current version, not to
  32, since schema 33 follows. Nothing is checked less.
- `tests/gui/test_field_editability.py`: the Monte Carlo page claims each
  dispersion field but `target`, and a new page `monte_carlo_attribute`
  shows an attribute dispersion first and claims `target`. The probe
  edits the first row's form only. Nothing is checked less.

## Overrides (transparency R6)

- `tests/test_build_journal.py::test_each_source_kind_is_known_and_another_is_refused`
  records the fifth source kind, `override` (decision OV-8), and still
  refuses an unknown one. Nothing is checked less.
- `tests/gui/test_field_editability.py`: the reason why the overrides
  have no Scenario form now names Run › Pipeline's module inspector and
  its tests (decisions OV-18, OV-22 and OV-23). Only the reason text
  changed.
- `tests/gui/test_dialogs_fit_the_screen.py`: `_FACTORIES` has the four
  override dialogs, so they are checked on a 1280 x 720 screen like every
  other dialog. Nothing is checked less.

## Parameter sweeps (PS-1 to PS-8, 2026-12-25)

- New `tests/test_sweep.py` (53 tests). The section: a grid and a
  paired sweep make their points; 14 malformed sweeps are refused with
  their reason; the point limit holds; the section saves only what is
  set and reads back the same; a version 28 file opens and saves as
  19; a rename takes a variable along. The values: every value has one
  writer and a row in the User Manual; each value is written into a
  copy and the scenario keeps its own; an invalid point keeps the
  reason; requirements are judged per point. The runs (Basilisk): three
  paired points on two processes, one invalid, then the kept point
  flown again; a cancelled sweep leaves no child process; the command's
  exit statuses. They fail on the old code (no `sweep` section).
- `tests/test_writing_style.py` checks the new
  `docs/user-manual/sweep.md`.
- `tests/data/scenario_hashes.json` recorded again: the templates move
  to `schema_version` 29, nothing else in them changes.
- `tests/gui/test_field_editability.py` and `tests/test_feature_access.py`:
  the `sweep` fields join the fields without a form, with their reason.
  The sweep editor comes with **Results › Sweep** in part 2.
  `docs/reference/feature-access.md` gives `sweep` a CLI row with the
  status Backlog until then.

## Solving for values (TG-1 to TG-8, 2026-12-25)

- New `tests/test_solve.py` (38 tests). The method on plain functions:
  two goals of two variables met with one measurement; a step cut to
  its max step; a variable held at its limit; a goal no variable moves;
  a start that does not fly; more goals than variables. The goal
  quantities of a state made from its elements, a circular equatorial
  orbit, and angles missed the short way round. The section: it saves
  only what is set and reads back the same; 15 malformed sections are
  refused with their reason; a rename takes the variables and goals
  along; a version 30 file opens as 31. Reading a value gives what
  writing it wrote, and applying solved values changes a copy only.
- With Basilisk: a labelled command keeps the exact state it left; one
  burn raises an apoapsis to its Hohmann value within 0.05 m/s; GMAT's
  Hohmann transfer sample solves to the two-body burns; a solved
  inertial burn to a place and time is the `lambert_transfer` burn. The
  command prints the runs, applies the values and writes the JSON. It
  exits 5 and writes nothing when a limit holds the goal out of reach.
- `tests/gui/test_field_editability.py` and `tests/test_feature_access.py`:
  the solve's fields are on the lists of fields without a form until the
  Solve page comes (part 2 of targeting). `tests/data/scenario_hashes.json`
  is recorded again for schema 31, as at every schema step.
- `tests/test_sweep.py`: the version 17 file's test checks that it saves
  at the current version, not at 18 (renamed to
  `test_a_version_17_file_opens_without_a_sweep_and_saves_as_the_current_version`).

## Solving for values in the app (TG-9 to TG-12, 2026-12-25)

- New `tests/gui/test_solve_gui.py` (4 tests): the Solve page edits its
  variables and goals, an optional limit only when ticked; the editor
  keeps a loaded solve and Results offers its page; Run in Solve mode
  lists the runs, and Apply writes the burn as one edit that Undo takes
  back (Basilisk); without a solve, Apply and Export are off and say
  why.
- `tests/gui/test_field_editability.py`: a new page probe "solve"
  (template 08 with a solve and a second spacecraft) changes every field
  of the section through its widget. The solve's fields come off the
  lists of fields without a form, here and in `tests/test_feature_access.py`.

## Parameter sweeps in the app (PS-9 to PS-12, 2026-12-25)

- New `tests/gui/test_sweep_gui.py` (4 tests). The page edits the
  section and counts the points, and a value that is not a number is
  not applied. The editor keeps a loaded sweep, and the **Results** area
  offers its page.
- Run in Sweep mode flies a 2 × 2 grid, and Results › Sweep shows,
  draws, exports and flies again a point. Open sweep... on a folder with
  no sweep says so. The tests fail on the old code (no Sweep page).
- `tests/gui/test_field_editability.py`: a new page `sweep` proves the
  `sweep` fields through the page's widgets, so they leave
  `NOT_IN_A_FORM`. `tests/test_feature_access.py` drops them from its
  list too. `docs/reference/feature-access.md` gives the run mode,
  **Results › Sweep** and the `sweep` command their rows, status OK.

## Copy as script on Compare and Monte Carlo (TR-135, 2026-12-26)

- New: `tests/gui/test_copy_as_script.py::test_the_copied_comparison_script_gives_the_compare_pages_figures`.
  Two runs of template 02 (0.05 day) are compared. The second run has a
  semi-major axis 50 km larger. The copied script runs in a new process.
  It must print each summary figure of both runs as the page has it
  (relative tolerance 1e-9). With one run ticked the button is off.
- New: `tests/gui/test_copy_as_script.py::test_the_copied_monte_carlo_script_gives_the_batchs_spreads`.
  The page shows a batch of template 25 (2 runs, 0.01 day). With another
  scenario open, the button is off. Then the batch's own scenario is
  given. The copied script must print the runs, the failed runs and the
  spreads at the end that the page shows (relative tolerance 1e-9).
- Changed: `test_the_button_makes_no_page_wider_and_goes_below_its_row_when_narrow`
  also checks the Compare and Monte Carlo pages.

## Start, open, undo and type without a pause (2026-12-26)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_results_widget.py::test_the_figure_warm_up_starts_after_the_start_up_read` | expected two warm-ups, the space weather's and the figures' | expects Basilisk's as the third | decision RESP-7 |
| `gui/test_background_threads.py::test_the_warm_ups_and_a_run_s_first_import_take_turns` | checked two warm-ups and a run | also checks Basilisk's warm-up | decision RESP-7 |

## Firmware section forms (FE-1 to FE-6, 2026-12-26)

- New: `tests/gui/test_firmware_editor.py` (7 tests). Setup edits the
  build settings, bus, plant and a case with each of its lists, and
  Apply hands on a section that validates. A refused value is shown
  with its place. Cases keep their lists, and a refresh keeps edits not
  applied.
- The same file checks that the copied standard cases equal the
  standard ones and that an unchanged form hands nothing on. The SIL
  criteria page edits criteria and faults. The window applies Setup,
  and Undo takes it back.
- Changed: `tests/test_feature_access.py` keeps only `last_build` of the
  firmware fields without a form.
- Changed: `tests/gui/test_field_editability.py` names, for each
  firmware field, the form that edits it and that form's test, instead
  of the backlog item FIL-09.

## The rail's width from the first frame (RAIL-1, 2026-12-26)

- New: `tests/gui/test_shell.py::test_the_rail_has_its_width_from_the_first_frame`.
  At 1440 x 900 the rail must have its final width right after the
  window shows. Before the fix it was 75 px there and 46 px a moment
  later.

## The window stays usable during a calculation (2026-12-26)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_home_palette_run.py::test_a_confirmation_shows_the_theme_caution_sign_not_a_question_mark` | read the message icon's size from a bare `AppStyle`, and checked a real question box only when an earlier test had left the app's style | takes `app_look`, reads the size from the question box's own style, and always checks the box's sign and its size in pixels | the size comes from the style sheet now (decision RESP-2); the check is stricter |

## A stored solve held for a moment (STORE-1, 2026-12-26)

- New: `tests/test_run_store_thermal.py::test_a_stored_solve_held_for_a_moment_by_another_process_still_reads`.
  The JSON file is refused twice, as on Windows while a virus scanner
  holds it, and the solve still reads. A file refused every time raises
  as before.

## The backlog has no transparency slice left to do (2026-12-26)

The slices of R6 are in "Done", so "Next release" holds no transparency
slice. Both tests are in `tests/test_transparency_records.py`.

- `test_every_release_is_in_the_backlog_as_slices_of_at_most_8_hours`
  took the first release still to do, and failed when there was none. It
  now accepts an empty list. It is also stricter: each of the 152 slices
  must be under "Next release" or in "Done".
- `test_the_transparency_slices_come_after_every_other_item` searched for
  the first slice still to do. With no slice left, it now checks that
  the sentence about the slices below is gone.

## Workspace lists are measured from the area's edge (STUDY-2, 2026-12-26)

- `test_orbit_workspace.py::test_the_orbit_list_has_the_scenario_trees_rows_and_edge`
  and `test_workspace_kit.py::test_every_workspace_list_has_the_scenario_trees_rows_and_edge`
  measure each list's left edge from the area's edge, not the window's.
  Both take `app_look` again, and the scan lists them no more.
- For about 100 ms after a scenario opens, the rail shows a scroll bar
  and is 39 px wider. The Scenario tree was measured in that moment:
  85 px from the window's edge against 46 px for the other lists. Once
  the rail settles, every list is flush with the area's edge.

## Commands and events between simulation and flight software (SW-19)

- `tests/test_sil_contract.py`: contract version 3 now exists, so the two
  checks of an unknown version use version 4.
- `tests/test_fil_schema.py`: an empty `firmware.sil` entry is refused
  with "give at least one criterion, fault or command".

## Earth albedo and infrared pressure (ERP-1 to ERP-9, 2026-12-26)

- New `tests/test_earth_radiation_pressure.py` (19 tests). A patch sum
  of the Knocke model checks the net flux factor at four altitudes for
  the infrared. It checks it at three Sun angles for the albedo. The infrared is
  also checked against the analytic `F (R / r)^2`.
- With Basilisk: the module's fluxes are the plain patch sums and point
  away from the Earth. Template 22: the push is 28 % to 48 % of the mean
  solar pressure (published: 38 %), points away from the Earth, and
  moves the orbit; with it off nothing of it is built.
- The force laws of the area and of a plate, and the area and
  coefficient read at Reset. The schema's refusals, round trip and step
  to 34, the lineage and the plot titles.
- New `tests/gui/test_earth_radiation_editor.py`: the editor's switch
  shows and gives back the value.
- `tests/gui/test_field_editability.py`: the field is claimed on template
  26's spacecraft page.
- `tests/test_scenario_explainer.py` (decision ERP-9): a new test checks
  that the force is **Off** and under **Not modelled** until it is on. It
  failed before the fix. The list of what no run models no longer has to
  name the albedo pressure, as a spacecraft can now turn it on.

## Gravity and magnetic fields beyond the Earth (GF-1 to GF-7)

- `tests/test_scenario_schema.py`: the refusal of harmonics on a body
  without a field now uses the Sun, because the Moon has a field.
  The two refusals of magnetic devices around Mars are the same, with new
  names (`..._around_a_body_without_a_magnetic_field_is_rejected`).
- `tests/gui/test_propagation_setup_dialog.py`:
  `test_a_central_body_without_a_field_disables_and_clears_harmonics` uses
  the Sun instead of the Moon, for the same reason.
- `tests/test_constellation.py`: the generators use the Moon's J2 with a
  field of degree 2 or more; the case of a body without a field is the Sun.
- `tests/test_constants.py`: the J2 of the Earth and Mars is compared with
  Basilisk's constant as before. A new test compares each body's with the
  field that the run loads.
- `tests/test_gravity_field.py`: the comparison with the independent
  evaluation covers all six fields, and the node-rate run also flies
  around Jupiter. New tests: the axes of the Moon's and Mercury's fields, the
  files' hashes and the build script. One more (GF-7): an orbit 50 km
  above the Moon or Mercury has no finding, and one that goes under the
  surface has hit it. It failed before the correction.
- New: `tests/test_magnetic_dipole.py`, a test of the script of a run
  around the Moon and Mercury in `tests/test_script_export.py`, and one of
  Explain's words in `tests/test_gravity_order.py`.

## Radiation dose behind a shield (2026-12-26)

- New: `tests/test_shielding_dose.py`, `tests/test_radiation_dose.py` and
  `tests/gui/test_radiation_dose_view.py`. The first one holds the output
  of NIST's own program for two spectra. No test has data of the electron
  maps (AE8): the spectra are made up, or AP8 is in their place.

## System Budget Studio merge, phases 2 to 7 (B-27 to B-40, 2026-12-26)

- New `tests/test_power_modes.py`: the load of each system mode with and
  without margins, the hold power, a mode change in the Mission Sequence,
  the battery of such a run, unknown loads, loads counted twice, renamed
  modes. New `tests/test_link_tables.py`: the published Eb/N0 values
  against calculations of their own, the loss between and below the rows,
  the margin of a run, the gate of the data downlink, refusals and
  findings. New `tests/test_budget_report.py`: the figures against the
  budgets' modules, unknown numbers, the three formats and the command.
- `tests/test_operations_flight.py`: the planner's load with hold powers
  equals the resource model's load of the finished plan.
- `tests/gui/test_power_workspace.py`, `test_mission_sequence_editor.py`,
  `test_comms_workspace.py`, `test_ccsds_gui.py`: new tests for the bus
  load panel, the mode step, the Eb/N0 and attenuation page, and the
  report's menu command.
- `tests/budgets_fixtures.py`, `tests/test_budgets_schema.py` and
  `tests/test_pointing_budget_schema.py` name version 4 of the `budgets`
  section where they named version 3. The refused newer version is now 5.
- `tests/data/scenario_hashes.json`: the hashes of templates 03, 23, 26
  and 38, whose `budgets` section saves as version 4. The golden files
  are unchanged.
- `tests/gui/test_reports_and_settings.py`: the page of the exports has
  one more row, "Budget report", so the test expects 27 rows, not 26.
- `tests/gui/test_field_editability.py`: two pages more, Power › Power
  modes and Comms › Eb/N0 and attenuation, change each new field through
  its widget. The list of the fields without a form has three new fields,
  each with the test that proves it.

## Telemetry packets from a SIL run (SW-21, 2026-12-26)

- `tests/test_network.py`: the list of reviewed modules has
  `sil/telemetry_link.py`, which sends to 127.0.0.1 only.

## Driven arrays in the traced scene (2026-12-26)

- New `tests/test_thermal_moving_arrays.py` (8 tests, decisions MA-01 to
  MA-04). It covers shading, planet shading and the averaged exchange
  at recorded poses, and pose grouping. It also covers the solve's poses
  from the run or the initial angles, the drawn parts giving way, and the
  section version. All failed before the change.
- `tests/test_thermal_schema.py`: the refusal of a newer section now
  uses version 13, as 12 is read.
- `tests/gui/test_field_editability.py`: the ray-traced radiation of
  `_thermal_wave2` turns **Arrays** on, so that the editor can turn
  **Driven arrays** on through its widget (it needs **Arrays**).
- `tests/test_thermal_moving_arrays.py::test_a_wing_drawn_without_a_joint_gives_way_to_a_fixed_arrays_panel`
  (decision MA-05) failed before the fix: the drawn wing stayed in the
  scene and hid the fixed array's cells.

## A release without the Windows setup program (WIN-1 and WIN-2, 2026-12-27)

- `tests/test_release_platforms.py` is new: the list, its errors, the
  output for the workflow, and the condition of the attach job.
- `tests/test_release_workflow.py`: the check of the attached files also
  runs without the setup program, and refuses one that is there.
- `tests/test_release_notes.py`: the notes of a listed version name no
  setup program and give the reason.
- `tests/test_bundle_build.py`: pip's Windows launchers leave the Linux
  bundle and stay in the Windows one.

## B-dot detumble (2026-12-27)

`tests/test_detumble.py` is new (BD-1 to BD-8). It checks these:

- the law and the published gain against hand values;
- the split over the rods and its common scale;
- the state machine and its hold time, and the step notes;
- the scenario checks, the migration and the series names;
- a run from template 13 at 7.1 deg/s that hands over to the wheels;
- a run that warns `detumble.not_ended`;
- the flight software export, which refuses a detumble.

`tests/test_template_claims.py` gains two tests for template 52, which has
a new golden file. `tests/data/scenario_hashes.json` is recorded again for
schema 37.

Some existing tests count the templates or list them, and they now count
52: `tests/gui/test_home.py`, `tests/test_monte_carlo_statistics.py` and
`tests/test_schema_fields.py`. `tests/test_fsw_export.py` leaves template
52 out of its attitude templates, as the export refuses its detumble, and
checks that refusal. `tests/gui/test_field_editability.py` claims the
detumble's fields on template 52's spacecraft page. No test is weakened.

## The style sheet in use (CPP-11, 2026-12-27)

Four tests of the theme read the application's style sheet from Qt. With the
C++ style, Qt has none. They now ask `theme.apply.style_sheet_in_use`, which
gives the sheet that draws the app in both cases:

- `test_apply_theme_sets_the_palette_and_one_sheet`
- `test_a_live_switch_restyles_once`
- `test_every_file_the_style_sheet_references_exists`
- in `test_dark_theme.py`, the test of a live switch to the dark theme

`test_design_rules.py` allows `rgb(` in `native_model_view.py`, as it does in
`model_view_widget.py`: a 3D part's own colour. What they check stays the same.

## The model editor's 3D view tested on both views (CPP-10, 2026-12-27)

The tests of the model editor's 3D view click and turn through
`tests/gui/model_view.py`. On the web page they send Plotly's own events, as
before. On the C++ widget they use the mouse:

- `test_the_view_bar_sets_the_camera_and_fit_keeps_the_turned_direction`
  compares the direction after **Fit** with the one the user turned to. It no
  longer has one fixed camera.
- `test_a_click_on_a_part_names_the_part` clicks beside the model on the C++
  widget, where the page's test clicks an axis.
- `test_the_3d_view_draws_the_elements_follows_the_spacecraft_and_reads_out`
  in `test_thermal_viewer.py` reads the state through `run_view.py`.

Nothing that was checked before is left out.

## The C++ parts on Windows (WIN-9, 2026-12-27)

- The Windows job of the workflow "SpaceMissionStudio C++" now uses the
  Python, Qt and Basilisk that the setup program ships. Before, it took the
  usual Windows packages for the engine process and could not load a C++
  widget into the app. It now runs the tests of the plots, look, forms and
  3D views in today's window too.
- `tests/test_windows_stack.py`: the bundle takes the five libraries that
  `build_core.sh` builds, stops when one is missing or cannot be used, and
  both workflows that build a setup program give them to it.
- `packaging/gui_smoke.py` runs a second time in the Windows workflows, with
  Windows' own window system. Until now every Windows check of the window
  ran without a screen, which is not what a user gets.
- `cpp/tests/test_native_style.py` compares a second group box, with a longer
  title. A title is now drawn in the middle of its room as Qt does, not
  2 px from the left: on Windows it was 1 px off. A failure also says where
  each of the two pictures is drawn.
- `cpp/tests/test_native_scenes.py` looks for the first row of the legend.
  The place it clicked before was right for the font of the Linux runner only.

## Results › 3D View tested on both views (CPP-9, 2026-12-27)

The tests of **Results › 3D View** read what the view shows through
`tests/gui/run_view.py`. The answer comes from the web page or from the C++
widget. Tests that looked into the page's own JavaScript keep that part for
the page:

- `test_the_run_is_drawn_in_the_app_s_own_page` is now two tests:
  `test_the_run_is_drawn_with_all_that_it_shows` and
  `test_the_page_is_the_app_s_own_file`.
- `test_reduced_quality_by_choice_and_by_itself` is now two tests: the
  user's choice, and the page's own choice.
- `test_a_software_renderer_starts_in_reduced_quality` gave its list of
  renderer names to `test_the_page_knows_software_renderers_by_their_names`.
- `test_a_theme_change_restyles_the_page_without_reloading` ends in
  `_restyles_the_view_without_reloading`.

Page-only tests have the marker `web_3d`. Nothing that was checked before is
left out.

## More checks of the Windows setup program (WIN-8, 2026-12-27)

- `tests/test_release_notes.py`:
  `test_the_notes_name_the_bundled_versions_and_space_weather_of_this_checkout`
  is now `test_the_notes_name_the_bundled_versions_and_the_data_left_out`.
  The notes listed data as part of the installers that the installers leave
  out (Q-02).
- The workflow "SpaceMissionStudio Windows installer" now also opens the
  main window of the installed app, as the release workflow does.
- The repeated full-suite runs of "SIL stress (Windows)" may take 180
  minutes, not 120. On 2026-12-27 three of six were stopped at 120 with no
  failed test. The suite has 11,552 tests there, and the longest run last.

## Popups left over at the end of the window tests (2026-12-27)

`pytest_sessionfinish` in `tests/gui/conftest.py` deletes the widgets that
the tests left over. It no longer deletes popups. The list of a `QCompleter`
is one, and the completer deletes it itself. When the list went first, the
completer deleted it a second time, and the test process crashed after its
last test. No test is changed.

## The logarithmic chart over time (2026-12-27)

- `tests/gui/test_radiation_belts_page.py`: `ticks` and `time_unit` come from
  `gui/log_time_chart.py`, where the chart moved. The values stay the same.

## The palette test puts the light theme back (2026-12-27)

`tests/gui/test_feature_access_gui.py::test_every_command_is_in_the_palette_and_runs_from_it`
runs each command, also View > Theme, and the last theme command is Dim.
It left the Dim theme for the next tests in the same worker process.
`tests/gui/test_thermal_views.py::test_a_theme_switch_redraws_the_plot_in_the_new_theme`
starts from the light theme, so it failed when it came later in that
process (Windows shard 5/5, 2026-12-27). The test now takes the fixture
`restored_theme`. No check changed.

## Central bodies and eclipse light in the 3D view (VW-13 to VW-17, 2026-12-27)

- New: `tests/test_body_rotation.py` compares the turn of each body and the
  direction to the Sun with SPICE.
- New in `tests/test_scene3d.py` and `tests/test_live_view.py`: the scene
  around Mars, and the light from the eclipse model, recorded and live.
- New in `cpp/tests/test_native_view3d.py`: each body has its own picture and
  turns, and a spacecraft gets darker in the penumbra and the umbra.

No test was removed or weakened.

## The children that build the Results page are stopped by the test (2026-12-27)

- `tests/gui/test_run_worker.py::test_a_plot_built_while_a_worker_imports_pandas_waits_for_the_import`
  and `tests/gui/test_results_widget.py::test_the_figure_warm_up_loads_what_the_first_plot_needs`
  now use the marker pattern of decision F12-21. Their children build a
  `ResultsWidget`, which holds Qt WebEngine. On Windows, on 2026-12-27,
  the first child printed the right result and then ended with
  0xC0000005 at interpreter exit. What the two tests check is the same.

## Schema 38: stop events and finite burns (2026-12-27)

- `tests/data/scenario_hashes.json` is recorded again: the templates have
  `schema_version` 38, and no other line of them changed.
- `tests/test_schema_fields.py` reads the parameters of a `maneuver` step
  also from `_validate_finite_burn`, and those of a `propagate` step also
  from `EVENT_VALUES`. The check is the same.
- `tests/test_sweep.py` has the new value `maneuver.burn_time_s` in its
  table.
- `tests/gui/test_mission_sequence_list.py`: a `maneuver` step with wrong
  parameters reads "Maneuver (burn)". A burn can now be finite.
- `tests/test_json_assist.py`: a `maneuver` step offers the six new
  parameters of a finite burn too.
- `tests/golden_capture.py` writes the finite burns of a Mission Sequence
  only when there are any. The golden files stay byte for byte the same.
- `cpp/tests/test_native_pages.py`: the random edits skip a list that is
  empty, as they already did for a list with ticks. The new value
  `maneuver.burn_time_s` changed their order, so that they now meet a study
  value without a target (a Lambert step, which the test's mission does not
  have). The comparison of the two forms is the same.

## The start-up tests leave WebGL to the tests after them (2026-12-27)

`tests/gui/test_start_up.py` starts Qt WebEngine before it makes a window that
builds its areas later. Without a screen, that window's hidden stand-in
(START-7) switched Qt Quick to software. Then no web page of the process got
WebGL, and `test_the_3d_view_fills_its_width_and_its_note_is_one_line_where_it_helps`
failed when it ran later in the same process.

The app was not affected. With a screen (checked with X11), the same order
gives WebGL. No test was weakened.

## Wheel rotor modes (2026-12-27)

`tests/test_wheel_jitter.py` gains nine tests for the rotor modes of a
reaction wheel (WJ-11 to WJ-14): the radial and rocking gains against hand
values, including the gyroscopic term and a flat rotor that never
resonates; the rigid swing and the torque scaled by the gain; a harmonic
that takes the larger whirl; the modes left out without a speed; the
contributor's source and the report; refused params and the wheel factory
that never sees them; and a Basilisk run that leaves the modes out and
says so. The existing tests are unchanged.

## The Windows version without Microsoft's runtime files (WIN-3 to WIN-8, 2026-12-27)

- New: `tests/test_windows_stack.py`. It checks the reader of a program's
  imports, the search for Microsoft files, the choice of libraries and the
  pins of the Windows build, and that `install.ps1` installs the same
  Basilisk requirement as the setup program.
- New in `tests/test_licences_tool.py`: each Windows library has an allowed
  licence; GCC's exception does not allow the GPL alone; a library without
  an entry fails the gate; the sources to offer are those of the LGPL
  libraries.
- `tests/test_hashed_installs.py` and `tests/test_bundle_build.py` expect
  the new Windows folders (`bin/python.exe`,
  `lib/python3.14/site-packages`).
- Removed from `tests/test_hashed_installs.py`:
  `test_the_licence_gate_knows_every_file_of_the_windows_python`. It
  listed the files of the earlier Windows Python.
- `test_the_release_constraints_pin_every_dependency_the_installers_use` no
  longer looks for `constraints.txt` in `install.ps1`, which reads
  `constraints-hashes.txt` only.
- `tests/test_fil_compilers.py`: the tests of the search for Visual Studio
  are removed with it (decision WIN-6). New: the Windows order without it,
  and the finding when `cl.exe` was the choice. The tests of the `/` flags
  now use `clang-cl`.
- `tests/golden_capture.py` gives a GCC build for Windows its own name
  (`mingw`). Its sensor noise is not compared with the records of Linux,
  as before with Visual C++.
- `tests/golden_capture.py` holds template 51 to 5e-4 of scale, not 1e-5,
  on another platform than the one of the records. Its torque rods solve an
  ill-conditioned system, as those of templates 23 and 34 do. On one Windows
  machine it moved by 4.57e-5 with OpenBLAS's kernels for AVX-512
  processors. It moved by 0 with those for Haswell, Sandy Bridge and Zen. On
  Linux its tolerance is unchanged.
- `tests/test_licences_tool.py`: Eigen's notice depends on the module
  `_spacecraft`, not on the name of a library.
- `tests/test_release_notes.py` expects the versions of the Windows
  Python and Qt.
- New in `tests/test_bundle_build.py`: the check of an installed app's
  results pairs each template with its record and names what has none.

## Pipe handles that no process has (2026-12-27)

`test_a_wrong_pipe_address_is_refused_with_the_reason` gave the program the
pipe handles 900 and 901 as ones that were never inherited. On Windows a
program can have a handle 900 of its own. The program then failed later, with
another reason, and so did the test in one CI run. The test now uses 900000 and 900001.
The program is unchanged.

## The evidence report of a run with dropped steps (2026-12-28)

- `tests/test_fil_report.py`: a long plot with a stretch without numbers,
  and a line without any, are drawn. Before the fix the first one raised
  the error that failed the Windows job of `develop` at `b4cfbb6a`.

## A failed read of the Earth picture (2026-12-28)

New in `tests/gui/test_icons.py`:
`test_a_failed_texture_read_is_logged_and_not_kept`. The Earth picture is
missing for one icon: the icon has no Earth layer, and the log names the
file. With the picture back, the next icon has its Earth layer. Before the
fix the log said nothing and the failure was kept.

`test_the_earth_shows_land_not_only_ocean` now also fails when an earlier
read of the Earth picture failed in the same process, and names the
reader's reason. A retry that hides the first failure would otherwise pass.

## 3D view at the picked time (2026-12-28)

New test, no old test changed:
`tests/gui/test_mission_view.py::test_a_time_picked_before_the_view_is_built_is_shown_first`.
It fails without the fix: the view stands at the start of the run.

## Orbit and attitude values in the 3D view (2026-12-28)

New (VAL-1 to VAL-5):

- `cpp/tests/test_view3d.cpp`: the elements against orbits made from known
  elements, the quaternion, the Euler angles, the orbit frames, the text of
  the sheets and their place in small views.
- `cpp/tests/test_view3d.cpp` also: a live run says when its body rate comes.
- `cpp/tests/test_native_view3d.py`: the sheets of a real run (template 07)
  against its recorded elements and MRPs, a live run, the drawing and the
  copy.
- `tests/test_scene3d.py`: frames at recorded times, the GM, the axes of
  body-equator elements against SPICE. `tests/test_live_view.py`: the GM of
  a live run.
- `tests/gui/test_mission_view.py`: the entries of **Show**, the choice of
  the spacecraft and the copied text.

Changed: `test_following_a_spacecraft_shows_it_at_true_size_with_its_axes`
switches the orbit values off first. The panel's line with the altitude and
the speed now shows only without them. No check is weakened.

## Arms and booms (2026-12-28)

- New: `tests/test_arms.py` (the checks of the settings, the motor and
  the plan by hand, the reaction on the body, the momentum, a run and its
  script) and `tests/gui/test_arms_editor.py` (the two tables).
- `tests/gui/test_field_editability.py`: the page `spacecraft_27` also
  gets an arm and a boom, and claims their fields. The cells with a
  format of their own (attached to, inertia, moves) are typed in
  `tests/gui/test_arms_editor.py` instead.
- `cpp/tests/test_native_pages.py`: the two new tables are compared with
  the Python ones, with texts for moves and an inertia.
- `tests/data/scenario_hashes.json` and the scenarios in
  `tests/data/simple_satellites/`: `schema_version` 39, and no other line
  of them changed.

## Solar array drives on eight more templates (2026-12-28)

New tests in `tests/test_scene3d.py` (decision SAD-13):

- The wings face the Sun in a run without attitude.
- A live view shows the same as the finished run.
- Only a satellite with wings on drives is drawn like this.

New tests of the fix for joints that name a solar array. One is in
`tests/test_operations_geometry.py`, one in
`tests/gui/test_spacecraft_editor.py`. Both fail without the fix.

Changed on purpose (decision SM-12), with the new results of the owner's
decision "All of them":

- `tests/test_satellite_models.py`: the equipment lists of 03 and 26 have
  the drives, and the mass of the wings counts as part of the dry mass.
- `tests/test_control_margins.py`, `tests/test_cli_control_margins.py` and
  `tests/test_control_gains_response.py` take template 06 as a rigid body
  of 1 kg·m². Its wings turn and flex now, so the tests take them off
  first. What they check is unchanged.
- `tests/test_operations_attitude_resources.py` has new tests of the power
  of solar arrays in a plan (decision SAD-14). One compares it with a run.
  `test_energy_follows_the_power_budget_s_equation` counts the wings and
  the drives of template 26.
- `tests/test_template_claims.py` has the new numbers of the descriptions
  of 03, 26, 35, 36, 48 and 52.
- `tests/test_energy_balance.py` and `tests/gui/test_power_workspace.py`:
  the drives need 4 W, so template 26's power budget and the loads that
  the tests set against it are higher. The panel on its bus is 0.09 m².
  What they check is unchanged.
- `tests/test_link_tables.py`: one test takes template 26 with its own
  integrator, because rk2 is refused for wings that flex. That test does
  not run the template, only a scenario of its own.
- `tests/golden_capture.py`: the wheel speeds of template 26 may differ
  by 1e-5 of their scale, not 1e-6, as those of 23, 27, 33 and 51. Its
  wings flex now, which makes last-digit differences larger. One wheel
  speed moved by 2.39e-6 with OpenBLAS's kernels for a processor without
  AVX-512.
- `tests/golden_capture.py` also has two floors for numbers that are close
  to zero. The hinge rate of template 48's wing may move by 5e-8 rad/s.
  At rest it moved by 5.6e-9 rad/s between the two kernels. A number of a
  thermal analysis may move by 2e-9. One heat flow moved by 1.6e-10 W.
  A new test in `tests/test_golden_outputs.py` checks both floors. The
  other templates of this change pass with both kernels.
- `tests/golden_capture.py`: template 48 has the limit of template 51 on
  another C++ library, 5e-4 of the scale. One commanded dipole moved by
  4.1e-5 of its scale on Windows.
- `tests/test_stock_models.py` takes the centre of mass of the body and
  its solar arrays together. The body of template 48 balances its single
  wing, so its own centre is 39 mm to the other side.
- New test `test_a_slow_recording_warns_unless_every_array_follows_the_sun`
  in `tests/test_scenario_explainer.py`.
- New test `test_a_model_in_use_stays_when_other_models_fill_the_cache` in
  `tests/test_satellite_models.py`. Without the fix,
  `test_one_round_of_checks_derives_and_places_each_model_once` failed
  after certain other tests.

## First import of Basilisk in two threads (2026-12-28)

New file `tests/test_basilisk_first_import.py`, no old test changed. Both
tests fail without the fix, the first one with the deadlock error that CI
showed.

## Contact studies (2026-12-28)

- `tests/test_contact.py` (new): the checks of the values, the start at
  the ports, a central touch, a fall and a slide against hand
  calculations, the momentum of a touch to the side, the latch, the notes,
  two detailed satellites, and the command `contact`.
- `tests/gui/test_contact_editor.py` (new): the page **Contact**, a study
  that follows a new name of its docking or spacecraft, a run with its
  drawing and files, and a study that cannot run.
- `cpp/tests/test_native_pages.py`: the page in C++ against the one in
  Python. `tests/gui/test_field_editability.py` and
  `tests/gui/test_dialogs_fit_the_screen.py` have the page too.
- `tests/field_probe.py`: a field that ends in `_n_m` is in N/m, and one
  name in a line of names counts as an edit of a list.
- `tests/data/scenario_hashes.json` and the scenarios in
  `tests/data/simple_satellites/`: `schema_version` 42, and no other line
  of them changed.

## Native stacks of crashed test processes on Windows (WIN-10, 2026-12-28)

- `tests/test_crash_evidence.py`: a worker that ends by a fail-fast or by a
  write to memory that is not there leaves its native stack in the log. An
  exception that the process handles itself leaves none. The test of a Qt
  fatal error looks for that stack too.
- The test of ProcDump's log file is gone with ProcDump.

## Deployment during a run (2026-12-28)

- `tests/test_arms.py`: the checks of the new values, the step limit with
  a latch, the momentum of an array that opens
  and latches, the swing after a latch against a hand calculation, the
  power of the cells and the script of the run. The sum of the momentum is
  now a function that two tests use.
- `tests/gui/test_arms_editor.py`: the new columns, and that the words of
  the table cover every drive.
- `tests/data/scenario_hashes.json` and the scenarios in
  `tests/data/simple_satellites/`: `schema_version` 40, and no other line
  of them changed.

## Detailed satellites for the templates (SM-1 to SM-6, 2026-12-28)

**New:** `tests/test_satellite_models.py` checks each model. The bus has
a plausible share of the mass, no unit is inside another, and the list
of equipment matches the parts. Nothing that needs the Earth flies far
from it. Each published size is on the page of sources. The stowed wings
do not touch the bus. It also checks what counts as a cover.

More new tests: the Customize dialog leaves out the parts of a
detailed model and says so (SM-8). The 3D model editor checks a model of
many parts in the background, and shows the same picture as before. A
third new test: the temperature map leaves out the covers (SM-9).

**Rewritten for the new models:** `tests/test_stock_models.py`.

**New expected numbers, the same checks:** the claims of the templates in
`tests/test_template_claims.py`, `tests/test_cli_control_margins.py`,
`tests/test_control_margins.py`, `tests/test_control_design.py` and
`tests/test_wheel_jitter.py`. The numbers follow the new inertia and
wings (`docs/changes.md`). In `tests/test_template_claims.py`, template
43 is compared with textbook formulas for each part now.
`tests/test_facet_shadowing.py` uses the new names of the panels.

**The simple satellites stay for the tests.** Some tests compare with
calculations by hand, such as the design checks and the thermal solver.
Others need few parts or the old part names. They now load templates 28,
32 and 33 as they were, from `tests/data/simple_satellites/`. These are
the tests of:

- the groups, the equipment list and the options of Generate;
- the pages of the design checks, the model analyses and the re-entry
  estimate, and the values that their cells explain;
- the thermal pages, the mesh of a node and the banded map;
- renaming a part with a stowed pose. The detailed satellites fold with
  joints.

**Changed checks:**

- `tests/test_budgets_mass_and_findings.py`: template 23 had a mass
  budget of kind "equipment list". Its parts hold the mass now
  (SM-2). So the test asks for the parts in every template. Their sum
  must be the dry mass of the run without the flexible arrays.
- `tests/test_albedo.py`: a cell of the albedo map can lie on the edge of
  a sensor's field of view. The rounding of the angle then decides if it
  counts. In that case the test asks for a reading between the integrals
  for a field of view 0.1° smaller and 0.1° larger. At most three samples
  may use this, and the others keep their tolerance.
- `tests/gui/test_thermal_viewer.py`: the avionics and the battery of
  template 33 are several units each now, which do not touch. A mesh
  needs parts that touch. So the test meshes the nodes of one part only.
- `tests/gui/test_thermal_mesh_tab.py`: Generate leaves a group of units
  without a mesh (SM-6). The test asks for triangles in every mesh.
- `tests/gui/test_spacecraft_editor.py` and
  `tests/gui/test_attitude_control_tools.py`: the suggested gains and the
  delay margin follow the new inertia. So do the gains in
  `tests/gui/test_gain_design.py` and `tests/gui/test_value_sheets.py`.
- `tests/gui/test_copy_as_script.py`: the test of the re-entry script
  gives the parts five materials in turn, not one for each name.
- `tests/test_facet_shadowing.py`, `tests/test_scene3d.py` and
  `tests/test_thruster_pulse_integrator.py`: the new part names, hinge
  fittings and mass.
- `tests/test_thermal_mesh.py`: the test that Generate meshes every node
  uses the simple satellite of template 32. For the detailed one, only a
  node of several parts may stay without a mesh (SM-6).
- `tests/test_thermal_studies.py`: the nodes of template 33 have a new
  order.
- `tests/test_json_refactor.py`: the first mounts of template 32 are on
  the body, so the test takes the first mount on the outer panel.
- `tests/test_series_categories.py` and
  `tests/gui/test_plot_workspace.py`: the shading of the outer solar
  arrays has two series now, one for each array. The plots call them
  "Cells shaded, +y outer array" and "Cells shaded, -y outer array".
- `tests/test_scenario_templates.py`: the equipment list of template 23
  has 17 items, because the trim masses are one.
- `tests/data/scenario_hashes.json`: the descriptions of templates 28 and
  43 are shorter.
- `tests/gui/conftest.py`: garbage is collected on the GUI thread only for
  a whole test file, not for each test (K44-17). Before, a file's shared
  window started its workers with the automatic collection on. On Windows
  such a worker ended the test process. A new test in
  `tests/gui/test_collection_on_the_gui_thread.py` checks it, and fails
  without the change.
- `tests/test_scene3d.py`: the wings of template 51 have drives now
  (SM-11). The roots of the wings are at 1.2 m, not at 0.75 m. The two-axis
  wing gives two groups of parts that turn: the wing, and the boom that
  does not tip. Without a joint, only the panel turns. The two hinge
  fittings of that test do not exist any more.
- `tests/gui/test_mission_view.py`: the page and a live run turn this boom
  as a third group of template 51.
- `tests/golden_capture.py`: on Windows, the outputs of template 33 may
  differ by 0.1 %, as those of template 34 may. Both have magnetic rods
  for which Basilisk's `svdcmp` does not converge in some steps (B213-11).
  Measured on Windows: 0.005 % of a wheel speed's scale. On Linux, a
  change of the orbit by 1e-14 of itself moves a wheel speed by 0.012 %.
  On Linux nothing changes.
- `.github/workflows/spacemissionstudio-cpp.yml`: the tests of the C++
  pages share their work between the processes until the end
  (`--dist worksteal`), as the other tests do. The job reached its time
  limit, because some tests of the spacecraft form take minutes.

## The page list with Docking and Contact (2026-12-28)

- `tests/gui/test_workspace.py`: the list of the Scenario pages has Docking
  and Contact after Links. Why: PR 632 adds the two pages. The Windows tests
  of the PR found it.

## Docking and separation (2026-12-28)

- `tests/test_docking.py` (new): the checks of the values, the stiffness
  of the port against a hand calculation, a pair that starts joined, a
  capture and a miss, the separation, a stack of three, the findings, and
  the script of a run.
- `tests/gui/test_docking_editor.py` (new): the page **Docking**, its
  fields, and a spacecraft that gets a new name.
- `cpp/tests/test_native_pages.py`: the page in C++ against the one in
  Python. `tests/gui/test_field_editability.py` and
  `tests/gui/test_dialogs_fit_the_screen.py` have the page too.
- `tests/data/scenario_hashes.json` and the scenarios in
  `tests/data/simple_satellites/`: `schema_version` 41, and no other line
  of them changed.

## The ground map reads its picture again after a failure (2026-12-28)

`tests/gui/test_ground_map.py::test_a_failed_read_of_the_earth_picture_is_logged_and_tried_again`
is new (MAP-1). It paints the map once with a missing picture, then with
the real one. It checks the log line, the cache and that the second image
has the Earth. It failed before the change. No test is weakened.

## A ground track's own colour (2026-12-28)

- New: `tests/gui/test_theme.py::test_a_ground_track_never_has_the_colour_of_an_orbit`
  and `tests/gui/test_ground_map.py::test_the_map_draws_the_track_in_its_own_colour_and_the_legend_shows_both`.
- `tests/gui/test_ground_map.py::test_the_ground_track_is_on_by_default_flown_solid_and_to_come_dashed`
  also checks the two colours the view reports (`trackColour`, `colour`).
  Nothing is weakened.

## Guided approach to a port (2026-12-28)

- `tests/test_approach.py` (new): the checks of the values, the path, the
  frame of a turning port, the propellant, a flight to the port, the force
  at the wait point after Clohessy and Wiltshire, a separation after it,
  the findings, and the script of a run.
- `tests/gui/test_docking_editor.py` and `cpp/tests/test_native_pages.py`:
  the group **Guided approach** of the page **Docking**.
- `tests/gui/test_field_editability.py`: the docking of the page has an
  approach, and each of its fields changes.
- `tests/data/scenario_hashes.json` and the scenarios in
  `tests/data/simple_satellites/`: `schema_version` 43, and no other line
  of them changed.

## The loads in the joints (2026-12-28)

- `tests/test_joint_loads.py` (new): the loads by hand, the centripetal
  force, the torque and the force of the motors, a spacecraft on the arm,
  its release, and the series of a run.
- `tests/test_arms.py`: a run with segments has the module of the loads and
  its two series for each joint, and the script builds it.

## Arms and booms in the 3D View (2026-12-28)

- `tests/test_scene_segments.py` (new): which parts a segment moves and
  where they go, the box of a segment without parts, the notes, the data
  for the view, and the frames and samples of a live run.
- `cpp/tests/test_view3d.cpp`: a segment goes where its pose puts it.
- `cpp/tests/test_native_view3d.py`: an arm and a boom are seen to move.

## Pictures in the guides (2026-12-28)

Three new tests, no old test changed.
`tests/gui/test_mission_sequence_editor.py::test_the_form_beside_the_list_has_room_for_three_numbers`
checks the width of a step's form.
`tests/gui/test_model_view_picking.py::test_the_depth_planes_of_the_page_follow_the_camera`
is for PIC-3. It needs WebGL, as the other tests of the drawn view do. It is
skipped where the C++ view draws.
`tests/gui/test_app_shell.py::test_a_thermal_solve_goes_from_the_status_bar_with_its_scenario`
checks that the status bar forgets a solve with its scenario.

## Pictures in tests need the application object (2026-12-28)

`tests/test_output_provenance.py::test_png_keeps_its_image_and_carries_the_record`
asks for `qapp`; its checks are the same. `tests/test_pictures_have_the_app.py`
is new (QAPP-1): it refuses a test outside `tests/gui` that makes a picture
without the application object. It failed before the change. No test is
weakened.

## A port on an arm (2026-12-28)

- `tests/test_arm_docking.py` (new): the checks of the values, a renamed
  segment, the place of the port, the frequency with a load, the momentum
  of an arm that moves a spacecraft, the same port on the body, a boom that
  catches and lets go, a guided approach to an arm, and the scripts.
- `tests/test_arms.py`: the sum of the momentum is in two helper functions,
  so the new tests can use it. Its checks are the same.
- `tests/gui/test_docking_editor.py` and `cpp/tests/test_native_pages.py`:
  the choice **Port 1 is on** of the page **Docking**.
- `tests/gui/test_field_editability.py`: the first spacecraft of the
  docking has an arm, so that the choice has a segment.
- `tests/data/scenario_hashes.json` and the scenarios in
  `tests/data/simple_satellites/`: `schema_version` 44, and no other line
  of them changed.

## test_multipleInterfaces counts from the kernels already loaded (2026-12-28)

`src/simulation/environment/spiceInterface/_UnitTest/test_multipleInterfaces.py`
no longer asserts that no kernel is loaded at its start (KRN-1). It counts the
kernels loaded then and checks that the count is back to that number at its
end. Steps 2 and 3 are unchanged. It failed before the change after
`test_scenarioStationKeepingMultiSat.py` in one process.

## Templates 53 and 54 (2026-12-28)

- `tests/test_template_claims.py`: six tests run the two templates and
  check each number of their descriptions, with the "Try changing" lines.
  The test of 53 also checks that the approach error is 0 from the capture.
- `tests/golden/`: a file for each. `tests/data/scenario_hashes.json`: a
  row for each.
- `tests/gui/test_home.py`, `tests/test_monte_carlo_statistics.py`: 54
  templates, not 52. Why: two new templates.
- `tests/test_stock_models.py`, `tests/test_budgets_mass_and_findings.py`:
  the segments of arms and booms are not in the mass of the 3D model, as
  the flexible arrays. Why: they have masses of their own.
- `tests/test_fsw_export.py`: the export refuses template 53's client.
- `tests/test_series_names.py`: a series name with spaces is read whole.
- `tests/test_schema_fields.py`: a dry mass is used by 53 templates, not 51.
- `tests/golden_capture.py`: some series of 53 and 54 have a tolerance of
  their own on every platform (at most 1 %), and the torque in the ports
  of 54 a floor of 2.5e-6 N*m. Why: the joint of two spacecraft makes a
  small force of the last bit of their positions, which differs between
  processors. A change of the start by 1e-14 of itself gives the same
  differences on one machine (14 runs). The orbits keep 1e-6.
- `tests/golden_capture.py`: the rod command of template 51 is held to
  1 % on another standard library, not 0.05 % (decision CI-12). Its
  other outputs keep 0.05 %. Why: Windows CI measured 0.075 % where
  Basilisk's svdcmp did not converge near the end of the run. A change of
  the start by 3e-14 of itself gives 0.19 % on Linux. On Linux its
  tolerance is as before.
- `tests/test_scenario_checks.py`: template 53 shows one warning on
  purpose, on the slow arm with a satellite on it. The test asks that the
  guide text of the template explains it.

## Meshed parts of a moved group (2026-12-28)

New test, no old test changed:
`tests/test_thermal_mesh.py::test_a_part_in_a_moved_group_is_meshed_where_it_sits`
(MG-1). It fails without the fix: the elements lie at the body's origin.

## What the cameras see on the ground (2026-12-29)

- `tests/test_footprint.py` (new): the outline against plain geometry and
  against the sight test of `analyses.coverage`, the steps between two
  frames, and areas over the date line and around a pole.
- `tests/gui/test_ground_map.py`: the strip and the outline on the 2D map,
  a camera narrower than a pixel, and the strip painted in steps.
- `cpp/tests/test_native_view3d.py`: the outlines of the C++ view against
  `engine.footprint`, the strip forward and backward, its switch, a run
  without an attitude and a live run.
- `tests/gui/run_view.py`: the helper `with_camera`.

No test was removed or made weaker.

## 2026-12-29: ground link, the window

- `tests/gui/test_workspace.py`: the scenario tree has one more page,
  "Ground link", after "Payloads".
- `tests/gui/test_help.py`: `test_the_other_bundled_pages_are_the_current_pages`
  had a name for two pages. It now checks the how-to of the ground link too.
- `tests/gui/test_field_editability.py`: the fields of `ground_link` are
  edited on **Scenario › Ground link**. The test of that page is named.
- `cpp/tests/ground_link_runs.py`: the helper `Commander` moved here from
  `cpp/tests/test_ground_commands.py`, so the window's tests use it too.
- `tests/gui/test_exports_page.py`:
  `test_the_page_can_go_while_the_report_is_written` gave the worker a
  delay of 0.5 s to delete the page in. A loaded CI runner took longer, and
  the test failed. The worker now waits until the page is gone.

No assertion was removed or made weaker.

## 2026-12-29: ground link, the fields of a spacecraft

- `tests/gui/test_field_text.py`: the check that each number of a spacecraft
  has a title in the spacecraft editor leaves out `ground_link`. That section
  has a page of its own, **Scenario › Ground link**.
- `tests/gui/test_field_errors.py`: for the same reason, `ground_link` is the
  one field of a spacecraft without a place in the spacecraft editor. A new
  test shows that a problem about it opens its page.

## Home reads only what a template card shows (2026-12-29)

- New `tests/gui/test_home_reads_templates_lightly.py`. For every
  template, the summary read gives the same card texts as the full read,
  without the 3D models. Home builds its cards without one full read of
  a template; before the change it made 54 (decision PERF-1).
- `tests/gui/test_live_run_3d.py`: the live run goes at 100× real time
  (86 s), so it still goes on during the checks, then finishes as fast
  as possible. This is the change PR 642 makes, taken over as it is.
  On a busy Linux CI runner, making the 3D page outlasted the 8.6 s run
  (twice in a row on PR 646).

## pytest's walk over the loggers and a thread that adds loggers (2026-12-29)

- New `tests/test_logger_walk.py`: a thread adds 1,000 loggers while
  the test enters pytest's `catching_logs` again and again. Before the
  change in `tests/conftest.py` it failed with "dictionary changed size
  during iteration" in every run (decision CI-13).

## Altimeters (2026-12-29)

- `tests/test_payload_altimeter.py` (new): the repeat, the beam, the
  footprint and the noise against Jason-3 and ICESat-2, the mean axis
  against Basilisk's map, and the crossings along a run.
- `tests/gui/test_payload_editor.py`: the two new entries of the Add menu,
  and the ground track on the map. `tests/gui/test_field_editability.py`:
  the fields. `tests/test_template_claims.py`: the claims of template 55.

## A broadband antenna with several beams (2026-12-29)

- `tests/test_payload_broadband.py` (new): the pattern, the modulations and
  the speeds against published numbers, the colours, the areas on the
  ground, and a run with places.
- `tests/gui/test_payload_editor.py`: the new entry of the Add menu, and the
  drawing of the beams. `tests/gui/test_field_editability.py`: the fields.
  `tests/test_template_claims.py`: the claims of template 55.
- `tests/field_probe.py`: it knows the unit dB/K of a field name.

## Thermal infrared camera (2026-12-29)

- `tests/test_payload_infrared.py` (new): the camera against the published
  values of Landsat 8 TIRS and CIRC, Planck's law against its known sum, the
  saturation temperature put in as the scene, the cooler, and a run by day
  and night.
- `tests/gui/test_payload_editor.py`: a new payload of each kind has numbers
  and no note. `tests/gui/test_field_editability.py`: the fields for both
  kinds of detector. `tests/test_template_claims.py`: the claims of template
  55 about its infrared camera.

## Weather profiles from GNSS (2026-12-29)

- `tests/test_payload_occultation.py` (new): the profiles of a day against a
  published simulation, the slots and drifts against the published ones, the
  bending against Bouguer's integral, and a run against the design case.
- `tests/gui/test_payload_editor.py`: the new entry of the Add menu, and the
  map with the profiles of a run. `tests/gui/test_field_editability.py`: the
  fields. `tests/test_template_claims.py`: the claims of template 55.

## The payloads on the globe and the map (2026-12-29)

- `tests/test_footprint.py`: which payloads have an outline, its width on
  the ground against the design case, and a payload on a mounted camera.

## Passing a payload on to the run (2026-12-29)

- `tests/test_payload_pass_on.py` (new): the instrument, the heat source and
  the detector, the check of old values, what is missing, a run that counts
  with them, and the command.
- `tests/gui/test_payload_editor.py`: **Pass on** as an edit of the
  scenario. The form of a payload stays open after **Undo**.

## Imaging radar (2026-12-29)

- `tests/test_payload_radar.py` (new): the radar against the published
  values of TerraSAR-X and Sentinel-1, the published broadening of two
  windows, each echo against each pulse, the version of the section, the
  heat, and a run against the design case.
- `tests/gui/test_payload_editor.py`: the menu of **Add**, and the form of a
  radar. The tests that pressed **Add** now choose the camera there.
- `tests/gui/test_field_editability.py`: the fields of a radar in both
  modes. `tests/test_template_claims.py`: the claims of template 55 about
  its radar. `tests/data/scenario_hashes.json`: the new payload in 55.

## Signal receiver (2026-12-29)

- `tests/test_payload_receiver.py` (new): the collisions, the reach and the
  link against Reports ITU-R M.2084 and M.2413, the area of a round beam and
  ALOHA against their formulas, and a region along a run.
- `tests/gui/test_payload_editor.py`: a new payload of each entry of the
  Add menu (before: of each kind) has numbers and no note. A receiver shows
  its regions after a run. `tests/gui/test_field_editability.py`: the fields
  of a receiver. `tests/test_template_claims.py`: the claims of template 55
  about its receiver.

## A camera for other satellites and debris (2026-12-29)

- `tests/test_payload_surveillance.py` (new): the faintest target, the full
  pixel and the light of the Sun against published numbers, the geometry
  of shadow, limb and picture, and a run with another spacecraft.
- `tests/gui/test_payload_editor.py`: the new entry of the Add menu.
  `tests/gui/test_field_editability.py`: the fields.
  `tests/test_template_claims.py`: the claims of template 55.
- `tests/field_probe.py`: it knows the unit arcsec/s of a field name.

## Payloads (2026-12-29)

- `tests/test_payloads.py` (new): the geometry against the sine rule, the
  camera against the published values of Sentinel-2 and Pléiades, the
  telescope's MTF against an overlap that is counted on a grid, the section
  in the file, a run against the design case, and the command `payloads`.
- `tests/gui/test_payload_editor.py` (new): the page **Payloads**, its
  numbers after an edit, and a payload along a run.
- `tests/test_template_claims.py`: the claims of template 55.
- `tests/golden_capture.py`: three series of template 55 have a tolerance of
  their own, about ten times the measured difference. These are the command
  of the torque rods, the wheel speeds and the control torque. The rods of
  its spacecraft make a system that is nearly singular, as in template 51.
  Rounding decides at which step it does not converge.
- `tests/gui/test_field_editability.py` and
  `tests/gui/test_dialogs_fit_the_screen.py` have the page too.
- `tests/data/scenario_hashes.json` and the scenarios in
  `tests/data/simple_satellites/`: `schema_version` 45, and no other line
  of them changed. `tests/gui/test_home.py`: 55 templates.

## Quaternions as Markley and Crassidis write them; the Sun sensors' switch (2026-12-29)

| Test | Change | Why |
|---|---|---|
| `cpp/tests/test_view3d.cpp` `theQuaternionIsRightWhateverPartIsLargest`, `theSheetsSayWhatTheFrameShows`, `theBodyRateIsFromInertialAxesWhateverTheReference`, `aLiveRunSaysWhenItsBodyRateComes` | the scalar part is the last one, named "q4 (scalar)"; one more row, the heading with the convention | VAL-7 |
| `cpp/tests/test_native_view3d.py` `test_the_values_are_the_run_s_own_elements_and_attitude` and the template 03 test | the same names and order, still compared with Basilisk's `C2EP` | VAL-7 |
| `cpp/tests/test_view3d.cpp` `theQuaternionGivesTheAttitudeMatrixOfMarkleyAndCrassidis` | new | VAL-7 |
| `tests/gui/test_quaternion_order.py` | new: plots, readout, Compare, Output, the calculation, and a CSV that keeps its order | VAL-7 |
| `cpp/tests/test_view3d.cpp` `theSunSensorsHaveASwitchOfTheirOwn`, `tests/gui/test_mission_view.py` `test_the_sun_sensors_cones_are_hidden_until_they_are_switched_on` | new | VAL-8 |

## Found while the pictures of 2.37.0 were taken (2026-12-29)

- `tests/gui/test_results_widget.py`:
  `test_the_end_of_a_run_is_drawn_right_after_a_live_chunk` (new, LIVE-1).
- `tests/gui/test_ground_map.py`:
  `test_a_station_is_seen_from_close_above_and_not_from_behind_the_earth`
  (new, LBL-1), at three latitudes. Two of them failed before the change, in
  the C++ view and on the web page.
- `cpp/tests/test_native_view3d.py`:
  `test_a_target_is_seen_from_a_low_orbit` (new, LBL-1).
- `tests/test_release_workflow.py`: both installers are checked with
  `packaging/check_ground_link.py`, what that script
  counts, and which files it needs (new, GL-67).
- `tests/gui/test_spacecraft_editor.py`:
  `test_an_edit_in_the_form_keeps_the_ground_link_settings` and
  `test_the_form_hands_on_every_field_of_a_spacecraft` (new, FORM-1). Both
  failed before the change.
- `tests/gui/test_form_grid.py`: `test_no_page_keeps_moving` (new, FORM-2), at
  two widths, and template 51 as a new case of
  `test_the_fields_of_a_page_start_at_one_x`.
  `tests/gui/test_dialogs_fit_the_screen.py` checks the same for each dialog,
  and `cpp/tests/test_controls.cpp` for a list inside a field.
- `cpp/tests/test_ground_link_run.py`:
  `test_a_ground_tool_that_does_not_read_cannot_stop_the_run` failed on a
  slow computer. Its ground tool left after 3 s, before the connection was
  full, and that is another case. It now stays until the run has ended.

No test was removed or made weaker.

## A sharper Earth in the 3D view (2026-12-29)

- `tests/gui/test_earth_squares.py` (new): the squares of the Earth are
  complete, JPEG, at the right place and the files that are listed.
- `cpp/tests/test_view3d.cpp`, `cpp/tests/test_native_view3d.py`: which
  squares are drawn, a sharper Earth near it, and the widths of the lines.
- `tests/gui/test_payload_editor.py`:
  `test_the_beams_of_a_broadband_antenna_are_drawn` compared the colour of
  a line 1.5 px wide. Where the font puts the line between two pixels, both
  are a mix with the background, and the test failed on Windows by 61
  against 60. It now draws at four times the size, where the line covers
  whole pixels, and the colour must match within 6 instead of 60.

No test was removed or made weaker.

## Targets on the map (2026-12-29)

- `tests/test_target_views.py` (new): the views against plain geometry, the
  same views from a run in pieces, areas, and a place as a target of a
  scenario with and without an operations section.
- `tests/gui/test_map_targets.py` (new): the marks on the map and on the
  globe, the panel of a place, adding and undoing a target, a live run and
  the Timeline.
- `tests/test_footprint.py`: `strip_standpoints` also gives the times.
- `tests/gui/test_plot_items.py`: the colour rules are checked for the new
  event kind too.
- `tests/data/scenario_hashes.json`: the recorded hashes of templates 35 and
  36, which have a camera now. The other templates keep theirs.
- `tests/gui/test_live_run_3d.py`: the live run goes at 100× real time until
  its checks are done, and then as fast as possible. At 1000× it lasted 8.6 s,
  so on a slow machine it was over before the checks.

No test was removed or made weaker.

## 2026-12-29: the files for cFS and template 56

- `tests/gui/test_home.py` and `tests/test_monte_carlo_statistics.py`: 56
  templates, not 55.
- `tests/test_schema_fields.py`: 55 templates have a mass, not 54.
- `tests/data/scenario_hashes.json`: schema version 47. Each template has a
  new hash, because its text has the version.
- `tests/gui/test_field_errors.py`, `test_field_text.py` and
  `test_field_editability.py`: the block `cfs` has no form yet. The window
  gets its page with milestone M3.
- `tests/test_feature_access.py`: five fields of the block `cfs` are on the list
  of fields without a form, until milestone M3.
- `docs/reference/feature-access.md`: the summary that
  `tests/test_feature_access.py` checks has one more row with the status
  "Backlog", `cfs files`.

No test was removed.

## 2026-12-29: the link to cFS

- `docs/reference/feature-access.md`: the summary that
  `tests/test_feature_access.py` checks has three rows with the status
  "Backlog", the commands `cfs status`, `cfs describe` and `cfs send`. The
  window gets its page for cFS with milestone M3.

No test was changed or removed.

## 2026-12-29: cFS in the check of the packages

- `tests/test_no_ground_tool.py`: three more planted files, each with code of
  NASA cFS.
- `tests/gui/test_display_units.py`: "Relative sequences of SC" is a count, so
  its field has no unit.
- `tests/test_template_claims.py`, the recorded outputs and the hashes of template 56: the
  template, new in this version, has a radio link and a ground station.
- `cpp/tests/test_cfs_run.py`: `Ctrl+C` ends a run at real time.

No test was changed in another way or removed.

## 2026-12-29: the record of a run with cFS

- `cpp/tests/test_cfs_run.py` and `cpp/tests/test_cfs_real.py`: some tests
  also repeat their run from its record, and compare both.

No test was changed in another way or removed.

## 2026-12-29: the exchange with flight software programs in C++

- `tests/test_no_python_in_timed_paths.py`: the modules `sil.session`,
  `sil.pacing`, `sil.telemetry_link` and `sil.transport` have a new reason.
  They do the steps only in an installation without the C++ part. New in the
  list is `sil.native`, which sets one option of the socket before the first
  step.
- `cpp/tests/test_cfs_run.py`: a run with a flight software program is not
  refused any more. Three new tests fly one.

- `tests/gui/test_home_palette_run.py`: the test of the label **Spacecraft** in
  SIL mode leaves out the section **NASA cFS**, which has such a label too.
- `tests/gui/test_dialogs_fit_the_screen.py`: the dialog that sends a command
  through cFS is in the list of the dialogs.
- `tests/gui/test_forms.py`: new, the form of a spacecraft keeps the sections
  that have a page of their own.

No test was removed.

## 2026-12-29: stored commands and limits in cFS

- `tests/test_cfs_files.py`: the list of the files that are written has the
  new file with entries for HK and DS.
- `cpp/tests/test_cfs_run.py`: the list of the messages has one more,
  `SMS_MONITOR`. `seconds_at` comes from another module.
- `tests/gui/test_field_editability.py`: the settings of the limits are in the
  list of the fields that the page **Scenario › NASA cFS** edits.
- `tests/test_network.py`: two more modules that import `socket`, with the
  reason of each. Neither reaches another computer.

No test was removed.

## 2026-12-29: cFS in the window

- `tests/gui/test_field_errors.py`, `tests/gui/test_field_editability.py` and
  `tests/test_feature_access.py`: the block `cfs` has its page in the app, so
  the entries "no form yet" of milestone M2 are gone.
- `tests/gui/test_workspace.py`: the page **NASA cFS** is in the tree of the
  Scenario area.
- `tests/gui/test_help.py`: one more bundled how-to, `cfs.md`.
- `tests/test_fsw_export.py`: a spacecraft with further pointing modes is not
  in the list of the exports to C, because the export refuses it. Template 56
  is the first one.
- `docs/reference/feature-access.md`: four more rows, and no row with the
  status "Backlog".

No test was removed.

## SIL stress suites in halves, script export runs side by side (2026-12-29)

- New `tests/test_workflow_sil_stress_halves.py`. Every pytest step of
  the SIL stress suite job runs only its half (`--shard`). Before the
  change it failed (decision CI-15).
- `tests/test_script_export.py` runs the exported scripts and the app at
  the same time, each with its output in a file of its own. The checks
  are unchanged. A new test checks that the two runs overlap, and that a
  run that fails or passes the time limit is named.

## Every parallel suite run steals work (2026-12-29)

- New `tests/test_workflow_worksteal.py`. Each SpaceMissionStudio
  workflow's parallel run of the suite uses `--dist worksteal` and a
  durations report. Before the change it failed on the crash-loop
  workflow (decision CI-14).

## Choosing and testing an attitude controller (2026-12-30)

- New: `tests/test_attitude_controllers.py`: the controller of a section, and
  another one in its place.
- New: `tests/test_controller_test.py`: the figures, the start attitude, and
  a fast loop against the second-order response. A run with the recorder
  has the same results as one without it.
- New: `tests/gui/test_controller_choice.py`: the group in the form, and the
  page.
- `tests/gui/test_template_recreatability.py`: the controller of each
  template can be set with the fields of the Attitude page.
- `tests/test_template_claims.py`: the figures of template 57.
- `tests/gui/test_attitude_workspace.py`: the Attitude area has one page
  more. `tests/gui/test_home.py`: 56 templates.
- `tests/gui/test_copy_as_script.py`: the copied program of the controller
  test gives the page's figures.

## 2026-12-30: cFS, from an empty scenario

- `tests/gui/test_cfs_from_an_empty_scenario.py`: new. It makes template 56
  again with the forms of the window, and looks at the pages before there is
  a spacecraft.

No test was changed or removed.

## A user's own control law in C (2026-12-30)

- New: `tests/test_own_law.py`: the flight software around the law, and the
  starter beside the controller that it took its gains from. It also covers a
  law that gives no number or does not build, the warnings, the file and the
  command line.
- `tests/gui/test_controller_choice.py`: the tick of a program, what the test
  gets, and why its row cannot be used as a controller.
- `tests/gui/test_firmware_wizard.py`: from **Control law in C...** to a
  project that is ticked, and **Fly in SIL Mode...**. The wizard lists the
  control law after the attitude flight software.
- `tests/gui/test_firmware_page.py`, `tests/test_fil_starter.py`: the new
  text and the new entry of the list.
- `tests/data/scenario_hashes.json`: the schema version of each template.

## A user's own attitude controller, without code (2026-12-30)

- New: `tests/test_designed_controller.py`: the table in the file, what is
  refused, the filters, and the calculated loop against the textbook and
  against its own poles.
- New: `cpp/tests/test_native_designed_controller.py`: the compiled law against the
  same law written out, against `mrpFeedback`, in runs, and in the exported C
  project. The workflow "SpaceMissionStudio C++" runs it on Linux and
  Windows.
- New: `tests/gui/test_controller_design.py`: the form, from a new
  spacecraft on, the charts of Control margins and the spread.
- `tests/test_controller_test.py`: the test compares with the controllers of
  the app, not with a design that is not there.
- `tests/test_fsw_chain.py`: the catalogue has one module that is not
  Basilisk's.
- `tests/test_windows_stack.py`, `tests/test_licences_tool.py`,
  `tests/test_release_workflow.py`: the second extension of Basilisk in the
  setup program and its licence entry.
- `tests/data/scenario_hashes.json`: the schema version of each template.

## Form probes of templates 33 and 34 in parts (2026-12-30)

- `tests/field_probe.py`: a surface may say which widgets the probe
  changes (`keep`) and which rows of a table (`table_rows`). By default
  the probe changes every widget, as before (decision CI-16).
- `tests/gui/test_field_editability.py`: the cases `spacecraft_33` and
  `spacecraft_34` are now one case per part, such as
  `spacecraft_33-faces` and `spacecraft_33-thermal`. The claims checked
  are unchanged. A part that proves none of the claims has no editability
  case.
- `tests/gui/test_field_paths.py` probes each part, so every widget's
  path is still checked.
- New test: a part probes only its widgets and its rows. It failed before
  the change. Another new test checks that the parts prove each claim of
  their page once.

## Ground tools of the ground link tests (2026-12-30)

- `cpp/tests/test_ground_link_run.py::test_the_link_changes_no_result_and_loses_no_packet[49]`
  failed once in the Windows C++ job. The run's third port got no ground
  tool in 60 s. The re-run passed, and the cause is not proven.
- A run opens all its ports about 0.4 s after the tools start, here on
  Linux. So the tools' 30 s limit was not the cause.
- `free_port(count)` now checks as many ports as asked. The test asks for
  one per spacecraft, so three for template 49. Before, it checked two.
- One attempt to connect takes at most 5 s, so a hanging one cannot use
  up the tool's whole 30 s.
- A connection that comes back to itself is closed and tried again. That
  happens when the system gives an attempt the port it tries to reach.
- When no tool connects, the test now says what each tool did: its
  tries, the ports of its connection and its error.
- New tests: `free_port` finds three ports in a row, and a tool tries
  again after a connection to itself. Both failed before the change.

## The remaining modules of a step in C++ (2026-12-30)

- New `cpp/tests/test_native_modules.py`: each of these modules in C++ against
  its Python version, on random messages. A second test overrides every number
  of each module and compares again.
- `cpp/tests/test_native_orbit_control.py`: two more runs, with value overrides
  of a formation's controller.
- `tests/test_disturbance_torques.py`: the check with stand-in messages uses the
  Python version of the recorder, because a C++ module reads real messages.
- `tests/test_monte_carlo.py`: a negative factor of the air density is still
  refused. The C++ module writes the reason to the log, so the test looks for
  it there too.

## No JSON boxes in the forms (2026-12-30)

- `tests/gui/test_spacecraft_editor.py`: the test of the Attitude form checks
  that no JSON box is there. The round trip of parameters without a field
  also edits other fields and changes the mode to and fro. New: a mode
  without parameters shows no note about ticks and no Reset to template.
- `tests/gui/test_sensor_actuator_editor.py`: the tests that typed into the
  box open a device that has such a parameter. New: a wheel's harmonics stay
  through the form, and the JSON page changes them. Also new: the two new
  fields, and a kind that this version does not know.
- `cpp/tests/test_native_pages.py`: the devices and the mode start with
  parameters without a field, instead of typing them. Both forms must name
  the same ones and show or hide the same button.
- Removed: `test_dialog_rejects_invalid_fsw_params_json` and
  `test_item_editor_dialog_rejects_invalid_json`. The box that could hold
  text that is not JSON is gone. `tests/gui/test_json_view.py` has the same
  check for the JSON page.

## The orbit controllers in C++ (2026-12-30)

- New `cpp/tests/test_native_orbit_control.py`: 14 whole runs with each
  controller in C++ and in Python, with short pulses, an empty tank, new
  targets and each control law. Results and the decisions of a debug run are
  compared. It also checks that no step calls Python.
- `tests/test_formation_keeping_regression.py`: one check takes the smallest
  impulse from the thruster's shortest pulse, because the C++ thruster has no
  function for it.

## The satellite gallery

- Added `tests/test_satellite_gallery.py`: every mission's satellite is in
  the gallery, each makes a valid new spacecraft in both modes, swaps change
  what they say, the pictures are of today's models, and four with moving
  parts fly in Basilisk.
- Added `tests/gui/test_satellite_gallery_dialog.py`: the filter, the
  versions, a new satellite in a blank scenario, the ticks, a swap and its
  Undo.
- `tests/gui/test_spacecraft_template_dialog.py` is gone with its dialog. The
  three tests of **New from template...** in
  `tests/gui/test_spacecraft_editor.py` are one of **Choose a satellite...**;
  Cancel is in the new file.
- `tests/gui/test_value_mark_views.py::test_new_from_template_records_the_preset`
  is now `test_a_satellite_of_the_gallery_is_recorded_as_a_preset`.
- `tests/data/scenario_hashes.json`: template 22, for its description.
- `tests/test_scenario_files.py`: a mesh of the app is copied at a save.
- `tests/gui/test_mission_guide.py`: the empty Spacecraft page's new words.

## The modules of each step in C++ (2026-12-30)

- New `cpp/tests/test_native_step_modules.py`: each module in C++ against its
  Python version, on random states. It also compares four whole runs with and
  without the extension, and checks that no step calls Python. It
  needs a build of `cpp/step_modules`, which the workflow "SpaceMissionStudio
  C++" makes on Linux and on Windows.
- `tests/test_windows_stack.py`, `tests/test_licences_tool.py`: the tests of
  the ground link's folder in the setup run for each extension of Basilisk.
  New: an extension that the bundled app cannot use stops the build.
- `tests/test_build_journal.py`: the Python versions of three modules hold a
  setting twice, once under the name of the C++ one. The test looks for one
  journal entry for both.
- `cpp/tests/test_ground_link_run.py`, `cpp/tests/test_cfs_run.py`: the count
  of Python calls expects the app's own modules in Python only where the run
  has no `cpp/step_modules`.
- The C++ workflow on Windows installs the OpenGL of the 3D tests after an
  earlier failure too. Without it, one failed test made 21 others fail.

## Templates and examples recreatable from a blank scenario (2026-12-30)

- `tests/gui/test_template_recreatability.py`: brings in the scenarios that the
  example scripts build (`build_a_scenario.py`, with and without `--hardware`,
  and `hohmann_transfer.py --j2`) beside the 55 templates, and adds three
  tests (decision TRC-2):
  - `test_a_new_spacecraft_offers_every_section_a_template_gives`, in orbit
    only and in full attitude: a spacecraft that Add puts into a blank scenario
    has a field, or a tick, for each section that a template or an example
    gives a spacecraft in that mode. Four sections have pages of their own and
    are named with their page.
  - `test_add_offers_every_kind_a_template_uses`: the Add menus of a blank
    scenario offer every kind of sensor, actuator, 3D part, payload and
    Mission Sequence step that a template or an example uses. It fails when
    the Panel shape is taken out of the 3D model editor's Add menu.
  - `test_every_parameter_a_template_gives_has_a_row`: each key of a device's
    `params`, of `fsw_params` and of `control_params` is a row of its form,
    whether or not the form keeps an Advanced JSON box.
- `.github/workflows/spacemissionstudio-cpp.yml`: the job "Linux, the C++ pages
  in today's window" runs this file too, so the tests hold with the forms
  written in C++ as well as with the Python ones.

No test was removed or made weaker.

## The calmer card of values in the 3D view (2026-12-30)

- `cpp/tests/test_view3d.cpp`: the sheets have no heading rows now, so three
  tests count fewer rows. The numbers that they compare are the same.
- `theSheetsKeepInsideTheView` opens the orbit's section first. Closed, both
  sections are small enough for the low view of the test. It also checks that
  a section without room is drawn closed.
- New: a click opens only the section that it hits, and a drag turns the view
  and opens nothing.
- `cpp/tests/test_native_view3d.py`, new: a click in the app's window opens a
  section, the menu entry follows, and the next view has it open. The test of
  Copy values now checks that all values are in the text, with the card
  closed.
- `tests/gui/test_mission_view.py`: the test of the menu entries has
  **Every value** too. It found that `Shift+V` did not work after `V` was
  pressed twice; that is fixed.

## The cFS repeat test waits for cFS (2026-12-30)

- `tests/gui/test_cfs_window.py::test_a_run_is_repeated_without_cfs`
  failed once on Windows (develop 7e02e8c81). It sent its command as soon
  as there was a report. The link reports before cFS is connected, and a
  command sent then is lost.
- The release thread proved it: with the stand-in for cFS answering 2 s
  late, the test failed in the same way.
- The test now waits until the report has its version, as the first test
  of the file does. With the same delay it passes.

## The first values of the 3D view fit the scenario (2026-12-30)

- `cpp/tests/test_view3d.cpp`: the body rate has a total row now, and the
  closed orbit of the test run has the inclination too. The sheets are taller,
  so `theSheetsKeepInsideTheView` takes its
  heights from the boxes, which depend on the fonts of the machine. The numbers that these
  tests compare are the same.
- New: `theFirstValuesAreThoseTheScenarioIsAbout` checks the six lowest ranks,
  the pointing error for each aim, the partner's distance and a missing
  number. `aStationInViewIsNamed` checks the ground contact.
- `tests/test_scene_values.py`, new: partner, aim and rows of recorded series,
  against numbers worked out by hand.
- `cpp/tests/test_native_view3d.py` and `tests/gui/test_mission_view.py`: the
  attitude reference is "What suits the scenario" at first, so EME2000 and RTN
  are one entry further down. A run without attitude has no such section now.

## The ground link tests take ports that UDP may use too (2026-12-30)

- `free_port` in `cpp/tests/ground_link_runs.py` checked its ports for TCP
  only. Two UDP tests then failed to open their port on Windows with
  WinError 10013 (develop's C++ run on c1cc77b97). Windows keeps ranges of
  ports apart for each protocol, so a port that TCP may use
  can be one that UDP may not.
- `free_port` now opens each port for TCP and for UDP, and takes another
  one when either is refused. A new test refuses UDP its first port and
  failed before the change.

## The missing values of the 3D view's card (2026-12-30)

- `tests/golden/15_celestial_body_pointing.json`: one series and the seed name
  of its recorder are new. No number that was there has changed.
- `tests/test_target_pointing.py`, new: the angle against a case worked out by
  hand, for a body and for a ground station, and the series of a run.
- `tests/test_live_readings.py`, new: from the samples of the probe to the rows
  of the card, without Basilisk.
- `cpp/tests/test_native_live_view.py`: the rows of the card during a run are
  those of its results, at each sample. The runs have a battery and a memory,
  a tank, a controller, an impulsive burn, and segments. No step of a run calls
  Python for them, and the readings change no result.
- `cpp/tests/test_view3d.cpp`: the pointing error at the central body and at a
  ground station, and rows that grow with the frames of a live run.

## The exported scripts are tested with the C++ step modules (2026-12-30)

- CI's C++ job on Linux now runs `tests/test_script_export.py` with the
  step modules in C++, as the installers have them. Before, no job ran
  the exported scripts that way, and that is what users get. Template 05
  runs its whole 90 days there.
- CI's main job runs the same tests with the steps in Python, as a
  source install does. Template 05 is cut to its first 10 days there
  (`PYTHON_STEPS_DAYS`). Its 90 days took up to 29 min, side by side
  with the app's own run of them.
- Measured locally with template 05 cut to 20 days: the exported script
  took 20.6 s with the C++ step modules and 76.6 s without. The app took
  19.2 s and 75.2 s. With the C++ step modules, the whole file took
  3 min on 4 workers here, template 05's 90 days 159 s of it.
- The Linux C++ job may run 65 min (was 50).
- `tests/shard_durations.json` counts the shortened case as 200 s on both
  platforms, so that the main job's shards stay even.

## The shards' test times measured again (2026-12-30)

- `tests/shard_durations.json` holds the times of develop's runs on
  d21639482 and 5d2b20345 again, for Linux and Windows (`python
  scripts/test_durations.py update`). The file was last refreshed before
  many new tests came in. A test that is missing from it counts as 0.3 s.
- Linux shard 2 of 4 took 58 to 75 min on develop, while the others took
  33 to 45 min. One test that takes up to 29 min,
  `test_the_scripts_of_the_first_templates_give_the_apps_series[05_formation_flying_phasing]`,
  was missing, so it started last. The split from PR 664's estimates added
  to it.
- With the new times, each Linux shard of the same tests holds 164 to 172
  min of test time (before: 145 to 193). Each Windows shard holds 146 to
  152 min (before: 128 to 162). The long tests start first.

## A garbage collection after the window tests (2026-12-31)

- New: `tests/test_garbage_after_gui_tests.py`. A window test in a process of
  its own drops a widget, and the next test without a window must not find
  it. It fails without the change in `tests/conftest.py` (decision K44-20).

## The documents match the app (2026-12-31)

- `tests/gui/test_menu_bar.py`, new:
  `test_the_user_manual_names_each_menu_item`. It failed before the change of
  the manual, with the items that it did not have.
- `tests/test_docs_navigation.py`, new:
  `test_the_page_of_the_command_line_has_every_command` and
  `test_the_examples_of_the_guides_show_the_scenario_version_of_the_app`.
  Both failed before.
- `tests/gui/test_help.py`, new:
  `test_each_picture_of_a_bundled_page_is_in_the_package`. The how-to of the
  ground link is the first page beside the manual with a picture, and
  `scripts/sync_help.py` did not copy it.
- No older test changed.

## The workarounds that Basilisk 2.13.0 no longer needs (2027-01-01, B213-12 to B213-14)

| Test | Was | Is | Why |
|---|---|---|---|
| `test_planet_rotation.py` | Checks of the app's mid-step orientation: the rotation of a spinning frame, the repair of a stretched matrix, the untouched SPICE message | A two-body day against Kepler at several steps, and that the gravity model reads the same SPICE message as the other models | Basilisk turns the planet (B213-12) |
| `test_prince_dormand.py` | dp87 within 0.5 m of Kepler at 600 s and 1800 s, rkf78 over 1 km off at 1800 s; only dp87 had the exact mid-step orientation; the app's rotation of a spinning frame | dp87 within 0.02 m, rkf78 between 1 m and 20 m off. The two checks of the app's orientation are gone | The same |
| `test_scenario_checks.py` | The warning about a long step gave 11 m at 300 s and 8.6 km at 1800 s | The newly measured distances | The same |
| `test_gravity_field.py`, `test_task_rates.py`, `test_pipeline.py`, `test_build_journal.py`, `test_deep_trace.py`, `gui/test_deep_trace_gui.py`, `test_cli.py`, `test_script_export.py`, `test_no_python_in_timed_paths.py` | Named the modules `midStepOrientation_*` and `geodeticProxy_*` | Name the modules that a run has now | The modules are gone |
| `test_geodesy.py` | The stand-in position had the geodetic altitude and latitude on a sphere | Basilisk's atmosphere, with the radii of `use_wgs84`, gives the density at the geodetic altitude | B213-13 |
| `test_offline.py` | Importing Basilisk through the app made no connection to another computer, and the proxy settings came back; two copies of the guard did not call each other | Importing it tries no connection and no name lookup at all | B213-14. The guard is gone, and its two own tests with it |
| `test_network.py` | The audit of network code allowed `_offline.py` | It no longer does | The same |
| `cpp/tests/test_native_step_modules.py` | The C++ and the Python version of the mid-step orientation and the stand-in position agree | Those of the module for the axes of a gravity field agree | B213-12, B213-13 |
| `cpp/tests/test_native_modules.py` | Places for the Jacchia-Roberts model on a sphere; 142 densities above 0 | Places at geodetic heights; every density below 2000 km is above 0 | The model calculates the geodetic altitude itself. Near 2500 km its density can round to 0 |
| `test_golden_outputs.py` | – | The golden files are written again | `docs/changes.md`, 2027-01-01 |
| `test_template_claims.py`, template 37 | 1 of 30 cases loses more than 19 m, with a bound of 0.12 | 2 of 30 cases, with a bound of 0.17, as the text of the template says now | The same seed draws other drag coefficients and masses, because a run has fewer modules |
| `cpp/tests/test_ground_link_run.py`, `cpp/tests/test_cfs_run.py` | Without the C++ modules, a step had more than 100 calls of Python | More than 50 | Two Python modules are gone, so a step has 57 calls. The check only shows that the count works |

## The end-to-end test before release 2.40.0 (2027-01-01, E2E-D5)

| Test | Was | Is | Why |
|---|---|---|---|
| `gui/test_home_start.py`, `test_recovered_work_is_a_card_on_home_not_a_box` | This session's autosave replaces the file of the crash | The file of the crash stays until Restore or Discard; the session writes one of its own | Two copies of the app, or other work first, lost the recovered work (E2E-19) |

- `tests/test_series_categories.py`: `earth.dcm_PN` is no longer in the
  list of series without a category. The plot of the Earth's rotation
  matrix has a title and a unit now.

## A faster app (2027-01-01)

- `tests/gui/test_value_mark_views.py`,
  `test_a_generated_constellation_is_marked_computed`: the stand-in for the
  constellation dialog has `deleteLater()` too, as each Qt dialog has. The
  window calls it now, so that the dialog gives its memory back (decision
  FAST-8). What the test checks is the same.

## The visual review of January 2027 (2027-01-01, LK-1 to LK-22)

| Test | Was | Is | Why |
|---|---|---|---|
| `tests/gui/test_look.py` | – | New: the group title, a form narrower than its page, a wrapping row, an empty list, the picture of each template, the side bar at 1280 x 720, the status bar, nine digits, labels of the Sky View, the Customize window, the sort arrow | The fixes of the review |
| `tests/gui/test_home_palette_run.py::test_a_card_is_as_tall_as_its_title_and_kind_and_has_no_buttons` | A card is as tall as its texts | As tall as its texts or its picture, whichever is taller | A card has a picture (LK-10) |
| `tests/gui/test_sky_view_widget.py::test_the_sky_view_shows_the_run_and_follows_the_time_cursor` | Read the heading "Earth exclusion [deg]" on one line | Reads it with its line break as a space | Headings of two lines (LK-12) |
| `tests/gui/test_window_fits_the_screen.py::test_a_page_larger_than_the_window_scrolls` | Opened the Timeline, whose row of kinds was wider than the window | Opens Orbit and lifetime | The Timeline's kinds wrap, so its page is no longer wider (LK-8) |
| `cpp/tests/test_native_style.py` | – | Compares more controls in both looks: a form with labels, a group that is off, a button with an icon | LK-1, LK-2, LK-4 |

## The flight software in C and template 58 (2027-01-01, CFT-1 to CFT-5)

| Test | Was | Is | Why |
|---|---|---|---|
| `tests/test_fil_starter.py`, `tests/gui/test_firmware_wizard.py` | The control law was the second choice, the wheels came after it | One place later: the complete flight software is the second choice | CFT-2 |
| `tests/gui/test_home.py`, `tests/test_monte_carlo_statistics.py`, `tests/test_schema_fields.py` | 57 templates (56 with a dry mass) | 58 (57) | Template 58 |
| `tests/gui/test_cfs_from_an_empty_scenario.py` | Had the helpers that type a scenario | Takes them from `tests/typed_scenario.py`; what it checks is the same | The test of template 58 uses them too |
| `tests/golden_capture.py` | – | Template 58 is compared by shape on another standard library, as template 07, whose satellite and navigation errors it has | The random numbers differ between the libraries |
| `tests/test_flight_software_in_c.py`, `tests/gui/test_flight_software_from_an_empty_scenario.py` | – | New: the sensors of a program, the C files, the flight of template 58 against the simulation's truth, and template 58 typed into an empty scenario | CFT-1 to CFT-5 |
| `cpp/tests/test_sil_exchange.py`, `.github/workflows/spacemissionstudio-cpp.yml` | – | New: a program that reads sensors, with faults on them, gives the same flight, traces and packets with the exchange in C++ (which the installers have) and in Python; the tests of template 58 also run with the one in C++ | CFT-1 |
| `tests/test_series_names.py`, `tests/test_script_export.py`, `cpp/tests/ground_link_runs.py` | Shorten a template's duration | Also take out the pass or fail criteria whose time is past the new end (`cut_to_duration`), else template 58 is refused | CFT-5 |

## Comparison with outside programs (2027-01-01)

- `tests/test_atmosphere_tables.py`: the US Standard Atmosphere 1976 ends at
  87.179 km of height, which is 86 km of geopotential altitude (EV-10). A new
  check has the density that the standard lists for 80 km.
- `tests/test_scene3d.py`,
  `test_the_sun_direction_at_an_equinox_and_a_solstice`: the direction is in
  J2000 now (EV-7). The test turns it to the equator of the date, in which an
  equinox is defined.
- `tests/golden/30_mars_optical_navigation.json`: recorded again with Mars's
  gravity constant of DE440 (EV-4).
- `tests/validation/test_v01_time_scales.py` to `test_v06_ccsds_oem.py`: the
  limits are the same. Each difference now also goes to the page of the
  validation.

## More comparisons with outside programs (2027-01-01)

- `tests/validation/external_cases.py`: the latch of ATT-07 has a damping of
  5 % in place of 2 %, which is the default, so the comparison can see the
  setting. Its reference from Pinocchio was made again. The limits are the
  same.

## The watch over the Linux test workers (2027-01-01, CI-17)

| Test | Was | Is | Why |
|---|---|---|---|
| `tests/test_ci_test_watch.py` | – | New: reads memory and the running test, picks the worker to stop, and stops a stand-in hung worker with its stack written | Linux test shard 4 lost its runner twice with no log (CI-17) |

## App preferences (PREF-1 to PREF-8, 2027-01-02)

- **New:** `tests/gui/test_preferences.py`: the values and their checks,
  the preferences file, the page (list, search, palette, narrow window),
  and what each preference does.
- **Changed:** `tests/gui/test_settings_page.py::test_the_settings_forms_share_one_label_column`
  counted three drop-down lists on the page; it has eleven now. Each of
  them still has to show its entries whole within the field width. The
  test puts each list back as it was.

## The names of areas, pages and menus in the documents (2027-01-02)

| Test | Was | Is | Why |
|---|---|---|---|
| `tests/gui/test_menu_bar.py::test_the_paths_in_the_documents_are_places_of_the_app` | – | New: each path such as **Orbit › Lifetime and disposal** in the user documents is an area and its page, or a menu and its item | Names of areas that no longer exist stayed in the documents |
| `tests/gui/test_menu_bar.py::test_the_term_list_has_each_area_and_its_pages` | – | New: the term list of the writing standard names each area and each page of the app | The term list was that of release 2.11.0 |
