### Added

- **Firmware in the loop: test the code that charges the battery.** New
  Firmware Test offers the power control interface for a spacecraft
  with a power section. Your code sets the charge current and switches
  the solar array's sections from the cells' voltages and the currents.
  The bench runs a new bus voltage model with Basilisk's
  `simpleSolarPanel` and `simpleBattery`. The cases PWR-01 to PWR-08
  check charging, the top of charge, an eclipse, a cold or empty
  battery and broken cell readings.
