## Task rates for the environment and the flight software (transparency R4, TR-R4-04 to TR-R4-09)

- **TRATE-1 (the fields and the tasks):** `sim_settings.environment_task_rate_s`
  and `sim_settings.fsw_task_rate_s`, empty by default and written only
  when set (schema step 16 to 17, which only sets the version). Empty, or
  equal to the dynamics step, keeps every model in `dynTask` exactly as
  before: the golden files and an equal-rate run are bit-identical. A
  longer rate must be a whole number of dynamics steps (rules
  `schema.task_rate_range` and `schema.task_rate_multiple`), so a held
  value always covers whole steps; it makes `envTask` or `fswTask` in
  `dynProcess` with priorities -2 and -3, so on a shared tick the
  dynamics run first, then the environment, then the flight software.
  Rationale: the simplest order that keeps "sensors read the state, the
  flight software reads the sensors, the actuators read its command at
  the next step" of the one task.
- **TRATE-2 (what the environment is):** the eclipse (with the combined
  eclipse and a small body's shadow copy), the atmosphere with its
  geodetic proxy, the space weather, the wind and the Monte Carlo density
  scale, the WMM magnetic field, the albedo, and the recorders of the
  sunlight, the density and the albedo. SPICE and the gravity model's
  planet orientation stay at the dynamics step (finding V-04: the gravity
  model needs the orientation of every step). The environment reads the
  state the step has just reached and holds its output for its whole
  step: with dp87 and rkf78 the mid-step state is moved half the
  environment's step forward, at t = 0 too, and the geodetic proxy reads
  the planet orientation half the environment's step on; the recorded
  sunlight and density are stamped with the time of the state they read.
- **TRATE-3 (what the flight software is):** guidance (each `fsw_mode`,
  the attitude timeline, comms pointing's two chains and its arbitrator),
  attTrackingError, ephemerisConverter, mrpFeedback, the control margins'
  loop gain and delay, rwMotorTorque, thruster force mapping and firing,
  momentum dumping, tamComm and mtbMomentumManagement, cssWlsEst, and the
  recorders of their commands. simpleNav and every sensor, every
  effector, the orbit controllers (Python models that fire the thrusters
  themselves), the operations plan executor and the wheel torque bias
  stay at the dynamics step. Rationale: those are hardware or act on the
  orbit at the step their burns are timed for.
- **TRATE-4 (export and SIL):** the flight-software capture reads its
  modules from `fswTask`, records one row per flight-software step and
  primes momentum dumping one flight-software step in (as the run does);
  SIL's reset tap sits in that task, so the contract's `rate_ns` is the
  flight software's. The export's configuration digest gets a "flight
  software rate" part only when that rate makes a task of its own, so
  every export made before stays current. A flight-software module left
  at the dynamics step is refused.
- **TRATE-5 (sample time):** the control margins analysis and the gains
  read-out of the spacecraft form use the flight software's rate as the
  controller's sample time (the dynamics step when it is empty).
- **TRATE-6 (link margin):** the comms pointing mode and pointing error,
  recorded at the flight software's rate, are held from their last sample
  on the slant range's grid for the link margin; on one grid they are
  used as they are.
- **TRATE-7 (the page):** the two fields sit under "Record every" on
  Scenario › Environment, "Every step" at 0; a note under them names a
  rate that is not a whole number of steps while it is typed. Explain's
  settings sheet lists a rate only when it makes a task of its own.
