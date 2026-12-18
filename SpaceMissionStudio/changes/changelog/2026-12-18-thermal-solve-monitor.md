### Added

- **Follow a thermal solve as it runs** (thermal coherence review
  TC-01, TC-02, TC-10). Solve used to give one line of text for
  minutes. Meanwhile the page said "No thermal result. Press Solve".
  Now the page shows the Solve monitor while it solves:
  - the case and step now, a bar, the time elapsed and about how long
    is left;
  - a table of the cases: their state, orbits, what was left to go,
    heater-sizing steps and time;
  - a chart of each periodic start converging against the tolerance;
  - a log of every step, to copy or export.

  **Cancel** stops the solve at its next step and keeps the cases
  already solved. Each case shows in the tabs as soon as it is solved.
  A case that cannot be solved no longer drops the others. **All
  cases** beside **Solve** picks the cases to solve. The status bar
  shows the solve from any area. **Solve log** shows the monitor again
  after it. The temperatures do not change.
