### Added

- **Approach zones, a rendezvous planner and close approaches**
  (follow-up FU-PX, decisions PX-9 to PX-12). Results › Relative Motion
  gets an **Approach ellipsoid** (its own size on each axis, starting at
  the space station's 1 x 2 x 1 km) and an **Approach corridor** (a cone
  about one axis that a deputy inside the keep-out sphere should stay
  in): the sheet counts the entries and the stretches outside the
  corridor, and the views draw both. A **Rendezvous plan** gives the two
  burns of a Clohessy-Wiltshire transfer from the deputy's state at the
  time cursor to a point near the chief, and draws its arc. All three are
  view settings: nothing goes into the scenario or the run. The Timeline
  lists a **close approach** while two spacecraft are nearer than 1 km
  (parameter `results.proximity_event_range_m`), with the least range
  and its trace.
