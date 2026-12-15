# Visual comfort and screen layout audit (December 2026)

Scope: visual and graphical fatigue over long working sessions in the
SpaceMissionStudio GUI. That covers contrast in both themes, glare and
low-light use, information density, motion and flashing, interruptions
(toasts, banners, panels that open by themselves), and text that is cut
off, elided or overlapped on every page and dialog.

- Code: `0h3xn4/basilisk_space-mission-studio`, branch `develop` at
  `1cb3eaa` (after #445 and #447; the same code as release 2.26.0, PR
  #448).
- How it was run: the real GUI, offscreen (PySide6, Qt offscreen
  platform), with a screen of the stated size set through the offscreen
  platform's screen configuration, and the UI scale set the way
  Settings › UI scale sets it (`QT_SCALE_FACTOR`, `gui/app.py:49`).
  Each combination ran in a fresh user profile, opened template 23, ran
  it, and visited every Scenario page, every area and tab, the three
  side panels and 12 dialogs.
- Matrix: screens 1280 x 720 and 1920 x 1080; UI scale 100, 150 and
  200 %; light and dark theme. 12 combinations, 58 screenshots each (696
  in all). An automatic check flagged clipped labels, clipped buttons,
  elided tabs and choices, hidden field text, overlapping sibling
  widgets and windows larger than the screen. Every finding below was
  then confirmed by looking at the screenshot.
- Evidence: the screenshots cited are in
  `audit/visual-comfort-2026-12/`. The probe scripts are in
  `audit/visual-comfort-2026-12/probes/`.
- Not repeated: the UX-* and HF-* findings of the combined
  `audit/AUDIT.md`. None of them has come back. HF-18 (UI scale up to
  200 %) is fixed, but the larger scales it allows expose VC-01 and
  VC-02.
- Limits: the offscreen platform lets a window be larger than its
  screen. A real desktop places it the same way, with the overflow off
  the screen, but I could not check this on Windows, macOS or a Linux
  window manager. WebGL does not draw offscreen here, so the 3D View is
  black in the screenshots (the known UX-06 case). Contrast numbers are
  WCAG 2.2 ratios computed from `gui/theme/tokens.py`.

## Summary

| ID | Severity | Finding | Confirmed | Needs Burki's decision |
|---|---|---|---|---|
| VC-01 | High | At UI scale 150 % or more, the main window grows past the screen and the status bar and right edge go off screen | reproduced | No |
| VC-02 | Medium | Dialogs wider or taller than the screen at 150 to 200 %, with OK and Cancel off screen | reproduced | No |
| VC-03 | Medium | ROE formation dialog: fields overlap and the last field is cut off at 150 to 200 % | reproduced | No |
| VC-04 | Medium | Startup data-fetch consent dialog cuts off its explanation at every size, scale and theme | reproduced | No |
| VC-05 | Medium | Error toasts disappear after 2.6 s and leave nothing in the status bar or the Log | reproduced | No |
| VC-06 | Medium | One transient edit sets off six error signals, opens the Problems panel and moves the field being typed in | reproduced | Decided: as recommended |
| VC-07 | Medium | No calm, low-light option: light theme is 93 % near-white, dark theme is 16:1 white-on-black | measured | Decided: as recommended |
| VC-08 | Low | Compact empty states cut off their own text (Trace and Inspector panels, Budgets) | reproduced | No |
| VC-09 | Low | Dark theme: single-series plots use the dimmest palette colour (3.2:1) | measured | Decided: as recommended |
| VC-10 | Low | Colour pairs drawn by the GUI but not in the contrast test: hovered warning icon, link on a selected row, disabled text, surface edges | measured | No |
| VC-11 | Low | Attitude gains show 16-digit numbers with a cut-off unit beside a 4-figure legend | reproduced | No |
| VC-12 | Low | Elided choices and status texts (Walker type, control law, space weather, run phase, run state at 150 %) | reproduced | No |
| VC-13 | Low | Budgets › Equipment fits four scrolling tables into a 1280 x 720 screen | reproduced | No |
| VC-14 | Low | "Reduce motion" covers only toast fades and does not follow the system setting | code reading | No |

Counts: 0 critical, 1 high, 6 medium, 7 low (14 findings). Three needed
Burki's decision: VC-06, VC-07 and VC-09. **Decided 2026-12-15 10:12 UTC:
Burki chose "All three as recommended"** (inline-only errors while
typing and no auto-open of Problems; a new Dim theme beside Light and
Dark; dark plot palette slots 1, 3, 5 and 7 raised to at least 4.5:1,
same order).

What is already good: the dark and light text tokens pass WCAG AA
wherever `tokens.CONTRAST_PAIRS` lists them. Nothing flashes. Motion is
short (120 to 180 ms), and the 3D View moves only when the user presses
Play or asks for it during a run. At 100 % on both screens no page or
dialog overlaps, and only the items below cut text.

## Findings

### VC-01 (High): at UI scale 150 % or more, the main window grows past the screen

- Where: the minimum sizes of the area pages. Results › 3D View's
  control row (`gui/mission_view_widget.py:438`) needs 1054 px, the
  Timeline's control row (`gui/event_timeline_widget.py:503`) 923 px,
  and Budgets › Equipment (`gui/budgets_area.py:555`) 449 px of height.
  The area stack (a `QStackedWidget`) takes the largest minimum of all
  its pages, and the main window is never smaller than that, whatever
  the screen.
- Confirmed: reproduced in all 8 combinations at 150 % and 200 %.
  Measured window sizes in logical pixels: 853 x 480 on the Home page
  (the screen), 969 x 559 once template 23 is open, 1104 x 559 after
  Results › 3D View, and 1259 x 671 with the Problems panel open.
  - 1280 x 720 at 150 %: the window becomes 1888 x 1006 px on a
    1280 x 720 screen.
  - 1920 x 1080 at 200 %: 2208 x 1118 px with the 3D View shown, and
    2518 x 1342 px with the Problems panel open.
  - By the same numbers, 1366 x 768 at 125 % (1093 x 614 logical) also
    overflows, by width once the 3D View is shown and by height with
    the Problems panel open.
  - At 100 % on both screens, and at 150 % on 1920 x 1080, the window
    fits.
- Evidence: `01_window_overflow_1920x1080_200pct_3d_view.png` and
  `02_window_overflow_1280x720_150pct_results.png`. The red area is off
  the screen. It holds the status bar (run state, "1 warning", frames),
  the search field and the right part of every page.
- User task: long working sessions with larger text, which is the HF-18
  use case and the reason the scale now goes to 200 %.
- Likely human error: the user does not see the status bar's run state
  or warning count, and cannot reach the search field, the Inspector or
  the bottom rows of a page.
- Consequence: missed warnings, or a stale or failed run taken as done.
  The user may also give up on the larger scale, and with it the
  comfort it was meant to bring.
- Proposed fix: let control rows wrap (`gui/flow_layout.py` exists) or
  move rarely used controls into an overflow menu. Put tall pages in a
  scroll area. Then make the minimum size of the whole window at most
  the available screen size: test it at 1280 x 720 at 150 % and at
  1920 x 1080 at 200 % with every area visited, as
  `tests/gui/test_dialogs_fit_the_screen.py` does for dialogs at 100 %.
  In Settings › Appearance, name the largest scale that fits this
  screen.

### VC-02 (Medium): dialogs wider or taller than the screen at 150 to 200 %

- Where: `gui/theme/dialogs.py:100-110` (`keep_on_screen` limits a
  dialog's height to the screen but keeps its width), with widths set
  in code at `gui/spacecraft_editor.py:660` (1046 px),
  `gui/help_dialog.py:540` (1200 px) and the minimum width of the
  phasing dialog (860 px). Two dialogs have a minimum height above the
  room the screen leaves: Walker (563 px) and ROE formation (544 px).
- Confirmed: reproduced. At 1280 x 720 at 150 % (853 x 480 logical),
  the spacecraft editor, the user manual and the phasing dialog are
  wider than the screen, and Walker and ROE are taller. At 1920 x 1080
  at 200 % (960 x 540), the spacecraft editor and the manual are wider,
  and Walker and ROE are taller. At 200 % on 1280 x 720 the spacecraft
  editor is 296 logical px tall, which leaves about 150 px for the form.
- Evidence: `03_dialog_spacecraft_1280x720_150pct.png` (OK and Cancel
  off the screen) and `04_dialog_roe_1920x1080_200pct.png`.
- User task: editing a spacecraft, adding a formation, reading the
  manual at a large text size.
- Likely human error: the user closes the dialog with Esc or the window
  close button, because OK cannot be seen.
- Consequence: edits are lost, or the user believes they were applied.
- Proposed fix: limit the width as well as the height to `room()`. Put
  the Walker and ROE forms in a scroll area. Extend
  `tests/gui/test_dialogs_fit_the_screen.py` to 150 % and 200 %.

### VC-03 (Medium): ROE formation dialog fields overlap and the last field is cut off

- Where: `gui/roe_formation_dialog.py` (the form's pages are a
  `QStackedWidget` at `:149` with no scroll area;
  `self.resize(self.sizeHint())` at `:204`).
- Confirmed: reproduced at 150 % and 200 % on both screens. Along-track,
  Radial half-size, Cross-track half-size and Phase overlap by 8 to 10
  px each, and the Phase field is cut in half. The overlap check found
  the same three overlaps in every 150 % and 200 % combination. The
  "Control law" choice is also elided ("Impulsive burns (planned with
  the J2 mo…").
- Evidence: `05_roe_overlap_150pct.png`.
- User task: setting up a passively safe formation.
- Likely human error: the user misreads which spin box belongs to which
  label, or types the phase into the cross-track field.
- Consequence: a formation set up with the wrong size or phase. The
  closest-approach line shows the result, but only if it is read.
- Proposed fix: put the form in a scroll area (as the propagation setup
  dialog does) and give the stacked page its minimum height.

### VC-04 (Medium): the startup data-fetch consent dialog cuts off its explanation

- Where: `gui/startup_fetch_dialog.py:239-246`. The word-wrapped label
  is limited to 420 px wide with no height for width, and the dialog
  opens at 173 px tall.
- Confirmed: reproduced in all 12 combinations. The label needs 64 px
  (four lines) and gets 48 px. The first line ("SpaceMissionStudio
  runs fully offline otherwise.") is cut at the top, and the last ("This
  requires internet access.") is cut at the bottom.
- Evidence: `06_startup_fetch_clipped_100pct.png` and
  `07_startup_fetch_clipped_150pct_dark.png`.
- User task: deciding at first start whether to let the app download
  data.
- Likely human error: the user agrees to, or refuses, network access
  without reading what it is for and that it needs the internet.
- Consequence: an uninformed consent decision. That matters for an app
  whose design rule is "offline". A refused fetch also leaves runs
  without support data.
- Proposed fix: no maximum width (or a minimum height for the label at
  that width), so that `theme/dialogs.fit` can size the dialog. Add the
  dialog to `test_dialogs_fit_the_screen.py`.

### VC-05 (Medium): error toasts disappear after 2.6 s and leave no trace

- Where: `gui/feedback.py:107` (`show_toast`, 2600 ms by default, does
  not log and does not write to the status bar). It is called directly
  with `kind="error"` at `gui/exports_page.py:269` (calculation report
  not written), `gui/results_widget.py:2447`, `:2451` and `:2499` (plot
  export failed), `gui/main_window.py:1823` (run not deleted),
  `gui/operations_editor.py:635` (operations not imported) and
  `gui/main_window_run.py:379` (SIL run options). Only `feedback.report`
  writes to the Log and the status bar.
- Confirmed: reproduced with `probes/probe_toasts.py`, which calls the
  real handler `ExportsPage._on_report_failed("Permission denied: …")`.
  The toast shows at 0.4 s and is gone at 3.2 s. The status bar is
  empty and the Log has no line about it.
- User task: exporting a calculation report or plots for a review.
- Likely human error: the user looks at the file manager or another
  screen during the export, misses the toast, and assumes the export
  worked.
- Consequence: an old report or no report is handed over, and nothing
  in the app shows that the export failed.
- Proposed fix: send every error and warning toast through
  `feedback.report`, so that it is logged and shown in the status bar.
  Keep error toasts until they are dismissed, or at least 10 s and
  paused while the mouse is over them. Consider a short notification
  history in the status bar. Add a test that every `show_toast(...,
  kind="error")` call site also logs.

### VC-06 (Medium, needs decision): one transient edit sets off six error signals and moves the field being typed in

- Where: `gui/main_window.py:1771-1772` (the Problems panel opens when
  a valid scenario becomes invalid) and `gui/scenario_editor.py:742`
  and `:900-920` (the page's problem banner is put above the form).
- Confirmed: reproduced with `probes/probe_problems.py` at 1280 x 720.
  On Spacecraft › Orbit / mass, I selected the name and pressed
  Backspace before typing a new one. Within a second:
  1. a red banner appeared at the top of the page;
  2. an inline message appeared under the field;
  3. the Problems panel opened (140 px) with the error;
  4. the tree showed red badges on three nodes;
  5. the top bar showed an error icon;
  6. the status bar showed "1 error".

  The banner pushed the Name field down by 34 px while it was being
  typed in, and the field moved back once the new name was typed. The
  Problems panel stayed open.
- Evidence: `09a_edit_before.png`, `09b_edit_name_cleared.png` and
  `09c_edit_name_retyped.png`.
- User task: editing names and values, all day long.
- Likely human error: the user clicks or types where the field was a
  moment ago. They also learn that red means "I am still typing", so a
  real error later gets the same glance.
- Consequence: misplaced input, a smaller work area until the panel is
  closed by hand, and alarm fatigue that weakens the error signal.
- Proposed fix (decision: this changes the G8 rule "an edit that makes
  a valid scenario invalid opens the Problems panel"): show an error of
  the field that has the focus only inline until the field loses focus
  or the user pauses for about 1 s. Then show the page banner and the
  counts. Do not open the Problems panel for an error the user is still
  typing in. Keep the banner's space reserved, or show it as an overlay,
  so the form does not move.
  Recommended: yes.

### VC-07 (Medium, needs decision): no calm, low-light option

- Where: `gui/theme/tokens.py` (`BRIEF`, the token table of
  `docs/ui/UI_OVERHAUL.md`, shared with SystemDesignStudio and
  HarnessDesignStudio).
- Confirmed: measured.
  - Light theme: the surface is pure white (#FFFFFF) and the canvas
    #F7F7F8. Over the first 49 screenshots at 1280 x 720 (every page
    and panel, and the first dialogs), 93 % of
    pixels have a relative luminance above 0.85 (mean 0.91). Body text
    is 17.8:1.
  - Dark theme: text #E7E9EC on #0B0D10 is 16.0:1, and 93 % of pixels
    are near black (luminance under 0.01). Such a high ratio of light
    text on near-black makes text appear to bleed (halation) for many
    readers with astigmatism. Dark UI guidance (for example Material's
    dark theme) keeps the background off black and the body text near
    87 % white for this reason.
  - Results › 3D View is black space in both themes, so in the light
    theme, moving between Plots and 3D View halves the mean screen
    luminance (0.92 to 0.41).
  - There is no theme in between, and none that follows the time of day.
- Evidence: `13_light_results_overview_1920.png`,
  `14_dark_results_overview_1920.png` and
  `15_light_3d_view_luminance_jump.png`.
- User task: long sessions in a dim office or at night, which are
  typical during operations or a campaign.
- Likely human error: eye strain and fatigue, then slower reading and
  misread numbers late in a session.
- Consequence: errors in values read from screens and plots, and less
  willingness to keep the app open.
- Proposed fix (decision: a new theme, or token changes against the
  shared brief): add a third, "Dim" theme. For example, canvas #1B1E23,
  surface #212429, text #CDD1D7 (about 11:1), secondary text at least
  4.5:1, and the status and chart colours re-checked by the existing
  contrast and palette tests. Optionally soften the light theme's
  surface to an off-white (#FBFBFC or similar), keeping every
  `CONTRAST_PAIRS` entry. Recommended: add Dim, and leave Light and Dark
  as they are, so no existing look changes.

### VC-08 (Low): compact empty states cut off their own text

- Where: `gui/widgets.py:1116-1117`. A compact `EmptyState` gets a
  `Maximum` vertical size policy, so its word-wrapped text keeps the
  height of its size hint, not the height it needs at the panel's
  width.
- Confirmed: reproduced. When the first Show calculation opens the Trace
  panel at 1280 x 720 (277 px wide), it reads "…each input with its
  unit and source, and the" and the last line is cut off, with plenty of
  empty space below. The Inspector's "Select a field to see its value,
  allowed range and help here." and Budgets' "An item without a power
  mode is in the mass budget only." are cut the same way when their
  panel is narrower.
- Evidence: `08_trace_empty_state_clipped_1280x720.png`.
- User task: learning how to trace a number.
- Likely human error: the user does not learn where the standard
  behind a number is shown.
- Consequence: small. The panel's purpose is less clear.
- Proposed fix: `Preferred` vertical policy and a height-for-width
  layout, or set the label's minimum height from `heightForWidth` on
  resize. Add a test that the empty states of the three panels show all
  their lines at 240 px.

### VC-09 (Low, needs decision): dark theme draws single-series plots in its dimmest colour

- Where: `gui/theme/palettes.py`, `CATEGORICAL["dark"]`. Slot 1, #5B4AEA,
  is 3.18:1 on the plot surface #111418. Slots 3 and 7 are 3.10 and
  3.14, while slots 2, 4 and 6 are 5.6 to 6.4.
- Confirmed: measured. Seen on Results › Plots (Link Margin, one
  series): a thin, saturated blue-violet line on near-black.
- Evidence: `12_dark_plot_first_series.png`.
- User task: reading values off plots for long periods in the dark
  theme.
- Likely human error: misreading peaks and crossings. Saturated
  short-wavelength lines on black also blur (chromatic aberration).
- Consequence: slower and less exact plot reading. It still passes the
  3:1 minimum.
- Proposed fix (decision: the palette is validated for colour-vision
  deficiency, and its order is part of the design): raise slots 1, 3, 5
  and 7 of the dark palette to at least 4.5:1, keeping their hues, and
  re-run the palette tests. Alternatively, start dark plots at the
  brightest slot. Recommended: the first option, because the slot order
  stays the same in both themes.

### VC-10 (Low): colour pairs the GUI draws that the contrast test does not check

- Where: `gui/theme/tokens.py` (`CONTRAST_PAIRS`).
- Confirmed: measured from the tokens.
  - Light: a warning icon (`status.caution`) on a hovered row
    (`bg.hover`) is 2.86:1. Tables have row hover (design rule), so the
    Problems table draws this pair when the mouse is over a warning row
    (code reading).
  - Light: a link (`text.link`) on a selected row (`bg.selected`) is
    4.49:1.
  - Disabled text is 2.41:1 (light) and 3.15:1 (dark). WCAG does not
    require more, but a disabled Run or Export is hard to read, and so
    is the reason it is disabled.
  - Light canvas against surface is 1.07:1, and `border.subtle` against
    the surface is 1.18 to 1.26:1. On many laptop and office screens the
    areas run together.
- User task: scanning the Problems table and finding which commands are
  available.
- Likely human error: a warning row is overlooked while the mouse is
  over it. A disabled command is taken as missing.
- Consequence: small.
- Proposed fix: add these pairs to `CONTRAST_PAIRS` and adjust
  `ADJUSTED` (for example `status.caution` light to about #B07A00).
  Raise `DISABLED_SHARE` so disabled text is at least 3:1 in light.

### VC-11 (Low): attitude gains show 16-digit numbers with a cut-off unit

- Where: `gui/spacecraft_editor.py:2382-2385` (`_show_default_gains`
  puts the full float into the unticked fields).
- Confirmed: reproduced on Spacecraft › Attitude control at every size.
  The legend shows "Attitude gain K 0.07389 N·m", and the field beside
  it shows "0.07388888888888889 N·r" with its unit cut off. Rate gain P
  shows the same problem.
- Evidence: `10_attitude_gains_raw_floats.png`.
- User task: checking the controller gains.
- Likely human error: the field and the legend are taken for two
  different values. The precision also suggests the value is exact.
- Consequence: visual noise, against the design rule of consistent
  significant figures.
- Proposed fix: round to the field's decimals (or 4 significant
  figures) for display only, and keep the exact value for the run.

### VC-12 (Low): elided choices and status texts

- Confirmed: reproduced.
  - Walker dialog type choice: "Walker-Delta (planes spread over 360°,
    e.g. GPS)" needs 334 px and has 319. See
    `17_walker_combo_elided.png`.
  - Propagation setup: "Nominal: MSFC 50th percentile (AD10 end of
    life)" needs 333 px and has 320.
  - ROE dialog: "Control law" at 150 % (see VC-03).
  - Home "All categories" at 150 %.
  - Status bar during a run: "Step 1 of 5: Propagate until smallsat-1's
    next pass over berlin-gs starts" needs 431 px and has 320.
  - Top bar: at 1280 x 720 at 100 %, "Unchanged · Run 1 at 09:20 UTC,
    done, 7.1 s · from template 23" ends at "done, 7.1 …". At 150 % on
    1280 x 720 it shows only "Unchanged · Run …". The status bar's chip
    still shows the run state, so HF-17 has not come back, but the top
    bar's copy is gone. See `16_topbar_state_elided_150pct.png`.
- Where: `gui/constellation_dialog.py:59`,
  `gui/propagation_setup_dialog.py:599`, `gui/app_shell.py:139` (the run
  phase label), and the top bar detail in `gui/main_window.py`.
- User task: choosing an option, following a run.
- Likely human error: two options with the same beginning are mixed up.
- Consequence: small.
- Proposed fix: choice fields as wide as their longest entry (up to
  `FIELD_WIDTH["choice"]`, with the full text in the popup). Shorter
  labels, such as "Walker-Delta (planes over 360°)". Put the top bar's
  run state first, before "Unchanged".

### VC-13 (Low): Budgets › Equipment fits four scrolling tables into 1280 x 720

- Where: `gui/budgets_area.py:555` (`EquipmentPage`).
- Confirmed: reproduced at 1280 x 720 at 100 %. The page shows the
  equipment list (7 of 14 rows), then "Power modes", "System modes" and
  "Power settings" side by side. That makes four scroll regions, "System
  modes" scrolls sideways with a cut-off column, and "Power settings"
  cuts off its last visible row. The same "Synthetic example value; not
  from a data sheet or a standard." fills every Mass source cell.
- Evidence: `11_budgets_equipment_1280x720.png`.
- User task: building a power budget.
- Likely human error: editing the wrong table, or missing a column that
  is scrolled out of view.
- Consequence: an incomplete power mode table, and tiring scanning.
- Proposed fix: put the three lower tables behind tabs (or show one at a
  time for the selected item). Show a repeated source once as a note
  above the table instead of in every row.

### VC-14 (Low): "Reduce motion" covers only toast fades

- Where: `gui/theme/apply.py:101-103` and `gui/feedback.py:141`.
- Confirmed: code reading. The setting turns off only the toast fade
  (150 ms). It does not follow the system's own setting (Windows "Show
  animations", GNOME "enable-animations", macOS "Reduce motion"), and the
  indeterminate progress bars (`gui/app_shell.py:164` and
  `gui/startup_fetch_dialog.py:412`) keep animating while the option is
  on.
- User task: long sessions for users sensitive to motion.
- Likely human error: none directly. Steady peripheral motion during
  long runs adds to fatigue.
- Consequence: small.
- Proposed fix: default the setting from the system's preference when
  the user has not set it. With it on, show a determinate or static
  busy indicator.

## Checked with nothing to report

- Flashing: nothing changes luminance more than three times a second.
  Toast fades are 150 ms. The 3D View moves only during playback or a
  live run the user asked to watch, and plots are not animated (design
  rule; live plots redraw as data arrives, without transitions).
- Overlaps on pages: none at any size or scale. The only overlaps
  found are in the ROE dialog (VC-03).
- Tab bars: no elided or hidden tabs at 1280 x 720 or 1920 x 1080 at
  100 %.
- The 1440 px Inspector rule (UI-06): at 1280 x 720 the Inspector starts
  hidden, and Ctrl+I opens it at 277 px.
