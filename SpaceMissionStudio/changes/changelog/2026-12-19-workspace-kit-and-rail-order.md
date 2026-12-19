### Changed

- **The navigation rail follows the order of the work** (workspaces
  review 2026-12, slice W0-2, decision D-2). Thermal and Software now sit
  after Budgets and before Timeline and Exports, where the subject
  workspaces (Spacecraft model, Orbit, Attitude, Power, Comms) will join
  them one slice at a time. Every shortcut stays as it was: Ctrl+6
  Timeline, Ctrl+7 Exports, Ctrl+8 Thermal, Ctrl+9 Software. The Go menu
  lists the areas in the same order.
- **The Thermal and Software lists look like the Scenario tree.** They
  are flush with the area's edge, no longer inset in a box, and their
  rows have the Scenario tree's height.

### Fixed

- **The Thermal and Software lists had rows 16 px apart instead of
  24 px** (WK-14). They were filled at start-up, before the style sheet
  reached them, and nothing laid them out again. They are now laid out
  again when they show and when the style or font changes.
- **Software › SIL runs starts at the top of the page.** Before the
  first SIL run, its text and list sat in the middle of the page's
  height.
