### Added

- **Firmware in the loop: test the code that drives the torque rods.**
  New Firmware Test now offers the magnetorquer interface for a
  spacecraft with one to three torque rods. Your code turns each rod's
  dipole command into a PWM duty and polarity, or a coil current. The
  bench runs the rods through Basilisk's `MtbEffector` in a field that
  the case sets, with a coil whose resistance follows the temperature.
  The standard cases MTB-01 to MTB-09 check the dipole step, the torque's
  sign, saturation, a bus drop, hot rods and a lost command.
