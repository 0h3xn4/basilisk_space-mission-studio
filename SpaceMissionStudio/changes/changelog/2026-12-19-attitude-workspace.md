### Added

- **An Attitude area on the rail** (workspaces review 2026-12, slice A-1,
  WK-02; `Ctrl+Shift+3`, Go › Go to Attitude and pointing). Its
  **Overview** has a row for each spacecraft. The row gives its state
  ("Controlled", "No controller" or "Needs Full attitude") and guidance
  mode. It counts the actuators and sensors by kind and gives the pointing
  budget status. **Open pointing budget** opens the budget of the spacecraft
  that you pick. **Edit attitude control** opens its attitude control in
  the Scenario area.

### Changed

- **The pointing error budget moved from Budgets › Pointing to Attitude ›
  Pointing budget.** The page, its commands (Tools › Pointing Budget,
  `Ctrl+Shift+E`, `Ctrl+Shift+T`), its Copy as CSV and its "Measured
  from Run N" are the same. A problem or a trace that names a field of the
  pointing budget opens it there. The Budgets area keeps Equipment,
  Power, Mass and Propellant.
- **Control margins moved from Software › Control margins to Attitude ›
  Control margins.** The page, its read-out, Run the test and Save... are
  the same. The Software area keeps Projects and SIL runs.
