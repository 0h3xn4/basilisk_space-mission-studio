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
