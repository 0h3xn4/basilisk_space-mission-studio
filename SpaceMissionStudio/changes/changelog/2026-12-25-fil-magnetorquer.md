### Added

- **Firmware in the loop: test the code that drives the torque rods.**
  New Firmware Test now offers the magnetorquer interface for a
  spacecraft with one to three torque rods. Your code turns each rod's
  dipole command into a PWM duty and polarity, or a coil current. The
  bench runs the rods through Basilisk's `MtbEffector`, with a coil whose
  resistance follows the temperature. The cases MTB-01 to MTB-09 check
  the dipole step, the torque's sign, saturation, a bus drop, hot rods
  and a lost command. MTB-10 to MTB-12 open a coil, bias a current
  sensor and flip a bit, and a case may spread the coil's values.
