### Added

- **Gravity harmonics for the Moon, Venus, Mercury and Jupiter.**
  Scenario › Environment, **Enable spherical-harmonics gravity**, now
  works for each central body but the Sun and Eros: the Moon with GRGM900C
  to degree 180, Mercury with HgM008 to 100, Venus with MGNP180U to 70, and
  Jupiter with the zonal terms J2 to J10 of JUP365. The files are in the
  app. The fields of the Moon and Mercury are read in their own axes. A
  lunar polar orbit at 100 km is 4 m from the reference after one day, and
  68 m with SPICE's axes alone.
- **Magnetometers and torque rods around Mercury and Jupiter.** A
  magnetometer, magnetic momentum management, a residual dipole and
  momentum-bias torque rods read a dipole field at the planet's centre,
  Basilisk's `magneticFieldCenteredDipole`. The Moon, Venus, Mars and the
  Sun have no field model and are refused, as before.
- **The scenario file moves to schema version 32.** Older files open as
  before. An older version of the app refuses a version 32 file.

### Fixed

- **Copy as script keeps the order of the gravity field.** A script of a
  scenario with an order below the degree
  (`gravity.central_body_order`) flew the full field.
