# Backlog

## Next release

- **In progress** (branch docs/pdf-phase2b, 2026-12-01) — the weekly run
  skips it. PDF editions, phase 2b (decisions PDF-1 to PDF-13): the other 15 ECSS
  documents of `compliance/docs` as PDF files with
  `scripts/build_pdf_docs.py`, one PDF each, each restructured like the
  ICD where its cells are dense, its facts kept (about 36 hours); then a
  page-by-page review of each of them (about 3 hours). Ask the owner
  first: does the release attach the PDFs, and does a new issue number
  go with a restructured document (H01)? About 39 hours in all.

- Thermal tables: a new row that validates (found by the strict field
  test, decision FA-25). On a spacecraft's Thermal model, Add puts an
  empty row in each table (nodes, faces, conductors, heat pipes,
  radiative links, dissipation, heaters, cases, Monte Carlo
  dispersions). The row has no name, no node and no value, so the
  spacecraft does not validate until each needed cell is typed, and
  Remove cannot be shown on its own. Give a new row a start that
  validates, as Add does for a device: a free name, the first nodes for a
  coupling, the first part with its node for a face, a value for each
  number the kind needs. The design choice: what each kind of row starts
  with. Then take the nine fields off `NOT_IN_A_FORM` in
  `tests/gui/test_field_editability.py` and claim them on the page
  `spacecraft_33`. About 3 hours with the tests.

- A theme switch adds a JSON error to the Problems panel (found on
  2026-11-29, on develop too). With template 19 open, View › Theme: Dark
  adds "JSON view: line 1, column 1: Expecting value" (offscreen, the
  first switch). Find why the JSON view reads an empty text then. About
  1 hour.

- More texts of the window that name a place differently from the
  window (found in the User Manual rewrite, decision DOC-48; not in the
  items done there): the status bar's reference data tooltip
  (`gui/app_shell.py`, "open the Reference data dialog", which
  `tests/gui/test_data_panel_widget.py` quotes), the thermal environment's
  albedo message (`thermal/environment.py`, "the Reference data
  dialog"), the start-up fetch card's detail (`gui/startup_fetch_dialog.py`,
  "Reference data dialog" and "The Propagation Setup"), and "Spacecraft
  editor" in tooltips of `gui/roe_formation_dialog.py` and
  `gui/ground_station_editor.py` ("Spacecraft editor's Power tab": the
  group is on **Power / propulsion / link budget**). The flight-software
  export writes "Spacecraft editor" into `TRACEABILITY.md`
  (`fsw_export/traceability.py`): a generated output; the owner allowed
  it to change too (2026-12-01). About 45 minutes with the tests that quote them.

- The sun-sensor copies of the Sun-heading estimate draw one seed
  (found while building decision SF-2). The copies in
  `fsw.build_css_sun_estimation` are not models of a task, so
  `seeds.assign_rng_seeds` does not reach them: a copy of a sensor
  without a fault keeps Basilisk's default seed, and noisy copies draw
  the same noise (audit E5 for these copies). A fix gives each copy its
  sensor's seed, as SF-2 does for a faulted sensor. A change of
  computation for a scenario with noisy sun sensors in the estimate
  (template 14 has none). About 1 hour with its records.

- Template 43's note on Save As (decision SAF-6). Its description says
  to give the mesh's full path, or import it again, after Save As in
  another folder. Save As now copies the mesh. The text is in the
  template file, so its two hashes (`tests/data/scenario_hashes.json`)
  and the scenario hash its runs record change. The owner allowed the
  change of the description and its hashes on 2026-12-01; record it in
  `docs/changes.md`.

### PDF editions with each release

The owner's request of 2026-12-01: attach the PDF editions to each release.

- **REL-PDF-01: PDF editions in the release workflow.** About 4 hours.
  After: none. Goal: The release workflow
  (`.github/workflows/spacemissionstudio-release.yml`) installs pandoc,
  Node.js with Playwright's Chromium and poppler-utils, runs `python
  scripts/build_pdf_docs.py --all`, attaches each PDF to the release and
  adds it to `SHA256SUMS-linux`. A failed PDF build fails the release
  (no partial set). Files:
  `.github/workflows/spacemissionstudio-release.yml`. Tests: a dry run
  of the workflow by hand (`workflow_dispatch` without publish) lists
  the PDFs; `tests/test_pdf_docs.py` still passes. Done when: the tests
  above pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated; the PDFs are on a test release with
  their checksums.

- **REL-PDF-02: PDF editions in the release records and check.** About 4
  hours. After: REL-PDF-01. Goal: `packaging/release_check.py` expects
  the PDFs; `docs/developer/releasing.md` lists them; `CLAUDE.md`'s
  release procedure counts the new number of files (it says eleven
  today). Files: `packaging/release_check.py`,
  `docs/developer/releasing.md`, `CLAUDE.md`. Tests:
  `tests/test_release_check.py`: a release without the PDFs fails the
  check. Done when: the tests above pass; the checks of `CLAUDE.md`
  pass; golden files unchanged; CHANGELOG and decisions updated; the
  next release has the PDFs.

### The project file (.smsproj)

The owner asked for it on 2026-11-29 and confirmed its defaults on 2026-11-30: the extension `.smsproj`; the results off by default (a checkbox at export); several scenarios per project (the scenarios of one folder). The installed reference data stays out; its SHA-256 goes in the manifest. Save As already copies a scenario's own files (`scenario_files.py`, SAF-1 to SAF-6): the export uses its list and its copy rules.

- **PROJ-01: Project file: export engine.** About 8 hours. After: none.
  Goal: `spacemissionstudio/project_file.py`: write `name.smsproj` (a
  ZIP) with the scenarios of one folder, every file each names (the list
  of `scenario_files.py`), each scenario's change history, the settings
  the work needs, the plugins with versions, and a manifest
  (`manifest.json`, schema version 1: each file's path, SHA-256, the app
  and schema versions, the SHA-256 of the installed reference data).
  Results of the last run only when asked (off by default). Reuse
  `reproduction.py`'s copying and manifest. Files: `project_file.py`,
  `reproduction.py`. Tests: `tests/test_project_file.py`: a template
  folder exports; the manifest lists every file with its SHA-256. Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated; decisions entry.

- **PROJ-02: Project file: import engine.** About 8 hours. After:
  PROJ-01. Goal: Read a `.smsproj` into a folder: the import code's safe
  archive limits (size, paths), every SHA-256 checked before anything
  opens, older scenarios migrated as Open does, a report of missing
  plugins and of reference data that differs. A `script_block` never
  runs without consent. Files: `project_file.py`. Tests:
  `tests/test_project_file.py`: a round trip; a changed byte is refused;
  a `..` path is refused. Done when: the tests above pass; the checks of
  `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **PROJ-03: Project file: command line and ICD.** About 6 hours. After:
  PROJ-02. Goal: `spacemissionstudio project export` and `project
  import`; the file format in the ICD with the manifest's schema. Files:
  `cli.py`, `compliance/docs/ICD.md`. Tests: `tests/test_cli.py`. Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated; ICD-02 and a new
  file entry.

