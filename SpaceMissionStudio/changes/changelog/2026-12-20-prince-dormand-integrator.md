### Added

- **A Prince-Dormand 8(7) integrator for long orbit-only runs**
  (`sim_settings.integrator` `dp87`, scenario schema 15). Choose it in
  Propagation setup for runs of months to ten years. It runs on
  Basilisk's own generic embedded Runge-Kutta class with the
  Prince-Dormand table, takes steps of 300 s to 600 s and keeps the
  orbit: thirty days in a 700 km Sun-synchronous orbit with degree-8
  gravity, drag, SRP, the Sun and the Moon were 479 m off a 10 s
  reference at a 300 s step, where rkf78 was 3.5 km off at 60 s. Ten
  years of that orbit took 13.5 min at 300 s (rkf78 at 60 s: 29 min).
  With dp87 the gravity model turns the planet orientation exactly to
  mid-step, and the eclipse and the air density are taken at mid-step,
  so a long step does not bias SRP and drag. Its tolerances are the new
  parameters `dynamics.prince_dormand_relative_tolerance` (1e-12) and
  `dynamics.prince_dormand_absolute_tolerance` (1e-8); the pre-run
  checks flag a step above `checks.long_step_prince_dormand_s` (600 s).
  dp87 is refused for full-attitude runs. Runs with the other
  integrators give the same results as before; files that use dp87
  open only in this version and later.
