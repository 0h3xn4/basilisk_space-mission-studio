### Added

- **Worst case per node, with review margins** (thermal review R5,
  TH-05). Run › Thermal › Summary first shows each node's coldest and
  hottest temperature over every case, with the case that gives each,
  its margins to the operating range and its status. A new `margins`
  section of the thermal model (Spacecraft › Thermal model › Solver ›
  Margins) sets an uncertainty margin, which widens the computed range
  before it is held against the limits (ECSS-E-ST-31C), and acceptance
  and qualification margins, which give the test ranges. With no margin
  (the default) the verdicts are as before; the temperatures never
  change. A node that keeps its limits only without the margin gets the
  finding `thermal.margin`. The record holds the table
  (`results.worst_case`), the exports add `thermal_worst_case.csv`, and
  `spacemissionstudio thermal` prints it.
- **Studies are kept and saved** (thermal review TH-09). The last sweep
  or sensitivity table stays on Run › Thermal › Studies after the next
  Solve, marked as made on an earlier solve. **Export table as CSV...**
  beside the study buttons writes it with its provenance, and **Save... ›
  Everything to a folder...** puts it in `thermal.json` (`studies`) and a CSV file.

### Changed

- **The thermal section has version 2** (decision TW-01). It adds
  `margins`. Files of version 1 open as before; a model without margins
  is still saved as version 1, so every template saves, hashes and
  computes as before. Versions before this one do not open a model that
  sets margins.
