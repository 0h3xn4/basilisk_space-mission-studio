## Correlation with measured temperatures (CR-01 to CR-07, 2026-12-25)

Thermal review R13 (backlog package P8). A thermal model is correlated
with a thermal balance test or with flight data before it predicts the
mission. The app could not read measured temperatures or compare a case
with them.

- **CR-01 The measured file is CSV.** The first column is `time_s`
  (seconds from the start of the case's pass) or `time_utc` (ISO 8601).
  Each other column is a node or a thermal sensor, in degC, or in K with
  a `[K]` suffix. A blank cell is a missing sample, and a line that
  starts with `#` is a comment. **Why:** test data systems and telemetry
  tools export this shape.
- **CR-02 The case is read at the measured times.** The comparison
  interpolates the case's temperature linearly at each measured time
  inside its pass. Samples outside the pass, and columns that name no
  node or sensor, are left out and named.
- **CR-03 No built-in acceptance criterion.** The comparison gives the
  mean, the standard deviation, the largest and the RMS of predicted
  less measured per column, and the RMS of all samples. **Why:** each
  project sets its own criteria, and the app has no source for one
  default.
- **CR-04 A bounded Levenberg-Marquardt fit.** The Jacobian comes from
  forward differences of 1 % of each parameter's range. Each step is
  clipped to the bounds, and the fit stops after at most 40 solves.
  **Why:** a few smooth parameters need no new dependency; numpy is
  enough.
- **CR-05 The fit proposes values.** The thermal model does not change.
  The study table, its CSV export and the record keep the proposal.
- **CR-06 The Studies tab fits one parameter.** It fits the parameter
  chosen above between two values. The command line takes several
  `--fit` options.
- **CR-07 No format change.** The measured file is an input only. The
  thermal section keeps its version.
