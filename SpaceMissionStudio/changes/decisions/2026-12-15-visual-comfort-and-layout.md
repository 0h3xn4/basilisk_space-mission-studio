## Visual comfort and layout (audit 2026-12 VC-01 to VC-14, 2026-12-15)

The visual comfort audit (`docs/audit/visual-comfort-2026-12.md` on the
audit branch, 14 findings). Burki approved the three decisions on
2026-12-15 ("All three as recommended"): VC-06, VC-07 and VC-09.

- **VC-1. The main window fits the screen at UI scale 150 % and 200 %
  (VC-01).** Every area page sits in a scroll area (`shell.PageScroll`)
  whose minimum is `PAGE_SCROLL_MIN` (320 x 120 px), the navigation rail
  scrolls (`shell.RailScroll`), and the window's minimum stays within
  `WINDOW_MIN_SIZE` (560 x 384 px) whatever area, tab or panel is open.
  Settings › Appearance names the largest UI scale at which the window
  fits this screen (`largest_fitting_ui_scale`: 150 % on 1280 x 720 and
  1366 x 768, 200 % on 1920 x 1080). **Why:** at 150 % on a 1280 x 720
  screen the window was 1054 px wide (the 3D View's toolbar) and 923 px
  (the Timeline), its status bar and right edge off the screen. A page
  that needs more room now scrolls inside the window.
- **VC-2. Dialogs fit the screen at every UI scale and cut off no text
  (VC-02, VC-03, VC-04).** A dialog's body is a `ScrollBody`; the fit
  filter keeps a shown dialog on the screen when its content grows; side
  by side forms of a `FormGrid` align their label columns separately (the
  phasing dialog was 860 px wide); the Walker pattern and solar activity
  choices are shorter, with the detail in a tooltip; the startup fetch
  dialog's text is no longer held to 420 px. `tests/gui/layout_checks.py`
  finds cut-off text (a label, button, check box or drop-down narrower
  than its text) and overlapping siblings; every dialog is checked at
  1280 x 720 at 100 % and 150 % and at 1920 x 1080 at 200 %.
- **VC-3. Error and warning toasts stay at least 10 s, wait while the
  mouse is over them and leave a trace (VC-05).** Each is logged
  (`spacemissionstudio.gui`, ERROR or WARNING) and shown in the status
  bar, once (a toast from `report()` is already logged). **Why:** a
  6 s toast that vanished under the mouse left no record of what failed.
- **VC-4. An error the user is still typing shows at the field only
  (VC-06, Burki's decision).** The field's own message shows at once;
  the banner and the Problems counts follow once the user leaves the
  field, pauses typing for `SETTLE_MS` (1 s), or the form is flushed. The
  Problems panel no longer opens by itself: its count in the status bar
  shows the change (rule G8 changed; `tests/gui/test_panels.py`). In the
  embedded editors the banner sits below the form, so the field being
  typed into does not move.
- **VC-5. A third theme, Dim (VC-07, Burki's decision).** Canvas
  `#1B1E23`, surface `#212429`, raised `#272B31`, hover `#2D3239`,
  borders `#353B44` and `#434A55`, text `#CDD1D7` (10.2:1 on the
  surface, 10.9:1 on the canvas), secondary `#A7AEB8`, muted `#9AA1AC`,
  accent `#6FA0F7`, text on the accent the canvas. Its shares are the
  dark theme's except the control border and disabled text (0.51) and
  the shadow (0.40). One status word changes, `status.critical.text`
  `#FF817A` (the brief's red was 3.6:1 on a selected row). Its plot
  colours are its own (VC-6). Light and Dark keep their look; System
  still follows the platform's light or dark setting, so Dim is chosen
  by hand (View › Theme › Dim, Settings › Appearance). **Why:** in the
  dark theme 93 % of the screen is near black and body text is 16:1,
  which makes text bleed for many readers with astigmatism; the light
  theme is 93 % near white. Dim is for long sessions in a dim room.
  `BRIEF["dim"]` is this app's own, not part of the shared brief.
- **VC-6. Every dark plot colour is 4.5:1 on the surface (VC-09,
  Burki's decision).** The dark palette is now `#7766FF #9CA30D #B66776
  #36A9A3 #DE28BA #CC8FED #7E75B8 #C742D0` (was `#5B4AEA #929D03
  #9D4B46 #15A8AE #BE1099 #B76CE9 #72579D #C642D0`); the dim palette
  `#787BFF #9DA303 #C67181 #3BA99E #F333C3 #D797FC #8584C2 #D255DC`, also
  4.5:1 on its surface. Same order and hue families. **Why:** slot 1
  (every single-series plot) was 3.18:1, slots 3, 5 and 7 3.1 to 3.3:1.
  Raising only those four broke the colour-vision floors (indigo and
  magenta moved onto violet, brick onto olive under deuteranopia), so
  the search (OKLCH, every slot free within 12 degrees of its hue) kept
  all the existing rules: CIEDE2000 floors on the first six slots
  (measured dark, dim: normal 19.1, 18.6; protan 10.7, 10.3; deutan 10.7,
  10.4; tritan 9.1, 9.2), OKLab 15 between neighbours, 9 from every
  status colour and the accent (a closer one at least 15 degrees of hue
  away), OKLCH chroma 0.09 or more, and as little change as possible.
  The 3D View and the live map take the new dark steps (5.1:1 or more on
  black). The light palette is unchanged.
- **VC-7. Hovered and selected rows and disabled text are checked
  (VC-10).** `CONTRAST_PAIRS` gains the status icons (3:1) and words
  (4.5:1) on `bg.hover` and `bg.selected`, `text.link` on `bg.selected`,
  and `text.disabled` at 3:1 on the canvas, surfaces and hover fill.
  Light changes, each moved in OKLab lightness steps of 0.005 until it
  passed: `status.critical` `#F94749` (was `#FF4D4F`), `status.serious`
  `#DB690E`, `status.caution` `#B57E03` (2.86:1 on a hovered row),
  `status.normal` `#069E5B`, `status.standby` `#2E90CF`;
  `status.critical.text` `#D9053F` (hue moved 5 degrees so it stays 15
  OKLab from the brick plot colour), `status.serious.text` `#B64B02`,
  `status.caution.text` `#956102`, `status.normal.text` `#037D3D`,
  `status.standby.text` `#0572AC`; `text.link` `#2461E9` (4.49:1 on a
  selected row). `DISABLED_SHARE` is now per theme, the control border's
  share (light 0.51, 2.41:1 before; dark 0.42, 2.73:1 on hover before).
  **Not changed:** the light canvas against the surface (1.07:1) and
  `border.subtle` (1.2:1). They are area edges, not text or controls,
  and changing them would change the light theme's look.
- **VC-8. A compact empty state is as tall as its lines at its current
  width (VC-08).** Its size hint follows its width (`EmptyState.sizeHint`)
  and is renewed when the width changes. **Why:** its vertical policy is
  Maximum, so it kept the height of its lines at their preferred width,
  and in the 277 px Trace panel its last line was cut off.
- **VC-9. Unticked attitude gains show four significant figures
  (VC-11),** as the legend beside them does. **Why:** the field showed
  `0.07388888888888889` and cut off its unit. An unticked gain is not
  written to the file, so the engine still applies the exact value; a
  gain the user ticks is the value shown.
- **VC-10. Shorter versions before a cut, and room where there is room
  (VC-12).** The top bar leaves out the source, then the save state's
  word (its icon still shows it), before it cuts the run state
  (`ElidedLabel.set_variants`); the whole text stays its tooltip. The
  run phase in the status bar may take 480 px (was 320) while the bar has
  room. Home's category and text filters go under the "Templates" title
  in a narrow column, and one under the other in a narrower one. The
  Walker and solar activity choices are shorter (VC-2). **Not changed:**
  the order of the top bar's text (save state, run, source), which tests
  and HF-17 rely on.
- **VC-11. Budgets › Equipment: the lower tables are tabs, a shared
  source is said once (VC-13).** The power modes, system modes and power
  settings are tabs below the equipment list, each at the full width.
  When every item (two or more) has the same mass source, a note above
  the list says it and the Mass source column is hidden; **Edit Sources**
  shows the column until another spacecraft is shown. **Why:** at
  1280 x 720 the page had four scroll regions, one scrolled sideways and
  one cut a row, and template 23 repeated its source in all 14 rows. The
  side-by-side widths of UI audit B12 (`fit_lower`) went with the
  splitter.
- **VC-12. Reduce motion follows the system until the user sets it, and
  stills busy bars (VC-14).** Unset, it reads the system's setting once
  (`theme.system_reduces_motion`): Windows "Show animations in Windows"
  (`SPI_GETCLIENTAREAANIMATION`), GNOME's `enable-animations`
  (gsettings) and macOS "Reduce motion" (`defaults`), each with a 2 s
  limit; anything else is "animations on". With it on, a progress bar
  that does not know how long a task takes is hidden while it would
  only move (the run's, until the run reports a fraction, and the
  reference data fetch's); the words beside it say what runs. GUI tests
  pin the system setting to "animations on" (`tests/gui/conftest.py`),
  since a Windows runner may have animations off.
- **VC-13. In a window narrower than 1455 px the Inspector opens at
  `theme.INSPECTOR_SHARE` (22 %) of its width.** Before VC-01 the area
  stack was as wide as its largest page, hidden or not, which squeezed
  the Inspector to about 277 px at 1280 px; every layout beside it was
  made and tested at that width. With the pages scrolling (VC-01) it
  opened at its full 320 px, and on Windows' fonts the Attitude control
  page, the sensor and actuator forms and Budgets › Power's tables
  scrolled sideways. **Why 22 %:** 282 px at 1280 px keeps the room those
  pages had, and from 1455 px it is `INSPECTOR_WIDTH` as UI-56 chose. A
  width the user drags it to, or a saved layout's, is kept; Reset Layout
  fits it again.
- **VC-14. Rows that keep to their room.** A vector's Normalize goes
  under its x, y and z boxes when the line has no room, so the row is no
  wider than its boxes and unit; the template wizard's hint goes under its
  field where beside it would take more than two lines (an 800 px screen
  gave it 64 px, seven lines, once the dialog stayed on the screen); the
  pointing parameters' legend and the space-weather sheet's note wrap; the
  project import report cuts a long folder in its middle (whole in its
  tooltip). Two event filters (main window, Home) read their widgets with
  `getattr`: a window that Python's garbage collector frees has its
  attributes cleared while Qt still deletes its children, whose last
  events still reach the filter.
- **VC-15. The 3D view bar wraps.** The model view's bar (standard
  views, Fit, Display) is a flow layout that goes onto a second line in a
  narrow view. On one line its 476 px held the model editor 1156 px wide
  at UI scale 150 %, against 853 px of room on 1280 x 720 (the
  dialogs-fit test, once the S4 picking bar merged). Its least width is
  now the widest button.
