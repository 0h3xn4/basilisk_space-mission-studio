## The thermal Solve monitor (thermal coherence review S1, TSM-1..6, 2026-12-18)

- **TSM-1. The engine reports to a monitor held in a context variable
  (`thermal.progress`), not through new solver arguments.** The solver
  is called from the analysis, sweeps, sizing and the Monte Carlo; a
  context variable reaches every orbit and sizing step without changing
  one signature, and each thread (the GUI's worker) sees only its own.
  Without a monitor a report returns at once. Rationale: the smallest
  change; results are bit-identical with and without a monitor (test).
- **TSM-2. A report is also the Cancel checkpoint.** Cancel takes effect
  at the next orbit, sizing step or stage (well under a second on the
  templates), and raises `SolveCancelled` out of the analysis; the cases
  solved before it are kept. The integration loop itself has no
  checkpoint. Rationale: cooperative, no thread killed, no half-solved
  case shown.
- **TSM-3. Heater sizing runs its many nested solves quietly.** Their
  orbits and stages are not reported one by one (thousands of lines);
  each sizing step is, with the power tried and its margin to the
  setpoint. Rationale: sizing is about 80 % of a solve's time on
  template 33 (226 s with, 47 s without), so its steps must show, but
  not its inner orbits.
- **TSM-4. `analysis.analyse` gains `on_case` and `on_failure`.**
  `on_case` gets the analysis of the cases solved so far after each
  case; with `on_failure` a case that cannot be solved is reported and
  the others are still solved. Without them, `analyse` behaves as
  before (the command line and `api.thermal` still stop at the first
  failing case). Rationale: public behaviour unchanged.
- **TSM-5. The monitor is a page of the thermal page's stack, not a new
  tab.** It shows while a solve runs and stays reachable from **Solve
  log** after it; the tab list, the Thermal area's sections and every
  file Save... writes stay as they were. The log is exported with its
  own **Export log...** (one Save... per page, UI-44), as a text file
  with the spacecraft, the run and the start time at its top. Rationale:
  no output or format change.
- **TSM-6. The time left is estimated from the cases already solved**
  (their mean time), not at all before the first case ends, and not
  while the running case is past 95 % of that mean: then the bar turns
  busy and shows only the time elapsed. Rationale: the orbits a
  periodic start needs, and the sizing steps, are not known in advance
  (cold safe mode on template 33 takes 50 orbits, the other cases 11),
  and a guess from nothing, or a "99 %, 0:01 left" for minutes, would
  mislead.