- **PROJ-04: Project file: in the app.** About 8 hours. After: PROJ-03.
  Goal: File › **Export Project...** (a checkbox for the results) and
  File › **Import Project...** (a folder chosen), in workers, also in
  the command palette; the import's report as a `NoteList`. Files:
  `gui/main_window.py`. Tests: `tests/gui/test_project_file_gui.py`;
  reachability. Done when: the tests above pass; the checks of
  `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated; User Manual, a how-to page and the feature-access page.

### Pointing error budget, scope C

The absolute, relative and mean performance errors measured from a run's attitude error series over each requirement's windows, next to the budget's value (`docs/developer/pointing-error-budget-design.md` section 4; about 14 hours in all). Scope D stays in "Later".

- **PEB-C1: Pointing budget scope C: spike and the absolute error from a
  run.** About 6 hours. After: none. Goal: Spike first (1 h): read which
  attitude error series a run records and how a requirement's windows
  are given (design `docs/developer/pointing-error-budget-design.md`
  sections 3 and 4). Then compute the absolute performance error (APE)
  of each requirement from the run's attitude error series over its
  windows, at the requirement's probability, in
  `engine/pointing_budget.py`. Files: `engine/pointing_budget.py`.
  Tests: `tests/test_pointing_budget.py`: a synthetic series with a
  known APE. Done when: the tests above pass; the checks of `CLAUDE.md`
  pass; golden files unchanged; CHANGELOG and decisions updated;
  decisions entry for the spike's findings.

- **PEB-C2: Pointing budget scope C: relative and mean errors.** About 4
  hours. After: PEB-C1. Goal: The relative (RPE, over the requirement's
  window length) and mean (MPE) performance errors from the same series.
  Files: `engine/pointing_budget.py`. Tests:
  `tests/test_pointing_budget.py`: known RPE and MPE of a synthetic
  series. Done when: the tests above pass; the checks of `CLAUDE.md`
  pass; golden files unchanged; CHANGELOG and decisions updated.

- **PEB-C3: Pointing budget scope C: in the app and the records.** About
  4 hours. After: PEB-C2. Goal: The measured indices next to the
  budget's value on the pointing page and in `budgets --pointing` (text
  and CSV); the User Manual and the model page. Files: `gui/` pointing
  page, `cli.py`, `docs/models/`. Tests: `tests/gui/` pointing page
  test; `tests/test_budgets_import_and_cli.py`. Done when: the tests
  above pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated; scope C done; scope D stays in Later.

### Monte Carlo phase C

More dispersions and outcomes (`docs/developer/monte-carlo-plan.md` section 6; about 47 hours with the spikes), in the owner's order (MC-36). Each slice starts with its spike; the atmospheric density is done.

- **MC-C1a: Monte Carlo phase C: maneuver execution errors.** About 8
  hours. After: none. Goal: Spike first (2 h): how the Mission Sequence
  draws a burn's magnitude and direction error (the Controller cannot
  reach a command; `docs/developer/monte-carlo-plan.md` section 6, C1).
  Then the dispersion quantities for impulsive and Lambert burns, with a
  schema step and migration. Files: `engine/mission_engine.py`,
  `engine/monte_carlo.py`, `schema/scenario.py`, `schema/migrations.py`.
  Tests: `tests/test_monte_carlo.py`: drawn errors reach the burn; a
  batch reproduces with its seed. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated; decisions entries for the spike.

- **MC-C1b: Monte Carlo phase C: thruster force and misalignment.**
  About 6 hours. After: MC-C1a. Goal: Spike first (1 h): the Basilisk
  2.12.0 path for each thruster's force and direction. Then the
  dispersions. Files: `engine/monte_carlo.py`, `schema/scenario.py`.
  Tests: `tests/test_monte_carlo.py`. Done when: the tests above pass;
  the checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **MC-C1c: Monte Carlo phase C: reaction-wheel friction and bias.**
  About 6 hours. After: MC-C1b. Goal: Spike first (1 h): the wheel
  friction and bias paths. Then the dispersions. Files:
  `engine/monte_carlo.py`, `schema/scenario.py`. Tests:
  `tests/test_monte_carlo.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **MC-C1d: Monte Carlo phase C: propellant load and centre of mass.**
  About 6 hours. After: MC-C1c. Goal: Spike first (1 h): the tank's mass
  and the hub's centre-of-mass paths. Then the dispersions. Files:
  `engine/monte_carlo.py`, `schema/scenario.py`. Tests:
  `tests/test_monte_carlo.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **MC-C2: Monte Carlo phase C: custom outcomes.** About 4 hours. After:
  MC-C1d. Goal: Spike first (30 min). `monte_carlo.outcomes`: any
  recorded series of a spacecraft with a reduction (minimum, maximum,
  maximum of the magnitude, final, mean), usable in requirements. Files:
  `engine/monte_carlo_results.py`, `schema/scenario.py`. Tests:
  `tests/test_monte_carlo_results.py`. Done when: the tests above pass;
  the checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **MC-C3: Monte Carlo phase C: convergence and more cases.** About 4
  hours. After: MC-C2. Goal: Spike first (1 h): adding cases when
  Basilisk numbers cases from 0 (`runInitialConditions`, or a second
  batch merged by case number). The running estimate and bound against
  the number of runs; "add M cases". Files: `engine/monte_carlo.py`,
  `engine/monte_carlo_statistics.py`. Tests:
  `tests/test_monte_carlo_statistics.py`. Done when: the tests above
  pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated.

- **MC-C4: Monte Carlo phase C: envelopes over time.** About 3 hours.
  After: MC-C3. Goal: Spike first (30 min). Percentile bands of a
  retained series over time (the thermal and operations batches first).
  Files: `engine/monte_carlo_results.py`, `gui/monte_carlo_*`. Tests:
  `tests/test_monte_carlo_results.py`. Done when: the tests above pass;
  the checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **MC-C5a: Monte Carlo phase C: other sampling, spike and engine.**
  About 6 hours. After: MC-C4. Goal: Spike first (2 h): the app draws
  the values (Latin hypercube) and gives them to Basilisk as initial
  conditions. Then the engine. Files: `engine/monte_carlo.py`. Tests:
  `tests/test_monte_carlo.py`: a stratified design covers each stratum
  once. Done when: the tests above pass; the checks of `CLAUDE.md` pass;
  golden files unchanged; CHANGELOG and decisions updated.

- **MC-C5b: Monte Carlo phase C: other sampling, schema and app.** About
  4 hours. After: MC-C5a. Goal: The sampling design in the scenario
  (schema step) and on the Monte Carlo page; the docs. Files:
  `schema/scenario.py`, `gui/monte_carlo_*`,
  `docs/models/monte-carlo-statistics.md`. Tests:
  `tests/test_migrations.py`; field editability. Done when: the tests
  above pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated; phase C done.

The transparency slices below come after every item above. They
follow `docs/developer/transparency-design.md`; no slice needs a choice
of the owner. A slice runs only when each slice in its "After:" is in
"Done".

### Transparency R1a: trace every number, core

Design `docs/developer/transparency-design.md` sections 5 and 6 (decisions TR-1 to TR-8). About 208 hours.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-01: Trace record version 2.** About 6
  hours. After: none. Goal: `Trace` and `Quantity` get the version 2
  fields of design 5.2 with defaults: `id`, `kind`, `equation_id`,
  `model`, `data_files`, `code` (module, function, version; filled from
  the caller), and a `ref` on each input that a source text names.
  `to_dict` writes `trace_version` 2 and keeps every version 1 key;
  `from_dict` reads both; `text()` (the `--explain` output) does not
  change. Files: `engine/trace.py`. Tests: `tests/test_trace.py`: round
  trip of `to_dict`/`from_dict`; a ref for each source kind; the code
  names the producer's function; `--explain` text unchanged. Done when:
  the tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated; ICD-03's trace table lists
  the new keys.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-02: Equation catalogue.** About 8 hours.
  After: TR-R1a-01. Goal: `engine/equations.py`: one entry per equation
  (id, title, general text, result symbol and unit, reference,
  `docs/models` anchor). Each of the 56 `Trace(` sites names its
  `equation_id`; the selectable models (solar degradation, atmospheric
  gases) fill `model`. Files: `engine/equations.py`, every trace
  producer in `engine/`. Tests: `tests/test_equations.py`: each `Trace(`
  call in the package names an id of the catalogue (a syntax-tree
  check); each docs anchor is a heading of its page; the traces of a
  budget, a lifetime and a link budget name catalogue ids. Done when:
  the tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated; every trace names a
  catalogue entry; decisions entry.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-03: Series lineage record.** About 6
  hours. After: TR-R1a-01. Goal: `engine/lineage.py: SeriesLineage` with
  the fields of design 5.2 (`producer`, `module_class`, `model_tag`,
  `message`, `field`, `task`, `priority`, `recorder_interval_s`,
  `frame`, `units`, `configured_by`, `derived_from`, `function`,
  `docs`), `to_dict`/`from_dict`. `ResultSet.lineage: dict[str,
  SeriesLineage]`, empty by default. Files: `engine/lineage.py`,
  `engine/results.py`. Tests: `tests/test_lineage.py`: round trip; a
  `ResultSet` without lineage behaves as before. Done when: the tests
  above pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated; no series data changes; golden files
  unchanged.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-04: Lineage of the Basilisk-recorded
  series.** About 8 hours. After: TR-R1a-03. Goal: In
  `engine/service.py: _extract_results`, each series read from a
  Basilisk recorder gets its lineage: module class and ModelTag,
  message, payload field, recorder interval, frame and unit (`producer`
  `basilisk_message`). One helper next to each `result.add`. Files:
  `engine/service.py`, `engine/lineage.py`. Tests:
  `tests/test_lineage.py` (`requires_basilisk`): templates 01 and 05
  give each recorded series a lineage that names a module of the
  simulation's task. Done when: the tests above pass; the checks of
  `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated; each recorded series of those templates has a lineage.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-05: Lineage of computed and logged
  series; configured-by table.** About 8 hours. After: TR-R1a-04. Goal:
  Series computed in Python after the run (`python_post`: osculating and
  mean elements, elevation, navigation errors) name their function and
  `derived_from`; series logged by SpaceMissionStudio modules
  (`sms_module`: orbit maintenance, GEO keeping, data handling, link
  gate, degradation) name the module and its ModelTag. `CONFIGURED_BY`:
  a table per series family of the scenario fields and parameters that
  configure it (design 5.3 item 3). Files: `engine/service.py`,
  `engine/lineage.py`. Tests: `tests/test_lineage.py`: every
  `configured_by` ref resolves (`trace.field_known`, the registry). Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated; every series kind
  has a lineage producer.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-06: Graph snapshot of the simulation.**
  About 6 hours. After: TR-R1a-04. Goal: `engine/pipeline.py:
  snapshot(scSim)`: plain data from Basilisk's
  `GetMessageConnectionGraph` (modules with task, priority, execution
  order; connections). Measure its cost on the largest template; above 2
  % of the run, make it only on request. A Basilisk lineage gets `task`
  and `priority` from it. Files: `engine/pipeline.py`,
  `engine/service.py`. Tests: `tests/test_pipeline_snapshot.py`
  (`requires_basilisk`): the snapshot of template 01 holds the
  spacecraft hub and its gravity; the measured cost is written in the
  decisions entry. Done when: the tests above pass; the checks of
  `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated; the Basilisk framework untouched; cost recorded.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-07: Lineage for every template.** About
  6 hours. After: TR-R1a-05, TR-R1a-06. Goal: A test runs each template
  (short duration) and checks that every series has a lineage and that
  each Basilisk lineage names a module of the snapshot. Fix the gaps it
  finds. Files: `tests/test_lineage.py` (slow marker),
  `engine/service.py`. Tests: the test itself; it fails when a new
  series has no lineage. Done when: the tests above pass; the checks of
  `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated; the test passes for all templates.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-08: Point traces: osculating elements.**
  About 8 hours. After: TR-R1a-03. Goal: `engine/point_trace.py`:
  `osculating_element_at(result, series, index)` computes one sample of
  each osculating element again from the recorded position and velocity
  with the same code path as the series (a shared helper, not a copy)
  and gives a `Trace` (kind `sample`) with r, v, h, e vector and mu
  (from the provenance) as intermediates. Files:
  `engine/point_trace.py`, `engine/service.py` (the shared helper).
  Tests: `tests/test_point_trace.py`: at 11 samples of templates 01 and
  05, the trace's value equals the series' value within 1e-12, relative.
  Done when: the tests above pass; the checks of `CLAUDE.md` pass;
  golden files unchanged; CHANGELOG and decisions updated; decisions
  entry.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-09: Point traces: mean elements,
  altitude, elevation.** About 8 hours. After: TR-R1a-08. Goal: The same
  for the mean elements (first-order J2), the altitude above the sphere
  and the geodetic elevation, and the station elevation of an access.
  Files: `engine/point_trace.py`, `engine/mean_elements.py`,
  `engine/geodesy.py`. Tests: `tests/test_point_trace.py`: 1e-12 at 11
  samples of each template that records the series. Done when: the tests
  above pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated; each derivation has a point trace.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-10: Point traces: other series and any
  sample.** About 8 hours. After: TR-R1a-09, TR-R1a-05. Goal: Small-body
  relative state and navigation errors get point traces. Any other
  series gets a sample trace: the value, its time and index, its
  lineage, and the readout's interpolation when the time is between
  samples. `point_trace.at(result, name, column, t)` dispatches. Files:
  `engine/point_trace.py`. Tests: `tests/test_point_trace.py`: every
  series of templates 01, 05, 14 gives a trace at three times. Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated; a trace exists for
  any plot point.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-11: Trace panel: header, equation,
  inputs.** About 8 hours. After: TR-R1a-02. Goal: The Calculation panel
  becomes the Trace panel (same dock): header (value, unit, quantity,
  kind, model and choice), the catalogue's title and equation with
  **Open model page** (Help at the anchor), inputs and intermediates as
  a `ValueSheet` with a source column, data files, notes. **Copy** keeps
  the `--explain` text. Files: `gui/calculation_panel.py`,
  `gui/value_sheet.py`, `gui/main_window.py` (rename View › Calculation
  to View › Trace). Tests: `tests/gui/test_calculation_panel.py`: the
  header, the equation, a source column; `test_design_rules.py` passes;
  `docs/ui/TEST_CHANGES.md` notes any reach change. Done when: the tests
  above pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated; screenshot noted; User Manual names
  the panel.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-12: Trace panel: sources that open what
  they name.** About 8 hours. After: TR-R1a-11. Goal: Each input's ref
  is a link: a field opens the Scenario area and focuses its widget
  (`gui/field_paths.py` when present, else the page); a parameter opens
  its row on the Assumptions page; a series opens its plot with the
  cursor on the sample; a trace opens it (Back returns); a data file
  opens Reference data at its row. Files: `gui/calculation_panel.py`,
  `gui/main_window.py` (navigation slots), `gui/assumptions_page.py`.
  Tests: `tests/gui/test_trace_navigation.py`: one link of each kind
  lands on the right widget. Done when: the tests above pass; the checks
  of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated; every ref kind of R1a navigates.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-13: Trace panel: lineage, Copy JSON,
  Export.** About 6 hours. After: TR-R1a-12, TR-R1a-05. Goal: For a
  series or a sample: a lineage section (producer, module class and tag,
  message, field, task, rate, priority, configured by, derived from).
  **Copy JSON** and **Export...** (a `.json` file of the trace, in a
  worker). Files: `gui/calculation_panel.py`. Tests:
  `tests/gui/test_calculation_panel.py`: the lineage rows; Copy JSON
  gives `to_dict`. Done when: the tests above pass; the checks of
  `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-14: "How was this computed?" action.**
  About 8 hours. After: TR-R1a-11. Goal: `gui/trace_affordance.py:
  install(widget, provider)`: the context-menu item **How was this
  computed?**, the shortcut `Ctrl+Shift+I` (free in `docs/DESIGN.md`), a
  16 px Lucide `calculator` icon shown on hover or focus only. The first
  use shows the Inspector dock on a narrow window. The Overview cards
  use it, with the tooltip "Click: how this was computed". Files:
  `gui/trace_affordance.py`, `gui/results_overview.py`, `docs/DESIGN.md`
  (shortcut table). Tests: `tests/gui/test_trace_affordance.py`: the
  menu item, the key and the icon on a card;
  `test_shell_reachability.py` covers the command. Done when: the tests
  above pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-15: The action on the budget, lifetime,
  dashboard and timeline.** About 8 hours. After: TR-R1a-14. Goal: Every
  number of the propellant budget, End of Life, the Dashboard and the
  Timeline uses `install`. **Show calculation** buttons stay as a second
  way. Files: `gui/budget_widget.py`, `gui/lifetime_widget.py`,
  `gui/mission_dashboard_widget.py`, `gui/event_timeline_widget.py`.
  Tests: `tests/gui/test_trace_affordance.py`: one number of each page
  opens its trace. Done when: the tests above pass; the checks of
  `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-16: Plots and readout: "Why this
  value?".** About 8 hours. After: TR-R1a-14, TR-R1a-10. Goal: The
  readout row of a series and the plot's context menu get **Why this
  value?**, which opens `point_trace.at` for the cursor's time. A plot
  title's icon opens the series' lineage. Files:
  `gui/results_widget.py`, `gui/readout_panel.py`. Tests:
  `tests/gui/test_trace_affordance.py`: a click on a point, then the
  action, shows the sample's trace with its time. Done when: the tests
  above pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-17: Coverage test of the action.** About
  6 hours. After: TR-R1a-15, TR-R1a-16. Goal: A `CLAIMS` table of each
  page of R1a's scope that shows computed numbers (built like
  `tests/gui/test_field_editability.py`): each number widget has the
  action or is in `NOT_TRACED` with a reason. Files:
  `tests/gui/test_trace_affordance.py`. Tests: the test itself. Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated; no number of R1a's
  scope without the action or a reason.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-18: Field paths: the generic forms.**
  About 8 hours. After: none. Goal: `gui/field_paths.py: tag(widget,
  path)` and `path_of(widget)`. The form builders `inline_form.py` and
  `param_form.py` tag each widget with its scenario path. Files:
  `gui/field_paths.py`, `gui/inline_form.py`, `gui/param_form.py`.
  Tests: `tests/gui/test_field_paths.py`: each tag agrees with the field
  that `tests/field_probe.py` finds the widget changes. Done when: the
  tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-19: Field paths: the other forms.**
  About 8 hours. After: TR-R1a-18. Goal: Tag the widgets of
  `spacecraft_editor.py`, `orbit_ic_widget.py`,
  `propagation_setup_dialog.py` and the other hand-made forms. Files:
  those files. Tests: `tests/gui/test_field_paths.py` over the templates
  of `test_field_editability.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated; every field that `test_field_editability.py`
  reaches has a tag.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-20: Inspector: unit, default, allowed
  values, help.** About 8 hours. After: TR-R1a-18. Goal: For a tagged
  field the Inspector shows a `ValueSheet`: value, unit, default,
  allowed values or range, the help of `field_help.json`, the docs page.
  Files: `gui/workspace_panels.py` (`InspectorWidget`),
  `schema/fields.py`. Tests: `tests/gui/test_inspector.py`: a
  spacecraft's `dry_mass_kg` shows its unit, default and help. Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-21: Inspector: source chain.** About 8
  hours. After: TR-R1a-20. Goal: The source of the value: template,
  preset, import, edit (the change-history entry), computed or
  overridden (value mark), project parameter; the parameter or model it
  belongs to. Files: `gui/workspace_panels.py`, `history.py`,
  `schema/scenario.py` (value marks). Tests:
  `tests/gui/test_inspector.py`: an edited field names its history
  entry; a computed SSO inclination names its value mark. Done when: the
  tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-22: Inspector follows the selection.**
  About 6 hours. After: TR-R1a-21, TR-R1a-14. Goal: A number with a
  trace in Results shows a short trace in the Inspector (value,
  equation, inputs); the Trace panel stays the full view. Files:
  `gui/workspace_panels.py`, `gui/trace_affordance.py`. Tests:
  `tests/gui/test_inspector.py`: a focused card shows its trace. Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-23: trace.json in the run folder.**
  About 8 hours. After: TR-R1a-05, TR-R1a-02. Goal:
  `engine/trace_export.py`: `trace.json` (format 1) with the run
  summary's traces, every series' lineage and the catalogue entries
  used, and a JSON schema. `cli.py: _write_run_outputs`, reproduction
  bundles and `run_store` write and read it; an older run folder without
  it opens with lineage "not recorded". Files: `engine/trace_export.py`,
  `cli.py`, `reproduction.py`, `engine/run_store.py`,
  `compliance/docs/ICD.md`. Tests: `tests/test_trace_export.py`: written
  by `run --out`, valid against its schema, read back. Done when: the
  tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated; ICD-03 describes the file;
  golden files unchanged.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-24: trace.json from the app.** About 4
  hours. After: TR-R1a-23. Goal: The app's run save and **Export all**
  write `trace.json`; a run opened from disk shows its lineage. Files:
  `gui/exports_page.py`, `gui/run_worker.py`. Tests:
  `tests/gui/test_exports_page.py`: Export all writes it. Done when: the
  tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-25: Calculation report.** About 8 hours.
  After: TR-R1a-23. Goal: `engine/trace_report.py`: a Markdown and an
  HTML file (offline, no script) with each figure of the run, its trace
  and the lineage table of the series. Reports › Exports › **Calculation
  report**; `spacemissionstudio run --out DIR --explain` writes it too.
  Files: `engine/trace_report.py`, `gui/exports_page.py`, `cli.py`.
  Tests: `tests/test_trace_report.py`: every figure of template 01 is in
  the report with its equation. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated; User Manual names the export.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-26: Discoverability: names, keys, help
  page.** About 8 hours. After: TR-R1a-14. Goal: Ctrl+K finds the action
  with "why", "trace", "how computed", "equation", "source",
  "provenance"; Help › **How SpaceMissionStudio computes** (a help page:
  scenario, build, run, results, with links to `docs/models/`). Files:
  `gui/main_window.py`, `gui/command_palette.py`, `help/`,
  `scripts/sync_help.py`. Tests: `tests/gui/test_shell_reachability.py`;
  `tests/gui/test_help.py`. Done when: the tests above pass; the checks
  of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-27: Discoverability: first use.** About
  6 hours. After: TR-R1a-26. Goal: The Mission guide lists Trace and
  names one number of the open template to trace; after the first run,
  one toast "Click any number or plot point to see how it was computed
  (Ctrl+Shift+I)", once per user (a setting). The templates'
  descriptions do not change (design section 9: their hashes stay).
  Files: `gui/mission_guide.py`, `gui/settings_page.py`. Tests:
  `tests/gui/test_mission_guide.py`; a toast test that shows it once.
  Done when: the tests above pass; the checks of `CLAUDE.md` pass;
  golden files unchanged; CHANGELOG and decisions updated.

- **In progress** (branch feat/trace-every-number, 2026-12-01) — the
  weekly run skips it. **TR-R1a-28: Documents of R1a.** About 8 hours.
  After: TR-R1a-22, TR-R1a-25, TR-R1a-27. Goal:
  `docs/user-manual/trace-a-number.md` (a how-to), the User Manual
  section, the feature-access page, `docs/models` anchors for the
  catalogue, the walkthrough of `docs/definition-of-done.md` updated.
  Files: those documents. Tests: `tests/test_writing_style.py` lists the
  new page; `tests/gui/test_help.py`. Done when: the tests above pass;
  the checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated; R1a done; the human check of design 5.6 is a human
  action.

### Transparency R1b: trace coverage and the deep trace

About 128 hours. The deep trace reproduces a sample within 1e-6 of its scale (TR-3).

- **TR-R1b-01: Mass budget traces.** About 6 hours. After: TR-R1a-02.
  Goal: Each figure of the mass budget builds a `Trace` from the values
  it uses (the pattern of `propellant_budget.py`), with catalogue
  entries. Files: `analyses/mass_budget.py`, `engine/equations.py`.
  Tests: `tests/test_budgets_mass_and_findings.py`: each figure
  recomputes from its trace. Done when: the tests above pass; the checks
  of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **TR-R1b-02: Power budget traces.** About 6 hours. After: TR-R1a-02.
  Goal: The same for the power budget. Files:
  `analyses/power_budget.py`, `engine/equations.py`. Tests:
  `tests/test_power_budget_reference.py`: each figure recomputes from
  its trace. Done when: the tests above pass; the checks of `CLAUDE.md`
  pass; golden files unchanged; CHANGELOG and decisions updated.

- **TR-R1b-03: Pointing budget traces.** About 6 hours. After:
  TR-R1a-02. Goal: The same for the pointing error budget (each
  contributor and each requirement's total). Files:
  `engine/pointing_budget.py`, `engine/equations.py`. Tests:
  `tests/test_pointing_budget.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R1b-04: Data budget page and the Budgets area.** About 6 hours.
  After: TR-R1b-01, TR-R1b-02, TR-R1b-03, TR-R1a-14. Goal: The data
  budget page's figures get traces; every number of the Budgets area has
  the action. Files: `engine/data_budget.py`, `gui/budgets_area.py`.
  Tests: `tests/gui/test_trace_affordance.py` claims the Budgets area.
  Done when: the tests above pass; the checks of `CLAUDE.md` pass;
  golden files unchanged; CHANGELOG and decisions updated.

- **TR-R1b-05: Thermal summary traces.** About 6 hours. After:
  TR-R1a-02. Goal: The thermal summary values (node limits met, extreme
  temperatures, heater power) get traces. Files: `thermal/`. Tests:
  `tests/test_thermal_analysis.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R1b-06: Thermal page action.** About 6 hours. After: TR-R1b-05,
  TR-R1a-14. Goal: Every number of the Thermal page has the action.
  Files: `gui/thermal_widget.py`. Tests:
  `tests/gui/test_trace_affordance.py` claims the page. Done when: the
  tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated.

- **TR-R1b-07: Design check traces.** About 6 hours. After: TR-R1a-14.
  Goal: Each design check's figure gets a trace and the action. Files:
  `analyses/design_checks.py`, `gui/design_checks_widget.py`. Tests:
  `tests/test_design_checks.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R1b-08: Model analysis traces.** About 6 hours. After: TR-R1a-14.
  Goal: The same for the model analyses. Files:
  `analyses/run_analyses.py`, `gui/model_analyses_widget.py`. Tests:
  `tests/test_run_analyses.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R1b-09: Re-entry traces.** About 8 hours. After: TR-R1a-14. Goal:
  The re-entry figures (casualty area, surviving fragments, risk) get
  traces and the action. Files: `analyses/reentry.py`,
  `gui/reentry_section.py`. Tests: `tests/test_reentry.py`. Done when:
  the tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated.

- **TR-R1b-10: Operations plan resource traces.** About 8 hours. After:
  TR-R1a-14. Goal: The plan's resource figures (data, power, contacts)
  get traces and the action. Files: `operations/`, `gui/plan_widget.py`.
  Tests: `tests/test_operations_*`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R1b-11: Monte Carlo statistic trace.** About 8 hours. After:
  TR-R1a-02. Goal: A statistic's trace: the statistic model, the runs
  used and left out (failed runs by number), each run's value, and a
  `run_input` ref to `run<N>.json` (drawn values, seeds). Files:
  `engine/monte_carlo_statistics.py`, `engine/monte_carlo_results.py`.
  Tests: `tests/test_monte_carlo_statistics.py`: the statistic
  recomputes from its trace. Done when: the tests above pass; the checks
  of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **TR-R1b-12: Monte Carlo page: from a statistic to a run.** About 8
  hours. After: TR-R1b-11, TR-R1a-12. Goal: The Monte Carlo page's
  statistics have the action; a `run_input` source opens the run's drawn
  values and offers **Run This Case**. Files:
  `gui/monte_carlo_results_widget.py`, `gui/calculation_panel.py`.
  Tests: `tests/gui/test_monte_carlo_*`. Done when: the tests above
  pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated.

- **TR-R1b-13: Explain tiles.** About 8 hours. After: TR-R1a-14. Goal:
  Explain's stat tiles and derived orbit values get traces and the
  action. Files: `engine/scenario_explainer.py`,
  `gui/scenario_explainer_widget.py`. Tests:
  `tests/test_scenario_explainer.py`. Done when: the tests above pass;
  the checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R1b-14: Deep trace: the run again to a time.** About 8 hours.
  After: TR-R1a-07. Goal: `engine/deep_trace.py:
  inputs_at(scenario_as_run, provenance, series, t)`: builds the run
  again from the scenario as run and the recorded seeds, adds recorders
  on each upstream output message of the series' module (from the
  snapshot), runs to `t` and checks that the target sample agrees within
  1e-6 of its scale (TR-3). Files: `engine/deep_trace.py`. Tests:
  `tests/test_deep_trace.py` (`requires_basilisk`): the two-body
  template reproduces its sample. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R1b-15: Deep trace: payloads.** About 8 hours. After: TR-R1b-14.
  Goal: Each upstream payload is read field by field (SWIG attributes;
  `repr` with a note for an uncommon type). Past a segment boundary of a
  long run, refuse with the reason. Files: `engine/deep_trace.py`.
  Tests: `tests/test_deep_trace.py`: the drag template returns the
  atmosphere's payload. Done when: the tests above pass; the checks of
  `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **TR-R1b-16: Deep trace in the app.** About 8 hours. After: TR-R1b-15,
  TR-R1a-13. Goal: **Trace inputs at this time** in the Trace panel's
  lineage section, in a worker with progress and cancel; the payloads as
  `ValueSheet`s. Files: `gui/run_worker.py`, `gui/calculation_panel.py`.
  Tests: `tests/gui/test_deep_trace_gui.py`. Done when: the tests above
  pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated.

- **TR-R1b-17: Deep trace on three templates, and documents.** About 6
  hours. After: TR-R1b-16. Goal: The ADCS template too; the how-to page
  and the User Manual. Files: `tests/test_deep_trace.py`,
  `docs/user-manual/trace-a-number.md`. Tests: the tests. Done when: the
  tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated; R1b done.

### Transparency R2: see the pipeline

About 192 hours. Before R3 (TR-2).

- **TR-R2-01: Pipeline model.** About 8 hours. After: TR-R1a-06. Goal:
  Extend `engine/pipeline.py`: each module's class, tag, task, rate,
  priority, execution index, input and output messages, and each
  connection, as plain data. Files: `engine/pipeline.py`. Tests:
  `tests/test_pipeline.py`: template 01's modules in execution order.
  Done when: the tests above pass; the checks of `CLAUDE.md` pass;
  golden files unchanged; CHANGELOG and decisions updated.

- **TR-R2-02: Modules by spacecraft and device.** About 8 hours. After:
  TR-R2-01. Goal: Map each ModelTag to its spacecraft and device (the
  tags' prefixes; a table for the exceptions); mark flight software
  modules. Files: `engine/pipeline.py`. Tests: `tests/test_pipeline.py`:
  every module of templates 01, 14 and 22 has an owner or is listed as
  shared. Done when: the tests above pass; the checks of `CLAUDE.md`
  pass; golden files unchanged; CHANGELOG and decisions updated.

- **TR-R2-03: Build journal: the recorder.** About 8 hours. After:
  TR-R2-01. Goal: `engine/build_journal.py`: `record(module, attribute,
  value, source)` with source kinds field, parameter, engine default,
  Basilisk default; on the service; off-cost when unused. Files:
  `engine/build_journal.py`, `engine/service.py`. Tests:
  `tests/test_build_journal.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R2-04: Journal: dynamics and gravity.** About 8 hours. After:
  TR-R2-03. Goal: The build records each attribute it sets on the
  spacecraft hub, the integrator, gravity bodies and fields. Files:
  `engine/service.py`, `engine/gravity_field.py`. Tests:
  `tests/test_build_journal.py`: template 01's hub mass names
  `spacecraft[0].dry_mass_kg`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R2-05: Journal: environment and forces.** About 8 hours. After:
  TR-R2-04. Goal: Drag, SRP, eclipse, atmosphere, space weather, SPICE,
  Earth orientation, magnetic field. Files: `engine/service.py`,
  `engine/environment_models.py`, `engine/shadows.py`. Tests:
  `tests/test_build_journal.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R2-06: Journal: power, data and comms.** About 8 hours. After:
  TR-R2-05. Goal: Batteries, arrays, loads, data handling, link gate.
  Files: `engine/service.py`, `engine/data_handling.py`,
  `engine/solar_arrays.py`. Tests: `tests/test_build_journal.py`. Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated.

- **TR-R2-07: Journal: flight software, guidance and control.** About 8
  hours. After: TR-R2-06. Goal: The `fswAlgorithms` modules of
  `engine/fsw.py`: navigation, guidance, `mrpFeedback`, gains as
  applied. Files: `engine/fsw.py`. Tests: `tests/test_build_journal.py`:
  template 14's gains. Done when: the tests above pass; the checks of
  `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **TR-R2-08: Journal: sensors, actuators, orbit control.** About 8
  hours. After: TR-R2-07. Goal: Sensors, wheels, thrusters, torque rods,
  and SpaceMissionStudio's Python controllers. Files: `engine/fsw.py`,
  `engine/orbit_maintenance.py`, `engine/geo_station_keeping.py`,
  `engine/formation_control.py`. Tests: `tests/test_build_journal.py`.
  Done when: the tests above pass; the checks of `CLAUDE.md` pass;
  golden files unchanged; CHANGELOG and decisions updated.

- **TR-R2-09: Journal coverage.** About 8 hours. After: TR-R2-08. Goal:
  A test reports for each template the share of attributes with a known
  source; target 100 % for scenario-driven attributes; fix the gaps.
  Files: `tests/test_build_journal.py` (slow). Tests: the test. Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated; coverage recorded in
  the decisions entry.

- **TR-R2-10: Attribute and payload reader.** About 8 hours. After:
  TR-R2-01. Goal: Read a module's attributes and a message's payload
  generically (SWIG); `repr` with a note for an uncommon type. Files:
  `engine/pipeline.py`. Tests: `tests/test_pipeline.py`. Done when: the
  tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated.

- **TR-R2-11: Reader with the vendored headers.** About 8 hours. After:
  TR-R2-10. Goal: Use `fsw_export/cdecl.py` where a header exists, for
  field names, types and units. Files: `engine/pipeline.py`,
  `fsw_export/cdecl.py`. Tests: `tests/test_pipeline.py`. Done when: the
  tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated.

- **TR-R2-12: `spacemissionstudio pipeline`.** About 8 hours. After:
  TR-R2-02, TR-R2-09. Goal: A command that prints the pipeline as text,
  JSON or DOT; `pipeline.json` in the run folder; a build summary at
  INFO in the Log. Files: `cli.py`, `engine/service.py`,
  `compliance/docs/ICD.md`. Tests: `tests/test_cli.py`. Done when: the
  tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated; ICD-02 and ICD-03 updated.

- **TR-R2-13: Pipeline page: module table.** About 8 hours. After:
  TR-R2-12. Goal: Run › **Pipeline**: a `DataTable` of the modules
  (order, spacecraft, class, tag, task, rate, priority), sortable and
  filterable, with empty state. Files: `gui/pipeline_view.py`,
  `gui/main_window.py`. Tests: `tests/gui/test_pipeline_view.py`;
  reachability. Done when: the tests above pass; the checks of
  `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **TR-R2-14: Pipeline page: lane graph.** About 8 hours. After:
  TR-R2-13. Goal: A `QGraphicsView` lane graph: one lane per task,
  modules in order, connections; theme tokens; no new dependency. Files:
  `gui/pipeline_view.py`. Tests: `tests/gui/test_pipeline_view.py`;
  `test_design_rules.py`. Done when: the tests above pass; the checks of
  `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **TR-R2-15: Lane graph: one spacecraft at a time.** About 8 hours.
  After: TR-R2-14. Goal: Group by spacecraft; show one spacecraft at a
  time for large constellations (1000 spacecraft stay responsive).
  Files: `gui/pipeline_view.py`. Tests: a 1000-spacecraft test scenario
  renders in less than 50 ms per step on the GUI thread. Done when: the
  tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated.

- **TR-R2-16: Module inspector.** About 8 hours. After: TR-R2-15,
  TR-R2-11. Goal: A click on a module shows its parameters as built with
  the source of each (from the journal) and its docs. Files:
  `gui/pipeline_view.py`. Tests: `tests/gui/test_pipeline_view.py`. Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated.

- **TR-R2-17: Pipeline before the run.** About 8 hours. After: TR-R2-16.
  Goal: A build without a run in a worker, debounced, only when the page
  shows (SPICE loads take seconds). Files: `gui/pipeline_view.py`,
  `gui/run_worker.py`. Tests: `tests/gui/test_pipeline_view.py`: the
  page fills before a run. Done when: the tests above pass; the checks
  of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **TR-R2-18: Explain: Simulation section.** About 8 hours. After:
  TR-R2-12. Goal: Explain gets **Simulation**: integrator, step,
  recording, tasks, modules per spacecraft, what is not modelled. Files:
  `engine/scenario_explainer.py`, `gui/scenario_explainer_widget.py`.
  Tests: `tests/test_scenario_explainer.py`. Done when: the tests above
  pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated.

- **TR-R2-19: Field-usage map.** About 8 hours. After: TR-R2-09. Goal:
  `scripts/build_field_usage.py` writes `schema/field_usage.json` from
  the journal of every template (field to module attribute); a test
  checks it is current. Files: `scripts/build_field_usage.py`,
  `schema/field_usage.json`. Tests: `tests/test_schema_fields.py`. Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated; developer guide's
  generated-files table.

- **TR-R2-20: Inspector: Used by.** About 4 hours. After: TR-R2-19,
  TR-R1a-21. Goal: The Inspector says which module attribute uses the
  field. Files: `gui/workspace_panels.py`. Tests:
  `tests/gui/test_inspector.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R2-21: Lineage from the journal.** About 6 hours. After:
  TR-R2-09, TR-R1a-05. Goal: `configured_by` of a series comes from the
  journal; the hand table of R1a goes. Files: `engine/lineage.py`.
  Tests: `tests/test_lineage.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R2-22: Documents of R2.** About 8 hours. After: TR-R2-17,
  TR-R2-18, TR-R2-20. Goal: `docs/models/dynamics-run-control.md`, a
  how-to page, the User Manual, feature access, decisions. Files: those
  documents. Tests: `tests/test_writing_style.py`. Done when: the tests
  above pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated; R2 done.

### Transparency R3: the exact script export, values back

About 170 hours. The script shows the Basilisk calls (TR-2), reproduces the run within 1e-6 (TR-3), and refuses custom code outside its marked blocks (TR-5).

- **TR-R3-01: Script export: the marked values.** About 8 hours. After:
  TR-R2-09. Goal: `engine/script_export.py`: the block `# >>> SCENARIO
  VALUES >>>` ... `# <<< SCENARIO VALUES <<<` with `SCENARIO = {...}` (a
  Python literal) and `PARAMETERS = {...}`; a footer with the SHA-256 of
  the generated text. Files: `engine/script_export.py`. Tests:
  `tests/test_script_export.py`: the block reads back with
  `ast.literal_eval` to the same scenario. Done when: the tests above
  pass; the checks of `CLAUDE.md` pass; golden files unchanged;
  CHANGELOG and decisions updated.

- **TR-R3-02: Import of the script's values.** About 8 hours. After:
  TR-R3-01. Goal: Read only the marked block with `ast.literal_eval`
  (never run the file), validate, give the differences
  (`engine/scenario_diff.py`). An edit outside the marked blocks (the
  footer's SHA-256 differs) is refused: "move custom code into a plugin
  or a script block" (TR-5). Files: `engine/script_export.py`,
  `scenario_files.py`. Tests: `tests/test_script_export.py`: a changed
  value comes back; an edited build line is refused. Done when: the
  tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated.

- **TR-R3-03: Script blocks in their own marked blocks.** About 6 hours.
  After: TR-R3-02. Goal: Each `script_block` of the mission sequence is
  in its own marked block and comes back to it. Files:
  `engine/script_export.py`. Tests: `tests/test_script_export.py`. Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated.

- **TR-R3-04: Command line.** About 6 hours. After: TR-R3-03. Goal:
  `spacemissionstudio export-script` and `import-script` (with
  `--dry-run` for the differences). Files: `cli.py`,
  `compliance/docs/ICD.md`. Tests: `tests/test_cli.py`. Done when: the
  tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated; ICD-02 updated.

- **TR-R3-05: In the app.** About 8 hours. After: TR-R3-04. Goal: File ›
  **Export Script...** and **Import Script Values...** in workers; the
  differences shown; applied as one undoable edit recorded in the change
  history. Files: `gui/main_window.py`, `history.py`. Tests:
  `tests/gui/test_script_export_gui.py`; reachability. Done when: the
  tests above pass; the checks of `CLAUDE.md` pass; golden files
  unchanged; CHANGELOG and decisions updated.

- **TR-R3-06: Basilisk calls: process, task, integrator.** About 8
  hours. After: TR-R3-01. Goal: The script's build part, from the
  journal: create the process and task, the integrator and its
  tolerances. Values read from `SCENARIO` or `PARAMETERS` where the
  journal knows the source, else a literal with a comment. Files:
  `engine/script_export.py`. Tests: `tests/test_script_export.py`: the
  generated code compiles. Done when: the tests above pass; the checks
  of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and decisions
  updated.

- **TR-R3-07: Basilisk calls: spacecraft and gravity.** About 8 hours.
  After: TR-R3-06. Goal: Hub, mass properties, gravity bodies and
  fields, SPICE. Files: `engine/script_export.py`. Tests:
  `tests/test_script_export.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R3-08: Basilisk calls: environment and forces.** About 8 hours.
  After: TR-R3-07. Goal: Drag, SRP, eclipse, atmosphere, space weather,
  Earth orientation. Files: `engine/script_export.py`. Tests:
  `tests/test_script_export.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R3-09: Basilisk calls: power, data, comms.** About 8 hours.
  After: TR-R3-08. Goal: Batteries, arrays, loads, data handling, link
  gate. Files: `engine/script_export.py`. Tests:
  `tests/test_script_export.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R3-10: Basilisk calls: sensors and actuators.** About 8 hours.
  After: TR-R3-09. Goal: Sensors, wheels, thrusters, torque rods. Files:
  `engine/script_export.py`. Tests: `tests/test_script_export.py`. Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated.

- **TR-R3-11: Basilisk calls: flight software, part 1.** About 8 hours.
  After: TR-R3-10. Goal: Navigation, guidance and attitude control
  modules and their messages. Files: `engine/script_export.py`. Tests:
  `tests/test_script_export.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R3-12: Basilisk calls: flight software, part 2.** About 8 hours.
  After: TR-R3-11. Goal: Momentum management, mode switching, the comms
  pointing arbiter. Files: `engine/script_export.py`. Tests:
  `tests/test_script_export.py`. Done when: the tests above pass; the
  checks of `CLAUDE.md` pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **TR-R3-13: SpaceMissionStudio's own modules.** About 8 hours. After:
  TR-R3-12. Goal: Orbit and formation control and the other Python
  `SysModel`s, imported from `spacemissionstudio.engine`. Files:
  `engine/script_export.py`. Tests: `tests/test_script_export.py`. Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated.

- **TR-R3-14: Recording and results.** About 8 hours. After: TR-R3-13.
  Goal: Recorders at the recording interval; the post-processing calls
  that make the series; the output folder. Files:
  `engine/script_export.py`. Tests: `tests/test_script_export.py`. Done
  when: the tests above pass; the checks of `CLAUDE.md` pass; golden
  files unchanged; CHANGELOG and decisions updated.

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

## Later

Not for an unattended run: these wait until phase A is done and the
owner has answered the plan's open questions.

- A pointing error budget, scope D: scope C's indices over a Monte Carlo
  batch, the index at the requirement's probability over the runs
  (`docs/developer/pointing-error-budget-design.md` section 4). After
  scope C (slices PEB-C1 to PEB-C3 in "Next release").

## Done

- PDF editions, phase 2a (decisions PDF-8 to PDF-13), on
  `docs/pdf-phase2a` (2026-12-01): the build takes images with numbered
  captions, bundles of several Markdown files and documents without
  `Document:` lines; six more PDFs (User Manual, How-to Guide, Models and
  Methods Reference, Reference Guide, Input and Output Formats, Developer
  Guide), each checked page by page and by `tests/test_pdf_docs.py`.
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
