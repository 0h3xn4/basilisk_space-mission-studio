### Added

- **Solving for values (targeting)** (decisions TG-1 to TG-8, UXR-S6).
  A scenario can hold a `solve` section: values to change, such as burn
  components, orbit elements or a time of flight, and goals. A goal
  names a labelled Mission Sequence command, a spacecraft and a
  quantity, such as the radius, the eccentricity or a position
  component. `spacemissionstudio solve SCENARIO` flies the scenario
  again and again and finds the values that meet every goal.

  It prints each run and the values found, and `--apply FILE` writes
  the scenario with them. On GMAT's Hohmann transfer sample it finds
  the two-body Hohmann burns within 0.002 m/s. A Mission Sequence run
  now also keeps each spacecraft's state after every labelled command.
  The scenario file moves to schema version 30 (`solve`); older files
  open unchanged, and their results do not move.
