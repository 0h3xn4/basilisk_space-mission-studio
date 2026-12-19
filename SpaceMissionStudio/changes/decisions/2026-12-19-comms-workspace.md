## Comms workspace (CW-1 to CW-6, 2026-12-19)

Slice C-1 of the workspaces review
(`/mnt/project-files/reviews/workspaces-2026-12.md`, §5.3 and §7). The
owner chose "All five, Budgets folded in" on 2026-12-19. No file format
and no result changes.

- **CW-1: Ground stations and Links are borrowed, not copied
  (`comms_workspace.BorrowedScenarioPage`).** The content of the Scenario
  tree's page moves into the Comms page while the Comms area shows
  (`QScrollArea.takeWidget`/`setWidget`) and goes back when another area
  shows. **Why:** one editor, so Undo, the Problems panel and the field
  paths work as in the Scenario area; the Scenario page is empty only
  while no one can see it.
- **CW-2: a station's Edit (and Add) on Comms › Ground stations shows
  the Scenario area at the station's form.** **Why:** a station's form is
  a node of the Scenario tree; borrowing every station node too is work
  for slice C-2.
- **CW-3: the Overview's state words are Downlink and data, Downlink,
  Data, no downlink (caution icon: the memory only fills), Links only,
  No radio.** The figures come from the scenario only: the run's margins,
  passes and data come with slice C-3. **Why:** the scenario is all the
  workspace can read before C-3, and "Data, no downlink" is the mistake
  WK-01 describes (a setting that is off, and nothing says so).
- **CW-4: Tools › Link budget at a geometry... and What if... open the
  page Comms › Link budget; the window is gone.** The review lists the
  page as "the Tools window as a page". **Why:** one place for the
  budget; the command, its keywords and the What if... button stay, so no
  path that people use is lost.
- **CW-5: the area reads the scenario only while it shows** (when it
  shows, and 250 ms after `ScenarioEditorWidget.problems_changed` while
  it shows). **Why:** no cost for an area no one looks at, and no line in
  the window's per-keystroke refresh that the other wave 2 slices also
  edit.
- **CW-6: the wiring is in `gui/main_window_comms.py`
  (`add_comms_area`), called once at the end of `_fill_areas`.** The
  breadcrumbs read any workspace's list (`Workspace.current_path`).
  **Why:** the four wave 2 slices change `main_window.py` at the same
  time; one call each keeps their merges small.
