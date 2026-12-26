### Added

- **Overrides in the scenario (schema 29):** the new `overrides` list
  replaces a value, a message or a module of the built simulation.
  Each override has its reason. A value override sets a module's
  attribute (`sat-1_mrpFeedback.K`) after the build. A message override
  drives an output message from a CSV time series. A playback module
  takes the producer's place in its task and writes each row into the
  producer's own message, so every reader and recorder gets it. The build journal, the run's provenance and Explain list each
  override; a target the build does not make stops the build with the
  reason (backlog slices TR-R6-01 to TR-R6-07).
- **A plugin's function in place of a module:** a plugin declares
  `add_module_override(name, function, inputs, output)`, and a scenario's
  module override names it (`"acme:guidance"`). The function reads the
  module's input messages and writes its outputs at each step; the
  module does not run. Run asks before the plugin's code runs, and the
  command line needs `--allow-scripts`. A function that fails stops the
  run, naming the plugin, the module and the time. The provenance keeps
  the plugin's distribution and version (backlog slices TR-R6-08 to
  TR-R6-14).
- **Override... in Run › Pipeline:** the module inspector replaces a
  value that the engine or Basilisk gives with a value override in the
  scenario. Pick the parameter, then type the new value and the reason.
  Undo takes it back, and the same dialog changes or removes it
  (backlog slice TR-R6-15).
- **Override... in the Trace panel:** a series of the run shown lists
  the values of its module that the scenario does not give, each with
  its source. **Override...** on a value opens the same dialog (backlog
  slice TR-R6-16).
- **A message from a file and a plugin's function, in Run › Pipeline:**
  **Drive from a file...** chooses the CSV file of an output message or
  writes a template of its payload. **Replace with a plugin...** puts an
  installed plugin's function in place of the module (backlog slice
  TR-R6-17).
- **Overrides are marked where they act:** Run › Pipeline marks each
  module with an override in its table, its graph and its inspector. The
  Trace panel gives an "Overridden by" row for a series that an override
  changes. `pipeline.json` lists the run's overrides (backlog slice
  TR-R6-18).
- **Override a value, a message or a module:** a new how-to page,
  `docs/user-manual/overrides.md`, in the How-to Guide.
