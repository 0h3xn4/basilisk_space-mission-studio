## Links between two terminals (XL-1 to XL-6, 2026-12-18)

- **Decision XL-1: a link is a scenario-level list `links` of
  `LinkConfig` (schema 11), evaluated after the run by
  `engine/links.py` from the recorded states, not by a Basilisk
  module.** Each link has a transmitter and a receiver (spacecraft or
  ground station, at least one spacecraft) and its own radio settings.
  The idea comes from NASA's 42 simulator (review idea I42-17); 42's
  code is NOSA 1.3, so only the idea and public equations are used, no
  code and no data. **Why:** a link needs both ends' states, which the
  run already records; a post-run computation runs in milliseconds,
  changes no simulation result, and works the same for a long run's
  segments.
- **Decision XL-2: light time by fixed-point iteration, the transmitter
  backdated by a second-order Taylor step; Doppler from the classical
  one-way equation; relativistic terms left out.** **Why:** four steps
  converge to well under 1 ns for any Solar System link; the Taylor step
  avoids interpolating between samples 30 s apart; the left-out terms
  are about 1 Hz at S band in low Earth orbit, below what the app's other
  models resolve.
- **Decision XL-3: in view between two spacecraft means the segment
  clears the central body's equatorial radius plus
  `grazing_altitude_km`, and each of `occulting_bodies` (spheres at
  their recorded ephemeris); a ground end uses its station's pass.**
  **Why:** the station's pass already applies the geodetic elevation
  mask (audit SIM-05), so a downlink is in view exactly when the
  existing access says so; a sphere is enough for the blocking test.
- **Decision XL-4: the margin uses the existing link equation
  (`link_budget.margin_at_one_metre_db`) with fixed gains, and a link
  closes at `link.required_margin_db`.** **Why:** one link equation in the
  app; antenna patterns and pointing on a link are left for later (the
  manual lists them as not modelled).
- **Decision XL-5: data volume counts each link's own data; a relay
  does not store and forward.** **Why:** the simplest correct reading of
  "data-volume accounting for relays": the volume each hop could carry.
  A store-and-forward model would need a memory on the relay and a rule
  for what it sends first.
- **Decision XL-6: template 49 flies orbit only, degree-10 gravity, one
  day at 30 s.** **Why:** the links need only trajectories; the run takes
  about 3 s, so the golden test stays fast.
