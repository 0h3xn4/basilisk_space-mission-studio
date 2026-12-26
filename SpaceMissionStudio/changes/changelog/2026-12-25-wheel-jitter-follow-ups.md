### Added

- **Wheel jitter with flexible solar arrays, and wheel harmonics**
  (follow-up FU-WJ, decisions WJ-9 and WJ-10). With flexible solar
  arrays and a known wheel speed, **Add Wheel Jitter** and
  `spacemissionstudio wheel-jitter` give the hub's swing with the arrays'
  first modes. Near a mode it can be many times the rigid hub's, and a
  note gives the ratio. A wheel's params can list harmonics
  (`U_harmonics`). Each harmonic adds a contributor of its own, for
  example "rw-1 imbalance jitter at 2x speed".
