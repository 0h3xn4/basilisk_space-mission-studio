### Added

- **A page shows how the app compares with other programs.**
  [Validation against other programs](docs/validation.md) has more than 100
  comparisons with GMAT, Orekit, Tudat, CalculiX, ngspice and other outside
  programs. It gives each difference with its limit, the program with its
  makers and licence, and the faults that were found. It also names each
  feature and each setting that has no outside comparison. The makers of
  the other programs did not check or approve SpaceMissionStudio.

### Fixed

- **Orbits around Jupiter, Mercury, Mars and Venus use the planet's own
  gravity constant** (findings EV-3 and EV-4), from JPL's DE440. Jupiter had
  the mass of its moons too, and a low orbit was 1480 km from its place after
  a day. Of the examples, only template 30 changes, by at most 0.19 km in two
  days.
- **A Lambert transfer with whole turns on the way takes the smaller of its
  two possible burns** (EV-2). Before, it took the first one.
- **The heights of the US Standard Atmosphere 1976 are right** (EV-10). Its
  table lists geopotential altitudes, and the app read them as heights. The
  air was too thin by 1 % at 20 km and 15 % at 80 km. The re-entry estimates
  of five examples move by at most 0.21 km in height, and no casualty area
  changes.
- **The Sun stands in the right axes for the eclipses of an imported orbit,
  and for a thermal case at a beta angle** (EV-7). It was 0.37° away.
- **The planner's windows of a target start and end at the exact time**
  (EV-8). They were up to half a step too short at each end. The plans of the
  examples do not change.
- **The design page finds the gain limit of each control loop** (EV-6). For
  some loops it said that there is none.

[Changes to computed results](docs/changes.md) has the values before and
after.
