## The dynamics model on the Environment page (DM-1 to DM-5, 2026-12-20)

Backlog slices TR-R4-01 (integrator and tolerances), TR-R4-02 (step and
recording) and TR-R4-03 (force-model summary and Not modelled), in one
pull request. No schema step, no change to a run or a golden file.

- **DM-1 The Environment page keeps its name.** The backlog named the
  page Scenario › Dynamics model, "the Propagation setup, extended".
  The Environment page is that setup (it was the Propagation setup
  window until U-17); renaming it would move a page users and the tests
  know. It gains the tolerances and a Force model part instead.
- **DM-2 Tolerances stay configuration parameters.** They are the
  `dynamics.*_tolerance` parameters of the project configuration, not
  scenario fields, so no schema step: the page shows the value in
  effect and writes a typed value into the configuration file the
  scenario names, through `config.files.set_value` as Scenario ›
  Assumptions does. Without a file the fields are off with the reason.
  A value the parameter refuses leaves the file unchanged and says why.
- **DM-3 TR-R4-02 was already built.** Dynamics task rate [s] and Record
  every [s] are on the page with their units, and the notes under them
  give Problems' warnings (integrator accuracy, SIM-01; recording
  rounded up to whole steps, SIM-10). Nothing was added.
- **DM-4 Floats in exponent form get their point** (`1.0e-11`, not
  `1e-11`) in `config.files.format_value`: PyYAML reads `1e-11` as text.
  This was a fault before this work (uncommenting a tolerance line of
  the defaults file made the file unreadable); `config/defaults.yaml`
  was generated again.
- **DM-5 The force model and NEVER_MODELLED.** `scenario_explainer.force_model`
  lists the forces in the order a reader meets them, each with the
  scenario field that sets it (the page's Go to uses
  `problem_location.locate_field`). The scenario's own Not modelled list
  is unchanged (its test and Explain keep it); what no run models is a
  separate list (`NEVER_MODELLED`), checked against `engine.service`:
  no relativistic terms, a static gravity field (no tides), Basilisk's
  albedo feeds only the coarse sun sensors, no thermal re-radiation or
  outgassing, and drag's air turns with the planet without winds
  (zeroWindModel).
