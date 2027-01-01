### Added

- **Your own flight software in C, ready to read, change and fly.** The
  app writes a complete attitude flight software for your spacecraft: an
  attitude filter for the star tracker and the gyro, a detumble with the
  torque rods, a safe mode that points the solar cells at the Sun, Earth
  pointing on command, and the way back to the safe mode when the star
  tracker fails. It is plain C in 17 files, filled with the values of your
  spacecraft. It is an example for simulation, not qualified flight
  software. It needs a star tracker, an IMU and three reaction wheels.
  The page "Write your flight software in C" of the user manual's
  how-to guides has the steps.
- **Template 58, Your own flight software in C.** A satellite tumbles
  after the separation. The C code stops it, turns it to the Sun and, on
  command, points it at the Earth to 0.02 deg. It loses its star tracker
  for 15 min and recovers. Three pass or fail criteria judge the run.
- **A program that you build in the app can read the sensors of its
  spacecraft:** the star trackers, the IMUs, the Sun sensors, the
  magnetometers and the position of the navigation. An exported project
  and programs from before stay as they are.
- **Create Starter Files on Software › Firmware, tab Source:** writes the
  C files of a project whose folder is empty, such as that of a template.
  A file that is there is kept.

### Fixed

- **A scenario with SIL criteria, commands or faults could not be
  exported or built** when they were later than the first seconds of the
  run. The same stopped its controller test, its control margins and other
  studies that fly a shorter copy of it. They now leave out what is past
  the end of the copy.
- **New Firmware Test... waited for ever** when reference data was
  missing while it read the spacecraft's ports. It now gives the reason.
- **The line above the tabs of Software › Firmware** still named the last
  step of a build after the build had ended. It now says that the program
  is built, with the number of warnings.
