# Backlog

## Next release

Monte Carlo phase C is done (MC-C1a to MC-C5b in "Done"), and so are
the transparency releases R1a, R1b and R2 (their slices are in "Done").

The transparency slices below come after every item above. They
follow `docs/developer/transparency-design.md`; no slice needs a choice
of the owner. A slice runs only when each slice in its "After:" is in
"Done".

### Transparency R3: the exact script export, values back

About 170 hours. The script shows the Basilisk calls (TR-2), reproduces the run within 1e-6 (TR-3), and refuses custom code outside its marked blocks (TR-5).

- **TR-R3-15: Run loop and segments.** About 8 hours. After: TR-R3-14.
  Goal: The run loop, long runs in segments, re-entry checks; live
  probes left out. Files: `engine/script_export.py`. Tests:
  `tests/test_script_export.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R3-16: Mission sequence as Python.** About 8 hours. After:
  TR-R3-15. Goal: The mission sequence as Python control flow (events,
  commands, script blocks). Files: `engine/script_export.py`. Tests:
  `tests/test_script_export.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R3-17: Exactness: first templates.** About 8 hours. After:
  TR-R3-16. Goal: Run the exported script of templates 01, 05 and 14 in
  a subprocess and compare with the run as `reproduce` does: within 1e-6
  of each series' scale (TR-3). Files: `tests/test_script_export.py`
  (slow). Tests: the test. Done when: the tests above pass; the checks
  of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **TR-R3-18: Exactness: every template.** About 8 hours. After:
  TR-R3-17. Goal: The same for every template; fix the differences.
  Files: `tests/test_script_export.py` (slow),
  `engine/script_export.py`. Tests: the test. Done when: the tests above
  pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated.

- **TR-R3-19: Copy as script: budgets and lifetime.** About 8 hours.
  After: TR-R3-04. Goal: **Copy as script** on the budget, lifetime and
  link-budget pages: the API call with the page's options. Files:
  `gui/budget_widget.py`, `gui/lifetime_widget.py`. Tests:
  `tests/gui/test_copy_as_script.py`: the copied script gives the page's
  number. Done when: the tests above pass; the checks of `CLAUDE.md`
  pass; golden files unchanged; CHANGELOG and decisions updated.

- **TR-R3-20: Copy as script: the other analyses.** About 8 hours.
  After: TR-R3-19. Goal: The same for the other analysis pages. Files:
  the analysis pages. Tests: `tests/gui/test_copy_as_script.py`. Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated.

- **TR-R3-21: Round trip test.** About 6 hours. After: TR-R3-05,
  TR-R3-18. Goal: A round trip changes a value in the block and the app
  shows exactly that change. Files:
  `tests/gui/test_script_export_gui.py`. Tests: the test. Done when: the
  tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated.

- **TR-R3-22: Documents of R3.** About 8 hours. After: TR-R3-21. Goal:
  `docs/user-manual/scripts.md`, `docs/api.md`, the User Manual, feature
  access, decisions. Files: those documents. Tests:
  `tests/test_writing_style.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated; R3 done.

### Transparency R4: model options in the app

About 176 hours. The golden files stay identical with the defaults.

- **TR-R4-01: Dynamics model page: integrator and tolerances.** About 8
  hours. After: none. Goal: Scenario › **Dynamics model** (the
  Propagation setup, extended): the integrator and its tolerances,
  written into the project file as the Assumptions page does. Files:
  `gui/propagation_setup_dialog.py`. Tests:
  `tests/gui/test_propagation_setup.py`; field editability. Done when:
  the tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated.

- **TR-R4-02: Dynamics model page: step and recording.** About 8 hours.
  After: TR-R4-01. Goal: Step and recording interval on the page with
  their units and checks. Files: `gui/propagation_setup_dialog.py`.
  Tests: `tests/gui/test_propagation_setup.py`. Done when: the tests
  above pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated.

- **TR-R4-03: Force-model summary and Not modelled.** About 8 hours.
  After: TR-R4-02. Goal: A summary of each force term per spacecraft
  with links to its fields, and a **Not modelled** list (relativity,
  tides, albedo pressure on the orbit, ...), also in Explain. Files:
  `gui/propagation_setup_dialog.py`, `engine/scenario_explainer.py`.
  Tests: `tests/test_scenario_explainer.py`. Done when: the tests above
  pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated.

- **TR-R4-04: Task rates: schema step.** About 8 hours. After: none.
  Goal: Optional `sim_settings` rates for environment and flight
  software; schema version step and migration; the default is one rate
  (golden files unchanged). Files: `schema/scenario.py`,
  `schema/migrations.py`. Tests: `tests/test_migrations.py`. Done when:
  the tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated; ICD-01 updated.

- **TR-R4-05: Task rates: the build.** About 8 hours. After: TR-R4-04.
  Goal: The build puts environment and flight software modules in their
  own tasks at their rates when set. Files: `engine/service.py`. Tests:
  `tests/test_record_interval.py`-style test; golden files unchanged
  with the default. Done when: the tests above pass; the checks of
  `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **TR-R4-06: Task rates: flight software.** About 8 hours. After:
  TR-R4-05. Goal: `engine/fsw.py` at its own rate; message timing
  checked. Files: `engine/fsw.py`. Tests: `tests/test_fsw_*`. Done when:
  the tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated.

- **TR-R4-07: Task rates: SIL timing.** About 8 hours. After: TR-R4-06.
  Goal: The SIL timing check of `fsw_export/capture.py` follows the
  flight software's rate. Files: `fsw_export/capture.py`, `sil/`. Tests:
  `tests/test_sil*.py`. Done when: the tests above pass; the checks of
  `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **TR-R4-08: Task rates: in the app.** About 8 hours. After: TR-R4-07.
  Goal: The rates on the Dynamics model page. Files:
  `gui/propagation_setup_dialog.py`. Tests: field editability. Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated.

- **TR-R4-09: Task rates: golden check and tests.** About 8 hours.
  After: TR-R4-08. Goal: A multi-rate test scenario; every golden file
  unchanged. Files: `tests/`. Tests: the tests. Done when: the tests
  above pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated.

- **TR-R4-10: Gravity order below degree: the file.** About 8 hours.
  After: none. Goal: A truncated coefficient file for order below
  degree, hashed in the provenance. Files: `engine/gravity_field.py`.
  Tests: `tests/test_gravity_field.py`. Done when: the tests above pass;
  the checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R4-11: Gravity order: schema and page.** About 8 hours. After:
  TR-R4-10. Goal: The order field (default = degree, golden files
  unchanged) and its control. Files: `schema/scenario.py`,
  `gui/propagation_setup_dialog.py`. Tests:
  `tests/test_gravity_field.py`; field editability. Done when: the tests
  above pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated.

- **TR-R4-12: User atmosphere table.** About 8 hours. After: none. Goal:
  A user table of density against altitude, read and hashed like the
  bundled tables. Files: `engine/atmosphere_tables.py`. Tests:
  `tests/test_atmosphere_tables.py`. Done when: the tests above pass;
  the checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R4-13: Constant density.** About 8 hours. After: TR-R4-12. Goal:
  A constant density model, on the page. Files:
  `engine/environment_models.py`. Tests:
  `tests/test_environment_models.py`. Done when: the tests above pass;
  the checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R4-14: Ephemeris: DE440 download.** About 8 hours. After: none.
  Goal: DE440 as a consented download in the Reference data window (the
  network rules of `network.py`). Files: `engine/kernels.py`,
  `engine/reference_data.py`. Tests: `tests/test_network*.py`,
  `tests/test_offline.py`. Done when: the tests above pass; the checks
  of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **TR-R4-15: Ephemeris: choice in the scenario.** About 8 hours. After:
  TR-R4-14. Goal: The ephemeris choice (DE430 default) in the scenario;
  the run loads it; provenance hashes it. Files: `schema/scenario.py`,
  `engine/service.py`. Tests: `tests/test_service_*`. Done when: the
  tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated.

- **TR-R4-16: Ephemeris: in the app.** About 8 hours. After: TR-R4-15.
  Goal: The choice on the page, with the download if missing. Files:
  `gui/propagation_setup_dialog.py`. Tests: field editability. Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated.

- **TR-R4-17: Plot views: ECEF.** About 8 hours. After: none. Goal:
  Post-processing to ECEF for position and velocity series. Files:
  `engine/frames.py`, `plot_categories.py`. Tests:
  `tests/test_frames.py`. Done when: the tests above pass; the checks of
  `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **TR-R4-18: Plot views: RTN/LVLH.** About 8 hours. After: TR-R4-17.
  Goal: Post-processing to RTN/LVLH. Files: `engine/frames.py`. Tests:
  `tests/test_frames.py`. Done when: the tests above pass; the checks of
  `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **TR-R4-19: Plot views in the app.** About 8 hours. After: TR-R4-18.
  Goal: A frame choice on the plots. Files: `gui/results_widget.py`.
  Tests: `tests/gui/test_results_widget.py`. Done when: the tests above
  pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated.

- **TR-R4-20: A selectable model in place.** About 8 hours. After:
  TR-R4-03. Goal: A page that uses a selectable model
  (`config/models.py`) offers the choice where it is used. Files: the
  pages of the three choices. Tests: `tests/gui/`. Done when: the tests
  above pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated.

- **TR-R4-21: Documents of R4.** About 8 hours. After: TR-R4-09,
  TR-R4-11, TR-R4-13, TR-R4-16, TR-R4-19, TR-R4-20. Goal:
  `docs/models/dynamics-run-control.md`, the User Manual, feature
  access, decisions. Files: those documents. Tests:
  `tests/test_writing_style.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated; R4 done.

### Transparency R5: step and inspect in a debug run

About 176 hours. A separate debug-run mode; a normal run does not change (TR-4).

- **TR-R5-01: Debug run mode.** About 8 hours. After: TR-R2-12. Goal:
  Run › **Debug Run** (a separate mode, TR-4): the same build plus the
  debug parts; a normal run unchanged (a test checks no debug part is
  built). Files: `engine/run_control.py`, `engine/service.py`,
  `gui/run_page.py`. Tests: `tests/test_run_control.py`. Done when: the
  tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated.

- **TR-R5-02: Pause and continue.** About 8 hours. After: TR-R5-01.
  Goal: Pause at the next task step; continue; the series equal an
  uninterrupted run (bitwise). Files: `engine/run_control.py`,
  `engine/service.py`. Tests: `tests/test_run_control.py`. Done when:
  the tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated.

- **TR-R5-03: Step and run to.** About 8 hours. After: TR-R5-02. Goal:
  Step one task step; run to a time, the next event or the next mission
  command. Files: `engine/run_control.py`, `engine/mission_engine.py`.
  Tests: `tests/test_run_control.py`. Done when: the tests above pass;
  the checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R5-04: Segmented runs and cancel.** About 8 hours. After:
  TR-R5-03. Goal: Pause and step across segments of a long run; cancel
  while paused. Files: `engine/long_run.py`, `engine/run_control.py`.
  Tests: `tests/test_run_control.py`. Done when: the tests above pass;
  the checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R5-05: Inspect: message reader.** About 8 hours. After: TR-R5-02,
  TR-R2-10. Goal: While paused, read each message's payload with units
  and producer, on the worker thread (Basilisk is not thread-safe).
  Files: `engine/run_control.py`. Tests: `tests/test_run_control.py`.
  Done when: the tests above pass; the checks of `CLAUDE.md` pass;
  golden files unchanged; CHANGELOG and decisions updated.

- **TR-R5-06: Inspect: states.** About 8 hours. After: TR-R5-05. Goal:
  Spacecraft states from the dynamics manager. Files:
  `engine/run_control.py`. Tests: `tests/test_run_control.py`. Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated.

- **TR-R5-07: Inspect: request queue.** About 8 hours. After: TR-R5-06.
  Goal: A request queue between the GUI and the worker. Files:
  `gui/run_worker.py`. Tests: `tests/gui/test_run_worker.py`. Done when:
  the tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated.

