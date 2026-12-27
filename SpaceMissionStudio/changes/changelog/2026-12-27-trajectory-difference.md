### Added

- **See how far apart a spacecraft is in two runs** (GMAT review GM-08).
  **Results › Compare › Trajectory** gives the radial, along-track and
  cross-track difference and the distance, for the position and the
  velocity. **Show plot** draws it over time, and **Save CSV...** writes it.
  On the command line: `compare A B --trajectory --csv DIR`.
- **Compare a run with a trajectory of another tool.** **Add ephemeris...**
  in **Results › Compare** lists a CCSDS OEM file beside the runs. In
  `compare`, a file can stand in place of a run number.

### Fixed

- **An opened ephemeris that starts between two milliseconds** keeps its
  exact times. Before, the run was up to 1 ms early, 7.5 m along a low orbit.
