# Physical constants

SpaceMissionStudio's own calculations use one set of physical constants.
It is Basilisk's set, from `architecture/utilities/astroConstants.h`, except
for the GM of four planets (below).
Every simulated orbit uses the same set. Thus an estimate and a run of the
same orbit agree on the Earth.

- **Code:** `spacemissionstudio/constants.py`.
- **Test:** `tests/test_constants.py` compares each value with Basilisk's
  value. It also checks that every analysis takes the values from that
  file.

These calculations use the set:

- the lifetime estimate and the propellant budget;
- the orbit design (Sun-synchronous inclination, geostationary position,
  [the orbits by what they do](orbit-design.md));
- the constellation and formation generators and the template wizard;
- the scenario checks: the pass predictions, the orbit warnings and the
  gravity-truncation estimate;
- the environment estimates, for example the sensors' solar flux;
- optical navigation.

## The set

| Constant | Value | Unit | Basilisk's name |
|---|---|---|---|
| Earth's GM | 398 600.436e9 | [m^3/s^2] | `MU_EARTH` |
| Earth's equatorial radius | 6 378 136.6 | [m] | `REQ_EARTH` (from SPICE) |
| Earth's J2 | 1082.616e-6 | [-] | `J2_EARTH` |
| Earth's rotation rate | 360.9856235 deg/day (7.292115373e-5 rad/s), the prime meridian of pck00010 (IAU 2009): W = 190.147 + 360.9856235 d deg, d in TDB days from J2000 | [rad/s] | not `OMEGA_EARTH` (below) |
| Astronomical unit | 149 597 870 693 | [m] | `AU2M` |
| Solar flux at 1 AU | 1361 | [W/m^2] | `SOLAR_FLUX_EARTH` (ECSS-E-ST-10-04C Table 6-2 gives the same) |
| Equatorial radii of the Sun, Mercury, Venus, the Moon, Mars, Jupiter | 695 000; 2439.7; 6051.8; 1737.4; 3396.19; 71 492 | [km] | `REQ_*` |
| GM of Mercury, Venus, Mars and Jupiter, for an orbit around them | 22 031.868551e9; 324 858.592e9; 42 828.373621e9; 126 686 531.900e9 | [m^3/s^2] | none: each planet without its moons, from JPL's DE440 (NAIF, `gm_de440.tpc`). Basilisk's values are rounded, and its Jupiter has the mass of the moons too. As a third body, a planet keeps Basilisk's value |
| Mars's J2 | 1960.45e-6 | [-] | `J2_MARS` |
| Standard gravity g0 | 9.80665 | [m/s^2] | `EARTH_GRAV` (CGPM 1901): turns a specific impulse in seconds into an exhaust speed |
| Earth's triaxiality J22, and the longitude of its axis lambda22 | 1.8155875e-6; -14.92888 | [-]; [deg] | none: from GGM03S's C22 and S22, the field the run loads (J22 = sqrt(C22^2 + S22^2), lambda22 = atan2(S22, C22) / 2, unnormalized). GEO station keeping plans its east-west burns with them |
| Speed of light | 299 792 458 | [m/s] | SI definition |

**The Earth's rotation is SPICE's rotation, not the header's
`OMEGA_EARTH`.**

- The simulation turns the Earth with SPICE.
- The pass predictions and the GEO elements use the IAU_EARTH model of
  pck00010.
- `OMEGA_EARTH` (2 pi / 23.9345 h) rounds the sidereal day. It is 1.2e-6
  slow: 4.3e-4 deg a day. A GEO station keeper that fits its drift over a
  day sees that difference.

**Time:** the Earth's angle at a UTC epoch uses TDB from
`engine.time_system`, with the leap seconds of that date.

**Constants, not parameters:** a project does not change the Earth. A
study with a different set changes the values in `constants.py`. The test
then shows where the set is different from the simulation's set.

`docs/changes.md` gives the values that the code used before it had one
set ("one set of physical constants", 2026-10-30).

## Not in the set, and why

- **The reference values of the gravity field files** (GGM03S, GGM2B
  and the fields in `data/gravity`):
  the coefficients of a field are defined with them.
  `engine.gravity_field` rescales the coefficients to Basilisk's radius.
- **The WGS-84 ellipsoid** (6 378 137 m, 1/298.257223563): it defines
  geodetic latitude and height, for the stations and for the atmosphere's
  lookup. It describes a shape, not a gravity constant.
- **The J2 of the mean elements:** Basilisk's `J2_EARTH`, the standard
  input of the first-order map. The C20 of the propagated field is
  slightly different, and the map is not a model of that field.
- **Constants inside Basilisk's modules.** SpaceMissionStudio does not
  change them. Examples:
  - the faceted SRP uses 1361 W/m^2 since Basilisk 2.13.0, as the
    cannonball SRP, the solar panels and this table do. It was 1368 W/m^2
    before (audit SIM-14). The run record names the flux of each model.
    `tests/test_srp_flux.py` measures both models;
  - sensorThermal uses 1366 W/m^2. `engine.environment_models` corrects
    for it.
- **The re-entry altitudes:** two criteria, both parameters.
  - A run stops when the simulated altitude is below
    `dynamics.reentry_altitude_km` (100 km).
  - A lifetime ends when the orbit-averaged perigee reaches
    `lifetime.reentry_altitude_km` (120 km). From there, the orbit lasts
    days at most.
