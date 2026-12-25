## Transparency R3: the Basilisk calls of the script (TR-R3-06)

- **Decision TR-115: checked build, the app runs it.** The script's
  `build_basilisk()` makes the Basilisk calls of the build in explicit
  code. Before the run the script compares what these calls build with
  the app's build of the same values (`engine.script_calls.check_build`),
  then the app's runner makes the series from the same values. A fully
  standalone script would also have to copy the app's run loop,
  segments, mission sequence and post-processing (150 hours or more)
  and would drift from the app; the check gives TR-2 (the calls shown
  are the calls made) and TR-3 (the series are the app's). This is the
  recommended option of the design card of 2026-12-20; under the
  owner's standing permission the work goes on with it.
- **Decision TR-116: the calls are in a new module,
  `engine/script_calls.py`.** The code that writes the calls and the
  check grows with each slice (TR-R3-06 to TR-R3-16); `script_export.py`
  keeps the file format and the values. The writer marks each journal
  entry that its calls show; the check writes the calls again from the
  app's build and compares only the marked entries. It counts the
  others as "not shown yet", so each slice adds calls without a false
  difference.
- **Decision TR-117: a value is live where the journal names its
  source.** A journal entry from one scenario field whose value is the
  field's value is `SCENARIO[...]`; a field in seconds whose value in
  nanoseconds is the entry's value is `macros.sec2nano(SCENARIO[...])`;
  a parameter whose value in effect is the entry's value is
  `parameter("name")`, which reads `PARAMETERS` through
  `config.registry.effective`. Any other value is a literal with a
  comment that names its source and detail: a changed value then shows
  as a difference in the check, never as a silent change.
- **Decision TR-118: a build that fails still gives the values.** The
  export builds the scenario (about 0.2 s) to read the journal. When the
  build fails (for example, a reference file is not installed), the
  script still has its values, which come back with `import-script`;
  its `build_basilisk()` raises `CallsUnavailable` with the reason, the
  command line prints a warning and the app shows it. Refusing the
  export would also take away the values round trip.
- **Decision TR-119: the task periods that the journal does not hold are
  literals.** The optical and landmark navigation tasks are not in the
  build journal; their periods are literals with the comment "not in
  the build journal". The check still compares them with the app's
  tasks.
- **Decision TR-120: the calls use the app's own helpers where the app
  does.** Where the build calls a SpaceMissionStudio function that
  wraps Basilisk (`kernels.build_spice_interface`,
  `gravity_field.attach`, `small_bodies.body`), the calls call the same
  function, with a comment that names the Basilisk call inside it. A
  value that the app computes from several fields (the initial state
  from the orbit, the hub mass from the dry mass, the propellant and
  the arrays) comes from the app's function on the scenario of the
  values (`script_calls.initial_state`, `solar_arrays.hub_mass_kg`), so
  a changed orbit or mass still matches. A unit conversion (km to m,
  degrees to radians, days to seconds, nine numbers to a matrix) is
  written out where it gives the journal's value exactly.
- **Decision TR-121: a value that Basilisk cannot give back is shown,
  not compared.** A method that loads (`loadSpiceKernel`,
  `usePolyhedralGravityModel`), a coefficient file read into a matrix
  and the SPICE planet names have no read-back. The check counts them
  ("calls cannot be read back") and compares the rest.
- **Decision TR-122: the check compares the message connections between
  compiled modules.** The calls subscribe each message that the build
  journal names, in a messages part after the modules: first the calls
  that add an input (a spacecraft or a planet to a shared module), in the
  order of the build, then the subscriptions. The check compares
  Basilisk's connection graph of the script's modules with the app's.
  Basilisk's graph does not always list a connection into an input
  that an add method fills (a vector that grows, such as
  `scStateInMsgs` or `storageUnitInMsgs`), nor one from or to a Python
  module: in 1 of 6 to 15 builds of templates 07, 26 and 35 such a
  connection was missing, in the app's graph or the script's. These
  connections are not compared; the calls still make them, from the
  journal.
- **Decision TR-123: the environment reads the mid-step state where the
  app gives it.** With dp87 and rkf78 the eclipse and the wind model read
  each spacecraft's mid-step copy (`engine.mid_step`), although the
  journal names the spacecraft's own state for them; the calls give them
  the mid-step copy, and the connection check confirms it.
- **Decision TR-124: one writer for every compiled Basilisk module
  without a factory.** A compiled module (power, data, comms, sensors,
  flight software) gets the same calls: it is created, each plain value
  of its journal entries is set, its value methods (`addPartition`) are
  called, and it is added to its task; its add methods that take a
  message (`addPowerNodeToModel`, `addDataNodeToModel`,
  `addStorageUnitToTransmitter`, `addAccessMsgToTransmitter`,
  `addSpiceInputMsg`) come in the messages part. A value that sits in a
  message payload is not set on the module: the payload message comes
  with the slice of the module that writes it. Classes that a factory
  or a list of structures builds (wheels, thrusters, coarse Sun sensor
  constellations, fuel tanks, albedo) and the recorders have their own
  slices. A fixed-size C array that Basilisk gives back with zeros after
  the journal's values compares equal to them.
- **Decision TR-125: the wheels and thrusters come from Basilisk's
  factories, as the app calls them.** The calls create each wheel and
  thruster with `rwFactory` or `thrusterFactory` and the keyword
  arguments that `engine.fsw` passes: each one read from the device's
  parameters in `SCENARIO`, as a float where the app makes one, so the
  factory's own defaults and checks apply. The factory fills the
  effector with `addToSpacecraft`; each device's values are compared.
  The script keeps the factories with the build (`Built.keep`), as the
  app does.
- **Decision TR-126: a configuration message is compared by the payload
  that its reader gets.** The flight software reads configuration
  messages that no module writes: the factories' wheel and thruster
  configurations, and stand-alone messages (the vehicle's inertia, the
  torque rods, the coarse sun sensors). The calls make each one once per
  spacecraft and subscribe each module that reads it, as the app does.
  The check reads the payload at the module's input in the script's
  build and in the app's and compares them field by field. SWIG gives an
  array of structures in a payload as its first structure only: the
  rest of such an array (the thrusters after the first, the sun sensors
  after the first) is compared through the devices themselves.
- **Decision TR-127: devices in no task are written where the app makes
  them.** The flight software's copies of the coarse sun sensors (their
  constellation updates them), the flexible solar arrays (hinged panels
  of the spacecraft) and the fuel tank's model are in no task. The calls
  make them with the app's own helpers where it uses them
  (`solar_arrays.plate_inertia_kg_m2`, `hinge_stiffness_damping`,
  `dcm_hb`) and add them to their owner. Values that Basilisk gives
  back only through a method (`getR_TB_B`, `getUseSpiceOmegaFlag`,
  `getFaultState`) are read with it; a tank model's values are compared
  through the thrusters' propellant mass; albedo's map and instruments
  have no read-back.
