## Solving for values (TG-1 to TG-8, 2026-12-25)

The December 2026 user experience review asked for targeting (UXR-S6).
Burki chose "Sweep, then targeting" on 2026-12-20. This is its third
part of four: the solver and the command. The design is the P14 design
document of the "Close the remaining audit items" thread.

- **TG-1 A `solve` section in the scenario (schema 20).** It holds the
  variables, the goals, a step limit and a process count, and is written
  only when set. A variable names a value of the sweep's list that moves
  a spacecraft (`schema.solve.SOLVABLE_VALUES`, 19 values). The power,
  link and station values are left out, and so are the run's length and
  step and the density scale. **Why:** a goal is a state, so only values
  that move a spacecraft can meet it. The density scale is no scenario
  field, so a solved one could not be applied.
- **TG-2 A goal is judged right after a labelled command.** It names
  the command's label, a spacecraft and one of 14 quantities. They are
  the distance, altitude, speed, position components, the osculating
  elements, and the periapsis and apoapsis altitudes. A Mission Sequence run keeps
  each spacecraft's state, read from its integrator, after every
  labelled command (`CommandSummary.command_states`). **Why:** a
  recorder's last sample can be up to a record interval old. The
  integrator's state is the state at that instant, and reading it
  changes nothing in the run.
- **TG-3 Every try flies the whole scenario.** There is no Target block
  inside the Mission Sequence that restores Basilisk's state part way.
  **Why:** Basilisk has no general state restore across its modules.
  A whole run is the same run that `spacemissionstudio run` flies, so a
  solved value means the same in both.
- **TG-4 A damped Newton step with a Broyden update.** The misses are
  scaled by their tolerances. The first Jacobian, and any after a step
  that fails, is measured by forward differences (one run per variable,
  in parallel). After a step that is taken, Broyden's rule updates it.
  A step is cut to each `max_step`, kept inside the limits, and halved
  up to three times until the misses fall.

  With more goals than variables it is the least-squares step. **Why:** GMAT's
  differential corrector works the same way on the same settings
  (perturbation, limits, max step, tolerance). Broyden's rule makes most
  steps one run instead of one per variable.
- **TG-5 The solver proposes; it writes nothing.** `solve --apply FILE`
  writes the scenario with the solved values, only when every goal is
  met. **Why:** a solve is a study. The scenario keeps its own values
  until a person takes the solved ones.
- **TG-6 A solve that stops says why.** The reason is a value at its
  limit, a goal no variable moves, a step no halving helps, or the step
  limit (25). It keeps the best run it flew. **Why:**
  each cause has a different fix: a wider limit, another variable, a
  better start or more steps.
- **TG-7 Validated against GMAT's sample and a Lambert transfer.** GMAT's
  `Ex_HohmannTransfer.script` (GMAT fork) gives the two-body Hohmann
  burns within 0.002 m/s. GMAT's Earth has the same gravitational
  parameter. Three inertial burn components that meet a position 2400 s
  later come out as the burn that made it. The app's `lambert_transfer`
  command gives the same burn within 0.05 m/s. **Why:** both have an
  answer known without this solver.
- **TG-8 `solve --json FILE` keeps every run.** The record names the
  scenario file and its hash, every run's values and goals, and the
  result (ICD 5.3.3.15). **Why:** a solve's path, not only its answer,
  shows whether it converged well or by luck.
