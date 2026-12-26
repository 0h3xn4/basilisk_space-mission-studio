## Firmware in the loop: the sensor bench and the Sun sensors (slice FIL-32)

- **SN-1 The Sun sensor interface, version 1, reads the cells'
  currents.** In: the time and each cell's current. Out: the Sun's
  direction in the body frame as a unit vector, its validity, the cells
  used and the status bits. The configuration holds each cell's normal,
  half field of view and full Sun current; each per-cell
  field is an array of eight, and `num_cells` says how many are
  fitted. **Why:** design section 15.1, P2c. Fixed arrays keep the
  structs the same for every spacecraft.
- **SN-2 One bench serves every sensor kind.** `fil/sensor_bench.py`
  has no spacecraft and no dynamics. Each step the attitude turns at
  the case's body rate by the exact rotation. The case sets the
  acceleration, the Sun, the field and the shadow. It
  writes the truth to Basilisk's messages, runs the sensor modules, then
  the firmware. **Why:** a sensor's firmware only sees readings, and a
  truth the case sets makes each case repeatable to the bit.
- **SN-3 A sensor kind is a kit.** `fil/sensors/` holds one kit per
  kind. A kit builds the Basilisk modules, writes the configuration,
  turns the modules' outputs into the interface's inputs and records
  the errors. The magnetometer, the IMU and the star tracker add kits
  to the same bench. **Why:** the bench, the faults and the Monte
  Carlo stay shared.
- **SN-4 The cells are Basilisk's `coarseSunSensor`.** Each scenario
  cell gets one, with its normal, field of view and noise; a seed per
  cell comes from the case's seed. The current is the module's output
  times `full_sun_current_A`. **Why:** design section 15.1 names this
  module. Its cosine law, field of view and shadow are what the
  firmware must handle.
- **SN-5 The reference is Basilisk's `cssWlsEst`.** It reads the same
  cells, and the series hold both errors and the excess of the
  firmware's error over the reference's. A cell under 2 % of full Sun
  is dark for it, as for the reference firmware. **Why:** with six face
  cells the geometry alone gives errors near 30 degrees. Its default
  threshold of 0 takes the noise of a dark cell as a reading.
- **SN-6 The sensors' faults act on the readings.** `sensor_off` reads
  0, `sensor_stuck` keeps the readings of its start, and `bit_flip`
  flips one bit of one reading for one step. `unit` names the cell;
  without it the fault hits every cell. **Why:** these are a lost cell,
  a frozen converter and a single event upset.
- **SN-7 A sensor project names no devices and reads all the cells.**
  The spacecraft must have one to eight cells, and a fault's `unit` must
  be one of them. A case's profile may set the truth signals
  `rate_rad_s`, `accel_m_s2`, `sun_N`, `field_N_T`, `illumination` and
  `q_sign`. **Why:** one firmware reads all the cells. The truth is the
  sensor bench's only input.
- **SN-8 The only scale of a sensor case is `period`.** A criterion with
  an actuator's scale, or a case with an actuator's fault, is an error
  before the program starts. **Why:** a thrust or a dipole has no
  meaning for a sensor.
- **SN-9 The standard cases.** CSS-01 puts the Sun along each axis,
  and CSS-02 tumbles slowly for 120 s. CSS-03 has a 2 s eclipse, CSS-04
  lights one cell and CSS-05 checks the step time. CSS-06 loses a cell
  and CSS-07 flips a current's bit 30. In the tumble the firmware's
  error may exceed the reference's by at most 2 degrees. **Why:** these
  are the cases a Sun sensor's code most often gets wrong.