- **Decision TR-128: SpaceMissionStudio's own modules come from the
  app's builders.** The calls make an SMS module (orbit and formation
  control, access on the geodetic elevation, the comms pointing arbiter,
  the downlink gate, the disturbance recorder) by calling the builder
  that `engine.service` calls, with the scenario's objects and the
  script's modules and messages, where the first module the builder
  makes is in its task, so the order in each task is the app's. The
  modules the builder makes too (a thruster, a formation law and its
  navigation) are named by the builder's module. Their values are
  compared. An input that a shared module adds (an eclipse output for
  each spacecraft) is written as soon as its modules are made, in the
  order of the build, so a builder finds the output it reads. The check
  names each module in a task that the calls do not make yet (data
  handling, optical and landmark navigation, with their recorders:
  TR-R3-14).
- **Decision TR-129: the recorders come from the app's record function,
  named by the message they record.** `script_calls.app_build` notes
  each recorder that `engine.service` makes with its `_record` and the
  message it records; the message is named as `tag.member` (or
  `tag.member[k]`) by the address of the Basilisk object, among the
  modules in the tasks and the devices that the service keeps. The
  script makes the same recorder with `script_calls.recorder(scenario)`
  (the interval rule of `engine.service`: every
  `sim_settings.record_interval_s`, every step when it is 0) and adds it
  to its task where the app adds it. Recorders share their `ModelTag`,
  so the calls and the check name a recorder `record:<message>`. A
  recorder of an output that an add method makes waits for that add.
  A device in no task (a hinged array) is written where the app built
  it, by the order of the journal, so its recorder finds it. A builder
  that makes its own recorders (data handling, optical navigation)
  keeps them, named by the builder.
