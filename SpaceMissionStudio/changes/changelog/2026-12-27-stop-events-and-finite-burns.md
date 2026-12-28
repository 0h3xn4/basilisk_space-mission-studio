### Added

- **More events at which a `propagate` step stops** (GMAT review GM-03):
  the nodes, a true anomaly, an altitude or a distance on the way up or
  down, a latitude northbound or southbound, and the start or end of an
  eclipse.
- **Finite burns** (GMAT review GM-04). A `maneuver` step can push with
  thrust over time, not only change the velocity at once. It takes the
  thrust and the specific impulse, and a burn time or the delta-V. The burn
  can start at the point where the step before it ends, or have its middle
  there. The thrust can keep its direction or turn with the orbit.
- **Results › Events** and `run` show the duration, the delta-V, the
  propellant and the gravity loss of each finite burn. A sweep or a solve
  can change its burn time (`maneuver.burn_time_s`).

### Changed

- **The scenario format is version 38.** Files of older versions open and
  give the same results. Version 2.34.0 and older cannot open a file of
  version 38.
