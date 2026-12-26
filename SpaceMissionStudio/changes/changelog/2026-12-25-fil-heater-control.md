### Added

- **Firmware in the loop: test the code that drives the heaters.** New
  Firmware Test offers the heater control interface for a spacecraft
  whose thermal model has heaters, up to eight. Your code reads each
  heater's thermistor and current and sets each heater's duty. The
  bench runs the spacecraft's own thermal model over each period. The
  cases HTR-01 to HTR-08 check the cold and the warm, too little power,
  an over temperature, broken thermistors and a broken heater.
