# Visual sweep of the whole GUI (December 2026)

Asked by Burki on 2026-12-15: screenshot every window, page, tab, dialog,
popup, menu, tooltip and state of SpaceMissionStudio, look for overlaps,
cut-off text, glitches and graphical mishaps, then fix all of them.
Linux only (Burki, 2026-12-15 10:41). The screenshots and the probe
scripts are kept with the project's files (`audit/visual-sweep-2026-12/`),
not in the repository.

- **Build:** `develop` at 7fb5fe2 (the 2.27.0 release, with the visual
  comfort fixes of PR #452), Python 3.14, PySide6 from
  `packaging/constraints.txt`, Basilisk 2.12.0, support data fetched.
- **How:** Qt's offscreen platform with a fixed screen
  (`QT_QPA_PLATFORM=offscreen:configfile=...`), one process per look, each
  with its own HOME. The probe (`visual-sweep-2026-12/probes/sweep.py`)
  opens template 23 and visits: Home (empty, a template picked, the
  reference-data card), every area without a scenario, every Scenario tree
  node, every area and every tab at every nesting level, each scroll page
  of every page that scrolls, the three panels, the menu bar and each of
  its menus and submenus, every button menu and context menu, every
  command of the command palette that opens something (file dialogs,
  dialogs, windows, pages), the palette with queries, every dialog class
  (with its tabs and scroll pages), all 24 template wizards, a run (while
  running, finished), all of the above again after the run, then states
  (unsaved, invalid field, Problems, JSON view, JSON refused, two runs
  compared). Each shot is checked automatically for cut-off text, elided
  tabs and headers, cells whose text does not fit, choice fields that are
  empty or elided, floating-point noise in shown numbers, widgets outside
  their parent and overlapping siblings; then I looked at the shots.
  `tipsweep.py` renders every tooltip of five templates (930 texts).
- **Looks covered:** Light 1440 x 900 (527 shots), Dark 1440 x 900 (527),
  Dim 1440 x 900 (188), Light 1280 x 720 (545), Light 1920 x 1080 at
  150 % (about 500), and the 930 tooltips. About 2,300 images in all.
- **Not covered:** the 3D globe itself: the offscreen platform has no
  WebGL, so the globe is black in every shot (VS-17). Native file dialogs
  (Qt's own dialog is shown offscreen). Windows and macOS (Linux only, as
  asked).

## Summary

17 findings: 1 high, 4 medium, 12 low. Most of the visual comfort fixes
hold: no dialog grows past the screen, no tab is elided, and the
automatic checks found no cut label in the scenario forms at any of the
five looks. What is left is one
layout leak in Results, number formatting in two spacecraft tables,
tooltip widths, and small glitches.

| ID | Severity | Where | What | Status |
|----|----------|-------|------|--------|
| VS-01 | High | Results (all tabs) | After a run the 3D View bar needs 1054 px, so every Results tab scrolls sideways and cuts its right edge when the Inspector is open | Fixed (PR pending) |
| VS-02 | Medium | Scenario › Spacecraft › Orbit / mass, Surface facets | `0.6400000000000001` drawn over the next column; numbers left-aligned | Fixed (PR pending) |
| VS-03 | Medium | Scenario › Spacecraft › Orbit / mass, Initial body rate | 18-digit values (`0.057295779513082325°/s`) in 92 px fields: value and unit cut | Fixed (PR pending) |
| VS-04 | Medium | Tooltips everywhere | 105 of 930 tooltips are one line as wide as the screen | Fixed (PR pending) |
| VS-05 | Medium | Run › Thermal, Results › Thermal, Thermal › Analysis | Blank Spacecraft choice when no spacecraft has a thermal model | Fixed (PR pending) |
| VS-06 | Low | Results › 3D View | Empty camera choice in the bar before the first run | Fixed (PR pending) |
| VS-07 | Low | Every area page that scrolls both ways | Dark "┌" mark in the corner between the two scroll bars | Fixed (PR pending) |
| VS-08 | Low | Software › SIL runs | Two empty states at once | Fixed (PR pending) |
| VS-09 | Low | Settings › Firmware | Two "Find Compilers" buttons | Fixed (PR pending) |
| VS-10 | Low | Device editor dialog | "Start from a real device" heading far above its choice; empty column | Fixed (PR pending) |
| VS-11 | Low | Budgets tables | Columns as wide as their text: neighbouring cells touch | Fixed (PR pending) |
| VS-12 | Low | Timeline | Colour swatch glued to its check box | Fixed (PR pending) |
| VS-13 | Low | Run mode menu | Monte Carlo has an icon in the check column, the others none | Fixed (PR pending) |
| VS-14 | Low | Scenario › General | Simulation mode choice elided although the row has room | Fixed (PR pending) |
| VS-15 | Low | Export Project dialog | 560 px dialog: path fields show the end of the path, first letter cut | Fixed (PR pending) |
| VS-16 | Low | ROE formation dialog at 150 % | Closing note pushed far below the form | Fixed (PR pending) |
| VS-17 | Low | Results › 3D View (offscreen only) | Browser scroll bar beside the globe, white in Dark | Fixed (PR pending) |

## Findings

### VS-01 High: Results tabs scroll sideways and lose their right edge after a run

- **Where:** `spacemissionstudio/gui/mission_view_widget.py:438-527`
  (the 3D View bar: Play, Live, slider, time, speed, Globe/Map/Both,
  Colours, camera, Show, in one `QHBoxLayout`), which sets the minimum
  of `TabWidget#resultsViews` (`main_window.py`) for every tab.
- **What:** after a run fills the bar, `MissionViewWidget` has a minimum
  width of 1054 px. A `QTabWidget` takes the largest minimum of its pages,
  so all seven Results tabs need 1058 px. With the Inspector open the
  Results page has 1041 px at 1440 x 900 and 936-946 px at 1280 x 720:
  Overview, Plots, 3D View, Dashboard, Output, Thermal and Compare all get
  a sideways scroll bar, and their right edge is cut: the camera choice
  reads "Whole or" with no ellipsis, Show and the pop-out button are off
  the screen, the map legend is cut ("small", "flown", "still t"), the
  Compare empty state's sentence stops at "earlier sessions sh". VC-01
  measured this bar at 1054 px; PR #452 made the model editor's bar wrap
  (VC-15) but not this one.
- **Confirmed:** reproduced. `probes/overflow.py` (template 23, a run, the
  Inspector shown) prints for each tab "page scrolls sideways: viewport
  1041 content 1058" at 1440 x 900 and "viewport 936 content 1058" at
  1280 x 720; without the Inspector nothing scrolls. Screenshots
  VS-01a/b/c.
- **Proposed fix:** put the 3D View bar in the app's `FlowLayout` (as
  VC-15 did for the model view bar), so it wraps to a second line when
  narrow, and give the camera choice the app's `ComboBox` (ellipsis).
  Test: after a run, `results_views.minimumSizeHint().width()` stays at
  or below the Results page width at 1280 x 720 with the Inspector open.
