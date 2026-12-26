## Task rates for the environment and the flight software (transparency R4, TR-R4-04 to TR-R4-09)

- **TRATE-1 (the fields and the tasks):** `sim_settings.environment_task_rate_s`
  and `sim_settings.fsw_task_rate_s`, empty by default and written only
  when set (schema step 22 to 23, which only sets the version). Empty, or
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
- **GO-1 (gravity order):** `gravity.central_body_order`, empty by
  default (the degree, a full field) and written only when set, in the
  same schema step 17; from 0 to the degree, and only with a degree above
  0 (rule `schema.gravity_order`). The field model sets every
  coefficient of a higher order to 0 in memory, after the reference
  radius scaling; no truncated copy of the coefficient file is written,
  so the provenance keeps the hash of the one file read. The build
  journal names the order. Empty takes the same code path as before, so
  every template is bit-identical; an order equal to the degree is too.
  The field sits beside `central_body_degree`, so it is
  `central_body_order`, not the `gravity_order` of the design note.
- **AT-1 (your own atmosphere table):** the `space_weather.atmosphere_table`
  value `user` reads `space_weather.atmosphere_table_file`, written only
  with that table (schema step 17). The file is a CSV or whitespace text
  of altitude [km], density [kg/m^3] and an optional temperature [K]
  (0 when left out: drag does not read it), altitudes strictly rising,
  at least two rows, densities finite and not below 0; a header and `#`
  lines are skipped. A bad file stops the build naming its line. It goes
  to Basilisk's TabularAtmosphere as the published tables do, so a
  published table written out as your own gives the same run to the bit.
  A relative path is read from the scenario file's folder (the run's
  model folder); the provenance records the file and its SHA-256 under
  `atmosphere_table`, as for a published table. The drag warning above
  the table names "your atmosphere table" and its top row.
- **AT-2 (constant atmosphere):** the `space_weather.atmosphere_model`
  value `constant` with `space_weather.constant_density_kg_m3`, above 0
  and at most 10 kg/m^3 (rule `schema.constant_density`), written only
  with that model. The run builds a TabularAtmosphere of two rows of that
  density from -1000 km to 1,000,000 km, so no new Basilisk module and no
  "above the table" case; the lifetime estimate uses the density
  everywhere and warns (rule `lifetime.constant_atmosphere`). The
  Monte Carlo density scale applies to it as to the other models.
