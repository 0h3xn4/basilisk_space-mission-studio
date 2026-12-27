## Runs with pulsed thrusters use rkf45 (2026-12-27)

- **TPI-1. A run with pulsed thrusters uses rkf45 when the scenario chooses
  rkf78** (`Scenario.run_integrator`). Burki chose this on 2026-12-27
  ("Correct it automatically"), over a warning only. rkf78's error estimate
  is 41/840 of the sum of four derivatives with signs: two at the start of
  the step and two at its end. A pulse that starts with the step cancels in
  it. rkf45's estimate weighs the start of the step on its own. At a 0.5 s
  step it agrees with a 10 times shorter step to 0.02° over the first two
  minutes of templates 11 and 17.
- **TPI-2. The scenario keeps its setting, and the run says what it used.**
  The file format does not change. The log, Explain, the build journal, the
  command line and the provenance give rkf45 with its own tolerances. The
  choice is for the whole run, because the provenance has one integrator.
- **TPI-3. euler and rk2 stay as chosen.** They are fixed-step methods that
  a user must choose, and the checks warn about them. For rk2 at a step
  short enough for the orbit, `step.low_order` now also warns about pulsed
  thrusters.
- Not done: to end a dynamics step at each valve closing. It would be exact
  with every integrator, but the flight software sets the pulse lengths
  during the run and Basilisk has no step of variable length.
