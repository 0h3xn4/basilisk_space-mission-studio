## rkf45's own tolerance (2026-12-25)

- **RKT-1 rkf45 takes its own tolerances, 1e-12 relative and 1e-8
  absolute.** Burki said yes on 2026-12-25. Until then rkf45 shared
  rkf78's `dynamics.integrator_relative_tolerance` (1e-10). Once its
  eclipse and density read the mid-step state (MSE-4), rkf45's own
  error showed at 30 s and 60 s steps.

  The test orbit is a 700 km Sun-synchronous orbit with degree-8
  gravity, drag, SRP, the Sun and the Moon. Ten days, against dp87 at
  10 s, with the run time per simulated day on one CPU:

  | Relative tolerance | 10 s | 30 s | 60 s |
  |---|---|---|---|
  | 1e-10 (before) | 1.2 m, 3.7 s | 286 m, 1.2 s | 305 m, 0.78 s |
  | 1e-11 | 1.2 m | 27 m | 34 m |
  | 1e-12 (now) | 1.2 m, 4.0 s | 2.5 m, 1.7 s | 1.5 m, 1.0 s |
  | 1e-13 | 0.3 m | 0.7 m | 4.2 m |

  1e-12 is the first value that brings both long steps to a few metres.
  1e-13 gains little and costs more. A one-day two-body run at 7000 km
  is now 6 cm off Kepler's solution at 60 s, against 3.8 m before.

  The parameters are `dynamics.rkf45_relative_tolerance` and
  `dynamics.rkf45_absolute_tolerance`. rkf78 keeps
  `dynamics.integrator_relative_tolerance`, so its results do not move.
  The build looks up the parameters by the integrator's own name. Before,
  every integrator but dp87 took rkf78's parameters.
