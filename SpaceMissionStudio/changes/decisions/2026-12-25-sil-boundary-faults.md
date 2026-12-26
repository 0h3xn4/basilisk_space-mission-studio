## SIL boundary faults (FSW review slice SW-14)

- **SB-1 The faults live beside the SIL criteria, in `firmware.sil`.**
  The entry class becomes `SilSetup`, and it needs a criterion or a
  fault. **Why:** the review put the fault schedule in slice FIL-11's
  section. Both say how a spacecraft's SIL runs are tested.
- **SB-2 A signal names a port, a field or one element.** The schema
  checks the form; the run checks the names against its ports, before
  the program starts. **Why:** the ports depend on the flight software
  chosen, which the scenario file does not fix.
- **SB-3 The reference modules get the true inputs.** **Why:** the
  residuals then show what each fault changed in the program's answers.
- **SB-4 A stuck command acts on what the plant gets, not on the
  comparison.** **Why:** it is a fault of the path to the actuator; the
  program's own answer stays visible.
- **SB-5 A dropped step is not sent and not counted as a step.** The
  plant keeps the last commands, as after a missed deadline. **Why:** the
  program did not run that step; counting it as dropped by the deadline
  would blame the program.
- **SB-6 Noise is seeded per fault.** **Why:** a run with faults must
  repeat, as every run of the app does.
- **SB-7 A run with faults says so** in its first warnings and lists the
  faults under `faults` in the report. **Why:** a result with faults
  must not pass for a clean one (review: "results of SIL runs with
  faults only").
