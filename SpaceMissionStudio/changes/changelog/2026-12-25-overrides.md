### Added

- **Overrides in the scenario (schema 19):** the new `overrides` list
  replaces a value, a message or a module of the built simulation on
  purpose, each with its reason. A value override sets a module's
  attribute (`sat-1_mrpFeedback.K`) after the build. A message override
  drives an output message from a CSV time series: a playback module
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
- **Override a value, a message or a module:** a new how-to page,
  `docs/user-manual/overrides.md`, in the How-to Guide.
