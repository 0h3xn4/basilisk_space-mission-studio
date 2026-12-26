### Added

- **Copy as script on Results › Compare and Results › Monte Carlo.**
  On Compare, the script runs each ticked run again. It uses the values
  and the project parameters of each run. Then `api.compare` compares
  the oldest run with each other run. The script prints each figure of
  the summary and each event.
- On Monte Carlo, the script runs the batch again with `api.monte_carlo`.
  It prints the runs, the failed runs and the spreads at the end. The
  button is on only while the scenario open is the batch's own (TR-135).
