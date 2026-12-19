## Attitude area (AW-1 to AW-6, 2026-12-19)

Slice A-1 of the workspaces review
(`/mnt/project-files/reviews/workspaces-2026-12.md`). The owner chose
"All five, Budgets folded in" on 2026-12-19, which approves the pages
that move. No file format, command line or result changes.

- **AW-1: the pointing budget page moves; it does not show in two
  places.** Budgets › Pointing is gone and Attitude › Pointing budget is
  the same `PointingPage` with a spacecraft picker above it. **Why:** the
  review folds Budgets into the workspaces (D-4); one place is easier to
  find than two, and X-1 removes the rest of the Budgets area later.
- **AW-2: the command ids stay `budgets.pointing.*`; their area and
  palette group become Attitude.** **Why:** the ids are in saved keyboard
  settings and in the docs; only where the commands lead changes.
- **AW-3: the Overview's button opens the pointing budget in the area; a
  second button, Edit attitude control, opens the scenario form's
  attitude control.** **Why:** the area has no form section of its own
  until slice A-2 borrows it; until then the Scenario area is where the
  guidance mode and gains are edited. In Orbit only the second button is
  off and says why.
- **AW-4: the Overview's pointing budget column has the badge's words**
  ("All met", "Not met: N", "TBD values", "No
  requirement", "None"), with the status icon. **Why:** one vocabulary
  for one status.
- **AW-5: the pages fill from the scenario only while the area is shown**
  (as the Budgets area, B-23). **Why:** the Overview computes each
  spacecraft's pointing budget; an edit elsewhere should cost nothing.
- **AW-6: Control margins move from Software to Attitude** (they came
  with PR 515 as Software › Control margins, ACT-8; this changes ACT-8).
  The page itself is unchanged; it reads the scenario as the other
  Attitude pages do, and Close still cancels and waits for its test.
  **Why:** the gains and the margins are attitude control work, the
  subject of this area (WK-02); Software keeps the flight software
  projects and the SIL runs. The Overview has no gains columns: the
  Control margins page shows the read-out per axis.
