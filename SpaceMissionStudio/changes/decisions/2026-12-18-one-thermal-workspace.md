## One Thermal workspace (thermal coherence review S2, TCW-1 to TCW-7, 2026-12-18)

The owner chose "All four, triangles opt-in" on 2026-12-18, which
includes slice S2 (`reviews/thermal-coherence-2026-12.md`, section 5).

- **TCW-1: the list follows the work: Overview, Model, Cases, Solve,
  Results, Studies.** Model and Cases are the thermal editor's tabs
  (Cases and Solver make Cases, named "Cases and Monte Carlo" and
  "Margins and solver"); Results is the thermal page's tabs but Studies,
  which is its own node (TC-11). A tab the editor gains later (the mesh
  workbench of slice S3) becomes a node of Model by itself. **Why:** the
  review found the job spread over nine places (TC-07). Run › Thermal
  and Results › Thermal stay as places of the same page: nothing that
  users reach today goes away.
- **TCW-2: Model shows the Scenario Editor's own Thermal model section,
  moved, not a second editor.** `SharedTab` takes a view that is already
  a tab of its first place, and `forget()` ends a sharing.
  `ScenarioEditorWidget.thermal_form(name)` builds the spacecraft's form
  through that section. The section goes back to its form when another
  area shows, so the Scenario Editor and the Problems panel find it
  there. A form built again (an edit made outside it, Undo) deletes its
  section; Model then borrows the new form's. **Why:** one set of
  widgets: edits, validation, Undo and problem marks work as they did,
  and nothing is built twice. The first open builds the form (about
  0.35 s for template 33, as the Scenario area takes).
- **TCW-3: Edit thermal model opens Thermal › Model; Thermal Results opens
  Thermal › Results.** The Scenario tree's Thermal model node is
  unchanged. **Why:** TC-07, the editor left the area.
- **TCW-4: the workflow strip has four steps and one next step.** Each
  step is a button with its status icon and words (never the colour
  alone); a click opens its page. The next-step button is secondary: the
  top bar's Run stays the one accent (UI-03). Run and solve remembers the
  run it started ("Run 5") and solves when that run is on the thermal
  page; a later run ends the wait (that run failed, or was another
  mode). The strip reads the page through `ThermalWidget.page_state()`
  and follows its Solve button's state, its analysis and its findings.
- **TCW-5: kept solves are for the session only.** One per run (its
  result) and spacecraft, at most 8 (each holds its temperature
  series), and only those of the scenario opened. A thermal page cleared
  on a run and spacecraft with a kept solve shows it again by itself.
  Nothing is written. **Why:** TC-09 without a file change; storing a
  solve with its run is slice S6.
- **TCW-6: one name for each page.** User texts say Thermal › Solve,
  Results or Studies; "Run › Thermal" stays only as the tab's name in
  Run.
- **TCW-7: the Solve node asks the page for its Solve monitor** (slice S1,
  `show_monitor`) and the Results and Studies nodes for its results
  (`show_results`), when the page has them. Before the first solve the
  monitor is empty. The Solve node then leaves the page as it is, with
  its Solve button or its results.
- **TCW-8: a window that Qt enlarges at show is centred again**
  (`breakout.Breakouts.detach`). The minimum size read before show can
  be smaller than the one Qt applies at show (Windows fonts). Polishing
  first did not change the size read on Linux. So the window is centred
  again after show when its size changed. This applies only to a window
  that was centred: not a saved rectangle, Wayland or a maximised window.
