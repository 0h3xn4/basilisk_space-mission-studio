### Fixed

- **A rare error right after the start.** The app loads the simulation
  engine in the background. If you started a run or changed an orbit at
  the same moment, it could stop with a "deadlock detected" message. Now
  the second one waits for the first.
