## SIL requirement criteria (FSW review slice SW-11)

- **SC-1 The criteria live in the scenario's `firmware` section, as
  `sil`.** One entry per spacecraft, with the user's requirement and its
  criteria in the form of a case's. The section is then written also
  without a project. **Why:** the review put them in slice FIL-11's
  section. The section is not released yet, so it stays at version 1.
- **SC-2 The pointing error comes from the simulation, not from the
  program.** It is the guidance message of the run flown: the program's
  guidance input, or else the built-in guidance module's reference
  answer. **Why:** a program under test must not judge itself. The
  reference module reads the same navigation input as the program.
- **SC-3 Six signals, at the program's step times.** Pointing error,
  rate error, the largest wheel speed, its fraction of that wheel's
  limit, the wheels' momentum and the commanded torque. The run's own
  records are interpolated to the step times. **Why:** the review's
  list (pointing, rate, settling, overshoot, saturation, momentum); one
  time base lets every metric of `fil.metrics` work unchanged.
- **SC-4 Only the metrics that need no command or bench.** No scale
  either: `wheel_speed_fraction` gives saturation per wheel. **Why:** a
  SIL run has no command series and no single wheel.
- **SC-5 A failed criterion or one without a value gives exit status 5.**
  **Why:** a requirement that could not be shown met is not met; status
  5 is the CLI's "check did not pass" (ICD-02).
- **SC-6 The verdict table stands above the residuals** and is hidden
  without criteria. **Why:** the review's layout; a requirement verdict
  is read before the residuals that explain it.
