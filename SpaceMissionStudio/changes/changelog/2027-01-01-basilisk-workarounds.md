### Changed

- **Long time steps are more exact.** Basilisk 2.13.0 turns the planet
  inside a time step, so the app's own correction for it is gone (decision
  B213-12). A two-body day at 1800 s with the rkf78 integrator is 7.5 m
  from Kepler's solution, before 8.6 km. At the usual steps the results
  change very little: `docs/changes.md` lists them.
- **Basilisk calculates the geodetic altitude for the atmosphere itself**
  (decision B213-13). The results change only by rounding.

### Removed

- **The guard against Basilisk's request to github.com at the start.**
  Basilisk 2.13.0 no longer makes it (decision B213-14). The tests still
  check that nothing is contacted.
- **Two internal modules of a run**, `midStepOrientation_<body>` and
  `geodeticProxy_<spacecraft>`. An override of their seed or their settings
  has to be taken out of a scenario.
