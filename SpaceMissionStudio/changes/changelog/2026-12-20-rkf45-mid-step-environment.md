### Changed

- **rkf45 takes the eclipse and the air density at the middle of each
  step** (decision MSE-4), as rkf78 and dp87 do. Ten days of a 700 km
  orbit at a 10 s step are now 1.2 m from a dp87 reference (55 m
  before). At 30 s and 60 s rkf45 now shows its own tolerance error,
  about 300 m in ten days: use rkf78 for longer steps. No template uses
  rkf45, so no example result moves. RK2 and Euler do not change.

### Fixed

- **The dp87 step warning and the integrator tooltip give the current
  accuracy figures.** They still quoted the figures from before the
  mid-step environment: 479 m at 300 s for dp87 and 3.5 km at 60 s for
  rkf78. They now say 380 m and 8.6 m.