- **Decision TR-130: a builder that makes its own task makes it in the
  script too.** Optical and landmark navigation run on a task that
  their builder adds to the process; the script calls the builder with
  the process and does not make that task itself. The landmark filter
  gets the small body's shape as the polyhedral gravity loads it. The
  small body's shadow copy for eclipse
  (`planet_rotation.RenamedPlanetState`) is written as the service
  makes it. The data handling of a scenario with an `operations`
  section is the same build: only the operations analysis flies a plan
  (`SimulationService(plan=...)`), `api.run` does not.
- **Decision TR-131: the check finds the message connections by asking
  each input.** Basilisk's `GetMessageConnectionGraph` walks the
  modules with a set of `id()` values of short-lived Python objects; an
  id used again makes it skip a module's outputs (seen as a lost
  `SpiceInterfaceData.planetStateOutMsgs` after many builds in one
  process). The check therefore asks each input of a compiled module
  whether it reads each output of the same payload type
  (`isSubscribedTo`), keeping every object it reads until the end. The
  rule of TR-122 stays: Python modules and inputs that an add method
  fills are not compared. Basilisk is not changed; the Pipeline view
  still uses Basilisk's graph (a backlog item).
- **Decision TR-132: the script says how the app runs the values; it
  does not copy the run loop.** Under TR-115 the app's runner
  (`api.run`) runs the values, so TR-R3-15 and TR-R3-16 show the run
  instead of a second copy of it: `engine.script_run.run_plan` names the
  run loop (one run to the stop time, a long run in segments of
  `engine.long_run` with their lengths, or the mission sequence), the
  re-entry checks with drag and their parameters, the recording and the
  output folder; `sequence_outline` writes the mission sequence as
  Python control flow (a call per command, `if` and `while` with their
  conditions, a script block's code, a disabled command as a comment).
  The script prints both with `--plan` and stops, and prints the run
  loop before each run. Both come from the values when the script runs,
  so an edit of the values changes them. Live probes are left out: they
  feed the app's live view only.
- **Decision TR-133: exactness is checked by running the scripts as
  programs; Copy as script writes the page's analysis from the API.**
  TR-R3-17 and TR-R3-18 export each template, run the scripts in one
  new process and the app's `api.run` of the same values in another,
  and compare each series as `reproduce` does (within 1e-6 of its
  scale, TR-3): templates 01, 05 and 14 over their whole run, every
  template on a run cut to 0.02 day (a mission sequence runs as it is),
  in groups so that the test workers share them; the Eros template only
  with its files. No difference was found. **Copy as script**
  (`gui.copy_as_script`, `engine.analysis_script`) puts on the
  clipboard a program with the scenario's values as computed (the same
  `SCENARIO` and `PARAMETERS` as an exported script, so an edit not
  saved yet is in it, and a spacecraft or section as the page computed
  it), the run of the scenario when the page took numbers from a run
  (the run's own values when the editor changed since, as on the
  thermal page), the call with the page's options (the API function, or
  the engine function where the API has none: the mass budget, the
  altitude sweep, the control margins) and one `print` per figure that
  the page shows. The pages: lifetime, propellant budget with its sweep
  and trade, link budget, design checks, re-entry, power, mass and
  pointing budgets, Lifetime against altitude, thermal, model analyses,
  control margins and the plan (as scheduled: the button is off after an
  edit of the plan). The Compare and Monte Carlo pages show runs, which
  export as scripts themselves; their own scripts are a backlog item.
  The tests run each copied script in a new process with the tests'
  data folders and compare its figures with the page's.

- **Decision TR-134: the Copy as script button makes no page wider.**
  At the end of its page's row the button added about 100 px to the
  least width of seven pages (thermal 612 to 716 px here, 742 px on
  Windows), which a breakout test on Windows caught, and which works
  against the visual comfort fixes (1280 x 720 at 150 %). The button now
  sits on the row's line where there is room, and on a line of its own
  below the row where there is not (`copy_as_script.row`). Each page's
  least width is what it was before R3; a test checks each row with and
  without the button.
