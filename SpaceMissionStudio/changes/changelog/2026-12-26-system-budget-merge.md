### Added

- **The run can draw the system modes of the power budget.** On **Power ›
  Power modes**, choose the system mode that the run starts in, with or
  without margins. The battery then sees the load of that mode, not one
  constant load. A Mission Sequence step (controller **power**) changes
  the mode. An attitude mode can have a hold power, which adds to the
  load while the spacecraft holds it. The operations planner, the thermal
  model and the firmware bench use the same load. By default, nothing
  changes (B-27 to B-33).
- **Eb/N0 values and attenuation tables for the downlink.** The new page
  **Comms › Eb/N0 and attenuation** holds the Eb/N0 that a modulation and
  coding need, and the loss on the path over the elevation. The downlink
  uses the entries that you choose, in the run, the plan and every link
  budget. **Add published values** gives 18 values from ECSS, from JPL and
  for uncoded BPSK, each with its source (B-34 to B-37).
- **One budget report as PDF, Markdown or CSV.** **File › Export budget
  report...** writes the mass, power, pointing and link budgets of every
  spacecraft, with a summary, the findings and the provenance. The
  command is `budgets --report FILE`, and the Python function is
  `api.budget_report` (B-38, B-39).

### Changed

- **The `budgets` section is at version 4.** Older sections open as before
  and give the same results. Version 2.33.0 and earlier cannot open a
  scenario that has a version 4 section.

### Documentation

- **The merge of System Budget Studio is finished.** Its repository no
  longer exists, so the documents name it as an earlier tool. The import
  of its project folders is dropped (B-40).
