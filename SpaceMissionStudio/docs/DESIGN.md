# SpaceMissionStudio design system

The reference for how the app looks and behaves: its colour tokens, type,
layout, components, message and feedback patterns, and keyboard model.
It describes what the code does today. Where a rule is checked by a test,
the test is named; where the app falls short of `docs/ux-standard.md`,
the gap is listed under [Known gaps](#known-gaps) rather than glossed
over.

- **Standard:** `docs/ux-standard.md` (the goals).
- **Audit:** `docs/ux-audit.md` (the findings and each iteration's changes).
- **Brief:** `docs/ui/UI_OVERHAUL.md` (the design language this follows)
  and `docs/ui/UI_OVERHAUL_PLAN.md` (its milestones).
- **Single source of truth:** the theme package
  `spacemissionstudio/gui/theme/`. Its tokens generate the application
  style sheet, the `QPalette`, the Plotly template, the chart palette and
  the icon tints. No widget picks a colour, a font or a size of its own.
- **Decisions:** `docs/DECISIONS.md`; licences: `docs/THIRD_PARTY_ASSETS.md`.

This replaces the Carbon-based system of 1.0 and 1.1 (IBM Carbon g10/g100
colours and IBM Plex), which stays in git history.

## Contents

1. [Foundations](#foundations): colour, status colours, data colours,
   type, layout, icons
2. [Components](#components)
3. [Patterns](#patterns): messages, feedback, keyboard, themes, long
   operations, empty states, views in their own windows
4. [Rules for new code](#rules-for-new-code)
5. [Checking a change](#checking-a-change)
6. [Known gaps](#known-gaps)

## Foundations

### Colour

Calm, neutral surfaces with one accent; colour only where it means
something. The tokens are the brief's table, the same in
SpaceMissionStudio, SystemDesignStudio and HarnessDesignStudio
(`theme/tokens.py`, `BRIEF`). Values changed to pass WCAG 2.2 AA are in
`tokens.ADJUSTED` and in `docs/DECISIONS.md`; everything else is derived
from the table (`tokens.tokens(mode)`).

- **Accent:** the primary action, the selection and the focus ring only.
  **One accent button per view** (UI audit B2): the top bar's Run, while
  a run can start. A page's own buttons are secondary (the Run area's
  Run, Check, Estimate, the empty states' Run and Add, Bring back). Two
  exceptions, both while Run cannot start because no scenario is open:
  Home's Open template and the work areas' New scenario. A disabled Run
  is grey, so such a view has no second accent
  (`tests/gui/test_primary_action.py` walks every area, tab and Scenario
  page).
- **Surfaces, not lines:** areas differ by background (canvas, surface,
  raised) and spacing; borders are 1 px and subtle, for inputs, table
  headers, panels and splitters. Group boxes have no frame: their title
  is a heading.
- **Themes:** light and dark, following the system by default, and dim
  (a calm low-light theme, chosen by hand; audit 2026-12 VC-07), switched
  live (**Settings › Appearance**).

| Token | Light | Dark | Dim | Use |
|---|---|---|---|---|
| `bg.canvas` | `#F7F7F8` | `#0B0D10` | `#1B1E23` | window background (the brief) |
| `bg.surface` | `#FFFFFF` | `#111418` | `#212429` | lists, tables, cards, plots (the brief) |
| `bg.raised` | `#FFFFFF` | `#171B21` | `#272B31` | menus, popups, tooltips (the brief; light: plus a border, Qt draws no shadows) |
| `bg.hover` | `#F0F1F3` | `#1D222A` | `#2D3239` | hovered rows and controls (the brief) |
| `border.subtle` | `#E4E5E9` | `#222832` | `#353B44` | panel and table edges, splitters (the brief) |
| `border.strong` | `#D0D3D9` | `#2E3540` | `#434A55` | input borders, check boxes (the brief) |
| `text.primary` | `#16181D` | `#E7E9EC` | `#CDD1D7` | body text (the brief) |
| `text.secondary` | `#50565F` | `#A1A8B3` | `#A7AEB8` | hints, labels, axis text (the brief) |
| `text.muted` | `#666D77` | `#868E9A` | `#9AA1AC` | placeholders, the off status (the brief; adjusted, see DECISIONS) |
| `accent` | `#2563EB` | `#4C8DFF` | `#6FA0F7` | the primary action, selection and focus only (the brief) |
| `bg.selected` | `#E9EFFD` | `#1A273D` | `#2D384A` | selected rows: the accent at 10 % (light) or 16 % (dark) over bg.surface |
| `bg.field` | `#FFFFFF` | `#111418` | `#212429` | inputs: bg.surface |
| `bg.picture` | `#FFFFFF` | `#44474B` | `#43474C` | the ground under a satellite's picture: text.primary over bg.surface (24 % dark, 20 % dim), so that near-black solar arrays show (LK-10) |
| `border.focus` | `#2563EB` | `#4C8DFF` | `#6FA0F7` | the 2 px focus ring: the accent |
| `border.control` | `#88898C` | `#6B6D71` | `#797C82` | the border of a field, a check box and a radio button: text.primary over the surface (51 % light, 42 % dark), 3:1 against every background a control sits on (WCAG 1.4.11; audit G7) |
| `text.disabled` | `#88898C` | `#6B6D71` | `#797C82` | disabled text: text.primary at 38 % |
| `text.on_accent` | `#FFFFFF` | `#0B0D10` | `#1B1E23` | text on the accent fill (dark: the canvas, white is 3.2:1) |
| `text.link` | `#2461E9` | `#4C8DFF` | `#6FA0F7` | links: the accent |
| `accent.hover` | `#2159D4` | `#5E98FF` | `#7DAAF8` | primary button hover |
| `accent.pressed` | `#1E4FBC` | `#70A4FF` | `#8CB3F9` | primary button pressed |
| `accent.soft` | `#CFDDFB` | `#253D67` | `#3C4E6F` | text selection in fields |
| `status.critical` | `#F94749` | `#FF4D4F` | `#FF4D4F` | critical: icons and indicators (3:1) |
| `status.critical.text` | `#D9053F` | `#FF4D4F` | `#FF817A` | critical: words (4.5:1) |
| `status.critical.soft` | `#FFF2F2` | `#371D21` | `#452B2F` | critical: tinted background |
| `status.serious` | `#DB690E` | `#FF8A3D` | `#FF8A3D` | serious: icons and indicators (3:1) |
| `status.serious.text` | `#B64B02` | `#FF8A3D` | `#FF8A3D` | serious: words (4.5:1) |
| `status.serious.soft` | `#FCF4EE` | `#37271E` | `#45342C` | serious: tinted background |
| `status.caution` | `#B57E03` | `#F5B83D` | `#F5B83D` | caution: icons and indicators (3:1) |
| `status.caution.text` | `#956102` | `#F5B83D` | `#F5B83D` | caution: words (4.5:1) |
| `status.caution.soft` | `#FAF6ED` | `#352E1E` | `#433C2C` | caution: tinted background |
| `status.normal` | `#069E5B` | `#3DD68C` | `#3DD68C` | normal: icons and indicators (3:1) |
| `status.normal.text` | `#037D3D` | `#3DD68C` | `#3DD68C` | normal: words (4.5:1) |
| `status.normal.soft` | `#EEF8F4` | `#18332B` | `#254039` | normal: tinted background |
| `status.standby` | `#2E90CF` | `#56B4F5` | `#56B4F5` | standby: icons and indicators (3:1) |
| `status.standby.text` | `#0572AC` | `#56B4F5` | `#56B4F5` | standby: words (4.5:1) |
| `status.standby.soft` | `#F0F7FC` | `#1C2E3B` | `#293B4A` | standby: tinted background |
| `status.off` | `#666D77` | `#868E9A` | `#9AA1AC` | off: icons and indicators (3:1) |
| `status.off.text` | `#666D77` | `#868E9A` | `#9AA1AC` | off: words (4.5:1) |
| `status.off.soft` | `#F0F1F3` | `#1D222A` | `#2D3239` | off: tinted background |
| `code.key` | `#2461E9` | `#4C8DFF` | `#6FA0F7` | the JSON page: a key (text.link) |
| `code.string` | `#037D3D` | `#3DD68C` | `#3DD68C` | the JSON page: a string value (status.normal.text) |
| `code.number` | `#B64B02` | `#FF8A3D` | `#FF8A3D` | the JSON page: a number (status.serious.text) |
| `code.literal` | `#0572AC` | `#56B4F5` | `#56B4F5` | the JSON page: true, false, null (status.standby.text) |
| `code.punctuation` | `#50565F` | `#A1A8B3` | `#A7AEB8` | the JSON page: braces, brackets, commas, colons (text.secondary) |
| `code.current_line` | `#F8F8F8` | `#1E2125` | `#2B2E33` | the JSON page: the cursor's line, text.primary at 3 % (light) or 6 % (dark) over bg.surface, every code colour 4.5:1 on it |
| `code.bracket` | `#F4F7FE` | `#1A273D` | `#2D384A` | the JSON page: a matched bracket, the accent at 5 % (light) or 16 % (dark) over bg.surface, every code colour 4.5:1 on it |
| `diff.added` | `#EEF8F4` | `#18332B` | `#254039` | diff background: normal tint |
| `diff.removed` | `#FFF2F2` | `#371D21` | `#452B2F` | diff background: critical tint |
| `diff.changed` | `#FAF6ED` | `#352E1E` | `#433C2C` | diff background: caution tint |
| `shadow` | `#16181D` | `#000000` | `#000000` | floating elements' shadow colour |
| `chart.band` | `#50565F` | `#A1A8B3` | `#A7AEB8` | a Results plot's event bands (at 16 %) and mode-change lines: text.secondary, a grey no series, status or the accent uses (SRelD K-46) |
| `chart.event` | `#50565F` | `#A1A8B3` | `#A7AEB8` | a Timeline bar of the model analyses', thermal limits' and plan's events: text.secondary, never the accent (SRelD K-46) |

The table is checked against the theme package by
`tests/gui/test_design_rules.py::test_the_token_table_matches_the_theme`.

Widgets written before the token table read the role names in
`theme.PALETTE` (`text_muted`, `danger_soft` ...). Each role stands for
one token (`theme/state.py`, `ROLES`); new code uses the token names
(`theme.TOKENS["text.secondary"]`).

**Contrast.** Every pair the GUI draws is listed in
`tokens.CONTRAST_PAIRS` and tested in the light and dark themes
(`tests/gui/test_dark_theme.py::test_every_pair_the_app_draws_meets_wcag_aa`):

- text (primary, secondary, muted, links, status words) on every
  background it is drawn on: at least 4.5:1;
- icons, indicators and the focus ring: at least 3:1.

These are WCAG 2.2 criteria 1.4.3 and 1.4.11. Borders between surfaces
are deliberately low-contrast (the brief's 1 px subtle borders); an input
is also told apart by its fill and its hover and focus states.

### Status colours

The Astro UXDS taxonomy: critical, serious, caution, normal, standby, off.
A status colour means one thing everywhere. It is the only coloured
thing on a neutral screen. It never stands alone: a status is always
written out as well (a badge's text, a problem's "Error:" or "Warning:",
a toast's words).

| Status | Means | Icon / indicator | Words | Tint |
|---|---|---|---|---|
| critical | error, failed, blocks a run | `status.critical` | `status.critical.text` | `status.critical.soft` |
| serious | a serious condition | `status.serious` | `status.serious.text` | `status.serious.soft` |
| caution | warning, look at this | `status.caution` | `status.caution.text` | `status.caution.soft` |
| normal | success, done, met | `status.normal` | `status.normal.text` | `status.normal.soft` |
| standby | information, in progress | `status.standby` | `status.standby.text` | `status.standby.soft` |
| off | neutral, not known | `status.off` (text.muted) | `status.off.text` | `status.off.soft` |

**Badges** (`gui/badges.py`): `set_badge(label, kind)` with
`MUTED` (off), `SUCCESS` (normal), `DANGER` (critical), `ACCENT`
(standby) or `WARNING` (caution); the style sheet's `[badge=...]` rules
draw them.

**Problem counts in the scenario tree** (`PageTree.set_problem_count`):
caution when every problem is a warning, critical when at least one is an
error; a tooltip counts each kind.

### Data colours

`theme.SERIES_COLORS` is the theme's 8-colour categorical palette
(`theme/palettes.py`), stepped for each theme's surface:

- **Order:** fixed, assigned in order and never cycled.
- **Every pair of the first six slots differs** (`palettes.SHOWN_TOGETHER`;
  UI audit B10). Six is the most series that a standard plot shows: x,
  y, z, a quaternion, the timeline's six event kinds. The floors
  (`tests/gui/test_theme.py::test_the_series_a_plot_shows_together_differ_in_every_pair`):
  - CIEDE2000 Delta E 18 or more with normal vision;
  - 10 with simulated protanopia or deuteranopia, and 7.5 with
    tritanopia (Machado 2009, severity 1);
  - x, y and z: 30, and 20 with each deficiency.

  A new palette meets the same floors.
- **Validated** with the data-visualisation palette validator in both
  themes, for adjacent pairs of all eight and for all pairs of the first
  six; every colour at least 3:1 against its surface.
- **Distinct from status and the accent:** every colour is at least
  Delta E 8 from each status colour and from the accent
  (`tests/gui/test_theme.py::test_the_categorical_palette_is_distinct_and_readable`).
- **One hue family per slot in both themes:** indigo, olive, brick, teal,
  magenta, violet, plum, orchid.
- **A legend always:** slots 7 and 8 are checked against their neighbours
  only, so colour is never the only cue.
- **On space or the Earth's image** (3D View, live map), the spacecraft
  take the dark steps in both themes (`palettes.depicted()`). The light
  steps are made for a white surface.
- **Data, not the accent:** a chart line takes a categorical colour, never
  the accent (End of Life's altitudes, UI audit B10).

The 3D view's body axes use x red, y green, z blue
(`palettes.AXIS_COLOURS`): an identity convention for geometry, not a
status.

**Results › 3D View** takes its whole look as data from
`theme/mission_view_style.py` (its page under `gui/assets/mission_view/`
holds no colour, font or size). What it depicts keeps the same colour in
both themes (`palettes.py`). That is black space, the Sun, the
atmosphere's rim, the nadir and velocity arrows, and stations and their
line of sight. Each
spacecraft takes the categorical palette in order.

Fields of view are
the accent and plumes `status.caution`, as in the 3D model view. Its
overlays (the time panel and the labels) are floating panels on
`bg.raised` with `text.primary`. They have an 8 px radius and JetBrains
Mono for the time, and restyle with the theme.

**Temperatures on a 3D model** take `palettes.TEMPERATURE_STOPS`. That
is the sequential, perceptually uniform plasma scale, cold deep blue to
hot yellow (decision UXP-6; it was the diverging RdBu), the same in both
themes. They show on the 3D model tab of **Run › Thermal** and in
the Colours list of **Results › 3D View**. A part in no thermal node is
`palettes.NO_TEMPERATURE_COLOUR` grey. Each
view shows a colour bar with the values and the unit (thermal decision
T-42).

**The thermal plots** are SVG made by the app (thermal decisions T-31,
T-40). On screen, `svg_plot.SvgPlotView` draws them at their own aspect
ratio, never stretched. A worker makes them at the view's size in the
look of `theme/svg_plot_style.py`. The look is `bg.surface`, the text
tokens, Inter with JetBrains Mono for the numbers, and the categorical
palette. The bands are in `status.normal` and `status.caution`, each
named in the legend. The
exported files keep their fixed 900 x 420 look.

**Plots** take the Plotly template from the tokens
(`theme/plotly_template.py`): Inter, transparent backgrounds over
`bg.surface`, gridlines in `border.subtle`, axis text in
`text.secondary`, hover labels on `bg.raised`. Axis titles carry their
units, written as the window writes them (`units.axis_title`: "Inclination
[°]", "Torque [N·m]"; "[-]" for a dimensionless axis without a name). The
values and units follow **Settings › Plots** › **Plot units**
(`plot_categories.shown`). The choice is one of these:

- the display units: altitudes and semi-major axes in km, °, h; body
  rates in °/s, wheel speeds in RPM; position in m, velocity and delta-V
  in m/s (the owner's rule);
- as recorded (SI).

The Thermal plots' time axis follows it too, and no exported file
changes. The time cursor is drawn in the accent: it is a selection. The
event bands behind a plot's lines and the mode-change lines are
`chart.band`, a grey, so none shares a hue with a line. The buttons
above the plots name each kind.

A y axis spans at least a millionth of its largest value
(`results_widget._MIN_Y_SPAN_SHARE`). Thus a series that hardly moves
gets ticks such as "97.03001", not "97.03000000000399"; the values are
not changed. A line of a device's column has the device's name from the
scenario (a reaction wheel's "rw-1", not `wheel_0`). The series and the
exported files keep their columns (SRelD K-46).

**The Timeline** draws the run's six event kinds in the first six
categorical colours (one for each kind). It draws the events of the
model analyses, the thermal limits and the plan in `chart.event`. Each
is on its own named row.

### Type

| Use | Font | Size | Weight |
|---|---|---|---|
| Caption | Inter | 11 px | 400 |
| Small text, table cells, field messages, the status bar | Inter | 12 px | 400 |
| Body (the base) | Inter | 13 px | 400 |
| Buttons, tabs | Inter | 13 px | 500 |
| Section title, scenario name | Inter | 15 px | 600 |
| Page title | Inter | 18 px | 600 |
| Display (rare) | Inter | 22 px | 600 |
| Numbers in tables, IDs, code, logs | JetBrains Mono, or Inter with tabular figures | 12 px | 400 |

- **Weights:** 400, 500 and 600 only.
- **Files:** Inter 4.1 and JetBrains Mono 2.304 as TTF, unmodified, under
  the SIL Open Font License 1.1 (`gui/assets/fonts/<family>/`), registered
  with `QFontDatabase` at start-up; the GUI never depends on a system font.
- **Tabular figures:** `theme.numeric_font()` switches on Inter's `tnum`
  where Qt supports font features (6.7 and later), and uses JetBrains
  Mono otherwise.
- **Roles:** a label's size and weight come from its role
  (`theme.set_role(label, role="section-title")`), not from code.
- **Tests:** `tests/gui/test_theme.py::test_the_bundled_fonts_register_and_are_the_application_font`.

### Layout

The app shell (`gui/shell.py`, `gui/app_shell.py`; M2a) has a menu bar
(`gui/menu_bar.py`, since 2.8.0) and no other bar of buttons:

- **Navigation rail:** the areas in the order of the work
  (`gui.shell.RAIL_AREAS`, decisions WSK-1 to WSK-3). The order is Home,
  Scenario, Run, Results, Budgets, the subject workspaces, Thermal,
  Software, Timeline and Exports. A subject workspace (Spacecraft model, Orbit,
  Attitude, Power, Comms; Ctrl+Shift+1 to Ctrl+Shift+5) joins when its
  slice adds it. Ctrl+1 to Ctrl+9 keep their areas (Ctrl+6 Timeline,
  Ctrl+7 Exports, Ctrl+8 Thermal, Ctrl+9 Software). Settings and Help sit
  at the bottom; icon and label, or icons only (its last button). A rail too
  short for the names (a 720 px window with the Problems panel open) shows
  icons only until there is room again; the tooltips and accessible names
  keep the names (decision B-19).

  Where even the icons do not fit (1280 x 720 px), they stand closer
  together before the rail scrolls (LK-11).
- **Workspaces** (`gui/workspace_area.py`): Attitude (slice A-1), Thermal
  and Software are an area each with a side list of pages, the Scenario area's tree
  (`gui/page_tree.py`). A tabbed view can also be in other areas (the
  thermal page, `gui/shared_tab.py`). Its tabs are then the list's
  sections, and its own tab bar is hidden there (decisions WS-1 to WS-5).
  Every list is flush with the area's edge and has the Scenario tree's
  rows (WK-14). `gui/workspace_kit.py` (slice W0-2) has the parts the
  workspaces share: Overview, spacecraft picker, borrowed form section,
  group plots and events pages.
- **Area header:** the area's title and its commands as buttons (Run's
  run controls, Scenario's 3D Model...). A command there is a secondary
  button with an edge and a surface (`variant="secondary"`, the push
  button's look at the compact height). It is never a frameless word
  (UI audit UI-11), and none is the accent.

  Every area shows the header, Home, Reports and Settings too. It has
  one height in every area
  (`theme.AREA_HEADER_HEIGHT`, 48 px), so the tab rows under it start at
  one height. The commands are one row. With no room for their names,
  they show their icons only until there is room again. The names stay
  in their tooltips and accessible names.

  With no scenario open, the title stays and the commands step aside
  for the empty state.
- **Top bar:** across the window, under the menu bar and above the
  panels (UI audit UI-06). The window's menu widget (`windowHeader`)
  holds the menu bar and the top bar. Thus the Inspector and the rail
  start under it and never take its width. `MainWindow.menuBar()` returns the
  menu bar inside the header.
  - the scenario name, then its save state: an icon and the words
    "Unsaved changes", "Unchanged", "Saved" or "Not saved yet". Then
    where it came from and the last run. The breadcrumbs (area › page,
    in every area with pages) are under them. The subtitle elides; its tooltip
    has all of it;
  - while there are any, the problem count, then Undo, Redo, Save (it
    always reads Save; the three are secondary buttons with an edge, as
    the area headers' commands, UI audit B8), Run (the one primary, accent, button; disabled,
    with the reason in its tooltip, while no run can start) with its
    mode, and the command search (Ctrl+K). The count comes first. The
    mode button is as wide as its longest mode. Thus no button moves when
    the count shows or the mode changes. A top bar narrower than
    `theme.TOP_BAR_COMPACT_BELOW` (1040 px: the top bar is as wide as the
    window) shows the search's icon and key only. At 1280 px with the
    Inspector shown the subtitle is whole.
- **Home (M3, `gui/load_scenario_widget.py`):** while it asks, the
  reference-data card is across the top (it replaced the start-up
  dialog). Then come three columns:
  - Start: **New blank scenario**, the recent scenarios with their empty
    state, **Open a scenario file...**;
  - the template cards, in as many columns as fit (at least 264 px
    each). They are in groups under the headings of their categories, in
    the order of `scenarios/catalog.py` (decision TC-1). A category list
    and a text filter combine;
  - the selected card's whole description with **Open template** and
    **Customize and open...**. **Open template** is the page's one
    accent button while no scenario is open. With one open, the top
    bar's Run is the accent and **Open template** is secondary.
    **Customize and open...** shows the wizard first. Then the result
    opens unsaved, and its name says what it does differently (UI audit
    UI-38).

  A card is a `card` surface as tall as its title and kind, with no
  buttons of its own. Hover is `bg.hover`. Selected is `bg.selected`
  with a 2 px accent edge (the focus ring's width). Focus is the 2 px
  ring. Its lines (attitude mode, orbit, the description's first
  sentence) are read from the template file; the card shows the first.

  The cards are one Tab stop. The arrow keys, Home and End move between
  them; Enter or a double-click opens.

  The recent list holds the files
  opened or saved, and follows an open or a save at once. A template
  opens unsaved, so it is listed after it is saved, and the empty state
  says so (UI audit UI-32).
- **Scenario area:** the scenario tree on the left. Each spacecraft has a
  node per part of its editor. The first form is **General** (name,
  mode, epoch, description): the area and the breadcrumb already say
  Scenario (UI audit UI-52). The tree is as wide as its longest node
  needs, between 170 and 340 px (`theme.PAGE_TREE_WIDTH`; UI-18): its
  minimum width follows its nodes, so a restored narrower splitter
  position cannot cut a name; a longer one is elided, whole on hover.
- **Page inset (UI audit UI-16):** every page of every area starts its
  content `theme.PAGE_INSET` (16 px) from its left and top edges. The
  area header's title has the same inset. The inset applies to each tab
  of a tabbed area, and to the area itself when it has no tabs. It also
  applies to each page of the Scenario tree and the JSON page. The area applies it (`shell.inset_page`, from
  `AreaPage`), so a page draws no margin of its own around its content.

  Some pages scroll themselves: the Run page, Overview, Home, the
  embedded spacecraft, station and Environment forms. Such a page is
  marked `shell.INSET_INSIDE` and puts the inset inside its scroll area.
  Thus its scroll bar stays at the page's edge. The tab rows and the
  Scenario tree stay flush with the edges: they are navigation.
  `tests/gui/test_form_grid.py` measures every page.

  A section title starts at the inset too, where the line under it
  starts. The style sheet sets `qproperty-indent: 0` on
  `QLabel[role="section-title"]`. The reason: its padding gave it a
  frame, and Qt then indented its text by half an "x" (4 px; UI audit
  B8).
- **Forms (M4a, `gui/widgets.py`, `gui/units.py`):** a number field
  shows its unit as a suffix, typeset: "550.0 km", "97.59°", "1.000 m²",
  "300.00 Wh". A number field is a `NumberField`, or any spin box that
  `finish_form` styles. It is right-aligned in tabular figures, at most
  224 px wide. In a row of several, each is 128 px, and it shrinks to
  72 px on a narrow page.

  The label is the name alone. Messages still name the field
  "Name [unit]", and the label keeps its full text. A row too wide for
  its form puts its field under its label. An optional (checkable) group
  shows only its title while off.

  Rows of buttons or boxes wrap (`flow_row`) and do not widen the page.
  No framed panel and no scroll area inside a page.
- **One form grid (UI audit UI-26, `widgets.finish_form`):** all the
  forms of a page share one label column (`widgets.FormGrid`). The
  fields start at one x, whatever group or section holds them. The
  column is as wide as the page's longest label needs, at most 224 px
  (`theme.LABEL_COLUMN_MAX_PX`); a longer label wraps onto a second line.
  - A drop-down list is at most 320 px (`theme.FIELD_WIDTH["choice"]`).
    An entry longer than the field ends in "…", whole in the open list.
    A field sized to its entries shows them whole (UI audit B7).
  - A number field is at most 224 px (`FIELD_WIDTH["number"]`).
  - A button alone in a row keeps its own width at the left.

  The grid lines up again
  when a section is built, a group opens or a row shows. A form inside
  another form's field keeps its own column. Every Scenario page and
  Orbit › Lifetime and disposal (its numbers are `NumberField`s) is checked at
  1280 x 720.
- **A disabled input says why (UI audit UI-42):** a field or button that
  is off has a tooltip that starts "Off:". It says why and names what
  turns it on, for example "Off: the central body is a point mass. Tick
  Enable spherical-harmonics gravity to set it." `widgets.set_off_reason`
  keeps the input's own tooltip after the reason. It shows the input's
  tooltip alone while the input is on. Every disabled input on the Scenario pages and
  the Run and Reports tabs has one (a test walks them).
- **A command looks like its control (UI audit UI-11):**
  - a choice of a few is a segmented control
    (`widgets.SegmentedControl`);
  - an on/off command is a check box (`widgets.ActionCheckBox`);
  - any other command is a framed push button (`widgets.ActionButton`).

  Each is bound to its registry action. Thus it follows the action's
  state and shows its tooltip with the shortcut. A page shows no frameless tool button that
  reads as text.
- **Settings (UI audit B7, PREF-1, `gui/settings_page.py`):** one
  section under the other, each a form on the page's one label column.
  At the left, **Find a setting** and the list of the sections
  (`PAGE_TREE_WIDTH["min"]` wide). The list follows the scrolling. A page
  narrower than 760 px leaves it out. The sections, in order:
  - **Appearance**: Theme (a segmented control System · Light · Dark ·
    Dim), UI scale, Motion;
  - **Start and files**, **Runs** and **Plots**
    (`gui/settings_preferences.py`): each row is one preference of
    `gui/preferences.py`;
  - **Layout**: Panels, Status bar and Navigation rail as check boxes;
    Reset layout;
  - **Keyboard** (`gui/settings_shortcuts.py`): the user's own shortcut,
    then a `DataTable`. The last column takes the width left, the keys
    are in the monospace font, and the rows are at `ROW_HEIGHT`, as tall
    as its rows;
  - **Reference data**;
  - **Network**: Network use, its note, the hosts, Open the network log;
  - **Change history**: Author;
  - **Firmware**: C compiler, Find compilers;
  - **Back up and reset**: Save to a file, Load from a file, Reset;
  - **About**.

  **A new preference:** add its key, default and values to
  `preferences.PREFERENCES`, and a row with `_choice` or `_box`. The
  search, the palette, the file and the reset then have it. Its default
  is what the app does today, and it never changes a scenario file or a
  result.

  A note under a field is a row of its own, hidden while empty.
- **Boxes to tick in a form (UI audit UI-53):** a list of choices to
  tick is a `QListWidget` with the role `checklist` (the third bodies). It
  has no frame and the form's background. Each choice is a row at the
  table-row height (`RowHeightDelegate`). The list is as tall as its
  rows, with no scroll bar.
- **Inspector, on the right:** one dock, the focused field (Ctrl+I). No
  tabs. It opens `theme.INSPECTOR_WIDTH` (320 px) wide (UI audit UI-56;
  it was 380 px for one line of placeholder text). In a narrower window
  it takes `theme.INSPECTOR_SHARE` (22 %): 282 px at 1280 px (audit
  2026-12 VC-01). A width the user drags it to stays. A new window narrower
  than `theme.INSPECTOR_MIN_WINDOW_PX` (1440 px), or on a narrower
  screen, starts without it, so it never squeezes a 1280 px window
  (UI-06); Ctrl+I shows it.

  An embedded Scenario form that scrolls itself keeps its scroll area as
  wide as the page. It caps the form inside it
  (`scenario_editor._cap_form`). Thus its scroll bar sits beside the
  Inspector, with no strip between them that belongs to nothing.

  Explain is the Scenario tree's first node, Overview (M4b). It is asked
  for 250 ms after an edit and computed in a `QThread`; an overtaken
  answer is dropped.
- **Form · JSON:** a segmented control in the Scenario area's header;
  JSON mode shows the text in place of the tree. Back to Form applies a
  waiting edit and is refused while the text does not apply (Discard).
- **Lists edit inline:** a device's or dispersion's form is under its list
  (`gui.inline_form.InlineForm`). It is applied 300 ms after the last
  edit when it validates. When it does not, the reason is above the
  form. Add creates
  the item and opens it; no modal dialog.
- **Scenario › Operations (FA-18, FA-19):** a list of the operations
  section is a `DataTable`: a "#" column first, sortable, as tall as its
  rows up to eight. Add, Duplicate and Remove are above it. The form of
  the row picked is under it, titled with its name. An empty list shows
  the compact `EmptyState` with the page's one Add.

  The forms are built
  from field lists (`gui/operations_specs.py`, `gui/operations_inputs.py`).
  A value that can be missing has a tick box before its number boxes.
  The boxes are off, with the reason, while it is clear.
- **Run › History (M5a):** a `QTableView` over `HistoryModel`. Its
  columns: status (an icon and a word), run, scenario, mode, start and
  duration, and whether it is saved. Start (ISO 8601 UTC with Z) and
  duration are in JetBrains Mono; duration is right-aligned.

  The table is sortable, newest first, and Ctrl+C copies TSV. The empty state has Run (secondary, and disabled
  with Run's reason while no run can start). The provenance is in a
  popover (a card).
- **The Log's record of a run (M5a):** the GUI logs each run's start,
  end, warnings and where it is saved (`spacemissionstudio.run`). The
  Log shows it in JetBrains Mono, with the level filter, the search and
  Copy. A run's progress is the status bar's. The engine logs it at
  DEBUG. Thus the log file keeps it, and the Log (INFO and above) does
  not (UI audit UI-31).
- **The end of a run (M5a):** saving and pruning in a worker; Compare
  refreshed when shown; the results drawn once.
- **Results › Overview (M6a):** `gui.results_overview` shows one metric
  card for each `run_summary` figure (`role="card"`, 216 px wide, in a
  `FlowLayout`). The card has its label in the secondary tone, and its
  value in the numeric font (page size) with its unit. A card is
  critical (an icon, the words, the critical tone) only in two cases:
  - a link margin below the run's `link.required_margin_db` (0 dB by
    default);
  - a battery at or below the run's `results.battery_critical_fraction`
    of its capacity (empty by default).

  The figures are worked out in a `QThread`. The provenance is in
  History's popover. The empty state has Run.
- **The plots:** the C++ widget of `cpp/plots` draws them in the installers
  (decision CPP-8). It takes the same figures as the plot page.
- **The plot page (M6a), in an install from source:** one persistent
  `QWebEngineView` page (`plot_page.shell_page`). It loads plotly.js once.
  Each change goes there with `Plotly.react` (`render_script`, only the
  cells whose figure changed). The page reports "drawn" through its title (`plot_drawn`). Figures are
  kept per plot until what they show changes.
- **The Timeline (M7):** its table is a `DataTable` over lazy rows
  (`data_table.LazyRows`, `direct=True`). A row is formatted when shown,
  and sorted with NumPy by a header click. The columns are sized from the
  first rows. The Gantt keeps each lane's starts, ends and their running
  maximum in NumPy arrays. What is in view is found by bisection and
  drawn merged by pixel.

  The axis is UTC with `Z` when the run has an epoch. Zoom: the
  wheel, `+`/`-`; pan: Shift+wheel, a right or middle drag, the arrow keys;
  fit: `0` or Home.
- **Exports › All exports (M8):** `gui.exports_page`, the page of
  the Exports area. It shows every export (`EXPORTS`) in a `DataTable` with its
  format, view, destination, provenance and the last time written. Each
  export records that time with `gui.export_log.record(key, path)` when
  its files are written. A new export adds a row to `EXPORTS` and records itself.
  The table fits the page (`set_fit_width`, UI audit UI-27): no sideways
  scroll at 1280 px with the Inspector open or closed. Its text columns
  wrap (`set_fit_width(wrap=...)`, UI audit B12), so every entry reads
  whole without hover; the time last written stays on one line.
- **Motion and scale (M8):** toasts fade in and out over
  `feedback.TOAST_FADE_MS` (150 ms, ease-out), the only motion; with
  `theme.reduce_motion()` they appear and go at once. The UI scale
  (`theme.ui_scale_setting()`, 90-125 %) is applied as `QT_SCALE_FACTOR`
  by `app.main` before the application exists, so it takes effect at the
  next start.
- **DataTable (M6b):** `gui.data_table`, the table of a view: a
  `QTableView` over `DataModel` through a filter proxy. It has:
  - numeric columns right-aligned in the numeric font, with the units in
    the headers, typeset by `units.label` ("[deg]" shows "[°]");
  - a cell of text in a numeric column (`Row.plain`, a model's name)
    left-aligned;
  - headings left-aligned, a numeric column's right;
  - code columns (`code=`: keys, checksums) in the monospace font and the
    secondary colour;
  - a muted second line under a cell (`Row.notes`: a key under a name);
    the rows are then two lines high;
  - a status as a word with its status icon and ink (`Row.marks`);
  - no grid lines;
  - group rows across the table as section headings, in the heading
    weight on `bg.canvas`, never selectable (UI audit B4, UI-19);
  - bold and muted cells by role;
  - Ctrl+C copies TSV with the header; the header's context menu shows
    and hides columns;
  - columns sized once when filled; rows at `ROW_HEIGHT` (26 px; UI
    audit B9);
  - an empty state with its action.

  Output, Monte Carlo, Budget, Compare, **Scenario › Assumptions**,
  **Settings › Keyboard** and the **Reference data** window use it.
- **A table that fits its width (UI audit B9):** a `DataTable` with
  `set_fit_width()` shares the view's width among its columns
  (`data_table.fit_widths`). Examples: **Exports › All exports**, the
  **Reference data** window. When they all fit, each column gets its
  content's width, and the stretch column (or the last) takes the rest.
  Else the longest texts are cut to one width, never below their
  heading's. A heading is never cut.

  A cell whose text
  is elided shows it whole on hover (its own tooltip first). Only a table
  whose headings alone are too wide scrolls sideways, every value whole.


  A table that shows no sort indicator gives up the indicator's room
  (12 px a column) before it scrolls. It never gives up the room that
  the style draws the heading in (`sectionSizeHint`, 2.13.1).

  A short table of text names its `wrap` columns instead (UI audit B12).
  Their text wraps at word boundaries, never narrower than its longest
  word. The other columns keep their whole text. Each row is as tall as
  its tallest cell (at least `ROW_HEIGHT`). A table of numbers to
  compare (Output, Monte Carlo) keeps its columns and scrolls instead.
- **No heading cut (UI audit B9):** a column is at least as wide as its
  heading as the style draws it. This is `QHeaderView.sectionSizeHint`,
  with the style sheet's font and padding. A heading is short, with its unit
  ("C [J/K]", "G [W/K]"), and names the field in full on hover.
- **One look for every table (UI audit B9):** a table built another way
  (a `QTableWidget`, a view over its own model) takes the DataTable look.
  It uses `widgets.set_table_look(view, numeric=, rows=, docked=)`:
  - no grid lines;
  - headings on the left (a numeric column's on the right);
  - rows at `ROW_HEIGHT` (not for cells that hold controls);
  - no frame of its own when it fills a dock (`role="docked"`, the
    Problems panel).
- **Editable tables:** a table edited in place is a model/view grid too
  (a `QAbstractTableModel` with `ItemIsEditable`). Examples: Budgets'
  grids (`budgets_area.GridModel`) and the 3D model's thermal records
  (`thermal_editor.RecordTable`, UI audit UI-13). They have:
  - no grid lines; numbers right-aligned in tabular figures;
  - as tall as their rows;
  - their columns fitted to the page, so a page never scrolls sideways
    (a heading or a value too long is elided, whole on hover);
  - a column never narrower than its heading. Thus a table whose
    headings do not fit scrolls sideways itself (UI audit B9). Examples:
    the conductors and the nodes with the Inspector open at 1280 px;
  - for a list without a row, its compact empty state with Add.

  The Budgets grids fit their width the same way
  (`EditableTable.fit_columns`, UI audit B12). A long heading is two
  lines, the name above the unit ("Average" over "[W]"). The three grids
  under the equipment list share their row by what each needs
  (`EquipmentPage.fit_lower`) until the user drags a divider. At 1280 px
  no grid scrolls sideways. Only a system mode grid with many items (a
  column each) can. The thermal model's ten kinds of record are six tabs
  that fit 1280 x 720: Nodes, Faces, Couplings, Heat loads, Cases and
  Solver.
- **Run › Run (M5b):** the run mode is chosen in one place: the mode
  button beside the top bar's Run. Until audit 2026-12 UX-12, a
  segmented control in the Run area's header also set it. The Run page
  (`RunPage`) names the mode and shows what the next run uses for it:
  - for a single run, Live plot;
  - for a Monte Carlo batch, the archive folder (a field and Browse...,
    remembered for each scenario);
  - for a SIL run, the spacecraft and the program.

  The SIL page's "Spacecraft" label shows only with its list:
  with no spacecraft to choose, only the note that says why (UI audit
  UI-23). Forms that were dialogs are embedded (`embed_dialog`) and
  applied as edited; no OK.
- **Run › Thermal (UI audit B11):**
  - The top row: the spacecraft (a drop-down list at its 320 px width),
    Size the heaters, Solve and one **Save...** button. Its menu holds
    every export of the page: everything to a folder, the temperature
    plot as SVG or PNG. A page has one save entry point, never a button
    for each format.
  - The second row: the case and node lists, a one-line status ("Solved
    4 cases."), the findings as a `badges.StatusBadge` (an icon and
    words) and **Show in Problems**, a framed button.
  - Values are tables. Summary has a Status column (an icon and words).
    The Notes tab has each case's solution checks in a `ValueTable`, each
    column with three significant figures ("4.90e+03", not "4.9e+03";
    2.13.1).
  - Heat flows' table asks for its rows' height, and the plot takes the
    rest (at least 160 px).
  - A study's parameter is chosen by its label and unit, with its path on
    hover. "Other parameter, by its path" chooses any other.
  - A sweep's headings are the node's name over its extreme over its
    unit ("radiator" over "min" over "[°C]"). Thus template 33's sweep
    fits at 1280 px with the Inspector open, on Windows too (2.13.1,
    three lines since 2.22.0).
- **A heading in two lines:** a table heading may put its unit on a
  second line ("Conduction\n[W]"), so a table of many numbers fits;
  `units.label` keeps it there. Power › Power budget's table of the items
  writes every number's heading so ("Average" over "[W]"; "With" over
  "margin" over "[W]"): its twelve columns fit beside the Inspector at
  1280 px (2.13.1). A fitted table whose headings still do not fit
  scrolls sideways and keeps its stretching column whole.
- **Problems panel, at the bottom (Ctrl+J):** a `QTableView` over
  `ProblemsModel`: Severity (icon and word), ID (the field path), Object,
  Message. Errors come first, then the warnings, which stay listed while
  an error is there (UI audit UI-50). Any column sorts, Ctrl+C copies
  TSV, and Enter or a double-click goes to the field. It has the DataTable look and no frame
  of its own in the dock (UI audit B9). Its counts are on its title, in the
  status bar and the top bar.
- **One place for a warning (UI audit B5, UI-37):** a problem or a
  warning is written out in the Problems panel only:
  - the scenario's errors and plausibility warnings;
  - those of **Run › Plan** and **Run › Thermal**;
  - the shown run's warnings (`ResultsWidget.run_warning_rows`, the run
    as their Object, their rule on hover).

  The top bar and the status
  bar show its count, which opens the panel (`MainWindow.show_problems`);
  a field with an error is marked under the field. There is no footer
  under the editor and no warning line on Results › Plots, whose
  provenance line names what produced the run only.
- **Status bar:** the run job (phase, progress, time so far and left,
  Cancel) while a run goes, the run state chip otherwise. Then the
  problem count (it opens Problems). The entries for the Basilisk
  version, the reference data, the Earth orientation data and the frames
  show only when they need attention. **View › Status bar: all details**
  shows them always (`app_shell`, kept with the layout). The run state
  chip and the problem
  count show only while a scenario is open. "No run yet" and "No
  problems" say nothing about no scenario (UI audit B8).

  A message about a file names the file
  ("Opened 01_two_body_circular_orbit.json"), with the whole path as the
  bar's tooltip while it shows. Every message (`feedback.show_status`,
  which `report` uses too) is elided in the middle to the room left of
  the permanent entries. Thus its end, a file name, stays in view, and
  nothing is clipped at the first entry (UI-09). The whole text is then
  the tooltip.
- **Panels' title bars (UI audit UI-39):** each dock (Inspector,
  Problems, Calculation) has its own title bar (`app_shell.DockTitleBar`,
  `theme.DOCK_TITLE_HEIGHT`). It shows its title (it follows the dock's,
  "Problems (3)"). Then **Float** (**Dock** while it floats) and
  **Close** are compact icon buttons with 16 px icons. Each has a
  tooltip and an accessible name that name the panel ("Float
  Inspector", "Close Inspector (Ctrl+I)"). Tab reaches them, and Space
  presses them.

  Qt's own buttons were about 10 px, with no tooltip. A drag or a double-click
  on the title still moves or floats the panel. The layout version is 6:
  a layout saved with Qt's title bars (version 5) opens the default
  layout.
- **Layout memory:** **Settings › Layout** › **Reset layout** restores
  the panels and the rail. The layout (docks, rail, the main splitters) is kept per
  scenario file, and for the window between sessions (`layout.ini`).
- **Commands:** every command is in one registry (`gui/actions.py`).
  These come from it: the command palette, the menu bar, the area
  headers, the top bar and the shortcut list. Every tooltip ("Save
  (Ctrl+S)", then what it does) comes from it too.
- **Menu bar:** File, Edit, View, Go, Run, Tools and Help
  (`gui/menu_bar.py`, `MENUS`). Each item is a registry command. Thus a
  menu item, its shortcut and its buttons share one text and one enabled
  state. Every command is in exactly one menu
  (`tests/gui/test_menu_bar.py`). **File › Open Recent** reads the same
  list as Home. **View › Menu bar** hides it (kept with the layout); the
  shortcuts and the palette work without it.
- **Dialogs fit their text:** every dialog is at least as tall as its
  layout needs at its width (`gui/theme/dialogs.py`, applied by the
  application style). Thus a wrapped line or a button is never cut off,
  whatever size the window manager gives it.
- **Dialogs fit the screen:** a dialog is never taller than the screen's
  free area less 64 px for the title bar. One opened taller shrinks to
  it (`gui/theme/dialogs.py`). Tall content goes in a scroll area
  (`widgets.ScrollBody` for a dialog's body), so OK and Cancel stay in
  view. `tests/gui/test_dialogs_fit_the_screen.py` opens every dialog on
  a 1280 x 720 screen; a new dialog class gets an entry there.
- **Drop-down lists:** every combo box's list opens below the field. It
  is 12 rows high with a scroll bar, and at least as wide as its longest
  entry. It has control-height rows, a hover mark and the current entry
  selected. A list of 12 entries or more has a "Type to filter" field.
  Typing narrows the list, the arrows move in it, and Enter picks
  (`gui/theme/combo.py`).

  The application style applies it to every combo box. Menus have 32 px
  rows.

| Measure | Value | Where |
|---|---|---|
| Grid | 4 px: 4, 8, 12, 16, 24, 32 | `theme.SPACE` |
| Form gaps | 12 px between a label and its field, 8 px between rows, in every form | `theme.FORM_SPACING` |
| Control height | 32 px (28 px compact: header and top-bar buttons) | `theme.CONTROL_HEIGHT` |
| Table rows | 26 px | `theme.ROW_HEIGHT` |
| Corner radius | 6 px controls, 8 px panels, popovers and dialogs | `theme.RADIUS` |
| Focus ring | 2 px, the accent | `theme/qss.py` |
| Smallest window the views are checked at | 1280 x 720 px | `scripts/capture_screenshots.py --size` |
| Widest a form or a list editor grows | 960 px (`theme.CONTENT_MAX_WIDTH_PX`) | `scenario_editor._page`, the embedded forms, End of Life |
| Page inset | 16 px from a page's left and top edges, every page of every area | `theme.PAGE_INSET` |
| Number field | at most 224 px; 128 px each in a row of several, 72 px at least | `theme.FIELD_WIDTH` (`widgets.NUMBER_FIELD_MAX_WIDTH_PX`, `VECTOR_FIELD_MAX_WIDTH_PX`, `VECTOR_FIELD_MIN_WIDTH_PX`) |
| Drop-down list in a form | at most 320 px | `theme.FIELD_WIDTH["choice"]` |
| Form label column | one per page, at most 224 px (a longer label wraps) | `theme.LABEL_COLUMN_MAX_PX`, `widgets.FormGrid` |
| Scenario tree | as wide as its longest node, 170 to 340 px; 220 px to start | `theme.PAGE_TREE_WIDTH`, `gui/page_tree.py` |
| Results plot list | 16 % of the pane, 250 to 400 px, until the user drags the divider | `gui/results_widget.py` |
| Form group's title | 12 px under what is above it, its own fields follow with no more room than between two rows; 33 px in all, and a group that is off is only that | `theme.GROUP_TITLE_HEIGHT` |
| Icon and text of a button | 8 px apart | `theme/style.py`, `cpp/style/sheet_style.cpp` |
| Toast | as wide as its text on one line, at most 360 px; 16 px from the work area's edge, 8 px apart | `theme.TOAST`, `gui/feedback.py` |
| Inspector | 320 px; a new window under 1440 px starts without it | `theme.INSPECTOR_WIDTH`, `theme.INSPECTOR_MIN_WINDOW_PX` |
| A small dialog (About) | 480 px wide | `theme.DIALOG_WIDTH["small"]` |
| A message box's icon | 32 px, the theme's status sign | `theme.style.MESSAGE_ICON_PX`, `MESSAGE_ICONS` |
| A panel's title bar | a compact button's height and 4 px; 16 px icons on 28 px buttons | `theme.DOCK_TITLE_HEIGHT` |

**What keeps the full width:** plots, tables, the event timeline, the
JSON view, Compare and the model editor. A form keeps the left edge, and
the Scenario form sits at the top of its page. A page holds a narrower
form with `flow_layout.CappedColumn`. With a maximum width in a plain
column, Qt cuts the last line of a wrapped text (LK-13).

**Fields:** a 1 px `border.strong` edge on `bg.field`, 6 px corners; hover
darkens the edge, focus draws the 2 px accent ring; an error or warning
draws a 2 px status ring (`tests/gui/test_input_borders.py`).

**Shadows:** Qt style sheets cannot draw them; floating elements (menus,
popovers, tooltips) are `bg.raised` with a 1 px border instead.

### Icons

- **One set:** Lucide (ISC licence), only the icons the GUI uses, in
  `gui/assets/icons/lucide/` with its licence.
- **Tinted from the tokens when drawn:** `theme.icon(name, ink)` returns
  a `QIcon` whose engine finds the colour each time it paints. Thus an
  icon follows a live theme change. A disabled icon takes
  `text.disabled`. The style sheet's arrows and ticks are tinted copies
  (`theme/icons.py`, `icon_file`).
- **Sizes:** 16 px in the interface, 20 px in the navigation rail.
- **Command buttons:** every button of the top bar and the area headers
  has an icon, except the run-mode drop-downs
  (`tests/gui/test_theme.py::test_every_command_button_has_an_icon`). Run
  is in the accent, Cancel in critical, the rest in `text.secondary`. The
  top bar's Run draws its icon in `text.on_accent` on the accent fill.
  The top bar's Undo, Redo and Save are secondary buttons
  (`variant="secondary"`), as the area headers' commands.
- **App icon:** drawn in code (`gui/icons.py`) in `palettes.APP_ICON`.
  It shows the Earth (the 3D view's Blue Marble texture), an orbit, a
  satellite with a link beam to a ground station, and the Sun. They are
  on a dark rounded-square plate with a light rim. Thus it has 3 : 1 or
  more on dark and light desktop panels (`tests/gui/test_icons.py`). The installers use the same
  drawing: the hicolor PNGs and SVG of the `.deb`, the `.ico` of the
  Windows setup (`packaging/make_ico.py --from-app`).
  `scripts/build_app_icon_files.py` writes the documentation copies
  (`docs/images/app_icon.png`, the banner's icon).

## Components

| Component | Code | Use it for |
|---|---|---|
| Page tree | `page_tree.PageTree`: `add_page`, `add_section`, `set_problem_count`, `show_page`, `show_section` | A view with several forms: one node per form, sections per part, problem counts on nodes |
| Embedded form | `page_tree.embed_dialog`, then `setMaximumWidth(CONTENT_MAX_WIDTH_PX)` | A dialog's form shown as a page: no window, no OK/Cancel, long rows wrap |
| Form fields | `widgets.SpinBox`, `DoubleSpinBox`, `PreciseDoubleSpinBox`, `ComboBox` | Numbers and choices: they ignore the mouse wheel unless focused, keep a value from a file that is outside their range (and mark it), and show full precision |
| Field map | each form's `field_widget(path)`, `field_title(code)`, `problem_text(message)` | Where a field is, and what it is called, for Problems and for messages |
| Finished form | `widgets.finish_form(root)`: units into the fields, optional groups that collapse, `limit_field_widths`, a `FormGrid` | Every form, dialog or page: fields at their widths and one label column per page (UI audit UI-26) |
| Off reason | `widgets.set_off_reason(widget, enabled, reason)`, `own_tooltip(widget, tip)` | An input that can be off: its tooltip says "Off:", why and what turns it on, before its own (UI audit UI-42) |
| Page inset | `shell.inset_page(page)`, `inset_stack(stack)`, the `shell.INSET_INSIDE` property | A page's content at `theme.PAGE_INSET` from its edges; `AreaPage` applies it to its pages (UI audit UI-16) |
| List editor | a list with Add / Edit / Remove at their own width, left-aligned | Spacecraft, stations, sensors, actuators, dispersions |
| Command controls | `widgets.ActionButton(action, text=None)`, `ActionCheckBox(action, text=None)`, `SegmentedControl(name).add_action(action, text)`; `defaultAction()` | A command on a page: a framed button, an on/off check box, or one segment of a choice of a few; each follows its registry action (UI audit UI-11) |
| Empty state | `widgets.EmptyState(title, text, action, primary=, compact=)`: `set_text`, `add_action`, `add_detail`, `text()` | The one empty state of every view, list and panel: a title, a line of text and the action that fills it. The full form sits in the middle of its area; `compact=True` is as tall as its lines, for a panel, a short list or the room beside a table |
| Empty list | `widgets.EmptyStack(view, empty_state, fit_rows=)`: `refresh(empty=None)`, `showing_empty()` | A list, tree or table, or its `EmptyState` while it has no row; `fit_rows=True` makes a short list as tall as its rows. Edit, Remove and the other actions on a row are off until a row is selected |
| Table look | `widgets.set_table_look(view, numeric=(), rows=True, docked=False)`; `DataTable.set_fit_width()`, `hover_text(row, column)`, `data_table.fit_widths(wanted, floors, room, grow)` | The DataTable look for a table built another way (no grid lines, headings left, a number's right, rows at `ROW_HEIGHT`, no frame in a dock); a table that shares its view's width without cutting a heading (UI audit B9) |
| Badge / tag | `badges.set_badge(label, badges.SUCCESS)` and the other kinds | A state in a word: Explain, the dashboard, rule results |
| Status badge with an icon | `badges.StatusBadge(kind, text)`: `set_text`, `text()`, `icon_name()` | A status count beside the commands that act on it ("2 findings" behind the caution triangle, Run › Thermal): the status's icon and words on its soft tint, never the colour alone; not a control (UI audit UI-44) |
| Role | `theme.set_role(widget, role=..., tone=..., badge=...)` | A label's or frame's look from the style sheet: caption, heading, section-title, mono, hint, card; a status tone |
| Toast | `feedback.report(widget, text, kind)` | Something finished or failed, not tied to a field |
| Problem banner | `feedback.ProblemBanner` | Above a form: what is wrong in it |
| Stale results banner | `feedback.StaleResultsBanner` | Above the run views: the results no longer match the scenario, with Re-run |
| Field error | `feedback.show_field_error(widget, message, warning=False)`, `clear_field_error`, `clear_on_edit` | Under the field the problem is about, and the field marked |
| Dialog error | `feedback.show_dialog_error(dialog, text)` | A dialog's own problem, above its buttons |
| Problems | `workspace_panels.ProblemsWidget` (`ProblemsModel`, `ProblemsTable`) | Every problem with severity, ID, object and message; Enter or double-click jumps to the field |
| Inspector | `workspace_panels.InspectorWidget` | The focused field: label, value, range, help |
| Time cursor | `time_cursor.TimeCursor`, `ResultsWidget.cursor_actions` | One time shared by the plots, the timeline, the dashboard and the output |
| Command | `actions.ActionRegistry.add(id, text, handler, category=, area=, shortcut=, tip=)` | Every command of the window: its palette entry, header and top-bar buttons, tooltip ("Save (Ctrl+S)") and shortcut row come from it |
| Command of a view built later | `ActionRegistry.reserve(id, text, handler, ...)`, then `adopt(id, view_action)` | A command whose action a view makes (Run this case, the time cursor keys): its place in the registry and the menus is kept by a disabled stand-in until the view is built (START-1) |
| Area | `shell.Shell.register(id, icon, label, content, order)`, `AreaPage.add_command(action)`; `content_later=True` and `AreaPage.set_content(screen)` | A top-level area of the navigation rail, hosting a screen, with its commands in its header; its screen can come after the window shows (START-1) |
| Value sheet | `value_sheet.ValueSheet(title, rows=[(name, value, unit)], note=, empty=)`; `set_rows(rows, tips=)` gives a row a tooltip (its source) | Several values of one thing, to be read: one row each, the number right-aligned in tabular figures beside its unit, a title and a note (frame, source). Never a sentence of numbers. The core gives such values as rows of (label, value, unit), the unit in the code's spelling; `units.display_rows` shows each unit as the window does ("kg*m^2" as "kg·m²") |
| Value table | `value_sheet.ValueTable(title, headers, rows, numeric=)` | A matrix (an inertia tensor) or a few rows with several columns (principal axes); a long or sortable list is a `DataTable` |
| Note list | `value_sheet.NoteList(kind, notes, empty=, fold_after=4)` | Notes (`"note"`, info icon, secondary text), warnings (`"warning"`, caution triangle) or findings (`"finding"`): one row each, the icon then the wrapped text; past `fold_after`, "Show n more". `text()` gives the lines behind a mark for copying. Never a block of dash-led lines |
| Elided label | `app_shell.ElidedLabel` | One line that ends in "..." rather than widening the window; the whole text is its tooltip |
| SVG plot | `svg_plot.SvgPlotView`: `set_image(svg, image)`, `load(svg)`, `target_rect()`, `size_settled`; `svg_plot.render_image` in a worker | A plot made as SVG (the thermal plots): drawn at its own aspect ratio, made again at the view's size once a resize ends |
| Event table | `EventTimelineWidget.table`, a `DataTable` over `event_timeline_widget._EventRows` | Events, sortable; Ctrl+C copies the selection as TSV |
| Own window | `breakout.Breakouts`: `register(id, widget, title)`, `button(id)` for the view's row of buttons, `detach`, `attach`, `toggle`, `attach_all`; `breakout.BreakoutPlaceholder` | A bigger view in a window of its own and back (3D View, Thermal, Budgets, the 3D View's map): the same widget, so nothing is built twice; its place shows the placeholder with Bring back; Ctrl+Shift+D, **View › Own Windows** and the palette |
| Ground map | `ground_map_widget.GroundMapWidget`: `set_scene`, `extend`, `set_frame`, `set_live`; `ground_map_widget.MapRenderer` and `render_map` in a worker; the look in `theme/ground_map_style.py` | Ground tracks, stations and visibility circles on a flat Earth (Results › 3D View's Map), painted by a worker into a `QImage`; the GUI thread draws only that image, the outlines of what the cameras see and the markers; the projection and its paths are in `ground_map_paths.py`, the cameras in `ground_map_cameras.py` (`engine/footprint.py`), the targets in `ground_map_targets.py`; `map_targets.MapTargets` joins them, their worker (`target_watch.TargetWatch`) and the panel of a place (`target_panel.TargetPanel`, beside the map or under it); an `EmptyState` without a run |
| Help page | `help_dialog.ManualDialog(parent, manual, title)`: `load(path)`, `show_section(slug)`; the look in `theme/manual_style.py` (`style_steps`, `add_pager`, `PAIRS`) | The user manual and the model pages: the contents and one search field at the left, one chapter at a time in a column of `theme.READING_WIDTH_PX` on `bg.canvas`; Qt's Markdown import restyled from the tokens (body 13 px at 150 %, headings 22/18/15 px, tables without a grid, code on `bg.raised`, lists at most two levels, screenshots decoded in a worker); Ctrl+F finds in the page, Alt+Left and Alt+Right go back and forward |

## Patterns

### Messages

A message says what is wrong and what to do, in the user's terms.

**Field names.** In the GUI a message names a field by its form label,
after its section:
`my-sat: Station keeping: Reboost thrust [N] must be > 0`.

- **How:** `gui/field_text.py` replaces the codes when the message is
  shown.
- **Unchanged:** the message itself, the command line and the Log keep
  the scenario file's names (`station_keeping.thrust_n`), which is where
  a user fixes them by hand.
- **Orbit messages** start "Orbit (Classical elements): ...".
- **A section is named once** in a message.

**Units.** A label carries its unit in brackets ("Dry mass [kg]"); a
dimensionless value has "[-]". The window shows every unit through
`gui/units.py`: a field's suffix ("97.59°"), a table heading
(`units.label`: "Off-nadir [°]"), a value beside its unit
(`units.shown`: "W*h" as "Wh"). Text written in the GUI uses the
display form ("0° = equatorial", "kg·m²"). It never uses the code's
ASCII spelling ("deg", "kg*m^2", "W/m^2"). Field names, JSON keys, the
command line, messages and files keep that spelling (UI audit B4,
UI-35).

**Labels, not identifiers.** A form names a code by its professional
term (`gui/field_text.py`):

- a device kind: "Star tracker" for `star_tracker`;
- a guidance mode: "Sun pointing" for `sunSafePoint`, as the Overview
  names it;
- a body: "Mars barycentre" for `mars barycenter`;
- a configuration parameter: "Residual propellant fraction" for
  `propellant_budget.residual_fraction`.

The code stays the item's data, so the file is written as before. An
engineer finds it on hover or as a muted second line. The user's own names (st-1) stay as
they are (UI audit B4, UI-08, UI-19).

**Dashes.** A dash in the window's text and in the manual is an en dash
with spaces (" – "), never "--"; a figure the run does not give is "–"
(UI audit B4, UI-34). Command-line flags keep their hyphens. A
template's description keeps its "--" in the file; Home shows it as "–"
(`load_scenario_widget.shown_dashes`, 2.13.1).

**One line first.**

- A toast shows the message's first line whole, on one line when it fits
  its 360 px.
- Long paths wrap inside its 360 px (a zero-width space after each `/`
  or `\`, in the displayed text only).
- A multi-line error or warning adds "(more in the Log)", and the Log
  has all of it.

**Confirmations name the object and the consequence** ("Replace the
earlier export?"). They are the only message boxes the app uses. A
confirmation shows the theme's caution sign (the Lucide triangle in
`status.caution`), never Qt's "?": the application style
(`theme/style.py`, `MESSAGE_ICONS`) gives every message box the theme's
status icons at `MESSAGE_ICON_PX` (UI audit UI-48).

**About (UI audit UI-48):** **Help › About SpaceMissionStudio** is a
small window of the app (`gui.about_dialog.AboutDialog`,
`theme.DIALOG_WIDTH["small"]`), not a modal message box. It shows the
name, the version, the Basilisk version and the licence (a row each,
the value in the monospace font). Then the licence lines, and the
Disclaimer and sources, Third-party licences and User Manual commands as
buttons, two in a row. The text scrolls on a small screen, and the
buttons stay in view. Close is its
default button. One window, kept when
closed.

### Feedback: which one

| Situation | Use | Never |
|---|---|---|
| A field's value is wrong | Field error + the form's banner + a Problems row | A message box |
| A value from a file is outside a field's range | The field shows the nearest value, is marked as a warning, and Problems says which value the scenario keeps | Clamping silently |
| A routine action finished (saved, exported) | Success toast | A message box |
| An action failed (a file cannot be read) | Error toast; full text in the Log | A message box |
| A dialog's input cannot be used | Dialog error above its buttons; the dialog stays open | Closing the dialog |
| A run failed | The run chip says so; the Log opens at the error | |
| Results no longer match the scenario | Stale results banner with Re-run | Silent stale plots |
| Something cannot be undone | A confirmation that names the object and the consequence | Proceeding without asking |

**Toast durations** (`feedback._REPORT_TOAST_MS`):

| Kind | Duration |
|---|---|
| error | 6 s |
| warning | 6 s |
| info | 4.5 s |
| success | 3 s |

**Status bar:** `report` also writes the message there.

**Where a toast sits (UI audit UI-54):** at the bottom right of the
work area (`feedback.toast_area`: a main window's central widget). Thus
it is never over the top bar, a panel or the status bar. It sits beside
the Inspector and above Problems.

It covers no control. The stack moves up, 4 px at a time. It stops when
no button, field, drop-down list, tab bar or link is under it (with 4 px
to spare). With no such place, it stays at the bottom. It looks again when
the window or the work area changes size. While it shows, it also looks
every 150 ms (for a page laid out or scrolled after its toast), about a
millisecond each time.

A mouse click goes through a toast to what is
under it (`WA_TransparentForMouseEvents`): a toast has nothing to click.

### Keyboard

Every command is in the action registry, and every command with a
shortcut shows it in its tooltip. Keyboard shortcuts (Ctrl+/,
**Settings › Keyboard**) lists them all. The command palette (Ctrl+K, the top bar's
search) finds, by name or an older name ("events" finds the Timeline):

- the registry's commands;
- the areas and the pages of Run and Results;
- the Scenario tree's pages, its spacecraft and ground stations;
- the panels (Inspector, Problems) and the Settings sections;
- the templates;
- the plotted series.

A command that cannot run now is disabled in every place at once: the
menu, the palette, the header or top-bar button and its shortcut. Its
tooltip and its palette entry say why (`ActionRegistry.set_available`).
Examples:

- Run with no scenario, with an error in the scenario or while a run
  goes;
- Clear time cursor while no cursor is set (UI audit B2);
- the scenario's commands with no scenario open;
- Undo and Redo with nothing to change back;
- Cancel run with no run going;
- Open in own window on a view without a window of its own (UI audit
  B12).

A palette row (UI audit UI-40) shows:

- the command's name, and its path written with "›";
- its shortcut in a column of its own at the right, in the monospace
  font;
- under a disabled command, the reason, which is also its tooltip (the
  registry's reason, else the "Off:" line of `widgets.set_off_reason`'s
  form).

**One path separator (UI audit UI-23, UI-40):** the window writes a
path ("Settings › Keyboard", "Run › Run") with "›" only, never ">". A
palette entry keeps `Category > Command` as its key (the shortcut table
below, the tests); the palette shows it with "›". An engine message
keeps ">" (the command line, the Log, the files); the Problems panel
shows it with "›" (`workspace_panels.window_path`). A test walks every
label, button, tooltip, action, tab and palette row of the window.

Commands with a **standard key** take the platform's own key for it
(Qt's `QKeySequence.StandardKey`), so their keys differ between systems.
The table gives them as Qt binds them without a desktop theme (the CI's
offscreen platform). Qt's documentation gives Ctrl+Shift+Z for Redo on
GNOME and KDE. A command is named by its palette category and its
label. They are also its menu's name and item in the menu bar (the Time
Cursor commands are under **Go › Time Cursor**).

The table keeps the palette's key, `Category > Command`, with ">":
`tests/gui/test_design_rules.py` reads each row in that form. Thus the
writing check does not read the table.

<!-- check-writing: off -->

| Command | Keys | Standard key |
|---|---|---|
| File > New scenario | Ctrl+N | New |
| File > Open... | Ctrl+O | Open |
| File > Continue last scenario | Ctrl+Shift+O | - |
| File > Save | Ctrl+S | Save |
| File > Save as... | Ctrl+Shift+S | SaveAs |
| File > Quit | none | Quit |
| Edit > Undo | Ctrl+Z | Undo |
| Edit > Redo | Ctrl+Y | Redo |
| Edit > Settings... | Ctrl+, | - |
| Run > Run | Ctrl+R | - |
| Run > Cancel run | Esc | - |
| Run > Run this case | Ctrl+Shift+R | - |
| Run > Continue | F5 | - |
| Run > Pause | F6 | - |
| Run > Step | F10 | - |
| Run > Clear time cursor | Alt+Backspace | - |
| View > Inspector | Ctrl+I | - |
| View > Problems | Ctrl+J | - |
| View > How was this computed? | Ctrl+Shift+I | - |
| Own Windows > Open in own window | Ctrl+Shift+D | - |
| Time Cursor > Next sample | Alt+Right | - |
| Time Cursor > Previous sample | Alt+Left | - |
| Time Cursor > Ten samples on | Alt+Shift+Right | - |
| Time Cursor > Ten samples back | Alt+Shift+Left | - |
| Time Cursor > Next event | Alt+PgDown | - |
| Time Cursor > Previous event | Alt+PgUp | - |
| Time Cursor > Start of the run | Alt+Home | - |
| Time Cursor > End of the run | Alt+End | - |
| Help > User Manual | F1 | - |
| Help > Keyboard shortcuts | Ctrl+/ | - |
| Help > Command palette... | Ctrl+K | - |
| Go > Go to Home | Ctrl+1 | - |
| Go > Go to Scenario | Ctrl+2 | - |
| Go > Go to Run | Ctrl+3 | - |
| Go > Go to Results | Ctrl+4 | - |
| Go > Go to Spacecraft model | Ctrl+5 | - |
| Go > Go to Orbit and lifetime | Ctrl+Shift+2 | - |
| Go > Go to Attitude and pointing | Ctrl+Shift+3 | - |
| Go > Go to Power | Ctrl+Shift+4 | - |
| Go > Go to Communications | Ctrl+Shift+5 | - |
| Go > Go to Thermal | Ctrl+8 | - |
| Go > Go to Software | Ctrl+9 | - |
| Go > Go to Timeline | Ctrl+6 | - |
| Go > Go to Exports | Ctrl+7 | - |
| Budgets > Add equipment item | Ctrl+Shift+N | - |
| Budgets > Remove equipment item | Ctrl+Del | - |
| Budgets > Copy as CSV | Ctrl+Shift+C | - |
| Attitude > Add pointing requirement | Ctrl+Shift+E | - |
| Attitude > Add pointing contributor | Ctrl+Shift+T | - |

<!-- check-writing: on -->

The view shown moves into a window of its own with **Open in own
window** (in **View › Own Windows**). The views: **Results › 3D View**,
the thermal page and the 2D map. In that window, or on its placeholder, it reads Bring back. A view's window carries the global
commands and those of its area, so their shortcuts work there too.

Run this case acts on the run picked in Results › Monte Carlo › Runs;
with none picked it is disabled and says so. The Time Cursor commands
work while Results has the focus. Remove equipment item and Copy as CSV
act on the Budgets page shown; from another area they show the Budgets
area first. The table is
checked against the registry by `tests/gui/test_design_rules.py`; a
standard key is checked against the running platform's binding.

**Shortcuts inside a view:**

| Where | Keys | Does |
|---|---|---|
| Timeline | Ctrl+F | Search the events |
| Timeline | Esc | Clear the search |
| Timeline's event table | Ctrl+C | Copy the selected rows as TSV |
| Mission Sequence list | Alt+Up, Alt+Down | Move the step |
| Mission Sequence list | Delete | Remove the step |
| Scenario tree | Up, Down | Pass through a group or a page's sections in the key's direction |
| Home, template cards | Arrows, Home, End | Move between the cards (Up and Down by a row on the screen, across the category headings) |
| Home, template cards | Enter | Open the card's template |
| Home, recent scenarios | Delete | Take the scenario off the list |
| Scenario JSON page | Ctrl+Space | Suggest what can be typed at the cursor |
| Scenario JSON page | Ctrl+Shift+Space | Describe the key at the cursor |
| Scenario JSON page | F8, Shift+F8 | Go to the next, the previous problem |
| Scenario JSON page | F2 | Rename the spacecraft, ground station or part named at the cursor, everywhere |
| Scenario JSON page | F12 | Go to where the name at the cursor is defined |
| Scenario JSON page | Ctrl+. | Quick fixes for the key or value at the cursor |
| Scenario JSON page | Shift+Alt+F | Format the text |

**Tab order.** Iteration 7b walked with Tab at 1280 x 720 through
Templates, the Scenario page, a spacecraft's page, Results, Events, Log,
End of Life and Budget. It found:

- every visible field, button and list is in the chain, in reading order;
- since M2a the toolbars are gone; the rail, the area headers and the top
  bar are buttons in the chain, and every command has a shortcut or a
  palette entry. The keyboard-only walk of the shell is M2b's.

### Themes

**Settings › Appearance** offers System, Light, Dark and Dim:

- **System** follows the desktop (`QStyleHints.colorScheme`).
- **Dim** (audit 2026-12 VC-07) is a calm low-light theme: surfaces off
  black and body text at about 11:1 (`tokens.BRIEF["dim"]`). System
  never picks it.
- **Storage:** `~/.spacemissionstudio/settings.ini`, key
  `appearance/theme`.
- **When it applies:** at once. `theme.apply_theme(app, mode)` sets the
  palette and the one application style sheet and emits
  `theme.signals.changed`; plots, diagrams and item colours connect to it
  and redraw (`theme.on_change`, `theme/items.py`). With System, a change
  of the desktop's scheme applies while the app runs.
- **Time:** about 0.36 s with every template opened in turn, then
  template 23 (1.3.1; 0.53 s before it, 6.1 s before the overhaul on the
  same machine: SRelD K-19); Qt re-polishes every widget, most of them
  hidden. The brief's 100 ms is not met (see [Known gaps](#known-gaps);
  `docs/DECISIONS.md`).

### Long operations

Every slow job runs in a `QThread` worker, so the window never waits
on it:

- **Simulations:** a job in the status bar with progress and Cancel (Esc, in its tooltip).
- **The AD10 budget's sweeps:** their button turns into Cancel while
  they run.
- **Lifetime estimates and reference-data downloads:** run in workers
  too.

A widget that owns a worker has `wait_for_worker()`:

- `MainWindow` calls it on close;
- tests call it before a widget is destroyed, because destroying a
  running `QThread` aborts the process.

Garbage is collected on the GUI thread only (`gui/background_threads.py`,
SRelD K-44). A collection that a worker started destroyed widgets in the
worker, and the process crashed. A QObject that Qt calls back and that
only its parent refers to keeps no Python attribute (B11).

Some signals come from a child while Qt deletes it: the model reset of
an item widget, and `currentChanged` of a tab or stacked widget. Such a
signal reaches its owner through `widgets.connect_while_alive`, never a
direct `connect` (`tests/gui/test_teardown_signals.py` checks it).

### Empty states

An empty view, list or panel shows `widgets.EmptyState`, the GUI's one
empty state (UI audit B3). It has a title, a line of text and the action
that fills it (Add, Run, Check, Browse...). A list shows it in the
list's place (`widgets.EmptyStack`), never a blank box. A short list is
as tall as its rows. Its Edit and Remove stay off until a row is
selected.

A panel, a short list or the room beside a table takes the compact form
(**Run › Thermal** › Heat flows before a node is picked). Thus the table
keeps the height. Reasons go in a short list under the text
(`EmptyState.add_detail`, the Timeline's run without events). No view
draws its own centred line of text any more, and the style sheet has no
"empty" label role.

An empty view says why it is empty and what fills it, for example:

- **Results Dashboard:** "No live telemetry yet", and a line that asks
  for a run of a scenario with Comms pointing (template 19).
- **Output:** why it is empty after a run without Report steps.
- **Log:** "Nothing logged yet in this session."
- **Run › Plan:** what a plan is; with no operations section, Open
  Template 35 (the template that has one), else Plan.
- **Spacecraft model › Design checks, before the first check:** "Not checked yet",
  with Check; after a check without findings, "No design finding." once.
- **Problems, with no scenario open:** "No scenario is open", never "the
  scenario is valid".
- **Explain, while the scenario does not validate:** "The scenario has
  a problem (see Problems): fix it to see its summary here."
- **A work area with no scenario open** (Scenario, Run, Results,
  Timeline, Reports; the window starts so): "No scenario is open", what
  the area works on, and New scenario (the primary action), Open... and
  Go to Home (`gui.app_shell.NoScenarioState`, under the area's title in
  place of its commands and content: `AreaPage.show_empty`).

The other empty states' buttons are secondary: the top bar's Run is the
view's one accent (UI audit B2).

### Views in their own windows

A bigger view can open in a window of its own (`gui/breakout.py`,
decision "Breakout windows" in `docs/DECISIONS.md`):

- **The same widget moves.** Its tab or slot shows a
  `BreakoutPlaceholder`: "<view> is in its own window", **Bring back**
  and **Show window**. **Bring back** is secondary: the top bar's Run is
  the accent. The tab keeps its index and its text.
- **Every view opens docked** at start ("Calm by default"); no window
  opens by itself. Closing the window brings the view back; so do Bring
  Back, the view's own button and Ctrl+Shift+D.
- **The window** has the app icon, the title "<view> - <scenario> -
  SpaceMissionStudio", the `bg.canvas` background (`QWidget[breakout="true"]`
  in `theme/qss.py`) and the theme of the app. Its geometry is kept in
  `layout.ini` and used again only on a screen that still exists.
- **Showing a view in its window** (a command, the palette, a live run)
  brings that window to the front; the main window keeps its area.

## Rules for new code

| Rule | Checked by |
|---|---|
| No colour, CSS size, font family or style sheet in `gui/` outside `gui/theme/`; take tokens, fonts and roles from the theme (the exceptions are listed in the test, each with its reason) | `tests/gui/test_design_rules.py::test_no_hard_coded_style_outside_the_theme` |
| A new token is derived in `theme/tokens.py` for both themes, and is in the table above | `tests/gui/test_theme.py::test_both_themes_have_the_same_tokens_and_the_selected_tint`, `tests/gui/test_design_rules.py` |
| A colour pair a widget draws is in `tokens.CONTRAST_PAIRS` | `tests/gui/test_dark_theme.py` |
| Whatever paints a colour itself redraws on `theme.signals.changed` | `tests/gui/test_dark_theme.py::test_a_live_switch_restyles_every_open_view` |
| The style sheet parses without a Qt warning | `tests/gui/test_theme.py::test_the_style_sheet_parses_without_qt_warnings` |
| A new spacecraft number has a labelled widget in the spacecraft form's `field_widget` map | `tests/gui/test_field_text.py::test_every_numeric_spacecraft_field_has_a_title` |
| A validation message starts with what it is about (`<spacecraft>: <field path> ...`, `sim_settings.<field> ...`) so the GUI can locate and label it | `tests/gui/test_field_text.py::test_no_template_message_shows_a_field_code` |
| A form grows no wider than `CONTENT_MAX_WIDTH_PX` | `tests/gui/test_wide_screen.py` |
| Validation is never a message box; a message box only confirms | `tests/gui/test_messages.py::test_no_information_warning_or_critical_message_box_is_left` |
| A command with a shortcut is in the table above | `tests/gui/test_design_rules.py::test_the_shortcut_table_matches_the_registry` |
| A widget with a worker thread waits for it before it is destroyed | `tests/gui/test_lifetime_widget.py`, `test_budget_widget.py`, `test_data_panel_widget.py` |
| Garbage is collected on the GUI thread only; the heavy first imports off it take turns | `tests/gui/test_background_threads.py` |
| Help text is short and plain | `tests/gui/test_label_text.py` |
| No "--" as a dash and no unit in its ASCII spelling in the GUI's strings or the manual; a suffix from a unit goes through `units.suffix` | `tests/test_gui_strings.py` |
| A device kind, guidance mode, body and configuration parameter has a label in `gui/field_text.py` | `tests/gui/test_labels.py` |
| Every input box has a visible border in both themes | `tests/gui/test_input_borders.py` |
| A command on a page or in an area header looks like a button, a check box or a segment, never plain text | `tests/gui/test_settings_page.py` |
| A path in the window is written with "›", never ">" (a palette row, a tooltip, a label, a Problems row) | `tests/gui/test_home_palette_run.py::test_the_window_writes_every_path_with_the_single_angle_quote` |

## Checking a change

Each view is checked against the standard's list:

- keyboard only;
- light and dark;
- long names and 10-year runs;
- empty and error states;
- 1280 x 720 and 2560 x 1440;
- the tests;
- no new colour, size or font literal.

The screenshots come from an offscreen `QApplication`:

```bash
QT_QPA_PLATFORM=offscreen python scripts/capture_screenshots.py out/light --theme light --size 1280x720
QT_QPA_PLATFORM=offscreen python scripts/capture_screenshots.py out/dark --theme dark --size 2560x1440
```

`scripts/capture_ux_audit.py` captures the template 22 walk-through the
audit uses.

## Known gaps

Where the app does not meet `docs/ui/UI_OVERHAUL.md` after the overhaul
(measured in `docs/ui/BEFORE_AFTER.md`, the reasons in `docs/DECISIONS.md`):

- **Live theme switch time:** about 0.4 s, not 100 ms (the brief). The
  application style sheet is applied to every widget (6.1 s before the
  overhaul; SRelD K-19).
- **Stalls over 50 ms** remain (SRelD K-23):
  - when a template is opened (72-134 ms);
  - on the first visit to a spacecraft page (157-168 ms);
  - in the spacecraft editor dialog (381 ms);
  - at the end of a run that ends in the first seconds after start-up
    (up to 0.3 s; 27-52 ms otherwise).
- **Tables:** Output, Monte Carlo, Budget, Compare, the Timeline,
  Exports › All exports, Settings › Keyboard and the Reference data window
  are `DataTable`s. These are still `QTableWidget`s:
  - the readouts, the scenario overview's table, the SIL comparison;
  - the facet and data-handling editors;
  - the model analyses' observers;
  - the 3D model's face properties and envelope;
  - the IDM-CIC import and the input differences dialog.

  They have the DataTable look (`set_table_look`, UI
  audit B9), but not its copy, column menu or fitting.
- **Spacing:** the 4 px grid is in the style sheet and the theme's
  `SPACE` and `FORM_SPACING`; since the UX/UI review of 2026-12 every
  layout built in code takes its gaps from them too
  (`tests/gui/test_design_rules.py`, decision UXP-1).