- **Fixed:** `_TwoGroupBar`: the view choices go on a second row when the page is narrow; least width 601 px (was 1054). Test: no Results page scrolls sideways at 1280 x 720 with the Inspector open.

### VS-02 Medium: facet table shows floating-point noise over the next column

- **Where:** `spacemissionstudio/gui/facet_editor.py:106-112`
  (`_number_text`, `repr`) and `:115-127` (`FacetTableWidget`:
  `set_table_look(self.table)` without numeric columns).
- **What:** template 23's bus facets show `0.6400000000000001` in Area
  [m^2], drawn into the Normal x column with no gap. All numbers are
  left-aligned (design rule 4: numbers right-aligned).
- **Confirmed:** reproduced; the automatic check flags `float_noise` in
  cells 4,1 and 5,1 in every look. Screenshot VS-02.
- **Proposed fix:** show each number with at most 12 significant digits
  (`format(value, ".12g")`, which reads `0.64`) while the cell keeps the
  exact value as its data, so an open-and-OK still saves every digit;
  right-align the numeric columns. The saved file stays byte-identical
  unless the user edits the cell. Test: a facet of area
  0.6400000000000001 shows "0.64" and `to_list()` returns the exact value.
- **Fixed:** cells show 12 significant digits, right-aligned, headers `Normal x [-]`; the exact value is kept as item data and saved while the cell is unedited.

