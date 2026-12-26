### Added

- **Firmware in the loop: test the code that reads the Sun sensors.**
  New Firmware Test now offers the Sun sensor interface for a
  spacecraft with one to eight coarse Sun sensor cells. Your code turns
  the cells' currents into the Sun's direction. A new sensor bench
  turns the body and moves the Sun and the shadow; Basilisk's
  `coarseSunSensor` makes the currents. The cases CSS-01 to CSS-07
  compare your direction with Basilisk's `cssWlsEst` on a tumble. They
  also check an eclipse, a lone lit cell, a lost cell and a flipped bit.
- **Firmware in the loop: test the code that calibrates the
  magnetometer.** New Firmware Test offers the magnetometer interface
  for a spacecraft with one magnetometer. Your code turns raw counts
  into the field in the body frame with the calibration it is given.
  Basilisk's `Magnetometer` makes the readings. The cases TAM-01 to
  TAM-07 check the error, a tumble, saturation, a weak field, stopped
  readings and a flipped bit.
- **Firmware in the loop: test the code that calibrates the IMU.** New
  Firmware Test offers the IMU interface for a spacecraft with one IMU.
  Your code turns the gyros' and accelerometers' raw counts into the
  body rate and the acceleration. Basilisk's `imuSensor` makes the
  readings. The cases IMU-01 to IMU-07 check the errors, a tumble,
  saturation, stopped samples, a flipped bit and the IMU's own fault.
- **Firmware in the loop: test the code that checks the star tracker's
  frames.** New Firmware Test offers the star tracker interface for a
  spacecraft with one star tracker. Your code checks each frame's age,
  norm, jump and status and turns the case's attitude into the body's.
  Basilisk's `starTracker` makes the frames, and `stComm` is the
  reference. The cases ST-01 to ST-07 check a tumble, a flipped sign,
  stopped frames, a flipped bit and the tracker's own flag.
