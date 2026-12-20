### Changed

- **rkf78 takes the eclipse and the air density at the middle of each
  step** (decision MSE-1), as dp87 does. Before, they came from the
  state at the start of the step, half a step behind, which pushed the
  orbit in one direction. Ten days of a 700 km orbit at a 60 s step are
  now 0.5 m from a 10 s reference (338 m before).
  Results of rkf78 runs move slightly: eclipse times, power, drag and
  the orbit. rkf45, RK2 and Euler do not change.

### Fixed

- **dp87 eclipse, density and power series are stamped at the right
  time** (decision MSE-2). They were stamped a full step early; at a
  600 s step the eclipse edges were 300 s early. With dp87 and rkf78
  they are now stamped half a step before their step.
