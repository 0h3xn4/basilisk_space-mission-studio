## Thermal and Software areas (thermal review R2, FSW review SW-10, 2026-12-15)

Burki chose "Wave 1 plus Software area" on the FSW review's card
(2026-12-15 12:48 UTC): one Software area on the rail, built with the
thermal review's R2 workspace in one design. This also answers the FSW
review's D2: decision FIL-6's "Reports › Firmware" is the Software area
now. No file format, no computed value and no command line changes.

- **WS-1. One workspace design: an area whose page is a side list of
  pages, the Scenario area's tree (`gui/workspace_area.Workspace`, a
  `PageTree`).** **Why:** the Scenario area already works this way, with
  its keys, problem counts and `MainWindow.show_view`; a second kind of
  side list would be one more thing to learn. A later page (Build,
  Tests, Report of FIL; Cases of R6) is one more `add_page`.
- **WS-2. Thermal and Software come after Exports on the rail, with
  Ctrl+8 and Ctrl+9.** **Why:** Ctrl+1 to Ctrl+7 keep their areas, so no
  shortcut that users know changes. Their commands' area ids are
  `thermal` and `software` (`gui.actions.AREAS`).
- **WS-3. Thermal › Analysis is the same thermal page as Run › Thermal
  and Results › Thermal: a third place of its `SharedTab`. The page's
  tabs are the list's sections there, and its own tab bar is hidden
  while the area holds it.** **Why:** one page, one set of results and
  workers (TF-3). Run › Thermal and Results › Thermal stay, because the
  manual and users find the page there. `SharedTab.moved` and the
  breakout's `changed` show the tab bar again when the page is in
  another place or its own window.
- **WS-4. The thermal model is edited where it was, in Scenario ›
  Spacecraft › name › Thermal model; Thermal › Thermal model lists each
  spacecraft's model and opens it there (Edit Thermal Model, or a
  double-click).** **Why:** the model is an input of the scenario, and
  its form belongs to the spacecraft's form, which the scenario editor
  builds again on Undo, a list change or a mode change. Moving the live
  form to another area would leave it stale after such a rebuild. The
  table gives the overview R2 asked for (state, nodes, conductors with
  heat pipes, radiative links, heaters, cases; the three presets when
  the model names no case), and in Orbit only mode says that thermal
  needs Full attitude.
- **WS-5. Software › Projects is the Flight Software page as it was,
  without the comparison; Software › SIL runs holds the comparison and a
  list of this session's SIL runs (finished time in UTC, spacecraft,
  outcome, steps, dropped steps). Picking a row shows its comparison
  again. A run that did not start is a row too ("Not started").**
  **Why:** the review puts SIL results with the runs, not under the
  exports (FSW-UX-06). The list is for this session only, as the run
  history's failed runs are: the app keeps no SIL report on disk unless
  the user saves it, and a stored list would be a new file. The SIL
  options stay on Run › Run (one Run, U-18); **Prepare a SIL Run** goes
  there in SIL mode. Exports keeps its rows for the flight software
  project and the SIL report, which now name and open these pages.
- **WS-6. Two Lucide icons are added from the pinned `lucide-static`
  1.52.0 package (checksum as recorded): `thermometer` (Thermal) and
  `cpu` (Software).** **Why:** the bundled set had no icon for either
  subject. Same package, same licence, so no new dependency.
- **WS-7. The rail's least height is its buttons' own height
  (`NavRail.minimumSizeHint`), so the rail scroll area (VC-01) scrolls
  instead of cutting the buttons.** **Why:** a rail button's least
  height is the style's 32 px control height, under its 37 px icon
  height. With eleven buttons at 1280 x 720 and the Problems panel open
  (464 px of room for 498 px), the layout cut each button to 35 px. Now
  the rail scrolls by 34 px there; the window's least height does not
  change, because the scroll area's least height is still 120 px.
