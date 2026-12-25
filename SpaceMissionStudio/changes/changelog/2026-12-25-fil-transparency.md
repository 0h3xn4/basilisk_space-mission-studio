### Added

- **Firmware in the loop: each firmware series says who made it** (slice
  FIL-23). `fil_report.json` gives each case's series their lineage. The
  firmware's outputs name your program by its SHA-256. A run with
  firmware on the wheels records it in `provenance.json`: each program,
  its SHA-256, the step the run took and the isolation in force.
- **Firmware in the loop: the pipeline shows the firmware (FT23-5).** A
  closed-loop run's `pipeline.json` marks the wheel firmware as an
  external program with its SHA-256 and build key. Its build journal
  says where each motor drive parameter came from.
