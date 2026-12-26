## Firmware in the loop: Monte Carlo of bench cases (FMC-1 to FMC-6, 2026-12-25)

Slice FIL-20 of `docs/developer/firmware-in-the-loop-design.md`
(sections 9.6 and 9.7). Module `fil/monte_carlo.py`.

- **FMC-1 Each run draws from its own seed.** The seed is made of the
  case's seed and the run's number. A case without a seed draws one at
  the run, and the result and the report keep it. A normal spread adds a
  draw of its standard deviation, and a uniform one a draw between its
  bounds.
- **FMC-2 A new process per run by default.** With `between_runs` set to
  `reset`, one process gets a second `RESET` per run. The bench takes a
  started link for this and leaves it open.
- **FMC-3 The reset check flies run 1 again at the end.** It compares
  the series bit for bit with the first flight. The host's timing (step
  time, round trip, dropped steps) is left out.
- **FMC-4 The determinism check flies run 1 twice more.** Each flight
  starts a new process. It runs for each dispersed case. Section 9.7
  also asks for RW-01 twice in every suite, which comes with the suite's
  report (slice FIL-23).
- **FMC-5 Each criterion gets its statistics.** These are the pass rate,
  the worst run (the smallest margin) and the 5th, 50th and 95th
  percentiles of the metric.
- **FMC-6 The report shows a dispersed case as one case.** Its series
  are the worst run's, and each criterion is its worst run's result. A
  finding or a run that ended in an error makes the case an error.
  `fil_report.json` adds `monte_carlo` to the case (ICD 5.3.3.14).
