### Added

- **More libration-point orbits** (follow-up FU-LP, decisions LP-15
  to LP-17). A libration-point orbit can now be at L3 (planar Lyapunov
  orbits), at L4 or L5 (short-period planar orbits, stable in the
  Sun-Earth system), or a Lissajous orbit around L1 or L2 with its own
  in-plane and out-of-plane amplitudes and phases. The orbit form
  offers each point only the families it has. Scenario files move to
  schema version 24; every older file still opens.
- **Results › Libration Orbit** (decision LP-18). A run with a
  spacecraft on a libration-point orbit gets a page that shows its path
  in the frame that turns with the two bodies, in 3D or on the x-y, x-z
  and y-z planes, beside the three-body orbit it started on, with the
  orbit's period and size and the run's closest and farthest distance
  from the point.
