### Added

- **Comms › Spacecraft radio and data** (workspaces review 2026-12,
  slice C-2): the spacecraft form's Communications section (RF link, data
  handling, comms pointing), borrowed, not copied. An edit there is an
  edit of the scenario (Undo, the Problems panel).
- **Comms › Results** (slice C-3): the Results Plots view on the Link and
  Data plots, the run's passes, downlinks and antenna obstructions on a
  Timeline of their own, the antenna obstruction table of the model
  analyses, and **Link margins**: a row for every RF link of the run
  (each downlink to each ground station, each link of the scenario) with
  its passes, time in view, lowest and mean margin, time closed, largest
  Doppler shift and data sent, read from the run's series.
- **Go to > Communications > <page>** in the command palette.

### Changed

- **Edit radio and data on Comms › Overview opens Comms › Spacecraft
  radio and data**, in the area, not in the Scenario area.

### Fixed

- **Comms › Link budget now points to Comms › Results › Link margins for
  a run's own link margin** (WK-05): the margin of each link has a page
  of its own.