### VS-03 Medium: initial body rate fields cut their value and unit

- **Where:** `spacemissionstudio/gui/spacecraft_editor.py:864`
  (`omega1..3`, `_spin(..., decimals=4)`), `:890` (the row label, which
  also says "[deg/s]") and `:3272` (`_hbox`).
- **What:** the rate is saved in rad/s and shown in °/s, so 0.001 rad/s
  shows `0.057295779513082325°/s` (the field keeps every digit on
  purpose). The three fields are 92 px wide; the text needs 183-191 px,
  so the start of the number and the unit are hidden. The unit is written
  twice, in the label ("[deg/s]") and in the field ("°/s").
- **Confirmed:** reproduced in all five looks (`field_text_hidden`,
  `float_noise`). Screenshot VS-03.
- **Proposed fix:** let the three fields share the row's width (stretch
  in `_hbox` for these rows) so the full text shows; drop "[deg/s]" from
  the label because the fields carry the unit. No value changes.
- **Fixed:** the initial attitude group puts its fields under their labels and the rate fields may be 224 px wide; the text fits at the dialog's default 879 px and at 650 px. The label already shows no unit on develop (`finish_form` moves it into the fields), so it is unchanged.

### VS-04 Medium: tooltips wrap at three different widths, some as wide as the screen

- **Where:** every `setToolTip` with plain text; Qt wraps a tooltip only
  when its text looks like rich text, so a long plain sentence becomes one
  line up to the screen's width.
- **What:** of 930 tooltips, 105 render as one line 900-1440 px wide (the
  widest touches both edges of a 1440 px screen), while rich-text ones
  wrap at about 330 px and others at about 640 px. A screen-wide line is
  hard to read and covers the whole window.
- **Confirmed:** reproduced with `probes/tipsweep.py` (the real
  `QToolTip`, `objectName() == "qtooltip_label"`). Screenshots VS-04a/b.
- **Proposed fix:** one application event filter in `gui/theme/apply.py`
  that, for a ToolTip event whose text is plain and longer than about 80
  characters, shows it as rich text (escaped, line breaks kept) so Qt
  wraps it, with one maximum width from the theme. Test: a 200-character
  plain tooltip renders no wider than that width.
- **Fixed:** `theme/tooltips.py`: the style's polish watches Qt's tooltip label and shows a plain text over 80 characters as escaped rich text, so it wraps at about 80 average characters. Test in `test_theme.py` fails before the fix.

### VS-05 Medium: blank Spacecraft choice on the thermal pages

- **Where:** `spacemissionstudio/gui/thermal_widget.py:432-436` and
  `:926-940` (`set_run`, `set_scenario`, `_names` at `:985`).
- **What:** on Run › Thermal, Results › Thermal and all seven Thermal ›
  Analysis pages, a scenario with no thermal model (template 23) shows an
  empty, enabled Spacecraft choice with nothing in it, beside a disabled
  Solve. It reads like a broken field; the empty state below already says
  what to do.
- **Confirmed:** reproduced (`combo_empty`, 9 pages in each look).
  Screenshot VS-05.
- **Proposed fix:** placeholder "No thermal model" and the choice disabled
  while it is empty. Test: with template 23 the choice is disabled and
  shows the placeholder.
- **Fixed:** placeholder "No run yet" or "No thermal model", the choice off while empty. Test in `test_thermal_solve_current_model.py`.

### VS-06 Low: empty camera choice before the first run

