### Added

- **Libration-point orbits (42 review idea I42-12).** The orbit form has a
  fourth type, **Libration point**: a halo (northern or southern) or a
  planar Lyapunov orbit near L1 or L2 of the Sun-Earth or Earth-Moon
  system, given by its amplitude in km and a start phase. The app finds
  the periodic orbit in the circular restricted three-body problem
  (Richardson's third-order guess, then Howell's differential
  correction, with continuation to large amplitudes) and starts it on the
  real Sun and Moon (DE430) at the scenario epoch; the run propagates it
  with real gravity. The results add the position from the point along
  the rotating axes (`<name>.libration.position_R`, frame R) and the
  distance from the point, with their plots; a note gives the periodic
  orbit's period and a warning the time the spacecraft left the orbit
  (there is no station keeping yet). The scenario file gets six
  `orbit.libration_*` fields, written only for this type.
