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
  `orbit.libration_*` fields, written only for this type, and moves to
  schema version 12; files of version 12 do not open in 2.29.0 or earlier.
- **Template 50: a halo orbit around the Sun-Earth L2 point.** A 500 kg
  observatory on a 300,000 km halo for 120 days, seen in the rotating
  frame: it holds the orbit for about three months, then drifts away
  without station keeping.
- **A 600 s step limit for Sun-Earth libration-point orbits**
  (`checks.long_step_libration_s`): when every spacecraft flies one, the
  long-step warning starts above 600 s instead of 60 s.
