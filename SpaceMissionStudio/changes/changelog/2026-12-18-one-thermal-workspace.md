### Changed

- **The Thermal area holds the whole thermal job, in the order of the
  work** (thermal coherence review S2, TC-07, TC-11). Its list is
  **Overview**, **Model** (Nodes, Faces, Couplings, Heat loads),
  **Cases** (Cases and Monte Carlo, Margins and solver), **Solve**,
  **Results** (Temperatures to Notes) and **Studies**. Model and Cases
  show the thermal model editor in the area. It is the same editor as
  Scenario › Spacecraft › name › Thermal model, so edits, Undo and the
  Problems panel work as before. **Edit thermal model** (Overview, the
  empty thermal page, the command palette) opens it under Model, and no
  longer leaves for the Scenario area. Studies is a step of its own, not
  a tab among the results. Run › Thermal and Results › Thermal stay: they
  show the same page.
- **One name for each page.** The texts that said "Run › Thermal" now say
  Thermal › Solve, Results or Studies.

### Added

- **A workflow strip above the Thermal pages** (TC-08): Model, Run, Solve
  and Results, each with its status icon and words ("Solve: 4 cases, the
  model changed since"), and one button for the next step: Run and solve,
  Solve, Solve again (model changed) or Show results. Run and solve runs
  the scenario, then solves on that run.
- **Kept solves** (TC-09): a new run no longer discards a thermal solve.
  The solve of each run and spacecraft is kept for the session (at most
  eight, not saved), and Kept solves shows one again with its run,
  without a new solve.

### Fixed

- **A view opened in its own window stays centred when Qt enlarges it as
  it shows.** On Windows, the Thermal window opened 59 px right of the
  main window's centre. Its fonts made it wider than the size it was
  centred with. It is now centred again after it shows.
