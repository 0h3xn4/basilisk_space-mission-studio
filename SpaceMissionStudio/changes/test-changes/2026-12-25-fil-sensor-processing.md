## Firmware in the loop: the sensor bench and the Sun sensors (slice FIL-32)

- New `test_fil_sun_sensor.py`: the truth turns exactly at the body
  rate, the sensors' faults act on the readings, and the cells come from
  the scenario. A sensor case refuses an actuator's scale. The
  interface has the design's signals and no padding.
- With a compiler, the reference firmware passes CSS-01 to CSS-07 and
  agrees with `cssWlsEst` on the tumble. A naive firmware fails the
  cases that say so, and a dispersed case runs its Monte Carlo.
- New in it: a Sun sensor project is checked against its spacecraft,
  and the wizard offers the cells. `fil test` runs two cases on
  template 23's cells and writes the report.
- `test_fil_interfaces.py`: the layout, ICD and stub tests also run for
  the Sun sensors, and the padding test checks their header.
- New `test_fil_magnetometer.py`: the interface's signals and sizes, a
  bit flip of a signed count and a fault on one axis. The counts follow
  Basilisk's magnetometer, and a sensor case refuses an actuator's
  scale.
- With a compiler, the reference firmware passes TAM-01 to TAM-07, and
  a firmware without calibration or checks fails the cases that say so.
  The mount and the offset reach the firmware.
- New in it: a magnetometer project is checked against its spacecraft,
  and the wizard offers the magnetometer by name. `fil test` runs two
  cases and writes the report.
- `test_fil_sun_sensor.py`: a sensor project "reads" its sensors.
- New `test_fil_imu.py`: the interface's signals and sizes, and the
  velocity change of a step. The counts follow Basilisk's IMU. With a
  compiler, the reference firmware passes IMU-01 to IMU-07, and a
  firmware without calibration or checks fails the cases that say so.
- New in it: the stale bit waits for the configured steps, and an IMU
  project is checked against its spacecraft. The wizard offers the IMU,
  `fil test` writes its report, and a dispersed bias is calibrated out.
- New `test_fil_star_tracker.py`: the interface's signals and sizes,
  the angle between attitudes and the frames from Basilisk's tracker.
  With a compiler, the reference firmware links with the maths library,
  as a project's build does, and passes ST-01 to ST-07. A firmware without the mount or checks
  fails the cases that say so.
- New in it: a tight jump limit flags each step, and a star tracker
  project is checked against its spacecraft. The wizard offers the
  tracker, and `fil test` writes its report.