- **TR-R5-08: Watch probe.** About 8 hours. After: TR-R5-01. Goal:
  `engine/watch_probe.py`: a `SysModel` added at build in a debug run
  only; no-op without watches. Files: `engine/watch_probe.py`. Tests:
  `tests/test_watch_probe.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R5-09: Watch: fields.** About 8 hours. After: TR-R5-08. Goal:
  Watch any field of a message; values kept per step. Files:
  `engine/watch_probe.py`. Tests: `tests/test_watch_probe.py`. Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated.

- **TR-R5-10: Watch: live plot.** About 8 hours. After: TR-R5-09. Goal:
  A live plot of the watched fields. Files: `gui/inspect_panel.py`.
  Tests: `tests/gui/test_inspect_panel.py`. Done when: the tests above
  pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated.

- **TR-R5-11: Breakpoints: time and event.** About 8 hours. After:
  TR-R5-03. Goal: Breakpoints at a time or on an event (pass, eclipse,
  mode change, burn) with Basilisk terminal events, told apart from the
  mission engine's by `occurCounter`. Files: `engine/run_control.py`,
  `engine/mission_engine.py`. Tests: `tests/test_run_control.py`: stops
  at the first step where it holds. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R5-12: Breakpoints: conditions.** About 8 hours. After: TR-R5-11,
  TR-R5-09. Goal: A condition on a field (above, below, crosses); the
  cost per step shown. Files: `engine/run_control.py`. Tests:
  `tests/test_run_control.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R5-13: Breakpoints: list and persistence.** About 8 hours. After:
  TR-R5-12. Goal: The breakpoints list, saved with the debug session
  (not in the scenario). Files: `engine/run_control.py`,
  `gui/inspect_panel.py`. Tests: `tests/gui/test_inspect_panel.py`. Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated.

- **TR-R5-14: Run controls in the app.** About 8 hours. After: TR-R5-03.
  Goal: **Pause**, **Step**, **Run to...**, **Continue** (F6, F10, F5),
  in the Run page and the palette. Files: `gui/run_page.py`,
  `gui/main_window.py`. Tests: reachability; design rules. Done when:
  the tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated.

- **TR-R5-15: Inspect panel.** About 8 hours. After: TR-R5-07, TR-R5-14.
  Goal: The Inspect panel: messages, payloads (`ValueSheet`), states.
  Files: `gui/inspect_panel.py`. Tests:
  `tests/gui/test_inspect_panel.py`. Done when: the tests above pass;
  the checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R5-16: Breakpoints in the app.** About 8 hours. After: TR-R5-13,
  TR-R5-15. Goal: Add, edit and remove breakpoints; a stop shows where
  and why. Files: `gui/inspect_panel.py`. Tests:
  `tests/gui/test_inspect_panel.py`. Done when: the tests above pass;
  the checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R5-17: Decision logs of the controllers.** About 8 hours. After:
  TR-R5-01. Goal: In a debug run only (TR-4): each SpaceMissionStudio
  controller's `DecisionLog` (the rule fired, the values compared), the
  kind E traces moved from R1a. Files: `engine/orbit_maintenance.py`,
  `engine/geo_station_keeping.py`, `engine/data_handling.py`. Tests:
  `tests/test_orbit_maintenance.py`: a burn's decision names its rule.
  Done when: the tests above pass; the checks of `CLAUDE.md` pass;
  golden files unchanged; CHANGELOG and decisions updated.

- **TR-R5-18: Decision logs in the trace.** About 8 hours. After:
  TR-R5-17, TR-R1a-16. Goal: A sample of a logged series in a debug run
  shows the decision in its trace. Files: `engine/point_trace.py`.
  Tests: `tests/test_point_trace.py`. Done when: the tests above pass;
  the checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R5-19: Set a value while paused.** About 8 hours. After:
  TR-R5-15. Goal: Set a state or a message value while paused, recorded
  in the run's provenance. Files: `engine/run_control.py`. Tests:
  `tests/test_run_control.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R5-20: Replayed Monte Carlo cases.** About 8 hours. After:
  TR-R5-16. Goal: Step and inspect in a replayed case (a single run).
  Files: `engine/monte_carlo_case.py`. Tests:
  `tests/test_monte_carlo*.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R5-21: Documents of R5.** About 8 hours. After: TR-R5-18,
  TR-R5-19, TR-R5-20. Goal: `docs/user-manual/step-and-inspect.md`, the
  User Manual, feature access, decisions. Files: those documents. Tests:
  `tests/test_writing_style.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated; R5 done.

### Transparency R6: override anything

About 176 hours. Python overrides only from installed plugins (TR-5).

- **TR-R6-01: Overrides section.** About 8 hours. After: TR-R2-09. Goal:
  An `overrides` section in the scenario (value, message, module; each
  with a reason); schema step and migration. Files:
  `schema/scenario.py`, `schema/migrations.py`. Tests:
  `tests/test_migrations.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated; ICD-01 updated.

- **TR-R6-02: Overrides as value marks.** About 8 hours. After:
  TR-R6-01. Goal: Each override is a value mark; Explain and provenance
  list it. Files: `schema/scenario.py`, `engine/scenario_explainer.py`.
  Tests: `tests/test_value_marks.py`. Done when: the tests above pass;
  the checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R6-03: Message from a file: reader.** About 8 hours. After:
  TR-R6-01. Goal: Read a CSV time series for a message's payload type,
  with units and checks. Files: `engine/overrides.py`. Tests:
  `tests/test_overrides.py`. Done when: the tests above pass; the checks
  of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **TR-R6-04: Message playback module.** About 8 hours. After: TR-R6-03.
  Goal: `MessagePlayback` SysModel writes a stand-alone message of the
  same payload type. Files: `engine/overrides.py`. Tests:
  `tests/test_overrides.py`. Done when: the tests above pass; the checks
  of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **TR-R6-05: Consumers subscribed again.** About 8 hours. After:
  TR-R6-04, TR-R2-01. Goal: The consumers subscribe to the playback
  message (public `subscribeTo`); the replaced module leaves the task.
  Files: `engine/overrides.py`, `engine/service.py`. Tests:
  `tests/test_overrides.py`. Done when: the tests above pass; the checks
  of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **TR-R6-06: Payload type check.** About 8 hours. After: TR-R6-05.
  Goal: Refuse a file whose payload type differs, naming both types;
  refuse a message read inside a C effector (not through a message),
  saying so. Files: `engine/overrides.py`. Tests:
  `tests/test_overrides.py`. Done when: the tests above pass; the checks
  of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **TR-R6-07: Message overrides: end to end.** About 8 hours. After:
  TR-R6-06. Goal: A template run with an attitude reference from a file.
  Files: `tests/test_overrides.py`. Tests: the test. Done when: the
  tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated.

- **TR-R6-08: Plugin API: add_module_override.** About 8 hours. After:
  TR-R6-01. Goal: `plugins.py`: a plugin declares a module override
  (TR-5: Python only in installed plugins). Files: `plugins.py`. Tests:
  `tests/test_plugins.py`. Done when: the tests above pass; the checks
  of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **TR-R6-09: Adapter module: inputs.** About 8 hours. After: TR-R6-08.
  Goal: An adapter SysModel reads the replaced module's input messages.
  Files: `engine/overrides.py`. Tests: `tests/test_overrides.py`. Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated.

- **TR-R6-10: Adapter module: outputs.** About 8 hours. After: TR-R6-09.
  Goal: It writes the replaced module's output payload from the plugin
  function's result. Files: `engine/overrides.py`. Tests:
  `tests/test_overrides.py`. Done when: the tests above pass; the checks
  of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **TR-R6-11: Force models through extForceTorque.** About 8 hours.
  After: TR-R6-10. Goal: A plugin's force or torque model through
  Basilisk's `extForceTorque`. Files: `engine/overrides.py`,
  `engine/service.py`. Tests: `tests/test_overrides.py`. Done when: the
  tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated.

- **TR-R6-12: Consent and records.** About 8 hours. After: TR-R6-11.
  Goal: The script-block consent applies; the plugin and its version go
  into the provenance. Files: `engine/overrides.py`,
  `engine/results.py`. Tests: `tests/test_overrides.py`. Done when: the
  tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated.

- **TR-R6-13: Module overrides: end to end.** About 8 hours. After:
  TR-R6-12. Goal: A template run with a plugin's guidance module. Files:
  `tests/test_overrides.py`. Tests: the test. Done when: the tests above
  pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated.

