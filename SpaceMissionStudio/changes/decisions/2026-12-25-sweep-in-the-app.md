## Parameter sweeps in the app (PS-9 to PS-12, 2026-12-25)

The second part of the parameter sweep (UXR-S4), after the engine and
the `sweep` command (PS-1 to PS-8).

- **PS-9 Scenario › Sweep comes after Monte Carlo, and does not repeat
  its outcomes.** The page has the switch, the design, the processes,
  the point limit and the variables. A variable's form is under the
  list, as a Monte Carlo dispersion's. **Outcomes and requirements...**
  opens the Monte Carlo page. **Why:** one list of outcomes and
  requirements for both studies (PS-3).
- **PS-10 The chart draws one outcome: a line for one variable, a heat
  map for two.** The other variables are held at the values of the point
  picked. A point that meets every requirement is filled, or framed in
  the heat map; a requirement's limit is a dashed line. The chart starts
  on the outcome of the first requirement. **Why:** a sweep is read as
  "where does the requirement hold", so the chart shows that first.
- **PS-11 Sweep is a run mode, one job at a time.** Run in Sweep mode
  takes the folder on **Run › Run** and asks for one when it is empty.
  It asks before it replaces an earlier sweep. **Cancel** ends the
  points' processes and keeps the finished ones. **Why:** the same Run,
  progress and Cancel as a Monte Carlo batch.
- **PS-12 Fly this point flies the sweep's own scenario.** It is the
  scenario kept in `sweep.json` with the point's values, not the
  editor's. A density scale is built in as the sweep built it. The
  run's scenario holds the values; its provenance has no record of the
  sweep yet. **Why:** the point the user picked, as it flew, even after
  the scenario was edited.
