### Fixed

- **The commands of the magnetic torque rods are right in every step**
  (ROD-1 to ROD-6). In a run with torque rods, Basilisk's calculation did
  not reach its result about once in 10,000 to 30,000 steps. It printed
  `no convergence in 30 svdcmp iterations`, and the rods got a wrong
  command for that step. Two computers could get it at different steps, so
  their results could differ.
  - The app now has its own module for this, with the same law. It is in C
    in the installers and in the flight software export. It is a changed
    version of Basilisk's module, under Basilisk's licence. Basilisk's
    authors did not review it.
  - **Results change a little.** In 49 of the 58 templates nothing
    changes. In template 23, the rod command of one step differs by
    20.7 A·m², and the wheel speeds by up to 0.04 rad/s after it. In eight
    other templates the rod command of single steps differs by at most
    0.22 A·m² and the wheel speeds by at most 0.001 rad/s. Orbits, passes,
    power and events stay the same. The list is in `docs/changes.md`.
  - An exported flight software project now contains
    `rodMomentumManagement.c` in place of `mtbMomentumManagement.c`. The
    inputs, outputs and values are the same.