- **SN-10 The report shows a sensor case's sensors.** A sensor case has
  `sensors` (the scenario's kind and the names) in place of `wheel`.
  Its plots show both errors, the direction, the cells used and the
  flags. **Why:** a reviewer compares the firmware with the reference
  at a glance.
- **SN-11 The magnetometer interface, version 1, calibrates raw
  counts.** In: each axis's signed count and the converter's sample
  counter. Out: the field in the body frame, its validity and the
  status bits. The configuration holds each axis's tesla per count, the
  offset, the sensor-to-body rotation, the plausible band and the full
  scale. **Why:** design section 15.1, P2d. A calibration error is the
  bug such code most often has.
- **SN-12 Basilisk's `Magnetometer` makes the reading.** It has the
  scenario's noise and bias, the plant's offset on top and the plant's
  range as its limit. The plant's 3-2-1 mount turns the sensor frame.
  The bench rounds the sensor-frame field to counts. **Why:** design
  section 15.1 names this module. A default mount that is not the body
  frame catches a firmware that skips the rotation.
- **SN-13 The reference is the exact calibration.** The bench
  calibrates the same counts in double precision with the
  configuration's values. The tumble judges the firmware's error less
  the reference's, within 1 nT. **Why:** Basilisk has no flight module
  that calibrates raw counts; this one leaves only the firmware's own
  error.
- **SN-14 A fault's `unit` is one axis of the magnetometer.** With a
  unit, `sensor_off` and `sensor_stuck` change that axis's count only.
  Without one they also stop the sample counter. A bit flip of a signed
  count stays a signed count. **Why:** a lost axis keeps the converter
  running, and a hung converter stops its counter.
- **SN-15 The magnetometer's cases.** TAM-01 to TAM-05 check the field
  along each axis, a tumble, saturation, a field too weak to be real
  and the step time. TAM-06 stops the readings and TAM-07 flips bit 30
  of a count. The error limit of 25 nT suits a 5 nT step and 1 nT of
  noise. **Why:** these show a missing calibration or a missing check.
- **SN-16 The IMU interface, version 1, calibrates raw counts.** In:
  each gyro's and accelerometer's signed count, the sample counter and
  the IMU's own status word. Out: the body rate, the acceleration, the
  validity and the status bits. The configuration holds the steps, the
  biases, the rotation, the full scales and the stale steps. **Why:**
  design section 15.1, P2e. A real IMU reports its own faults, and the
  firmware must act on them.
- **SN-17 Basilisk's `imuSensor` makes the reading.** It has the
  scenario's noise and bias, the plant's biases on top and the plant's
  ranges as its limits. The bench rounds its output to counts. Its
  first sample after the reset reads 0, so the cases judge from the
  second step on. **Why:** design section 15.1 names this module.
- **SN-18 The velocity change of a step is that step's
  acceleration.** The bench adds the acceleration of the step's own
  time over the period. **Why:** `imuSensor` divides the change by the
  period. The truth then matches at a change, not one step later.
- **SN-19 The IMU's cases.** IMU-01 to IMU-05 check the rate and the
  acceleration along each axis, a tumble under thrust, a saturated
  gyro, stopped samples and the step time. IMU-06 flips bit 30 of a
  gyro count, and IMU-07 sets bit 0 of the status word. **Why:** these
  show a missing calibration or a missing check.
- **SN-20 The star tracker interface, version 1, checks frames.** In:
  the newest frame's quaternion, time tag, counter and the tracker's
  status word. Out: the body's attitude, scalar first with its scalar 0
  or more, the validity and the status bits. The configuration gives
  the case-to-body turn, the oldest usable frame, the norm tolerance and
  the largest turn between frames. **Why:** design section 15.1, P2f.
  These are the checks a tracker's frames need before the attitude
  filter uses them.
- **SN-21 Basilisk's `starTracker` makes the frames, and `stComm` is
  the reference.** The tracker has the scenario's noise and the plant's
  mount. It sends one frame each step, times the truth's `q_sign`.
  `stComm` turns the same frames into the body's attitude. **Why:**
  design section 15.1 names the tracker module. `stComm` is Basilisk's
  own conversion to the body frame.
- **SN-22 The error ignores the quaternion's sign.** The angle between
  two attitudes uses the absolute dot product, and a zero quaternion is
  180 degrees off. A separate criterion checks the scalar of `q_BN`.
  **Why:** both signs are the same attitude, and a filter downstream
  still needs one sign.
- **SN-23 The star tracker's cases.** ST-01 to ST-05 check a turn about
  each axis, a 120 s tumble, a flipped sign, frames that stop and the
  step time. ST-06 flips bit 30 of a quaternion element, and ST-07 sets
  the not-tracking bit. **Why:** the tumble passes the half turn where
  the true scalar changes sign.
