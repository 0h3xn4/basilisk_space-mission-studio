## Thermal case matrix (thermal review R6, TW-06 to TW-09, 2026-12-17)

Thermal wave 2, slice R6 (TH-04), under the owner's standing permission
and the recommended option of the wave's decision card ("all opt-in,
results unchanged").

- **TW-06 Four optional case fields, section version 3.** `epoch_utc`,
  `beta_extreme` (`highest`, `lowest`), `beta_target_deg` and `attitude`;
  at most one of the first three. The section is written as version 3
  only when a case sets one (TW-01's rule). Rationale: no template uses
  them, so every template saves, hashes and computes as before.
- **TW-07 A short Basilisk pass per flown case, not a rotated copy of the
  run.** The spacecraft alone, 1.5 to 2 orbits (not longer than the run),
  initial elements with the node and the argument of periapsis moved by
  their J2 secular rates, anomaly kept; cached by epoch and attitude.
  Rationale: the run's own models (eclipse, attitude control, the albedo
  map's planet orientation) give the fluxes, as for the run; a pass of a
  few seconds is cheap next to the solve. The other spacecraft, the
  Mission Sequence, the operations plan, the Monte Carlo and the formation
  controllers are left out: they belong to the mission, not to one
  thermal case.
- **TW-08 The beta search and the note.** A year from the run's epoch,
  6-hour steps refined to 10 minutes, with the node's J2 drift and the
  Astronomical Almanac's low-precision Sun; the extremes are of |beta|.
  A hot or cold preset case that flies the run gets a note (not a
  finding) when the year's extreme |beta| is more than 10 degrees away.
  Rationale: a note informs without adding Problems rows to existing
  models (template 33 is 7.6 degrees from its extreme, so it gets none).
- **TW-09 Earth only.** The drift and the beta search use Earth's
  constants and the Sun as seen from Earth; a flown case on another
  central body is refused with its name.
