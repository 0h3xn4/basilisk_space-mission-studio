### Added

- **Orbit batch envelopes** (backlog item MC-L1, decision MC-54).
  Results › Monte Carlo › Plots of an orbit batch now has the envelope
  of the altitude and of the radial, along-track and cross-track
  offsets: the percentiles of all the runs at each step, as a thermal
  or operations batch already had.
- **Add cases... and a convergence plot in the window** (backlog item
  MC-L2, decisions MC-55 and MC-56). Results › Monte Carlo has **Add
  cases...**: it adds cases to the orbit batch shown, as
  `monte-carlo --add-cases` does, in the background with progress and
  Cancel. It first offers the runs that the requirements still need. The
  Requirements tab plots the picked requirement's estimate and upper
  bound against the number of cases, with its allowed probability.
- **Custom outcomes pick their series from a list** (backlog item
  MC-L3, decision MC-57). The Series field of a custom outcome lists
  the series that a run records for the spacecraft picked. A typed name
  still works; a note says when the scenario does not record it.

### Fixed

- **Run this case runs a case added to the batch.** A case added with
  `--add-cases` was refused ("the batch has no case N"), because the
  check used the scenario's number of runs, not the batch's.
