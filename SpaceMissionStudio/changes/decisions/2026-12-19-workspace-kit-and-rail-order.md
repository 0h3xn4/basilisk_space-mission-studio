## Workspace kit and rail order (WSK-1 to WSK-6, 2026-12-19)

Slice W0-2 of the workspaces review
(`/mnt/project-files/reviews/workspaces-2026-12.md`, §5.0 and §6). The
owner chose "All five, Budgets folded in" on 2026-12-19, which approves
D-2 (one rail area per workspace, 15 areas), D-3 and D-4.

- **WSK-1: one table of the rail's areas, `gui.shell.RAIL_AREAS`.** Each
  entry has the area's id, icon, rail label, shortcut, full name and
  palette words. The window, the Go menu and the tests read it.
  **Why:** the order lived in `MainWindow._AREAS`, the palette words in a
  second dict and the Go menu in a third list; one table keeps them in
  step.
- **WSK-2: Ctrl+1 to Ctrl+9 keep their areas; the five subject
  workspaces take Ctrl+Shift+1 (Spacecraft model) to Ctrl+Shift+5
  (Comms), in rail order.** So Timeline (Ctrl+6) and Exports (Ctrl+7)
  sit below Thermal (Ctrl+8) and Software (Ctrl+9). **Why:** people
  have learned the keys; slice X-1 decides Ctrl+5 when Budgets goes.
- **WSK-3: a subject workspace joins the rail when its slice builds it
  (`RailSlot.later`, `MainWindow.add_workspace_area`).** Its Go command
  goes into its place in the Go menu then (`menu_bar.place_command`).
  **Why:** no empty area on the rail meanwhile, and each wave 2 slice
  adds one line to `main_window.py` instead of editing a shared list
  that five threads change at once.
- **WSK-4: short rail labels, full names in the header, the tooltip and
  the Go command** ("Model" and "Spacecraft model", "Comms" and
  "Communications"). **Why:** the rail is as wide as its longest
  label, and "Spacecraft model" would make it wider for every area.
- **WSK-5: the kit (`gui/workspace_kit.py`) is the Thermal area's parts,
  taken out of it; Thermal now uses them.** Overview table, spacecraft
  picker, borrowed form section, the Plots view with a group filter
  (`share_plots`, `PlotCatalog.set_groups`), the Timeline of some event
  kinds (`EventTimelineWidget(kinds=...)`). **Why:** one implementation
  that the Thermal tests already cover; the five workspaces add pages,
  not copies. The icons rotate-3d, zap and satellite-dish are bundled
  now for Attitude, Power and Comms.
- **WSK-6: every workspace list is flush with the area's edge, its pages
  at the page inset (`Workspace.inset_pages`), and its rows laid out
  again when it shows or the style changes (WK-14).** A row above the
  pages (`Workspace.add_header`) holds the thermal workflow strip or a
  workspace's spacecraft picker. **Why:** the lists were filled before
  the style sheet reached them, so their rows kept the bare font's
  16 px; and the Scenario tree, the model for the lists, is flush.
