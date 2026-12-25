### Added

- **Decision logs of the controllers in a debug run** (transparency
  release R5, slices TR-R5-17 and TR-R5-18). Station keeping, phasing
  keeping, GEO station keeping, the data ledger and the downlink gate
  record each decision they make: the time, the rule that fired, the
  outcome and the values they compared (for example "reboost starts,
  because the smoothed altitude fell below the target altitude less the
  deadband"). "Why this value?" on a sample of a series one of them
  logs shows the decision and its values. A normal run records nothing
  and computes nothing more.
