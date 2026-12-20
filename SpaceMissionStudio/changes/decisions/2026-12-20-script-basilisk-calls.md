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
  Basilisk's graph does not always list a connection from or to a
  Python module (in 1 of 15 builds of template 07 the connection from
  the geodetic proxy to the atmosphere was missing, in the app's graph
  or the script's), so connections of SpaceMissionStudio's own Python
  modules are not compared.
- **Decision TR-123: the environment reads the mid-step state where the
  app gives it.** With dp87 and rkf78 the eclipse and the wind model read
  each spacecraft's mid-step copy (`engine.mid_step`), although the
  journal names the spacecraft's own state for them; the calls give them
  the mid-step copy, and the connection check confirms it.
