### Added

- **Parameter sweeps** (decisions PS-1 to PS-8, UXR-S4). A scenario can
  hold a `sweep` section: one or more values from a fixed list, each
  with the values it takes. Examples are an altitude, a dry mass, a burn
  component or the run's epoch. A grid flies every combination; a
  paired sweep flies the n-th values together. `spacemissionstudio
  sweep SCENARIO --out DIR` flies one run per point, several at once.

  It keeps every point's outcomes and requirement results in
  `DIR/sweep.json` and can write them as a CSV table.
  `sweep --summarize DIR --point N` flies one point again as a normal
  run. The outcomes and requirements are the scenario's Monte Carlo
  ones. A point the scenario cannot take is kept as an invalid row with
  its reason. The scenario file moves to schema version 18 (`sweep`);
  older files open unchanged, and their results do not move. A sweep
  editor and a **Results** page for sweeps come in a later release.