- **Where:** `spacemissionstudio/gui/mission_view_widget.py:492-498`;
  filled only in `:842-845` when a scene arrives.
- **What:** before a run the 3D View bar shows a blank choice after
  "Model colours".
- **Confirmed:** reproduced (screenshot VS-06).
- **Proposed fix:** disable it with a placeholder ("Camera") until a scene
  fills it.
- **Fixed:** placeholder "Camera" until a run is shown; the first view is selected when the list fills.

### VS-07 Low: dark corner mark between two scroll bars

- **Where:** `spacemissionstudio/gui/shell.py:298` (`PageScroll`) and the
  style sheet `gui/theme/qss.py:512-523` (scroll bars; no rule for the
  corner).
- **What:** when an area page scrolls both ways (VS-01), the corner
  between the scroll bars shows a dark "┌" mark from the base style.
- **Confirmed:** reproduced; `childAt` at that point is the `PageScroll`
  itself. Screenshot VS-07.
- **Proposed fix:** `QAbstractScrollArea::corner { background:
  transparent; border: none; }` in the style sheet.
- **Fixed:** `QAbstractScrollArea::corner { background: transparent; border: none; }`.

### VS-08 Low: Software › SIL runs shows two empty states

- **Where:** `spacemissionstudio/gui/software_workspace.py:113` (table
  empty state) and `sil_comparison_widget.py:123` (title "No SIL run
  yet" with a disabled "Save report...").
- **What:** "No SIL run in this session yet." and, below, "No SIL run
  yet" with a greyed button: two messages for one fact.
- **Confirmed:** reproduced (screenshot VS-08).
- **Proposed fix:** hide the comparison panel while the run list is empty.
- **Fixed:** the comparison panel is hidden until the first SIL run is listed.

### VS-09 Low: two "Find Compilers" buttons in Settings › Firmware

- **Where:** `spacemissionstudio/gui/settings_page.py:499` (the form's
  button) and `:508-509` (the table's empty state with the action "Find
  Compilers").
- **What:** the same button twice, one above the other.
- **Confirmed:** reproduced (screenshot VS-09).
- **Proposed fix:** the empty state without its own button (the form's
  button stays; the text already names it).
- **Fixed:** the compilers table's empty state has no button of its own.

### VS-10 Low: device editor dialog leaves a gap under "Start from a real device"

- **Where:** `spacemissionstudio/gui/sensor_actuator_editor.py:525-562`
  (catalog column, fixed 340 px; the card's scroll area takes the stretch
  even while hidden).
- **What:** the heading sits at the top of the left column and its choice
  and button at the bottom, about 150 px lower, with nothing between them.
- **Confirmed:** reproduced at 1280 x 720 (screenshot VS-10).
- **Proposed fix:** keep the choice and button right under the heading;
  put the stretch after the card, not on it, while no device is picked.
- **Fixed:** a stretch after the device card takes the room while no device is picked.

### VS-11 Low: Budgets tables, neighbouring cells touch

- **Where:** `spacemissionstudio/gui/budgets_area.py:360`
  (`EditableTable`, columns resized to their contents).
- **What:** a column is exactly as wide as its widest text, so "platform"
  (Bus) runs into "released" (Maturity) with one or two pixels between.
- **Confirmed:** reproduced (`cell_clipped`, screenshot VS-11).
- **Proposed fix:** add the theme's cell padding (`SPACE["md"]`) to each
  content-sized column.
- **Fixed:** content-sized columns get `SPACE["md"]` (12 px) more.

### VS-12 Low: Timeline colour swatches glued to their check boxes

- **Where:** `spacemissionstudio/gui/event_timeline_widget.py:505-511`
  (`set_role(box, series=...)`) and the swatch rule in `theme/qss.py`.
- **What:** the coloured bar sits flush against the check box's
  indicator.
- **Confirmed:** reproduced (screenshot VS-12).
- **Proposed fix:** a 4 px gap between swatch and indicator in the rule.
- **Fixed:** swatch padding 8 px (was 4 px).

### VS-13 Low: Run mode menu, one icon in the check column

- **Where:** `spacemissionstudio/gui/main_window.py:706-723`
  (`run_mode_menu`; only Monte Carlo has an icon).
- **What:** Single run shows a check mark, Monte Carlo a dice icon in the
  same column, SIL nothing. With an icon, Qt draws a checked Monte Carlo
  as a framed icon, not a check mark (code reading).
- **Confirmed:** screenshot VS-13 (Single run chosen); the checked Monte
  Carlo look is code reading only.
- **Proposed fix:** no icon on the three exclusive mode actions in this
  menu, so all three show the same check mark.
- **Fixed:** the three run mode actions hide their icons in the menu; the command palette keeps them.

### VS-14 Low: Simulation mode choice elided with room to spare

- **Where:** `spacemissionstudio/gui/scenario_editor.py:327-331` and the
  choice width cap `widgets.py:627` (`CHOICE_FIELD_MAX_WIDTH_PX`, UI-26).
- **What:** "Full attitude (sensors, actuators, FSW, po…" on the General
  page, where the Name field beside it is 1.7 times wider.
- **Confirmed:** reproduced (screenshot VS-14).
- **Proposed fix:** let this one field be as wide as its longest entry
  (`setMaximumWidth` from its size hint).
- **Fixed:** the simulation mode choice may be as wide as its longest entry.

### VS-15 Low: Export Project dialog path fields

- **Where:** `spacemissionstudio/gui/project_file_dialogs.py:126-160`.
- **What:** the dialog opens 560 px wide; the two path fields show the
  end of the path with its first letter cut ("cemissionstudio/...").
- **Confirmed:** reproduced (screenshot VS-15).
- **Proposed fix:** a minimum width for the path fields (about 480 px) and
  the cursor at the start of the text, with the full path as tooltip.
- **Fixed:** path fields at least 480 px wide, showing the start of the path, with the full path as tooltip.

### VS-16 Low: ROE formation dialog note far below the form at 150 %

- **Where:** `spacemissionstudio/gui/roe_formation_dialog.py:198`
  (`body_layout.addStretch(1)` before the note).
- **What:** at 150 % on 1920 x 1080 the note "Closest approach, radial and
  cross-track: ... passively safe." sits about 400 px under the last
  field.
- **Confirmed:** reproduced (screenshot VS-16).
- **Proposed fix:** the note right under the form, the stretch after it.
- **Fixed:** `widgets.CurrentPageStack` (other pages hidden): a `QStackedWidget` asked every page for its height for a width whatever its size policy. The note now sits 6 px under the fields.

### VS-17 Low: browser scroll bar beside the 3D globe (not confirmed)

- **Where:** `spacemissionstudio/gui/assets/mission_view/mission_view.html`
  (no `overflow` before `MV.setStyle` runs).
- **What:** offscreen, with no WebGL, the 3D globe is black and the page
  shows Chromium's own scroll bar, white in the Dark theme. The theme's
  CSS hides the overflow once `MV.setStyle` runs; offscreen it seems not
  to run.
- **Confirmed:** not confirmed: seen only on the offscreen platform without
  WebGL. Needs a look on a real Linux desktop.
- **Proposed fix:** `html, body { overflow: hidden }` in the page itself,
  so the page never shows a scroll bar before or without the theme.

## Checked and found fine

Home, every scenario page of template 23, Budgets, Timeline,
Exports, Thermal model page, Software projects, Settings, all menus and
submenus of the menu bar in Light and Dark, the command palette, About,
Licences, Manual, Propagation setup, Spacecraft editor (all tabs),
Ground station, Dispersion, Walker, Phasing, SIL run, Start-up fetch, Box
facets, OBJ import, sequence step, 3D model editor (all tabs), Link budget,
all 24 template wizards: no cut text, overlaps or elided tabs found. Dark
and Dim: no hard-coded light surfaces found except VS-17.
- **Fixed:** `html, body { overflow: hidden }` in the page itself (not confirmable offscreen).
