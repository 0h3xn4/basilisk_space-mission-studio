## Libration station keeping (2026-12-25)

Follow-up FU-LP of the 42 review idea I42-12 (part 2: station keeping).
The work ran under the owner's standing permission (2026-12-13). It
shares schema version 24 with part 1. The golden files are
byte-identical: no template uses the new block.

- **Decision LP-19: x-axis crossing control, predicted with the real
  Earth, Moon and Sun.** At each planned time the controller looks for
  the first crossing of the rotating x-z plane at least
  `libration_station_keeping.horizon_efolds` (1) e-folding times ahead
  and finds, by Newton iteration with a finite-difference gradient, the
  smallest velocity change after which the rotating x velocity there is
  zero (Howell and Pernicka, "Stationkeeping method for libration point
  trajectories", JGCD 16, 1993). The prediction integrates point masses
  of the Earth, the Moon and the Sun, their states read from the
  ephemeris and interpolated (cubic Hermite), with RK4. **Why:** three
  other methods were measured on the same orbits and rejected.
  Cancelling the unstable Floquet mode against the three-body reference
  (Simó et al. 1987) cost 18.5 m/s a year on a 300,000 km Sun-Earth L2
  halo and 85 m/s in 60 days on a 15,000 km Earth-Moon L2 halo: it
  fights the real gravity's difference from the three-body model. The
  same crossing condition predicted in the three-body model cost as
  much. Targeting two crossings with one burn cost more (64 m/s in 30
  days on the Earth-Moon halo). With the ephemeris prediction the
  Sun-Earth halo cost 4.4 m/s a year, the Earth-Moon halo 14.3 m/s in
  90 days (6.3 m/s of it the first burn), a Sun-Earth Lissajous orbit
  8.3 m/s a year and an Earth-Moon one 15 m/s in 60 days; every orbit
  stayed within its size. A nearer target crossing (half an e-folding
  time) hardly depends on the burn, and farther ones cost more in the
  three-body tests.
- **Decision LP-20: the burn interval.** With `maneuver_interval_days`
  empty, a burn is planned every `libration_station_keeping.interval_fraction`
  (0.5) e-folding times, and at most every quarter period. The
  e-folding time comes from the monodromy matrix's stability index, or
  from the point's linear equations for a Lissajous orbit (about 25 days
  on the Sun-Earth L2 halo, about 2 days on the Earth-Moon one). **Why:**
  on the Sun-Earth halo a year cost 3.1, 3.4, 4.4 and 6.2 m/s at 3, 6,
  12.3 and 24 days; half an e-folding time keeps the burns near the
  three-week cadence of real halo missions for a delta-V close to the
  lowest. The first planned burn comes one interval after the start.
- **Decision LP-21: the scenario block.** `SpacecraftConfig.libration_station_keeping`
  (thrust, Isp, propellant, smallest burn, interval) is written only
  when set, so every older file and template saves and hashes as before.
  It needs a libration-point orbit of L1, L2 or L3 (the L4 and L5
  orbits are stable), the Sun and the Moon in `third_body_perturbers`,
  and replaces the other station-keeping blocks. A segmented run (past
  90 days) starts each later segment on the carried Cartesian state; its
  station keeping holds the first segment's orbit (a transient attribute
  on the segment's spacecraft, never saved), its propellant carries on,
  and its schedule starts again at each segment.
- **Decision LP-22: results and findings.** The run records
  `<name>.libration_station_keeping.delta_v`, `.propellant_remaining`
  and `.burn_on`. The propellant budget takes the flown delta-V as the
  in-plane (orbit control) contributor, since its burns point any way.
  A planned time with no crossing in the prediction gives no burn and
  the warning `libration.station_keeping_unplanned`; the departure
  finding then says the station keeping did not hold the orbit.
