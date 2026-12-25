### Added

- **Overrides in the scenario (schema 19):** the new `overrides` list
  replaces a value, a message or a module of the built simulation on
  purpose, each with its reason. A value override sets a module's
  attribute (`sat-1_mrpFeedback.K`) after the build. A message override
  drives an output message from a CSV time series: a playback module
  takes the producer's place in its task and writes each row into the
  producer's own message, so every reader and recorder gets it. The build journal, the run's provenance and Explain list each
  override; a target the build does not make stops the build with the
  reason. Module overrides from plugins come in a later slice and are
  refused until then (backlog slices TR-R6-01 to TR-R6-07).
