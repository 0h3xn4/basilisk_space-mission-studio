### Added

- **Fly a thermal case at its own epoch, beta angle or attitude** (thermal
  review R6, TH-04). A case can set an epoch, the year's highest or
  lowest |beta|, a beta target or an attitude mode (Spacecraft › Thermal
  model › Cases). Solve then flies the spacecraft alone for one and a half
  to two orbits at that epoch and attitude, with the orbit's node moved by
  its J2 drift, and solves the case on that pass; cases with the same
  epoch and attitude share one pass. Run › Thermal › Notes shows where
  each case flew and the beta angle over the year after the run's epoch;
  a hot or cold case far from the year's extreme gets a note. The record
  holds each case's `flight` and `model.beta_year_deg`; the CLI prints
  them. Earth orbits only. A model with such a case saves as thermal
  section version 3; cases without the new fields solve as before.
