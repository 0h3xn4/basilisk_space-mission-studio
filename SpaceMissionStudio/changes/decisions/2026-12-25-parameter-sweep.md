## Parameter sweeps (PS-1 to PS-8, 2026-12-25)

The December 2026 user experience review asked for a sweep runner
(UXR-S4). Burki chose "Sweep, then targeting" on 2026-12-20. This is
the first of its four parts: the engine and the command. The design is
the P14 design document of the "Close the remaining audit items"
thread.

- **PS-1 A `sweep` section in the scenario (schema 29).** It holds the
  variables, the design (grid or paired), a process count and a point
  limit. It is written only when set, so older files save and hash as
  before. A variable names a value of a fixed list
  (`schema.sweep.SWEEPABLE_VALUES`, 26 values), never any dotted path.
  **Why:** a sweep is part of the study, so it belongs with the
  scenario and its hash. A fixed list gives each value its unit, its
  limits and the checks that this scenario can take it.
- **PS-2 At most 400 points unless the sweep raises its limit (at most
  10,000).** A sweep over its limit is refused with the count it would
  make (rule `sweep.points`). **Why:** every point is a whole run, and
  a grid multiplies its variables; a mistyped count should not start a
  sweep of days.
- **PS-3 The outcomes and requirements are the scenario's Monte Carlo
  ones.** A point is judged met, not met or not evaluated against each
  requirement; a point is one run, so confidence does not apply.
  **Why:** one list of outcomes for both studies, and the targeter
  (UXR-S6) can reuse the same case evaluator.
- **PS-4 A point that cannot be flown stays in the table.** A point the
  scenario cannot take, or whose orbit then starts below the surface,
  inside the body or escaping, is `invalid` with the reason. A point
  that fails in flight is `failed`. **Why:** the grid keeps its shape,
  and the reason says where the design space ends.
- **PS-5 `sweep.json` holds no pickle and no series.** A point is flown
  again as an ordinary run to look at it. Its outcomes agree with the
  kept ones to rounding (about 1e-12 relative between a child process
  and the parent). **Why:** no unpickling of files (audit BLD-01), and
  a few kilobytes per point instead of a run folder.
- **PS-6 Points fly in `spawn` child processes, at most one per CPU.**
  Cancel, or Ctrl+C, ends every child and keeps the finished points.
  The file is written after each point. **Why:** the same isolation as
  a Monte Carlo batch, and a stopped sweep keeps its work.
- **PS-7 Exit statuses as for a Monte Carlo batch.** 0: every point
  flew and met the requirements. 5: a point does not meet one. 3: a
  point is invalid, failed or cancelled. 1: the sweep cannot start; 2:
  a usage error. **Why:** a script reads a sweep as it
  reads a batch.
- **PS-8 An altitude is the semi-major axis less the central body's
  equatorial radius.** A body without a known radius refuses the
  altitude and points to the semi-major axis. **Why:** the same
  altitude the Orbit page shows for a circular orbit, with no hidden
  reference ellipsoid.
