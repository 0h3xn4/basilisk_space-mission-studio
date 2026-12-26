## Solving for values in the app (TG-9 to TG-12, 2026-12-25)

The fourth and last part of "Sweep, then targeting" (UXR-S6), which
Burki chose on 2026-12-20.

- **TG-9 Scenario › Solve, after Scenario › Sweep.** Two lists, each with
  the picked item's form under it: the variables and the goals. A
  variable's optional numbers each have a tick, so "not set" stays
  distinct from 0. Add gives the first burn's first component and a goal
  after the last labelled command. **Why:** the same list and form as
  the sweep's variables, so a user who knows one knows the other.
- **TG-10 Solve is a run mode.** It runs as a sweep does: one at a time,
  with the progress strip and Cancel. Each run is listed in **Results ›
  Solve** as it ends. **Why:** a solve flies many runs, so
  seeing them come in shows that it moves and where it goes.
- **TG-11 Apply solved values is one edit, and only for a met solve.**
  The values go into the edited scenario through the same writers the
  solver used, and Undo takes them back. **Why:** a solve proposes
  (TG-5). Applying a solve that missed its goals would put values in the
  scenario that meet nothing.
- **TG-12 Results › Solve shows the best run.** It lists the variables
  (start, solved, change), the goals (target, achieved, tolerance, met)
  and every run with its largest miss in tolerances. **Why:** the best
  run is what Apply writes; the runs show how the solve got there.
