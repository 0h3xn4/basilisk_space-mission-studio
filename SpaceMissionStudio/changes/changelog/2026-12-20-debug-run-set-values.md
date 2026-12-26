### Added

- **Set a value while a debug run is paused** (transparency release R5,
  slice TR-R5-19). The Inspect panel sets a spacecraft state (position,
  velocity, attitude, body rate; on States) or a number of a message
  (on Messages). A state is where the next task step starts; a message
  value holds until its module writes it again. Each value set is kept
  in the run's provenance record (`debug_edits`: the time, the target,
  the value before and after, the unit). "Trace inputs at this time"
  refuses such a run, because a run again would not have the values.
- **Replayed Monte Carlo cases in a debug run** (slice TR-R5-20): a test
  shows that a case stopped, stepped and run on to its end gives the
  batch's positions.
