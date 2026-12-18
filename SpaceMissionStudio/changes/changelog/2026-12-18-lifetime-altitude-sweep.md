### Added

- **Lifetime against altitude on the End of Life page.** Type the
  altitudes (for example `400, 450, 500, 550`) and press **Sweep
  altitudes**. The page estimates the lifetime at each altitude and
  shows a table (inclination, re-entry date, lifetime, the 5-year rule
  and the 25-year guideline) and a plot of the lifetime against the
  altitude. **Keep Sun-synchronous** sets the inclination again at each
  altitude. The sweep runs in the background and can be cancelled. A
  row opens its calculation (`Ctrl+Shift+I`). Before, the user had to
  change the orbit and estimate once per altitude, so the altitude
  sweep example could not be done in one step in the app (template
  recreatability audit TR-04).

### Changed

- **`examples/altitude_lifetime_sweep.py` uses the app's sweep.** It
  calls `engine.lifetime_sweep`, so the example and the app give the
  same numbers. The altitude is now measured from the equatorial radius
  that the app uses (6378.1366 km) and not from 6378 km, so each
  lifetime is about 0.01 to 0.02 years longer (400 km: 2.68 years, was
  2.67; 550 km: 17.29 years, was 17.27). See `docs/changes.md`.
