# Backlog

## Next release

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

## Later

Not for an unattended run: these wait until phase A is done and the
owner has answered the plan's open questions.

- PDF editions: the owner's questions (decision PDF-14). Does the
  release attach the PDFs (today they are built on request into
  `build/pdf/`)? Does a restructured document get a new issue number
  (H01; each keeps its issue today)? Do the three analyses without a
  DRD (the coding standard, the dependability and safety analysis, the
  security analysis) get PDFs too (in `LEFT_OUT` today)? About 2 hours
  for each yes.

- Three stale facts in the ECSS documents, found in phase 2b of the PDF
  editions and left as they are (decision PDF-16). SUM 7.4 says the
  window has no menu bar; 2.8.0 added one. CSD section 3 says the tool's
  exchanged data has no quaternions; the AEM 2.0 of 2.10.0 has them
  (CSD's change record, 2.10.0). The SRelD's record of 2.14.1 has its
  publication only, not its contents. Correct each from the code and
  the records. About 1 hour.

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
  (`fsw_export/traceability.py`): a generated output, so the owner
  decides. About 45 minutes with the tests that quote them.

- A pointing error budget, scope C: the absolute, relative and mean
  performance errors measured from a run's attitude error series over
  each requirement's windows, next to the budget's value (design
  section 4; about 12 hours). After scope B. Scope D (over a Monte
  Carlo batch) follows C.

- Monte Carlo phase C: more dispersions and outcomes
  (`docs/developer/monte-carlo-plan.md` section 6; about 30 hours, each
  item with a spike first). In the owner's order (MC-36): maneuver
  execution errors of the Mission Sequence's burns, thruster force and
  misalignment, reaction-wheel friction and bias, propellant load and
  centre of mass (the atmospheric density is done); then outcomes from
  any recorded series; convergence and adding cases to a batch;
  percentile bands over time; other sampling designs.

- The sun-sensor copies of the Sun-heading estimate draw one seed
  (found while building decision SF-2). The copies in
  `fsw.build_css_sun_estimation` are not models of a task, so
  `seeds.assign_rng_seeds` does not reach them: a copy of a sensor
  without a fault keeps Basilisk's default seed, and noisy copies draw
  the same noise (audit E5 for these copies). A fix gives each copy its
  sensor's seed, as SF-2 does for a faulted sensor. A change of
  computation for a scenario with noisy sun sensors in the estimate
  (template 14 has none). About 1 hour with its records.

- A project file that holds everything, with Import and Export. The
  owner asked for it on 2026-11-29: "some kind of project file that
  contains everything and could be imported and exported". One file, for
  example `name.smsproj` (a ZIP archive), that a colleague opens on
  another computer and gets the same work:
  - its scenarios (the scenario files, at their schema version);
  - every file a scenario names: meshes, IDM-CIC models, the project
    configuration (named parameters), a local space-weather or MSFC
    file;
  - each scenario's change history, and the settings that the work
    needs (not the user's window layout);
  - a list of the plugins it uses, with their versions (not their code:
    a plugin is an installed package);
  - a manifest with each file's path in the project, its SHA-256 and
    the app and schema versions;
  - as an option, the results of the last run of each scenario.
  The installed reference data (SPICE kernels, gravity fields, Earth
  orientation) stays out, as in a reproduction bundle. Its SHA-256 goes
  in the manifest. The import says when this computer's copy differs.
  - **In the app:** File › Export Project... and File › Import
    Project...; also in the command palette. The import opens the
    project in a folder the user chooses. It checks every SHA-256 before
    it opens anything, and it migrates older scenarios as Open does. It
    lists what it found: missing plugins, other reference data. It never runs
    a `script_block` without the user's consent.
  - **On the command line:** `project export` and `project import`.
  - **Reuse:** the reproduction bundle's copying and manifest
    (`spacemissionstudio/reproduction.py`) and the safe archive
    reading of the import code (size and path limits).
  - Save As and Customize copy a scenario's own files already
    (`scenario_files.py`, SAF-1): use its list of files.
  - Records: a file-format entry in the ICD, a schema version for the
    manifest, decisions, the User Manual, a how-to page, and the
    feature-access page.
  - The owner's choices: the file extension (`.smsproj`); results in
    the file (off by default, a checkbox at export); several scenarios
    per project (the scenarios of one folder).
  About 20 hours.
  **Ready to start (the owner, 2026-11-30):** the owner confirmed the
  three defaults above and allowed Save As to copy a scenario's own
  files. That part is done (`scenario_files.py`, decisions SAF-1 to
  SAF-6): the export can use its list of files and its copy rules.

- Template 43's note on Save As (decision SAF-6). Its description says
  to give the mesh's full path, or import it again, after Save As in
  another folder. Save As now copies the mesh. The text is in the
  template file, so its two hashes (`tests/data/scenario_hashes.json`)
  and the scenario hash its runs record change. The owner decides.

## Done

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
