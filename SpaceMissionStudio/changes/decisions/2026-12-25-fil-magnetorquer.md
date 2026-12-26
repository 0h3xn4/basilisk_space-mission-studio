## Firmware in the loop: the magnetorquer (slice FIL-30)

- **MT-1 The magnetorquer interface, version 1, is the torque rods'
  driver.** In: the dipole command of each rod, the measured field, the
  bus voltage, the coil currents and the temperature. Out: the drive
  mode, the PWM duty and polarity or the current set point of each rod,
  and the status bits. Each per-rod signal is an array of three;
  `num_rods` says how many are fitted. **Why:** design section 15.1,
  P2a. Three rods cover the scenarios' torque rod sets, and fixed arrays
  keep the structs the same for every spacecraft.
- **MT-2 An interface's C constants are part of its definition.**
  `Interface.constants` holds them, and the code generator reads them
  there. The wheel's generated files stay byte for byte the same.
  **Why:** the generator named the wheel by its kind, which does not
  scale to more devices.
- **MT-3 The coil plant averages the PWM and follows the temperature.**
  `fil/plants/mtb_drive.py` solves the coil's RL circuit exactly over a
  step. The resistance is R_20 (1 + alpha (T - 20 degC)), and the dipole
  is k_m times the step's mean current, clamped at the rod's largest
  dipole. The defaults are a CubeSat rod: 2 A*m^2/A, 40 ohm, 10 mH,
  0.12 A, on a 5 V bus. **Why:** Basilisk's `MtbEffector` takes the
  dipole as given. A driver that ignores the bus or the temperature
  makes too little dipole, and the cases must see that.
- **MT-4 The bench uses Basilisk's `MtbEffector` with the scenario's
  rods.** The hub cannot turn, as on the wheel bench. The case's field
  goes to the firmware and to `MtbEffector` alike, 30 uT along y unless
  the case sets it. The torque of a step is read one step later, so the
  run takes one more Basilisk step. **Why:** the torque in the report is
  Basilisk's, not a copy of its formula.
- **MT-5 An array element is `name[i]` in profiles, criteria and
  series.** The schema's copy of an interface's inputs lists the
  elements. **Why:** one rule for every array, and the profile and the
  metrics need no new code.
- **MT-6 The `dipole_max` scale is the largest dipole of the rod the
  signal's index names.** A torque or field index is an axis, so it
  takes the largest rod. The wheel's scales are an error on the rods'
  bench. **Why:** rods of different sizes get their own limits.
- **MT-7 The standard cases are MTB-01 to MTB-09.** They cover power on, a
  dipole step, the polarity and torque sign, and three rods on a sine.
  They also cover saturation, a bus drop with a brown-out, hot rods, a lost command
  and the step time. The reference firmware passes them all. A driver that
  takes the nominal resistance and a fixed 5 V fails the bus, hot-rod
  and timeout cases. **Why:** the design's "done when the cases run with
  a reference firmware".
- **MT-8 The rods have faults of their own.** They are `coil_open`, a
  `current_bias` on one rod (`unit`) or on each, `magnetometer_off`,
  `magnetometer_stuck` and `bit_flip` of one input element. The
  firmware reads the faulted inputs, while the coils and `MtbEffector`
  get the truth. A project refuses a fault of the other device. **Why:**
  the wheel's encoder, friction and seizure have no meaning for a rod.
  An open coil and a lost magnetometer are the rods' common failures.
- **MT-9 A magnetorquer project drives all its spacecraft's rods as one
  device, `torque_rods`.** It names no devices, and the spacecraft must
  have one to three rods. Its `plant` holds the coil's values, and its
  cases run on the bench only. **Why:** one driver board commonly serves
  every rod, and the interface has one array per signal.
- **MT-10 Each rod has its own dipole per ampere.** The configuration
  holds an array of three. A project that leaves the value at 0 gives
  each rod its largest dipole at 80 % of the current limit. **Why:** the
  templates' rods have 15 to 30 A*m^2, a CubeSat rod 0.2 A*m^2. One
  default value cannot suit both, and a fixed one would fail every case
  on the templates.
- **MT-11 The report keeps version 1 and gains a `rods` entry.** A rods'
  case has `rods` (the axes and the largest dipoles) in place of
  `wheel`. Its limits count per rod, and its plots show each rod's
  dipole, current and voltage, then the hub's torque. **Why:** an added
  optional entry, as FIL-40 and FIL-42 did.
- **MT-12 One Monte Carlo serves both benches.** `fil.monte_carlo` takes
  a bench adapter that makes, runs and judges a run: `WheelBench` or
  `RodsBench`. A rods' case may spread the coil's values. **Why:** the
  draws, the state and determinism checks and the statistics are the
  same for every device.
- **MT-13 The fault cases are MTB-10 to MTB-12.** An open coil on rod 1
  must set the internal fault bit within 0.2 s and leave the rod off. A
  bias on rod 0's current sensor must not move its dipole or raise a
  flag. A flipped bit in a dipole command must stay within the rod's
  limit. **Why:** the firmware's own checks, as RW-13 to RW-16 test the
  wheel's.