- **TR-R6-14: Module overrides: errors.** About 8 hours. After:
  TR-R6-13. Goal: A plugin function that raises stops the run with the
  plugin named; type mismatches refused. Files: `engine/overrides.py`.
  Tests: `tests/test_overrides.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R6-15: Edit effective defaults in place.** About 8 hours. After:
  TR-R2-16, TR-R6-02. Goal: In the module inspector, **Override...** on
  an engine default or Basilisk factory value writes it into `params`
  with a reason. Files: `gui/pipeline_view.py`,
  `engine/effective_config.py`. Tests:
  `tests/gui/test_pipeline_view.py`. Done when: the tests above pass;
  the checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R6-16: Override from the Trace panel.** About 8 hours. After:
  TR-R6-15, TR-R1a-12. Goal: **Override...** on an input of a trace.
  Files: `gui/calculation_panel.py`. Tests:
  `tests/gui/test_calculation_panel.py`. Done when: the tests above
  pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated.

- **TR-R6-17: Message and module overrides in the app.** About 8 hours.
  After: TR-R6-07, TR-R6-13, TR-R6-15. Goal: Choose a file or a plugin
  function for a message or a module in the Pipeline view. Files:
  `gui/pipeline_view.py`. Tests: `tests/gui/test_pipeline_view.py`. Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated.

- **TR-R6-18: Marks in views and traces.** About 8 hours. After:
  TR-R6-17. Goal: Each override is marked in the views, the provenance,
  the traces ("overridden by") and Explain. Files: `gui/*`,
  `engine/results.py`. Tests: `tests/`. Done when: the tests above pass;
  the checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R6-19: Monte Carlo: disperse any attribute.** About 8 hours.
  After: TR-R6-15. Goal: A dispersion of any module attribute shown in
  the pipeline. Files: `engine/monte_carlo.py`. Tests:
  `tests/test_monte_carlo.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R6-20: Monte Carlo: the paths shown.** About 8 hours. After:
  TR-R6-19. Goal: The Monte Carlo page shows the Basilisk path each
  dispersion writes (`_QUANTITY_PATHS`). Files: `gui/monte_carlo_*`.
  Tests: `tests/gui/`. Done when: the tests above pass; the checks of
  `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **TR-R6-21: Documents of R6.** About 8 hours. After: TR-R6-18,
  TR-R6-20. Goal: `docs/user-manual/overrides.md`, the User Manual,
  feature access, decisions. Files: those documents. Tests:
  `tests/test_writing_style.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated; R6 done.

### Firmware in the loop, phase 1 (about 184 h)

Design `docs/developer/firmware-in-the-loop-design.md` (decisions FIL-1 to
FIL-12). The owner started this work on 2026-12-11, while TR-R2-22 was
in review.

- **FIL-03: Spike: the bundled compiler.** About 8 hours. After:
  FIL-01. Goal: Measure zig (pinned) on Linux and Windows CI: the first
  and the later compile times of the probe and of a 2000-line C file,
  with the full and the cut tree; the licence-clean musl tree; the
  licence list of each file kept. Files: `scripts/fil_compiler_spike.py`,
  `docs/developer/firmware-in-the-loop-design.md` (section 10, the
  numbers). Tests: none (a spike). Done when: the numbers are in the
  design and in a decisions entry, with the owner's answer to Q2 and
  Q3.

- **FIL-06: The pipe transport.** About 8 hours. After: FIL-01. Goal:
  The address `pipe:` on both sides; the harness moves the frame
  handles away from standard input and output before user code;
  `SIL_CONTRACT.md` section 2 gets the row. Files:
  `fsw_export/templates/fsw_transport_pipe.c`,
  `fsw_export/templates/SIL_CONTRACT.md`, `sil/transport.py`. Tests:
  `tests/test_sil_transport.py`: a session over a pipe with a program
  that prints to its standard output; the existing contract tests pass
  unchanged. Done when: the tests above pass; old exports still run
  over sockets.

- **FIL-07: The process guard.** About 8 hours. After: FIL-06. Goal:
  The harness's resource limits (Linux), the Job Object (Windows), the
  clean environment, the network namespace probe, and the result in
  the run record. Files: `fil/guard.py`,
  `fsw_export/templates/fsw_host.c`. Tests: `tests/test_fil_guard.py`
  with small C programs built in the test: one that crashes, one that
  hangs, one that allocates without end, one that writes 100 MB of
  output. Each gives an Error with the right reason, and the test
  process lives on. Done when: the tests above pass on Linux and
  Windows CI.

- **FIL-08: Your own attitude flight software, built in the app.**
  About 8 hours. After: FIL-04, FIL-06. Goal: Generate the adapter part
  of the export into the sandbox, add the user's sources, build
  `fsw_adapter_host`, and run it with the existing SIL runner; an
  app-built program needs no trust tick, a picked one still does. Files:
  `fil/attitude.py`, `fsw_export/generate.py` (the adapter part as a
  function), `sil/runner.py`, `cli.py` (`fil build`). Tests:
  `tests/test_fil_attitude.py`: template 06 with a user folder that
  wraps the exported modules gives zero residuals. Done when: the tests
  above pass; golden files unchanged.

- **FIL-09: The Firmware tab.** About 8 hours. After: FIL-05. Goal:
  **Reports › Firmware** with the project list, the badges, the empty
  state, the tabs **Source**, **Build**, **Tests**, **Report**, and the
  build job in the status bar. Files: `gui/firmware_page.py`,
  `gui/reports_area.py`, `gui/actions.py`. Tests:
  `tests/gui/test_firmware_page.py`, `tests/gui/test_design_rules.py`,
  `tests/gui/test_shell_reachability.py`. Done when: the tests above
  pass; the new contrast pairs are in `tokens.CONTRAST_PAIRS`; no
  action of the GUI waits over 50 ms.

- **FIL-10: The New Firmware Test wizard.** About 8 hours. After:
  FIL-09, FIL-11. Goal: The four steps of section 5.2 and **Create
  Starter Files** (never overwrites). Files: `gui/firmware_wizard.py`.
  Tests: `tests/gui/test_firmware_wizard.py`. Done when: the tests
  above pass; the starter files build with the system compiler.

- **FIL-11: The scenario section `firmware`.** About 8 hours. After:
  FIL-01. Goal: The dataclasses, the validation, the schema step and
  the migration of section 13. Files: `schema/scenario.py`,
  `schema/field_help.json`, `compliance/docs/ICD.md`. Tests:
  `tests/test_schema_migration.py` (each older version opens),
  `tests/test_fil_schema.py`. Done when: the tests above pass; golden
  files unchanged; the compliance generators leave `compliance/docs`
  unchanged after their run.

- **FIL-12: The interface framework.** About 8 hours. After: FIL-01.
  Goal: The data model of section 7.1 and the generators of the
  header, the stub, the glue and the interface ICD. Files:
  `fil/interfaces/__init__.py`, `fil/codegen.py`,
  `fil/templates/`. Tests: `tests/test_fil_interfaces.py`: a test
  interface; the header compiles with `-Werror -pedantic`; the layout
  hashes agree with `fsw_export.model.layout_hash`. Done when: the
  tests above pass.

- **FIL-13: The reaction-wheel interface, version 1.** About 6 hours.
  After: FIL-12. Goal: The signals of section 8.2 as data; the generated
  files kept as golden text. Files:
  `fil/interfaces/reaction_wheel.py`. Tests:
  `tests/test_fil_interfaces.py`: no padding on `-m32` and `-m64`; the
  ICD lists each signal with its unit. Done when: the tests above pass.

- **FIL-14: The wheel's motor drive.** About 8 hours. After: FIL-13.
  Goal: The `SysModel` of section 8.4 (off, voltage, current modes; the
  exact RL step; the bus headroom; the current sensor; the encoder
  count). Files: `fil/plants/wheel_drive.py`. Tests:
  `tests/test_fil_wheel_drive.py`: the step response against the
  analytic solution within 1e-12 relative; with `L = 0`, `k_e = 0` and
  no limits, the torque equals `motorVoltageInterface`'s with the gain
  `k_t / R`. Done when: the tests above pass.

- **FIL-15: The wheel bench.** About 8 hours. After: FIL-07, FIL-14.
  Goal: The bench simulation of section 8.5 with the device task, one
  session per wheel through `sil.session.SimulationSide` and the
  interface's ports; the test worker process. Files: `fil/bench.py`,
  `fil/device_bridge.py`. Tests: `tests/test_fil_bench.py` with a C
  firmware built in the test. Done when: the tests above pass; a crash
  of the firmware is an Error and the worker lives on.

- **FIL-16: Cases, profiles and metrics.** About 8 hours. After:
  FIL-15. Goal: The case model of section 9.1, the profiles, the metric
  library of section 9.2 with a trace per metric and the equations in
  the catalogue. Files: `fil/cases.py`, `fil/metrics.py`,
  `engine/equations.py`. Tests: `tests/test_fil_metrics.py` on series
  with known answers. Done when: the tests above pass; each metric has
  its catalogue entry and its anchor in `docs/models/`.

- **FIL-17: The standard wheel cases and two reference firmwares.**
  About 8 hours. After: FIL-16. Goal: RW-01 to RW-11 with their default
  limits; a reference firmware in C that passes each; a broken one (a
  sign error, no current limit, no timeout) that fails RW-03, RW-08 and
  RW-10. Files: `fil/library/reaction_wheel.py`,
  `tests/data/fil/rw_reference/`, `tests/data/fil/rw_broken/`. Tests:
  `tests/test_fil_rw_cases.py`. Done when: the tests above pass on
  Linux and Windows CI.

- **FIL-18: The report and the evidence.** About 8 hours. After:
  FIL-17. Goal: `fil_report.json`, the offline HTML, the CSV files, the
  **Report** tab, **Export Evidence...**. Files: `fil/report.py`,
  `gui/firmware_report.py`, `compliance/docs/ICD.md`. Tests:
  `tests/test_fil_report.py`, `tests/gui/test_firmware_page.py`. Done
  when: the tests above pass; the HTML has no network reference.

- **FIL-19: The closed loop.** About 8 hours. After: FIL-18, FIL-08.
  Goal: The firmware on the scenario's wheels in a SIL run: the plant
  between `rwMotorTorque` and the wheels, the run copy's step, the
  run-time estimate, case RW-12; then the wheel firmware together with
  the user's attitude flight software (Q4). Files: `sil/runner.py`,
  `fil/device_bridge.py`. Tests: `tests/test_fil_closed_loop.py` on
  template 06 with the reference firmware. Done when: the tests above
  pass; a normal run and a normal SIL run are unchanged (golden files).

- **FIL-20: Monte Carlo of bench cases.** About 8 hours. After: FIL-17.
  Goal: Dispersions of the plant, a process per run or a reset per
  run, the state-across-reset check, the determinism check, the
  statistics per criterion. Files: `fil/monte_carlo.py`. Tests:
  `tests/test_fil_monte_carlo.py`: a firmware with a static counter
  that is not reset gives the finding. Done when: the tests above pass.

- **FIL-21: The command line.** About 6 hours. After: FIL-18. Goal:
  `spacemissionstudio fil build`, `fil test` (`--out`, `--case`,
  `--expect-sources`) and `fil report`; exit status 5 when a case
  fails, as `sil --max-error`. Files: `cli.py`. Tests:
  `tests/test_cli_fil.py`. Done when: the tests above pass; the User
  Manual's command list has them.

- **FIL-22: The compiler in the installers.** About 8 hours. After:
  FIL-03. Goal: The pinned, hashed, cut zig tree in the `.deb` and in
  `setup.exe`; its licence texts; the installer sizes measured. Files:
  `packaging/build_deb.sh`, `packaging/windows/spacemissionstudio.iss`,
  `packaging/constraints-hashes.txt`, `docs/THIRD_PARTY_ASSETS.md`,
  `THIRD_PARTY_NOTICES`. Tests: `packaging/release_check.py`; the
  install test of the release workflow builds the reference firmware
  with the bundled compiler. Done when: the measured sizes are in the
  decisions; the licence workflow passes.

- **FIL-23: The transparency hooks.** About 8 hours. After: FIL-19.
  Goal: Section 14: the build journal of the plant, the lineage kind
  `external_program`, the pipeline node, the `firmware` provenance
  block. Files: `engine/lineage.py`, `engine/pipeline.py`,
  `engine/results.py`, `fil/bench.py`. Tests:
  `tests/test_lineage.py`, `tests/test_build_journal.py`. Done when: the
  tests above pass; golden files unchanged.

- **FIL-24: The User Manual.** About 6 hours. After: FIL-21. Goal: The
  section "Testing your own firmware" with the workflow, the wheel
  interface, the cases, the security text; a tutorial with the
  reference firmware. Files: `USER_MANUAL.md`,
  `docs/user-manual/firmware-in-the-loop.md`, `help/`. Tests:
  `tests/test_writing_style.py`, `python scripts/sync_help.py`. Done
  when: the tests above pass.

- **FIL-25: Phase 1 acceptance.** About 6 hours. After: FIL-24, FIL-22,
  FIL-23. Goal: An end-to-end GUI test from **New Firmware Test...** to
  **Export Evidence...**; the screenshots; the measured build and step
  times in the User Manual. Files: `tests/gui/test_firmware_end_to_end.py`,
  `scripts/capture_ui_screens.py`. Tests: the test above. Done when: the
  checks of `CLAUDE.md` pass; the screenshot differences are noted.

### Firmware in the loop, later phases (coarse; each splits into slices of about 8 h when it starts)

- **FIL-30: Magnetorquer PWM.** About 40 hours. After: FIL-25. Goal:
  Section 15.1, P2a. Files: `fil/interfaces/magnetorquer.py`,
  `fil/plants/mtb_drive.py`. Tests: interface, plant and cases. Done
  when: the cases run with a reference firmware.
- **FIL-31: Thruster valve timing.** About 40 hours. After: FIL-25.
  Goal: P2b. Files: `fil/interfaces/thruster_valve.py`. Tests: as
  FIL-30. Done when: as FIL-30.
- **FIL-32: Sensor processing.** About 72 hours. After: FIL-25. Goal:
  P2c to P2f, one interface each, in that order. Files:
  `fil/interfaces/`. Tests: each against its Basilisk reference module.
  Done when: each interface has its cases.
- **FIL-33: Battery and solar charge control.** About 60 hours. After:
  FIL-25. Goal: P2g, with a bus voltage model. Files:
  `fil/plants/power_bus.py`. Tests: as FIL-30. Done when: as FIL-30.
- **FIL-34: Heater control.** About 40 hours. After: FIL-25. Goal: P2h.
  Files: `fil/interfaces/heater.py`, `thermal/`. Tests: as FIL-30. Done
  when: as FIL-30.
- **FIL-35: Data handling.** About 48 hours. After: FIL-25. Goal: P2i.
  Files: `fil/interfaces/data_handling.py`. Tests: as FIL-30. Done
  when: as FIL-30.
- **FIL-40: 32-bit and fixed-point checks.** About 48 hours. After:
  FIL-25. Goal: Section 15.3, the first two rows. Files: `fil/build.py`,
  `fil/report.py`. Tests: a firmware with an `int` overflow on 32 bits.
  Done when: the report shows the 32-bit results next to the 64-bit
  ones.
- **FIL-41: Step-time budget.** About 24 hours. After: FIL-25. Goal:
  The scale factor, the deadline, the target code size. Files:
  `fil/report.py`. Tests: `tests/test_fil_budget.py`. Done when: the
  budget criterion is in the library.
- **FIL-42: Fault injection.** About 40 hours. After: FIL-25. Goal:
  Plant and input faults on a schedule. Files: `fil/faults.py`. Tests:
  each fault kind. Done when: the wheel library has fault cases.
- **FIL-43: Bus frame encoding.** About 56 hours. After: FIL-42. Goal:
  CAN, UART and space-packet frames as ports; SIL contract version 2
  where needed. Files: `fil/frames.py`, `SIL_CONTRACT.md`. Tests: the
  contract tests of both versions. Done when: version 1 programs still
  run.

## Later

### Pipeline view: outputs that Basilisk's graph misses

`engine.pipeline.snapshot` takes Basilisk's `GetMessageConnectionGraph`,
which walks the modules with a set of `id()` values of short-lived
objects and can skip a module's outputs when an id is used again
(decision TR-131). The script check no longer uses it. The Pipeline
view should find the outputs itself in the same way, and the flaw
should be reported to Basilisk (an outside post needs the owner).

### From the December 2026 reviews: not built yet

The reviews of December 2026 proposed these slices. The owner approved
the workspace slices (2026-12-19). The others need a pull request each,
and a decision where they change a file format or results. The
project's backlog inventory of 2026-12-20 lists every item with its
size and source.

- **Workspaces, wave 3.** Lifetime and delta-V pages move into Orbit
  (O-2). Each workspace borrows its design sections (A-2, P-2, C-2, O-3,
  M-3). An actuator sizing page (A-3) and an energy balance page (P-3).
  Results pages per workspace (A-4, P-4, C-3, O-4, M-4). Then the
  Budgets area and Results › Model Analyses go (X-1).
- **Thermal.** Interactive plots (TH-10). Time-varying loads and heater
  control (R7). A project material library (R10). Network exchange with
  other thermal tools (R11). Named parameters and goal seek (R12).
  Correlation with measured temperatures (R13). Sensors and wheel
  motors tied to nodes (R14). Element editing and FE mesh import (S5).
  The solve kept with the run (S6). Ray tracing for arrays, albedo and
  inner faces.
- **3D model editor.** Joints and deployment (S13). Optical properties
  per face, shared with thermal (S14). glTF export with STK metadata
  (S15). Part labels, section planes, a grid and move handles in the
  view. Default masses of new parts.
- **Flight software and SIL.** Requirement criteria for SIL runs
  (SW-11), debug telemetry (SW-12), a Python test API (SW-13) and faults
  at the SIL boundary (SW-14). Later ideas: SW-16 to SW-25.
- **Ideas from 42.** More sensor types (I42-07). Star tracker blinding
  in the loop (I42-08). Spin and momentum-bias attitude (I42-09).
  Propellant slosh (I42-10). Control moment gyros (I42-11). The
  Jacchia-Roberts atmosphere from GMAT (I42-14). Trapped radiation
  (I42-15). Drag and SRP with self-shadowing (I42-16). True and on-board
  vectors in the 3D view (I42-19). Frames from the 3D view (I42-20). A
  heliocentric view (I42-21). An external trajectory shown as a run
  (I42-22). Real-time pacing for SIL (I42-23).
- **Follow-ups of finished features.** Station keeping, Lissajous orbits
  and L3 to L5 for libration orbits. Keep-out corridors and a rendezvous
  planner for proximity operations. Antenna patterns and
  store-and-forward for links. End stops, two axes and drive power for
  array drives. Flexible modes for wheel jitter.
- **Audit remnants.** The last import cycles (CQ-04) and private-slot
  test calls (CQ-10), both held by ratchet tests. An element frame on
  the central body's equator (SIM-07). A signature for Monte Carlo
  batches (BLD-01; see "Known limits" in
  `docs/reference/limitations.md`).

### Earlier items

- **Monte Carlo: an envelope for an orbit batch.** MC-C4 (decision
  MC-50) gives the thermal and operations batches an envelope. The same
  for an orbit batch's altitude and offsets.
- **Monte Carlo: add cases and see the convergence in the window.**
  MC-C3 (decision MC-49) adds `monte-carlo --add-cases` and the
  convergence on the command line. An "Add cases..." command on Results ›
  Monte Carlo and a plot of each requirement's estimate and bound
  against the number of cases.
- **Monte Carlo custom outcomes: the series from a list.** The Monte
  Carlo page's Custom outcomes form takes a typed series name (decision
  MC-48). A list of the series that the spacecraft records, to pick
  from.

Not for an unattended run: these wait until phase A is done and the
owner has answered the plan's open questions.

- A pointing error budget, scope D: scope C's indices over a Monte Carlo
  batch, the index at the requirement's probability over the runs
  (`docs/developer/pointing-error-budget-design.md` section 4). After
  scope C (done: PEB-C1 to PEB-C3, decisions PE-27 to PE-37).

- PDF editions: the owner's questions (decision PDF-14). Does the
  release attach the PDFs (today they are built on request into
  `build/pdf/`)? Does a restructured document get a new issue number
  (H01; each keeps its issue today)? Do the three analyses without a
  DRD (the coding standard, the dependability and safety analysis, the
  security analysis) get PDFs too (in `LEFT_OUT` today)? About 2 hours
  for each yes. The owner answered the first question on 2026-12-01:
  the release attaches the PDFs (REL-PDF-01 and REL-PDF-02 in "Next
  release"), and the PDFs are in the repository, in `docs/pdf/`
  (decisions PDF-20 to PDF-23).

- **NEPTUNE as a second orbit propagator: parked by the owner on
  2026-12-09.** Phase 1 is finished; Phase 2 is not approved and not
  started. The design is in `docs/neptune/NEPTUNE_PLAN.md`: the
  recommendation, the measurements, the milestones M0 to M6 and the
  open questions Q1 to Q17. The prototype code is on the branch
  `scratch/neptune-prototype` (never merged).

  The owner decisions OD-1 to OD-3 are taken. NEPTUNE ships precompiled
  in every distribution. SMS moves to platform wheels with NEPTUNE
  inside. The source is the owner's fork at `9c4b4ca`. Two blockers come
  before any code:
  - the worker process (Q1): a Fortran `stop` ends the whole process, so
    NEPTUNE cannot run in the GUI process;
  - the licences that could not be determined (Q2 to Q4, plan section
    10.4), above all the NRLMSISE-00, JB2008 and HWM07 code.

## Done

- **TR-R3-14: Recording and results.** Done on
  `claude/project-thread-fo118a` (2026-12-25, decisions TR-129 to
  TR-131). The recorders of the app's build at the recording interval,
  named by the message they record; the data handling and optical and
  landmark navigation through the app's builders, which make their own
  tasks and recorders. The series, the post-processing and the output
  folder are the app's runner's (`api.run`, decision TR-115). The check
  finds the message connections by asking each input. Tests:
  `tests/test_script_export.py`.

- **TR-R3-13: SpaceMissionStudio's own modules.** Done on
  `claude/project-thread-fo118a` (2026-12-20, decision TR-128). Orbit,
  GEO and phasing keeping, the formation laws and ROE formations,
  constant thrust, geodetic access, the comms pointing arbiter, the
  downlink gate and the disturbance recorder through the app's builders.
  Data handling and optical and landmark navigation make recorders and
  come with TR-R3-14. Tests: `tests/test_script_export.py`.

- **TR-R3-10: Basilisk calls: sensors and actuators.** Done on
  `claude/project-thread-fo118a` (2026-12-20, decisions TR-125 and
  TR-127). The wheels and thrusters from Basilisk's factories with the
  app's keyword arguments, the fuel tank, the torque rods, the sensors
  (with the flight software's copies of the sun sensors in their
  constellation, albedo, and the sensors' faults) and the flexible solar
  arrays. Tests: `tests/test_script_export.py`.

- **TR-R3-11: Basilisk calls: flight software, part 1.** Done on
  `claude/project-thread-fo118a` (2026-12-20, decision TR-126).
  Navigation, guidance and attitude control through the compiled-module
  writer (TR-124), with the configuration messages they read (vehicle
  inertia, wheel and thruster configurations, sun sensors); the check
  compares each payload at the reader's input. Tests:
  `tests/test_script_export.py`.

- **TR-R3-12: Basilisk calls: flight software, part 2.** Done on
  `claude/project-thread-fo118a` (2026-12-20). Momentum management with
  wheels, thrusters or torque rods and its configuration messages. Mode
  switching and the comms pointing arbiter are SpaceMissionStudio's
  Python modules and come with TR-R3-13. Tests:
  `tests/test_script_export.py`.

- **TR-R3-09: Basilisk calls: power, data, comms.** Done on
  `claude/project-thread-fo118a` (2026-12-20, decision TR-124). One
  writer for every compiled Basilisk module without a factory: solar
  panels, power sinks, batteries, the storage unit with its partitions,
  the transmitter, and their add methods. The link gate and the data
  ledger are SpaceMissionStudio's Python modules and come with
  TR-R3-13. Tests: `tests/test_script_export.py`.

- **TR-R3-08: Basilisk calls: environment and forces.** Done on
  `claude/project-thread-fo118a` (2026-12-20, decisions TR-122 and
  TR-123). Drag (with facets), SRP (with facets), gravity gradient,
  eclipse, MSIS, exponential and tabular atmospheres, wind, space
  weather, the Earth orientation files and the mid-step modules; the
  check compares the message connections too. Tests:
  `tests/test_script_export.py`.

- **TR-R3-07: Basilisk calls: spacecraft and gravity.** Done on
  `claude/project-thread-fo118a` (2026-12-20, decisions TR-120 and
  TR-121). The hub's mass properties and initial state (through the
  app's own conversion), the gravity bodies of `gravBodyFactory` with a
  spherical-harmonics field or a small body's polyhedron, the SPICE
  interface and a small body's SPK. Tests: `tests/test_script_export.py`.

- **TR-R3-06: Basilisk calls: process, task, integrator.** Done on
  `claude/project-thread-fo118a` (2026-12-20, decisions TR-115 to
  TR-119). `engine/script_calls.py` writes the script's
  `build_basilisk()` from the build journal and the simulation's
  processes and tasks; the script checks the calls against the app's
  build before the app runs it (exit code 4 on a difference). Tests:
  `tests/test_script_export.py` (the calls of every template compile and
  match the app's build).

- **TR-R3-05: In the app.** Done on `claude/project-thread-fo118a`
  (2026-12-20, decisions TR-112 to TR-114). File › Export script... and
  Import script values... in workers; the differences shown before
  Apply; one undoable edit; the next save records "values from the
  script ..." in the change history. Tests:
  `tests/gui/test_script_export_gui.py`; feature access rows; how-to
  `docs/user-manual/scripts.md`.

- **TR-R3-04: Command line.** Done on `claude/project-thread-fo118a`
  (2026-12-20, decision TR-111). `export-script SCENARIO --out FILE`
  and `import-script SCRIPT SCENARIO` (`--out`, `--dry-run`); a changed
  parameter goes into the project configuration file; ICD 5.3.2 and
  5.3.3.13. Tests: `tests/test_cli.py`.
- **TR-R3-03: Script blocks in their own marked blocks.** Done on
  `claude/project-thread-fo118a` (2026-12-20, decision TR-109). Each
  `script_block`, also a disabled one, is in
  `# >>> SCRIPT BLOCK <item path> >>>` as a raw string, and comes back
  exactly. Tests: `tests/test_script_export.py`.
- **TR-R3-02: Import of the script's values.** Done on
  `claude/project-thread-fo118a` (2026-12-20, decision TR-110). Only
  the marked blocks are read, with `ast.literal_eval`; an edit outside
  them is refused by the footer's SHA-256; the values are validated and
  compared with `engine.scenario_diff`. Tests:
  `tests/test_script_export.py`.
- **TR-R3-01: Script export: the marked values.** Done on
  `claude/project-thread-fo118a` (2026-12-20, decision TR-108).
  `engine/script_export.py` writes `SCENARIO` and `PARAMETERS` and the
  footer; each of the 50 templates reads back to the same scenario; the
  script runs (through `api.run` until TR-R3-06) and gives the series
  of `run` within 1e-6. Golden files unchanged.
- **FIL-04: Build pipeline core** and **FIL-05: Findings and the build
  record.** Done in pull request #484, in `develop` at `0a2323e`
  (2026-12-17, decisions FB-1 to FB-11), brought forward for the export's
  **Build** button (SW-06). `fil/build.py`, `fil/flags.py`,
  `fil/diagnostics.py`, `fil/export_build.py`; the build record
  `build.json` is ICD-09. Tests: `tests/test_fil_build.py`,
  `tests/test_fil_diagnostics.py`. The generate step stays with FIL-08.
  Golden files are unchanged.
- **FIL-02: Compiler finder.** Done on `claude/project-thread-qieer6`,
  pull request #424 (2026-12-11, decisions FIL-13 to FIL-18).
  `fil/compilers.py` finds, identifies and probes the compilers in the
  order of decision FIL-1; Settings › Firmware keeps the choice and runs
  Find Compilers in a worker. Tests: `tests/test_fil_compilers.py`
  (fake GCC, Clang, MSVC and zig) and three in
  `tests/gui/test_settings_page.py`. The MSVC detection time on the
  Windows runner, 6.70 s, is in the decisions. Golden files are
  unchanged.
- **TR-R2-22: Documents of R2.** Done on `feat/r2-22-docs`, in
  `develop` at `28f9af4` (2026-12-11, decision TR-107). The model page
  of the run has "The pipeline", the how-to is
  `docs/user-manual/see-the-pipeline.md`, the User Manual has the
  pipeline in chapters 4, 6, 7 and 8, and the feature-access page has
  no Backlog row for the pipeline. Golden files are unchanged. With this
  slice, R2 is done (decision CI-4: one release now).
- **FIL-01: Records of the design.** Done on
  `docs/records-fil-doc50-tr107` (2026-12-11, decisions FIL-1 to
  FIL-12). The decisions are in `docs/DECISIONS.md`, with the owner's
  answers to Q1 to Q7 ("Yes, as proposed", 2026-12-11). The slices
  FIL-02 to FIL-43 are under "Next release". The design document is
  accepted and is in the Developer Guide's PDF from the next rebuild
  (`scripts/build_pdf_docs.py`, after the transparency design).
- **TR-R2-17: Pipeline before the run.** Done on
  `feat/r2-17-pipeline-before-run`, in `develop` at `81c9c18`
  (2026-12-09, decision TR-106). While the page shows, the scenario is
  built without a run (debounced 250 ms, in a child process, with the
  build journal), with a status line and Cancel. No build runs during a
  run, and a run's record replaces the build's. Tests: the page fills
  before a run. Golden files are unchanged.
- **TR-R2-16: Module inspector.** Done on `feat/r2-16-module-inspector`,
  in `develop` at `81c9c18` (2026-12-09, decision TR-105). A module
  chosen in the table or graph shows its facts, its parameters as built
  from the build journal (with the source of each), its messages and
  connections, and its model page in Help. Golden files are unchanged.
- **TR-R2-15: Lane graph: one spacecraft at a time.** Done on
  `feat/r2-15-one-spacecraft`, in `develop` at `81c9c18` (2026-12-09,
  decision TR-104). Lanes are grouped by spacecraft. A Spacecraft
  chooser shows one spacecraft with the shared modules; "All spacecraft"
  is available up to 300 modules. The table rows are lazy. A
  1000-spacecraft record takes less than 50 ms for each GUI step
  (`test_1000_spacecraft_stay_responsive`). Golden files are unchanged.
- **TR-R2-14: Pipeline page: lane graph.** Done on
  `feat/r2-14-lane-graph`, in `develop` at `81c9c18` (2026-12-09,
  decision TR-103). Run › Pipeline › Graph: a `QGraphicsView` lane graph
  of `ResultSet.pipeline`, with one lane per task, the modules in
  execution order and the connections. Colours come from the theme
  tokens and follow `theme.on_change`. The graph is built only when it
  shows. There is a `keep` hook for TR-R2-15. Golden files are
  unchanged, and there is no new dependency.
- **TR-R2-20: Inspector: Used by.** Done on `feat/r2-20-used-by`, in
  `develop` at `88b4c0a` (2026-12-09, decision TR-102). A "Used by"
  table in the Inspector from `schema.fields.used_by`: module,
  attribute, unit, set from, templates.
- **TR-R2-18: Explain: Simulation section.** Done on
  `feat/r2-18-explain-simulation`, in `develop` at `88b4c0a`
  (2026-12-09, decision TR-101). `scenario_explainer.simulation_summary`
  (a `ValueSheet` of integrator, step, tolerances, recording and seed;
  `ValueTable`s of tasks and modules per spacecraft from the last run's
  pipeline record; a "Not modelled" `NoteList`); golden files unchanged.
- **TR-R2-13: Pipeline page: module table.** Done on
  `feat/r2-13-pipeline-table`, in `develop` at `88b4c0a` (2026-12-09,
  decision TR-100). Run › Pipeline: a sortable, filterable `DataTable`
  of the modules from `ResultSet.pipeline`, with an empty state;
  reachable as `Go to > Run > Pipeline`; golden files unchanged.
- **TR-R2-12: `spacemissionstudio pipeline`.** Done on
  `feat/r2-batch-4` (2026-12-09, decision TR-97). The command
  (`--format text|json|dot`), `pipeline.json` in the run folder (format
  1, ICD 5.3.3.12) and the build summary at INFO in the Log; golden
  files unchanged.
- **TR-R2-19: Field-usage map.** Done on `feat/r2-batch-4`
  (2026-12-09, decision TR-98). `scripts/build_field_usage.py` writes
  `schema/field_usage.json` from the journal's field entries of the 46
  templates that build (188 fields, 335 entries; 31 needs the Eros
  files); `schema.fields.used_by` reads it, and
  `tests/test_schema_fields.py` checks that the file is current.
- **TR-R2-21: Lineage from the journal.** Done on `feat/r2-21-lineage`,
  in `develop` at `0a2f7c9` (2026-12-09, decision TR-99).
  `configured_by` comes from the build journal (module, parts, task);
  the R1a table is gone; the app, `run` and `api.run` build with the
  journal; golden files unchanged, also with the journal on for every
  service.
- **TR-R2-09: Journal coverage.** Done on `feat/r2-batch-3`
  (2026-12-09, decision TR-96). A slow test requires a journal entry
  for each attribute that a template's build sets: 3311 of 3311 in the
  46 templates that build (83.4 % before); the gaps are recorded in the
  engine; template 31 is reported, not asserted.
- **TR-R2-08: Journal: sensors, actuators, orbit control.** Done on
  `feat/r2-batch-3` (2026-12-09, decision TR-95). The journal records
  sensors (noise, bias, faults, seeds), wheels, thrusters, torque rods,
  the fuel tank and the Python orbit and formation controllers with
  their sources; tests on templates 03, 05, 07, 11-14, 17, 18, 20, 24,
  29, 40, 41 and 47.
- **TR-R2-07: Journal: flight software, guidance and control.** Done on
  `feat/r2-batch-3` (2026-12-09, decision TR-94). The journal records
  navigation, guidance, mrpFeedback gains as applied, rwMotorTorque,
  thruster mapping and momentum management, each with its source;
  tests on templates 11-14, 19 and 41.
- **TR-R2-06: Journal: power, data and comms.** Done on
  `feat/r2-batch-3` (2026-12-09, decision TR-93). The journal records
  the solar panels, bus load, battery, arrays, degradation, instruments,
  storage, transmitter, data ledger, link gate and ground stations;
  tests on templates 19, 26 and 27.
- **TR-R2-05: Journal: environment and forces.** Done on
  `feat/r2-batch-3` (2026-12-09, decision TR-92). The journal records
  SPICE, the mid-step orientation, eclipse, wind, space weather,
  atmospheres, WMM, drag and SRP; tests on templates 02, 04, 26 and 42.

- **TR-R2-11: Reader with the vendored headers.** Done on
  `feat/r2-batch-2` (2026-12-09, decision TR-91). The reader gives each
  field's C type, unit and description from the vendored headers (25
  payloads, 15 flight software configurations), in header order, with a
  note for a declared field the object lacks.
- **TR-R2-04: Journal: dynamics and gravity.** Done on `feat/r2-batch-2`
  (2026-12-09, decision TR-90). The build records the hub, integrator,
  step, gravity bodies and spherical-harmonics field with their sources;
  template 01's hub mass names `spacecraft[0].dry_mass_kg`.
- **TR-R2-10: Attribute and payload reader.** Done on `feat/r2-batch-1`
  (2026-12-09, decision TR-89). `pipeline.read_attributes` and
  `pipeline.read_payload` give plain entries, with a `repr` and a note
  for an uncommon type; `tests/test_pipeline.py` checks the rules and
  template 01's hub mass and start position.
- **TR-R2-03: Build journal: the recorder.** Done on `feat/r2-batch-1`
  (2026-12-09, decision TR-88). `build_journal.record` with four source
  kinds; `SimulationService(journal=True)` holds it, off by default at
  about 70 ns a call; `tests/test_build_journal.py`.
- **TR-R2-02: Modules by spacecraft and device.** Done on `feat/r2-batch-1`
  (2026-12-09, decision TR-87). `pipeline.with_owners` gives each module
  its spacecraft and device and marks flight software; every module of
  templates 01, 04, 05, 14 and 22 has an owner or is shared.
- **TR-R2-01: Pipeline model.** Done on `feat/pipeline-model`
  (2026-12-09, decision TR-86). Each module of the snapshot has its
  class, rate, priorities, input and output messages with payload types;
  each connection has its payload; `pipeline.in_order` gives the
  execution order. `tests/test_pipeline.py` checks template 01's three
  modules in execution order.
- **TR-R1b-17: Deep trace on three templates, and documents.** Done on
  `tr-r1b/mc-traces-and-tiles` at `551776c` (2026-12-08, decision
  TR-73). Template 07's control torque runs again to t = 300 s and
  agrees to 0.0; its inputs are the guidance error and the wheel
  speeds. The how-to page "Trace a number" and the User Manual explain
  the deep trace, Monte Carlo statistics and the overview's tiles. This
  branch's R1b slices are done; TR-R1b-04 to -10 are on other branches.
- **TR-R1b-13: Explain tiles.** Done on `tr-r1b/mc-traces-and-tiles`
  at `66b001a` (2026-12-08, decision TR-72). `tile_traces` gives each
  tile of Scenario › Overview its trace, made in the explanation's
  worker; each tile has the action; the test computes each tile again
  for every template.

- **TR-R1b-12: Monte Carlo page: from a statistic to a run.** Done on
  `tr-r1b/mc-traces-and-tiles` at `e57ad6f` (2026-12-08, decision
  TR-71). Each cell of the Statistics tab and the 1-sigma and extreme
  tiles have the action. **Go to** on a run of the trace picks its row
  of the Runs tab, with Run This Case ready. The Trace panel lists 100
  inputs and says how many more.
- **TR-R1b-11: Monte Carlo statistic trace.** Done on
  `tr-r1b/mc-traces-and-tiles` at `dec6961` (2026-12-08, decision
  TR-70). `statistic_trace` and `spread_trace`: one input per run with
  a `run_input` ref to `run<N>.json`, the runs left out by number; the
  test computes each statistic again from its trace.

- **TR-R1b-10: Operations plan resource traces.** Done on
  `tr-r1b/check-and-analysis-traces` at `9259a5c` (2026-12-08, decisions
  TR-84 and TR-85). `operations/traces.py` traces each spacecraft's
  counts, contact time, lowest state of charge and data figures, and the
  status at a time; Run › Plan has "Resources over the horizon" with the
  action.
- **TR-R1b-09: Re-entry traces.** Done on
  `tr-r1b/check-and-analysis-traces` at `9259a5c` (2026-12-08, decision
  TR-83). Each fragment's figures in both bounds, the casualty areas, the
  risk and the verdict have traces in `ReentryEstimate.traces` and the
  action; the test computes each figure again from its trace.
- **TR-R1b-08: Model analysis traces.** Done on
  `tr-r1b/check-and-analysis-traces` at `8813d68` (2026-12-08, decision
  TR-82). Each figure of Results › Model Analyses has a trace in
  `RunReport.traces` that names its series; the test computes each
  figure again from its trace and checks each sample it names.
- **TR-R1b-07: Design check traces.** Done on
  `tr-r1b/check-and-analysis-traces` at `8813d68` (2026-12-08, decisions
  TR-80 and TR-81). Each figure of Run › Design checks has a trace in
  `DesignReport.traces` and the action on its cell or row; the test
  computes each figure again from its trace, for every template too.

- **TR-R1b-06: Thermal page action.** Done on `tr-r1b/budget-pages` at
  `da601f6ed` (2026-12-07, decision TR-55). The Summary, Heat flows, Heaters
  and Radiators tables have the action; the coverage test claims the
  page. The Notes tab's solver checks, the beta angle's range and the
  plots are named in TR-55 with their reason.
- **TR-R1b-05: Thermal summary traces.** Done on `tr-r1b/budget-pages`
  at `75583be6d` (2026-12-07, decision TR-54). Each node's extremes, mean,
  margins and limit status, its orbit-average heat flows, and each
  heater's and radiator's figures have a trace in `CaseResult.traces`;
  the test computes each value again from its trace.
- **TR-R1b-04: Data budget page and the Budgets area.** Done on
  `tr-r1b/budget-pages` at `f399c4c00` (2026-12-07, decision TR-53). Every
  computed number of the Power, Mass and Pointing pages has the action;
  the coverage test claims them. The app has no data budget page: the
  data totals' traces got ids.
- **REL-PDF-02: PDF editions in the release records and check.** Done on
  `develop` at `eb3e70e` (2026-12-07, decisions PDF-26 to PDF-28). The
  release check refuses a commit whose `docs/pdf/` lacks a PDF; the
  notes list the PDFs in one download row; a release has 33 files.
  Checked on release 2.21.0 (2026-12-08, SRelD issue 68): 33 files, the
  22 PDFs in `SHA256SUMS-linux`, each the file of `docs/pdf/` at the
  tag, with its build provenance.
- **REL-PDF-01: PDF editions in the release workflow.** Done on
  `develop` at `87e844a` (2026-12-07, decisions PDF-24 and PDF-25). The
  Linux job copies the PDFs that `build_pdf_docs.py --list` names and
  adds them to `SHA256SUMS-linux`; a missing one stops the release. The
  release made by the tag workflow is the test release: 2.21.0 has the
  22 PDFs with their checksums (see REL-PDF-02).
- **TR-R1b-16: Deep trace in the app.** Done on
  `tr-r1b/deep-trace-app` (2026-12-07, decision TR-62). **Trace inputs
  at this time** is under the lineage of a recorded sample of the run
  last made. `run_worker.DeepTraceWorker` runs it with progress and
  **Cancel**. The sample and each upstream payload are value sheets.
- **TR-R1b-15: Deep trace: payloads.** Done on `tr-r1b/deep-trace`
  at `6045761` (2026-12-07, decision TR-61). Each upstream payload is read field by
  field from its recorder (from the message at the stop time where the
  recorder has no such field; `repr` with a note for an uncommon type).
  A sample past the first segment of a long run is refused with the
  reason. The drag template (22) returns the atmosphere's payload.
- **TR-R1b-14: Deep trace: the run again to a time.** Done on
  `tr-r1b/deep-trace` at `6045761` (2026-12-07, decision TR-60).
  `engine/deep_trace.py: inputs_at` runs the scenario as run again with
  the recorded seeds. It records the inputs of the series' module and
  of a hub's drag and SRP effectors. It stops at the sample and checks
  it within 1e-6 of the series' scale. Templates 01, 07 and 22
  agree to 0.0.
- **TR-R1a-19b: Field paths: the model editor, Budgets, sequence.** Done
  on `tr-r1a/field-paths-rest` at `c205a62` (2026-12-07, decision
  TR-43). The 3D model editor, the Budgets area and the mission sequence
  carry their paths; LATER is empty. R1a is done.
- **TR-R1a-28: Documents of R1a.** Done on `tr-r1a/report-and-docs`
  at `4054ac5` (2026-12-07, decision TR-42). The how-to, the manual
  section, feature access, the walkthrough; the timing is human action
  H14. R1a is done except TR-R1a-19b.
- **TR-R1a-27: Discoverability: first use.** Done on
  `tr-r1a/report-and-docs` at `e3c2707` (2026-12-07, decision
  TR-41). The guide's Trace step names the run length; one toast after
  the first run, once per user.
- **TR-R1a-26: Discoverability: names, keys, help page.** Done on
  `tr-r1a/report-and-docs` at `f216935` (2026-12-07, decision
  TR-40). View > Trace, the palette words, Help > How SpaceMissionStudio
  Computes.
- **TR-R1a-25: Calculation report.** Done on
  `tr-r1a/report-and-docs` at `4bd9599` (2026-12-07, decision
  TR-39). Markdown and offline HTML; run --explain and Reports > Exports
  write it.
- **TR-R1a-24: trace.json from the app.** Done on
  `tr-r1a/report-and-docs` at `f732fe8` (2026-12-07, decision
  TR-38). Export all writes it; the Exports page names it; a saved run
  keeps its lineage.
- **TR-R1a-23: trace.json in the run folder.** Done on
  `tr-r1a/inspector-and-report` at `e1e8f82` (2026-12-07, decision
  TR-37). run --out-dir, the bundle and the run store write it; ICD
  5.3.3.11 describes it.
- **TR-R1a-22: Inspector follows the selection.** Done on
  `tr-r1a/inspector-and-report` at `751c5fc` (2026-12-07, decision
  TR-36). A selected number shows its value, equation and inputs;
  Ctrl+Shift+I opens the full trace.
- **TR-R1a-21: Inspector: source chain.** Done on
  `tr-r1a/inspector-and-report` at `45b5109` (2026-12-07, decision
  TR-35). Origin (preset, import or file), the newest history entry, the
  value mark and the owner; no project-parameter step.
- **TR-R1a-20: Inspector: unit, default, allowed values, help.** Done on
  `tr-r1a/inspector-and-report` at `e32baba` (2026-12-07, decision
  TR-34). A tagged field's sheet: value, unit, default, allowed values,
  help and the field reference's section.
- **TR-R1a-19: Field paths: the other forms.** Done on
  `tr-r1a/inspector-and-report` at `18435f3` (2026-12-07, decision
  TR-33). The Scenario editor's forms carry full paths; the 3D model
  editor, the Budgets area and the mission sequence editor moved to
  TR-R1a-19b.
- **TR-R1a-18: Field paths: the generic forms.** Done on
  `tr-r1a/inspector-and-report` at `20da07f` (2026-12-07, decision
  TR-32). `ParamForm` and `InlineForm` tag each widget with its path;
  the spacecraft's scope and the hand-made forms come with TR-R1a-19.
- **TR-R1b-03: Pointing budget traces.** Done on `tr-r1b/budget-traces`
  at `48b332172` (2026-12-07, decision TR-52). Each contributor's share, each
  term, each axis's sums and each requirement's total have a trace in
  `PointingBudget.traces`, in arcsec; the test computes each figure
  again from its trace.
- **TR-R1b-02: Power budget traces.** Done on `tr-r1b/budget-traces` at
  `ebc7e523e` (2026-12-07, decision TR-51). Each known figure of each system
  mode (items, subsystems, buses, totals, the duty-cycle average) has a
  trace in `PowerBudget.traces`; the test computes each figure again
  from its trace.
- **TR-R1b-01: Mass budget traces.** Done on `tr-r1b/budget-traces` at
  `e4eb8bb` (2026-12-07, decision TR-50). Each line's growth allowance
  (percent and kilograms) and each total have a trace in
  `MassBudget.traces`; the test computes each figure again from its
  trace.
- **PROJ-04: Project file: in the app.** Done on
  `feat/proj-04-in-app` at `76cebc5` (2026-12-07, decisions PROJ-14 to
  PROJ-17). File › Export Project... (a check box for the last runs, off
  by default) and File › Import Project..., in a worker with the
  progress strip, also in the command palette; the import's report is a
  `NoteList` in the window **Project imported**. The how-to page
  `docs/user-manual/project-file.md`; the feature-access page has no
  Backlog rows now.
- **PEB-C3: Pointing budget scope C: in the app and the records.** Done
  on `feat/peb-scope-c` (2026-12-07, decision PE-37). Budgets ›
  Pointing has **Measured from Run N**; `budgets --pointing --run N`
  (text and CSV); SRS-F-32, the User Manual and the model page. Scope C
  is done; scope D stays in "Later".
- **PEB-C2: Pointing budget scope C: relative and mean errors.** Done on
  `feat/peb-scope-c` (2026-12-07, decisions PE-34 to PE-36). The mean
  and relative errors from consecutive full windows of the run's
  attitude error angle; the relative one is not a bound (PE-36).
- **PEB-C1: Pointing budget scope C: spike and the absolute error from a
  run.** Done on `feat/peb-scope-c` (2026-12-07, decisions PE-27 to
  PE-33). `pointing_budget.measured_indices` gives each performance
  requirement its absolute error from the run's attitude error angle,
  beside the budget's value. Only the Mission Plan and comms pointing
  record that angle (PE-27).
- **TR-R1a-17: Coverage test of the action.** Done on
  `tr-r1a/action-everywhere` at `2589407` (2026-12-07, decision TR-31).
  `CLAIMS` holds the six pages of R1a's scope; the test finds each
  number label itself. Four numbers are in `NOT_TRACED` with a reason.
- **TR-R1a-14: "How was this computed?" action.** Done on
  `tr-r1a/action-everywhere` at `68a4950` (2026-12-07, decision TR-28).
  The 16 px `calculator` icon on hover or focus (a click on it is the
  action), the cards' tooltip "Click: how this was computed", and the
  Inspector shown on the first use. The menu item, the command on
  `Ctrl+Shift+I` and its palette keywords were there (TR-21).
- **TR-R1a-15: The action on the budget, lifetime, dashboard and
  timeline.** Done on `tr-r1a/action-everywhere` at `d3ec937`
  (2026-12-07, decision TR-29). Every number with a trace of the four
  pages has `install`; the Dashboard's samples open their point traces;
  Show calculation stays. The numbers without a trace (the budget's
  total delta-V and specific impulse, the dashboard's sim time and
  tracking word) are for the coverage test (TR-R1a-17).
- **TR-R1a-16: Plots and readout: "Why this value?".** Done on
  `tr-r1a/action-everywhere` at `05e8ec5` (2026-12-07, decision TR-30).
  The plot's context menu traces the selected plot's series at the time
  cursor; the plot's mode-bar calculator opens the series' lineage. The
  readout row had it (TR-23).
- **TR-R1a-11: Trace panel: header, equation, inputs.** Done on
  `tr-r1a/panel-and-action` at `442daf8` (2026-12-07, decisions TR-24
  and TR-25). The header (value, unit, quantity, kind, model and its
  choice, code), the catalogue's title and equation with **Open model
  page** (Help at the anchor; the model pages are package data now), the
  inputs and intermediates as value sheets with the source under each
  row, the data files and the notes. **Copy** keeps the `--explain`
  text. Screenshot: the panel at 320 px in both themes, no sideways
  scroll. The rename to View › Trace stays with TR-R1a-26 (decision
  TR-22).
- **TR-R1a-12: Trace panel: sources that open what they name.** Done on
  `tr-r1a/panel-and-action` at `f5bdb0d` (2026-12-07, decision TR-26).
  A field focuses its widget in the Scenario area (of the spacecraft
  that the trace is about), a parameter opens its Assumptions row, a
  constant the constants page, a series its plot at the sample, a trace
  opens in the panel (Back returns), a data file its Reference data
  row. `run_input` waits for R1b.
- **TR-R1a-13: Trace panel: lineage, Copy JSON, Export.** Done on
  `tr-r1a/panel-and-action` at `a2dc7bf` (2026-12-07, decision TR-27).
  **Export...** writes the Copy JSON record (the trace and the series'
  lineage) to a `.json` file in a worker; Back is at the top of the
  panel.
- **MC-C5b: Monte Carlo phase C: other sampling, schema and app.** Done
  on `feat/mc-phase-c` at `7dae585` (2026-12-07, decision MC-52).
  `monte_carlo.sampling` (schema 9, saved only when set), Sampling on
  the Monte Carlo page. Phase C done. Golden files unchanged.
- **MC-C5a: Monte Carlo phase C: other sampling, spike and engine.**
  Done on `feat/mc-phase-c` at `5f128a4` (2026-12-07, decision MC-51).
  A Latin hypercube gives the one-number uniform and normal dispersions
  their values (`run_monte_carlo(..., sampling="latin_hypercube")`).
  Golden files unchanged.
- **MC-C4: Monte Carlo phase C: envelopes over time.** Done on
  `feat/mc-phase-c` at `6c025ea` (2026-12-07, decision MC-50). A
  thermal node and an operations profile have an `.envelope` series:
  the runs' percentiles at each sample. Golden files unchanged.
- **MC-C3: Monte Carlo phase C: convergence and more cases.** Done on
  `feat/mc-phase-c` at `b404b6d` (2026-12-07, decision MC-49).
  `monte-carlo --add-cases M` adds cases N to N + M - 1, each with its
  own draws; the command line prints each requirement's convergence and
  the runs to show it met. Golden files unchanged.
- **MC-C1d: Monte Carlo phase C: propellant load and centre of mass.**
  Done on `feat/mc-phase-c` at `ec45813` (2026-12-07, decision MC-47).
  `propellant_mass_kg` sets the fuel tank's starting load;
  `center_of_mass_b_m` offsets the hub's centre of mass. Golden files
  unchanged.
- **MC-C2: Monte Carlo phase C: custom outcomes.** Done on
  `feat/mc-phase-c` at `ec45813` (2026-12-07, decision MC-48).
  `monte_carlo.outcomes` reduces a recorded series to a per-run number,
  usable in requirements. Golden files unchanged.
- **MC-C1c: Monte Carlo phase C: reaction-wheel friction and bias.** Done
  on `feat/mc-phase-c` at `c1541ad` (2026-12-07, decision MC-46).
  `wheel_coulomb_friction` sets each wheel's `fCoulomb`;
  `wheel_torque_bias` adds a torque to its command
  (`engine/wheel_torque_bias.py`). Golden files unchanged.
- **MC-C1b: Monte Carlo phase C: thruster force and misalignment.** Done
  on `feat/mc-phase-c` at `118c895` (2026-12-07, decision MC-45).
  `thruster_force_error` scales each thruster's `MaxThrust`;
  `thruster_misalignment` turns its direction. Golden files unchanged.
- **MC-C1a: Monte Carlo phase C: maneuver execution errors.** Done on
  `feat/mc-phase-c` at `712de8b` (2026-12-07, decisions MC-42 to MC-44).
  `burn_magnitude_error` and `burn_direction_error` act on each executed
  maneuver and Lambert transfer; the Mission Sequence draws them from a
  seed per run. Schema 9; golden files unchanged.
- **PROJ-03: Project file: command line and ICD.** Done on `develop` at
  `06c989a` (2026-12-07, decisions PROJ-12 and PROJ-13).
  `spacemissionstudio project export` and `project import`; the ICD's
  section 5.3.1.4 describes the file and its manifest; the
  feature-access page has two Backlog rows until PROJ-04.
- **PROJ-02: Project file: import engine.** Done on `develop` at
  `626dbc5` (2026-12-07, decisions PROJ-7 to PROJ-11).
  `project_file.import_project` checks the whole archive (limits, names,
  every SHA-256) before a file lands; the report names plugins,
  reference data, older scenarios and script blocks.
- **PROJ-01: Project file: export engine.** Done on `develop` at
  `1a87f4e` (2026-12-07, decisions PROJ-1 to PROJ-6).
  `project_file.export_project` writes the scenarios of one folder,
  their files and histories, and `manifest.json`; the last runs on
  request.
- A theme switch adds a JSON error to the Problems panel (decision
  JV-1), on `fix/four-small-items` at `10f3b5a` (2026-12-02). A change
  of the text's format only is no edit of the JSON page.
- More texts of the window that name a place differently (decision
  DOC-49), on `fix/four-small-items` at `10f3b5a` (2026-12-02),
  `TRACEABILITY.md` included (the owner's choice of 2026-12-01).
- The sun-sensor copies of the Sun-heading estimate draw one seed
  (decision SF-5), on `fix/four-small-items` at `10f3b5a`
  (2026-12-02). Each copy has its sensor's seed; no golden file changes
  (`docs/changes.md`).
- Template 43's note on Save As (decision SAF-7), on
  `fix/four-small-items` at `10f3b5a` (2026-12-02). Its two hashes
  change (`docs/changes.md`).
- Thermal tables: a new row that validates (decisions FA-28 and FA-29),
  on `fix/thermal-new-row-validates` at `b12bb25` (2026-12-02). Add on
  each thermal table puts a row that validates: a free name, the first
  nodes, a value for each number; the first face of the 3D model without
  an entry; a case and a dispersion that keep the Monte Carlo valid.
  The buttons name their row. The nine fields leave `NOT_IN_A_FORM`;
  the page `spacecraft_33` claims them.
- Three stale facts in the ECSS documents (decision PDF-16), corrected
  with the merge of `develop` into `docs/pdf-phase2b` (2026-12-01): SUM
  7.4 names the menu bar, CSD section 3 names the AEM's quaternions, and
  the SRelD's record of 2.14.1 holds its contents.
- PDF editions, phase 2b (decisions PDF-14 to PDF-18), on
  `docs/pdf-phase2b` (2026-12-01): the other 15 ECSS documents of
  `compliance/docs` as PDFs, one each, with their generated parts as
  annexes; each restructured where it was dense (change records, rows
  and sub-sections), its facts, identifiers and DRD headings kept; all
  15 in the writing check; each checked page by page and by
  `tests/test_pdf_docs.py`.
- PDF editions, phase 2a (decisions PDF-8 to PDF-13), on
  `docs/pdf-phase2a` (2026-12-01): the build takes images with numbered
  captions, bundles of several Markdown files and documents without
  `Document:` lines; six more PDFs (User Manual, How-to Guide, Models and
  Methods Reference, Reference Guide, Input and Output Formats, Developer
  Guide), each checked page by page and by `tests/test_pdf_docs.py`.
- Transparency slices TR-R1a-01 (the trace record version 2) and
  TR-R1a-02 (the equation catalogue), on `feat/trace-record-v2` at
  `7138574` (2026-12-01). Every trace names its catalogue entry, its
  model and its code; each named source gives a ref. Decisions TR-9 to
  TR-13.
- Transparency slices TR-R1a-03, TR-R1a-04, TR-R1a-05, TR-R1a-06 and
  TR-R1a-07 (the series lineage and the graph snapshot), on `feat/trace-lineage` at `47f1168`
  (2026-12-01). Every series of every template has a lineage from 44
  rules on the series' names; short runs of four templates check the
  modules and messages against Basilisk's connection graph. Decisions
  TR-14 to TR-17.
- Transparency slices TR-R1a-08, TR-R1a-09 and TR-R1a-10 (a trace for
  any plot point), on `feat/trace-points` at `d285cdc` (2026-12-01).
  Osculating and mean elements computed again from the recorded state
  (equal within 1e-12); any other sample with its lineage; the readout's
  interpolation between samples. The altitude is a summary figure and an
  access's elevation a recorded sample, so neither needs a computation
  again. Decisions TR-18 to TR-20.
- Save As keeps a scenario's own files (template 43, decisions TPL-B1
  and TPL-B6; the owner's choice of 2026-11-30), on
  `feat/save-as-copies-files` at `c72b216` (2026-11-30). Save As,
  Customize and the command line's `--out` copy the meshes and the
  project configuration that a scenario names relative to its folder;
  same SHA-256 skipped, a different file asked about (refused on the
  command line), a missing file or a `..` path named in a warning.
  Template 43's mesh goes to `meshes/`. Decisions SAF-1 to SAF-6.
- Sensor faults in the flight software's loop (template 47, TPL-B5; the
  owner's choice of 2026-11-30), on branch `feat/sensor-faults-in-fsw`
  at `fce961b` (2026-11-30). A copy of a faulted sun sensor in the
  Sun-heading estimate, and the momentum management's magnetometer, take
  the sensor's fault (the first faulted magnetometer's) and its seed
  (`seeds.link_seeds`). Not the bias, saturation or (for the
  magnetometer) noise. No golden file changes; template 47's note and
  its two hashes change. Decisions SF-1 to SF-4.
- Pointing budget: a gyroscope's angle error from the time between
  attitude fixes (PE-21), on `develop` at `68c52c9` (2026-11-30).
  `budgets.pointing.attitude_fix_interval_s`, a sourced time ("TBD"
  until set), in Budgets › Pointing; Add Scenario Sensors gives a
  gyroscope `gyro_noise_rad_s` x sqrt(T x 1 s), with the rule in the
  source. Budgets section version 3 with a migration; template 38 saved
  at version 3, its hashes recorded again, its golden file unchanged.
  Hand case 1e-5 rad/s over 100 s: 20.626480624709636 arcsec. Decisions
  PE-22 to PE-26.
- Documentation in Simplified Technical English, group 3: the User
  Manual, on `develop` at `7e311c0` (2026-11-30). Section numbers,
  headings, anchors and the "Which template next?" table kept; stale
  facts fixed; `GROUP_3`; the help synced. Decisions DOC-23 to DOC-29.
- Documentation in Simplified Technical English, group 4, the rest: the
  reference pages and `docs/api.md`, on `develop` at `ef8323b`
  (2026-11-30). Values, units, sources and the blocks tests read kept;
  `GROUP_4B`. Decisions DOC-30 to DOC-34.
- Documentation in Simplified Technical English, group 5: the developer
  documents, on `develop` at `8632200` (2026-11-30). 27 documents in
  `GROUP_5`; stale commands, workflows and file names fixed. Decisions
  DOC-40 to DOC-46.
- Documentation in Simplified Technical English, group 6: the
  compliance documents, stale facts only, on `develop` at `e78df6f`
  (2026-11-30). Nine facts in five files; the generators and
  `check_drds.py` clean. Decisions DOC-35 to DOC-39.
- App texts that name the wrong place (decision DOC-48), on branch
  `docs/ste-user-manual` (2026-11-30): the Exports page's paths of the
  starting orbits (**File › Export Orbits as CCSDS...**), the 3D model
  (**Tools › 3D Model...**) and the re-entry estimate (**Re-entry casualty
  (preliminary)**); "Scenario › 3D Model..." in `gui/reentry_section.py`
  and `gui/design_checks_widget.py`; the support-data message of
  `engine/kernels.py` and the tooltip of **Check Reference Data** (the
  **Reference data** window, **Tools › Reference Data...**, its
  **Download...** button); "spacecraft editor" in `gui/budget_widget.py`,
  `gui/phasing_formation_dialog.py` and the rule `import.power_defaults`
  (the **Scenario** area); "e.g." in the placeholders of the Customize
  dialog and the change history window ("for example"). Text only.

- An operations form (feature access), on branch
  `feature/operations-form` (2026-11-29): Scenario › Operations with a
  page for each part of the section (horizon and geometry, activity
  types, targets, requests, station and spacecraft planning, scheduler,
  what-if events, verification); tables with Add, Duplicate and Remove;
  Targets › Import... for CSV and GeoJSON; Add Operations Section and
  four Add commands in Tools › Scenario and the palette; templates 35
  and 36 saved byte for byte through every page. Decisions FA-17 to
  FA-24.

- Reproduce a bundle in the app (feature access), on branch
  `feature/cli-features-in-gui` (2026-11-29): Reports › Reproduce a
  Bundle... and File › Reproduce a Bundle...; the check and the run in
  workers with progress and Cancel, the consent dialog for script blocks,
  the report and both runs in Results › Compare, the new run in Run ›
  History. Decision FA-14.
- The run comparison as JSON in Results › Compare (feature access), on
  the same branch: Export JSON... and File › Export Run Comparison...,
  the bytes of `compare --out`, and the Exports row "Run comparison"
  (the count 23 to 24, logged in `docs/ui/TEST_CHANGES.md`). Decisions
  FA-9, FA-11. With them `link-budget` (Tools › Link Budget at a
  Geometry..., FA-13) and `spaceweather-resolve` (Scenario › Environment,
  FA-12) got their paths; no command is CLI only now (FA-15).

- Documentation in Simplified Technical English, group 4: the model
  pages (`docs/models/*.md`, 21 pages), on branch `docs/ste-models`
  (2026-11-29). Each page rewritten by the writing standard, its math,
  numbers and citations kept; the stale facts corrected (the ITU data
  file, the lifetime's tabular atmosphere, Budgets › Propellant, the
  places of Show calculation, the window's names). `GROUP_4` in
  `tests/test_writing_style.py`. Decisions DOC-10 to DOC-15. The
  reference pages and `docs/api.md` are a new item above.

- Documentation in Simplified Technical English, group 2: the how-to
  guides (2026-11-29, branch `docs/ste-howtos`). The 28 pages of
  `docs/user-manual/` follow the writing standard, are in `GROUP_2` of
  `tests/test_writing_style.py`, and their menu paths, labels,
  shortcuts and printed outputs were checked against the app; the stale
  ones are fixed (decisions DOC-16 to DOC-22). Three wrong paths of
  `docs/reference/feature-access.md` and the term list are corrected too.
- The pointing page's timing test on a loaded CI runner (2026-11-25,
  branch `fix/pointing-timing-best-of-five`): the best of five under
  50 ms, as the other 50 ms tests of the GUI thread; the limit stays.
- Templates for every feature, batch B: templates 43 to 47, on branch
  `feature/templates-batch-b` (2026-11-24). 43, a 3D model from
  cylinders, spheres and a synthetic `.obj` camera; 44, the attitude,
  inertia, body rate, SRP coefficient and density scale dispersions; 45,
  MSFC's 95th percentile over 110 days, chained past Basilisk's 104
  days; 46, the Mission Sequence's assignment, `if`, `while` and script
  block; 47, sensor faults. Each has a claims test, a golden file, a
  wizard and its rows on the coverage page. No template for an IDM-CIC
  import, plugins or a project configuration: a scenario template
  cannot carry them (the coverage page says where each is shown).
  Decisions TPL-B1 to TPL-B7.

- Feature access: no feature hidden (the owner, 2026-11-24), on branch
  `feature/feature-access`. The page `docs/reference/feature-access.md`
  (198 rows: 173 OK, 18 fixed, 5 backlog, 2 CLI only) and its tests; the
  pointing budget's commands in Tools › Pointing Budget with
  `Ctrl+Shift+E` and `Ctrl+Shift+T`; Tools › Scenario; the run exports in
  File; the exports in the palette; the empty states' actions; the
  palette's rows no longer cut the keys; the manual's lists. Decisions
  FA-1 to FA-10.

- Template 38, "Budgets: equipment list, power, mass and propellant",
  on branch `feature/template-38-budgets` (2026-11-24). The owner asked
  for a template for the budgets feature. A small LEO imager with a
  complete `budgets` section (12 items, four system modes whose duty
  cycles add up to 1, two buses, margins), a 3D model with the S-120
  mass budget, a mass limit and a launcher envelope, a small pointing
  error budget (three requirements, five contributors) and a propellant
  budget with a tank and a specific impulse. Every number of the section
  has the source "Synthetic example value; not from a data sheet or a
  standard.". Claims tests, a golden file, a wizard and the docs.
  Decisions TB-1 to TB-8.

- Templates in categories, on branch `feature/template-categories`
  (2026-11-24). `spacemissionstudio/scenarios/catalog.py` holds nine
  categories and each template's place, from simple to advanced; the
  numbers and file names stay. Home groups the cards under the category
  headings, with a category filter beside the text filter, an empty
  state and a count that reads the folder. The command palette, the
  template README and the User Manual follow the catalog; tests check
  the folder, the README and the manual against it. Decisions TC-1 to
  TC-5; three changes to the owner's list (17, 18, 15).

- A pointing error budget, scope B (the owner's answers of 2026-11-24
  to `docs/developer/pointing-error-budget-design.md` section 7), on
  branch `feature/pointing-budget` (2026-11-24). Budgets › Pointing after
  Mass: requirements and contributors entered by hand, the sum per index
  and axis, the value at the requirement's probability (no default
  probability: "TBD"), the margin with its status, a line-of-sight
  (half-cone) value, the window share for periodic contributors, the
  scenario's star trackers, gyroscopes and sun sensors as knowledge
  contributors with their sources, `budgets --pointing` and
  `api.pointing_budget`. Budgets section version 2 with a migration; no
  template or golden file changed. Decisions PE-10 to PE-20; SRS-F-32.

- A uniform dispersion with equal bounds (dry mass, drag or SRP
  coefficient, body rate) failed every run of the batch, as a new
  dispersion starts at [nominal, nominal]; branch
  `fix/uniform-equal-bounds` (2026-11-24, decision MC-41).
- Monte Carlo phase C, item 1: the atmospheric density dispersion, on
  branch `feature/monte-carlo-density` (2026-11-24). The owner's order
  of the phase C dispersions (Q6) is recorded as MC-36. A spike
  (`docs/developer/monte-carlo-plan.md` §6.1) chose a scale on the
  density that drag reads, between the atmosphere model and the drag, so
  it works with the three atmosphere models and with facets. New
  quantity `density_scale` (no spacecraft), scenario schema 8 with a
  version-only migration, the form, the summary, the Runs table, its CSV
  and the report. Decisions MC-37 to MC-40; the owner confirmed
  MC-37's meaning on 2026-11-24 (Q9: no F10.7 and Ap dispersion).
- Make the move of the 3D View into its own window, or back, take under
  50 ms of the GUI thread on the Windows runner, every time (SRelD K-40),
  on branch `fix/3d-view-move` (2026-11-24). Not the move's own work (3
  to 5 ms) and no native window made again: the GUI thread waited for a
  processor. After a move the page draws in software (WARP on the
  runner) on every processor, with threads at "above normal" priority,
  and the GUI thread was at "normal". The GUI thread now has their
  priority (its workers take it from it, as before), and the page draws
  each new size once. On the Windows runner the slowest of 60
  moves of the 3D View took 13.6 ms (56.2 ms before in 16). Measured:
  HISTORY.md and `docs/DECISIONS.md`, "The GUI thread outranks the 3D
  View's software drawing".
- Find and fix the test that sometimes made a local suite run hang
  (2026-11-23), on branch `fix/suite-hang`. The cancel test of a batch
  with 2 processes: Cancel's thread ended the processes in its list, but
  Basilisk's process pool started a new worker meanwhile, which outlived
  the batch with the resource tracker and kept the run's output open.
  The batch's child now has a process group of its own (a job on
  Windows) that ends with it. Measured: HISTORY.md and
  `docs/DECISIONS.md`, "A cancelled Monte Carlo batch leaves no process".
- Monte Carlo phase B, parts 2 and 3: the outcome statistics, the
  sensitivity and the trust checks (B2, B3, B6) on branch
  `feature/monte-carlo-insight`, decisions MC-26 to MC-31; the batch
  report (B5), `monte-carlo --summarize`, `--report`, `--csv`, `--runs`
  and `--processes` (B7) and template 37 (B9) on branch
  `feature/monte-carlo-report`, decisions MC-32 to MC-35 (2026-11-23).
  Phase B is done when the three parts are merged.
- Monte Carlo phase B, part 1: the batch seed (B1, SRelD K-24), the
  thermal Monte Carlo against the node limits (B4) and the small fixes
  (B8), on branch `feature/monte-carlo-seed` (2026-11-23). Optional
  `monte_carlo.seed` and thermal `confidence` at schema version 7; the
  Node limits tab and table; "Processes"; the Failed tile as a count;
  the starting attitude in degrees in the form. Decisions MC-20 to
  MC-25.
- Make the Budgets area quicker to show on a slow Windows machine
  (SRelD K-40), on `develop` at `29bbdb5` (2026-11-23). The cause: the
  Equipment page's word-wrapped note made the area's page say that its
  height follows its width, and Qt's stacked layout then asked every
  area's page, the hidden ones too, at each show. `shell.AreaPage` now
  says it does not. On Linux the area shows in about 1 ms (8 to 11 ms
  before), a move takes 3 to 5 ms (10 to 12 ms). The move test's limit is
  a plain 50 ms again, and it passed on the Windows runner (CI run
  45109373728). What the window shows is unchanged (82 grabs). Records:
  `docs/DECISIONS.md`, `docs/ui/TEST_CHANGES.md`. Only partly met: on
  the 2.14.2 release run's Windows runner the 3D View's move took 64.0
  and 72.7 ms (the item under "Next release").
- 2.14.1 small fixes, on branch `fix/2.14.1-small` (2026-11-22). pandas
  is imported in the batch's or the case's worker with
  `FIRST_IMPORTS` held, and the plots wait for that import (the first
  start: 258-271 ms of the GUI thread before, under 1 ms now). CI runs
  each reference data download through `scripts/retry_download.py`
  (four attempts, 60 s apart). "Slot '...::' not found" of K-44 has its
  cause and fix (below, and HISTORY.md, "2.14.1: small fixes").
- Monte Carlo phase A, part 2: run one case again (A3), on branch
  `feature/monte-carlo-rerun-case` (2026-11-21, based on
  `feature/monte-carlo-outcomes`). Run This Case in Results › Monte
  Carlo › Runs (Ctrl+Shift+R, the palette, the right-click menu),
  `monte-carlo --case N [--out-dir D]` and `api.monte_carlo_case`. The
  case agrees with the batch summary to 0.0 m at every kept sample for
  a 2-run batch of template 25 with one and with two processes. The
  owner's answer to Q3 is the provisional decision MC-17 (refuse when
  the scenario changed since the batch); the build choices are MC-18.
- Monte Carlo phase A, part 1: outcomes (A1), crashed runs' draws (A4)
  and requirements (A2), on branch `feature/monte-carlo-outcomes`
  (2026-11-21). Each run keeps its Overview figures; the summary keeps
  the draws of crashed runs; `monte_carlo.requirements` at schema
  version 6; the Requirements tab, the CLI table and exit status 5. The
  owner's answers to Q1, Q2, Q4, Q5 and Q8 are applied as provisional
  decisions (`docs/DECISIONS.md`, MC-11 to MC-16). Time per case of
  template 25: HISTORY.md, "Monte Carlo phase A, part 1".

## Needs human

- The rest of SRelD K-44 (fix/k44-thread-crashes, 2026-11-20). The
  access violation in `_SpaceWeatherWarmUp` and the export test's
  segmentation fault had one cause, now fixed: a garbage collection in a
  worker thread destroyed widgets of the GUI thread (HISTORY.md, "2.13.1:
  background-thread crashes (K-44)"). "Slot 'MainWindow::' not found"
  has a found cause and a fix in 2.14.1: the collector deleted a child
  before its owner, and the child's last signal reached the half-freed
  owner (reproduced with "Slot 'EmptyStack::'" and with a window's view
  tabs; the CI run itself has no log). One fault was not reproduced and
  has no cause yet:
  - Windows CI on #297: the child process of
    `test_results_widget.py::test_the_figure_warm_up_loads_what_the_first_plot_needs`
    ended with 0xC0000005 and empty stdout and stderr. It has no Python
    worker thread; it passed eight runs in eight on Linux.
  Needs a human: watch CI. If the 0xC0000005 or a "Slot '...::' not
  found" comes back, keep the job's log and add it to K-44. The child process prints no stack today; a
  decision to run it with `-X faulthandler` would change that test.
  Crashed workers since 2026-12-07 (audit 2026-12 CQ-01; from now on,
  one line per crash before its re-run, `CLAUDE.md`): date, job, test,
  exit code, Qt's message or the top native frames.
  - 2026-12-07, job 147013991482 (Windows):
    `test_workspace.py::test_the_layout_is_kept_and_reset`; no evidence.
  - 2026-12-08, jobs 147292878612 and 147387217537 (Linux):
    `test_exports_page.py::test_the_calculation_report_is_written_from_the_exports_page`;
    SIGABRT, "QThread: Destroyed while thread '' is still running"
    (fixed in bffebcb).
  - 2026-12-08, job 147387243792 (Windows):
    `test_theme.py::test_every_command_button_has_an_icon`; no evidence.
  - 2026-12-11, job 149906063102 (Windows, #424):
    `test_thermal_views.py::test_the_page_is_tabs_that_fit_1280_by_720[dark]`;
    no evidence.
  - 2026-12-11, job 150002098879 (Windows, crash loop on #427):
    `test_thermal_views.py::test_the_page_is_tabs_that_fit_1280_by_720[light]`;
    0xC0000409, "QThread: Destroyed while thread '' is still running"
    in `restored_theme`'s teardown (Run › Thermal's plot worker; fixed
    in #427, decision K44-9).
  - 2026-12-11, job 150002098969 (Windows, crash loop on #427):
    `test_json_view.py::test_a_theme_switch_is_no_edit_of_the_json`;
    0xC0000005, an access violation in `restored_theme`'s teardown at
    `qapp.setStyleSheet(...)` (the app-wide restyle); no Qt message; the
    dump was not readable (`-mp`). Cause not known yet.
  - 2026-12-12, job 150607585347 (Linux, `develop` at cc9a9ea):
    `test_theme.py::test_the_style_sheet_parses_without_qt_warnings`;
    SIGSEGV in `restored_theme`'s teardown at `qapp.setStyleSheet(...)`;
    no Qt message. Native stack: `QWidget::style()` called from two
    QtWidgets frames under `QApplication.setStyleSheet` (the app-wide
    restyle reads a widget that is gone). The same place as the
    `test_json_view.py` crash above. Not reproduced locally: 15 x 3
    runs of `test_theme.py` and the whole GUI suite (2746 tests,
    `-n 4`) with a probe that logged every widget destroyed during that
    restyle found none (audit CQ-01, 2026-12-12). Same crash on PR #435
    (job 150706853104). **Cause found the same day** (decision K44-12):
    the restore set one style sheet straight over another, and Qt
    re-polished deleted widgets from its style-rule cache. It needs a
    sheet left set by an earlier test in the process. Fixed with
    `theme.set_app_style_sheet` (clears first); this also explains the
    `test_json_view.py` crash above.
  - 2026-12-16, job 153691360173 (Windows 2/3, PR #474, run
    49873785273):
    `test_pipeline_view.py::test_graph_colours_are_theme_tokens_and_follow_a_theme_change`;
    0xC0000005, an access violation in `apply_theme` at the new sheet
    of `set_app_style_sheet` (after the clear); no Qt message. Native
    stack: `QPalette::operator=` (a null palette, written) under two
    unexported Qt6Widgets frames (`QStyleSheetStyle::polish` and its
    palette step by their place) under `QApplication::setStyle`: Qt's
    walk over its copy of all widgets reached one that was gone. The
    Linux GUI suite with a probe that logged every widget destroyed
    during an app-wide restyle found none, so the Windows trigger is not
    known. Made impossible from Python's side the same day (decision
    K44-13): `theme.widgets_kept_alive` deletes waiting `deleteLater`
    widgets first (no event loop running), holds the automatic garbage
    collection and a reference to every widget while Qt restyles.
  - 2026-12-18, job 155003185785 (Windows nightly stress, develop
    fe3e4f8):
    `test_thermal_pages.py::test_generate_fills_the_tables_from_the_3d_model_and_keeps_the_rest`;
    0xC0000005, a null pointer written in `Py_Dealloc` under PySide's
    attribute look-up of a posted event's receiver, "Garbage-collecting",
    while the Generate dialog's preview worker ran `thermal.mesh.build`.
    The file had no `requires_gui` mark, so the automatic collection was
    on and the worker freed widgets that earlier tests had dropped.
    Fixed by decision K44-14 (every test in `tests/gui` collects on the
    GUI thread).
  The other crashes of the audit's list (jobs 148774233369,
  148358077206, 148148334279, 147444611898) are in
  `docs/audit/2026-12/AUDIT.md`. From 2026-12-11 the log has a section
  "crash evidence (SRelD K-44)", and on Windows the native stacks of a
  ProcDump dump (decisions K44-4 to K44-8).
