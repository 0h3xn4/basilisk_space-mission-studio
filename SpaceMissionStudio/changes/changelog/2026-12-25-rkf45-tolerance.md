### Changed

- **rkf45 has its own error tolerance, 1e-12** (decision RKT-1). It
  shared rkf78's 1e-10, at which rkf45 was about 300 m off in ten days
  at a 30 s or 60 s step. It is now 2.5 m and 1.5 m off, and a run takes
  about 1.3 times as long. The new parameters are
  `dynamics.rkf45_relative_tolerance` (1e-12) and
  `dynamics.rkf45_absolute_tolerance` (1e-8). Results of rkf45 runs
  move slightly; rkf78 and dp87 do not change. No template uses rkf45.
