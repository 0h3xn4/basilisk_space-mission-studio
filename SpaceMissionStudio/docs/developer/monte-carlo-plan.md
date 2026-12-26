# Monte Carlo: plan (Step 0)

The owner's backlog item is "make the Monte Carlo features useful". The
owner accepted "Monte Carlo phase A" as the next item. This page defines
phase A, and phases B and C after it. It is Step 0 of the feature: an
investigation, a design and a plan. No code changed in this step.

- **Decisions:** `docs/DECISIONS.md`, section "Monte Carlo plan
  (2026-11-21)", decisions MC-1 to MC-10.
- **Backlog:** `BACKLOG.md`. Phases A, B and C are done, and so are the
  items that phase C left (decisions MC-54 to MC-57).
- **Base:** `develop` at `93eb298` (release 2.13.1), Basilisk 2.12.0
  from PyPI. Every Basilisk line cited below was read in the installed
  2.12.0 wheel (`Basilisk/utilities/MonteCarlo/`), not only in `../src`.

**Absolute rule.** Nothing outside `SpaceMissionStudio/` changes. The
plan uses Basilisk's Monte Carlo framework through its public API only:
`Controller`, `Dispersions`, `RetentionPolicy` and
`SimulationExecutor.applyModification`.

**Constants and models.** Every new number and every new statistical
method goes through the project's registry. Parameters are in
`spacemissionstudio/config/parameters.py`, model choices in
`spacemissionstudio/config/models.py`. The brief calls them
`settings.py` and `model_choices.py`; those files do not exist here.
Each method names its source. A value without a source is "TBD".

## 1. What exists

### 1.1 Inventory

| Layer | What it does | Where |
|---|---|---|
| Scenario schema | `MonteCarloConfig`: `enabled`, `num_runs` (default 10), `thread_count` (default 1), `verbose`, `dispersions`. No seed, no requirement, no outcome. | `schema/scenario.py:3028-3058` |
| Dispersions | `DispersionConfig`: spacecraft, quantity, kind, bounds, mean, std_deviation, element_spread, angle_std_deg. Seven quantities: `dry_mass_kg`, `attitude_sigma_bn`, `orbit_elements`, `inertia_kg_m2`, `angular_rate_bn_b`, `drag_coeff`, `srp_coeff`. | `schema/scenario.py:278-302`, `:2943-3010` |
| Limits (audit R4) | At most 100 000 runs and 256 processes; the batch uses one process per CPU at most. R2 and R3 of the same audit row are not about Monte Carlo (conditions, script consent). | `schema/scenario.py:3017-3024`; `HISTORY.md` "Limits on conditions, script consent and Monte Carlo" |
| Cross checks | A dispersion names a real spacecraft; inertia and rate need full attitude; Cd and Cr need drag or SRP and no facets. | `schema/scenario.py:3954-3970` |
| Engine | Wraps Basilisk's `Controller`. Each run builds the service with `initialize=False`, the controller applies the draws, then the run starts and flies the Mission Sequence or the set duration. | `engine/monte_carlo.py:399-439`, `:449-557` |
| Retained data | Each spacecraft's `r_BN_N` and `v_BN_N` only. | `engine/monte_carlo.py:442-446` |
| Seeds | `setShouldDisperseSeeds(True)`. Basilisk seeds NumPy and `random` with the run index times 10 before each run, then draws every model's `RNGSeed`. `sim_settings.seed` has no effect on a batch (SRelD K-24). | `engine/monte_carlo.py:524`, `:560-561`; Basilisk 2.12.0 `Controller.py:790`; `compliance/docs/SRelD.md:1115` |
| Summary | `batch_results.npz` and `.json` (format 1, pickle free): time grid (at most 2000 samples), r and v per run, the values each run drew, the failed run indices, the statistic. Kinds `orbit`, `thermal`, `operations`. | `engine/monte_carlo_results.py:60-72`, `:126-157`, `:214-266` |
| Statistics | Curvilinear radial, along-track and cross-track offsets from the runs' mean; their standard deviation (population or sample, the model `monte_carlo.spread_statistic`). Thermal and operations batches add "mean - 3 sigma" and "mean + 3 sigma" lines. | `engine/monte_carlo_results.py:274-296`, `:329-350`; `config/models.py:139-173`; `config/parameters.py:558-566` |
| Provenance | `archive.provenance.json`: versions, the scenario's hash, the nominal run's settings, the seed note, the models. | `engine/monte_carlo.py:573-601` |
| CLI | `monte-carlo SCENARIO --archive-dir --overwrite --allow-scripts`. Prints the 1-sigma at the end. Exit 3 when a run failed. No CSV, no seed, no run count override, no way to open an earlier batch. | `cli.py:567-608`, `:2487-2497` |
| API | `api.monte_carlo(scenario, archive_dir, ...)` returns the batch. It does not pass the file record to the provenance. | `api.py:185-199` |
| GUI: settings | Scenario tree › Monte Carlo: enabled, runs, "Thread count", the dispersion list and form. A new dispersion starts at the spacecraft's own value (audit 3.7). The starting attitude is in rad, the rest of the app uses deg. | `gui/monte_carlo_editor.py:85`, `:95`, `:246-255`, `:495-503` |
| GUI: run | The run mode "Monte Carlo" beside Run. The batch runs in a child process, with progress (finished cases) and cancel. | `gui/monte_carlo_process.py`; `gui/main_window.py:1904-1916` |
| GUI: results | Results › Monte Carlo: tiles (runs, failed, the three spreads at the end, the altitude range at the end), plots (per-run curves, spread), the Runs table (drawn values and the final offsets), Export table CSV with a provenance sidecar. | `gui/monte_carlo_results_widget.py:113`, `:196-239`, `:264-287` |
| Pre-run checks | One warning: more processes than CPUs. | `engine/scenario_checks.py:745-755` |
| Thermal Monte Carlo | Per spacecraft `thermal.monte_carlo`: runs, `seed` (default 1), case, dispersions by path. Seeded NumPy generator. Each node has `operating_c` and `survival_c` limits, but the batch does not count runs outside them. | `schema/thermal.py:112-113`, `:380-420`; `thermal/sweeps.py:188-227` |
| Operations robustness | `plan robustness --runs --seed ...`: a seeded batch of the plan, shown in the same view. | `cli.py:2606-2617`; `operations/robustness.py` |
| Templates | 09: dry mass, normal, 20 runs, 1 day. 25: orbit elements (normal) and drag coefficient (uniform), 20 runs, 3 days. 34: thermal Monte Carlo, 20 runs, seed 34. | `spacemissionstudio/scenarios/templates/` |
| Docs | User Manual section 10; how-to `docs/user-manual/monte-carlo.md`; `docs/models/monte-carlo-statistics.md`; `docs/reference/limitations.md:108-125`; `examples/monte_carlo_spread.py`. | as named |
| Tests | `tests/test_monte_carlo.py` (21 tests), `tests/test_monte_carlo_results.py` (9), `tests/gui/test_monte_carlo_editor.py` (15), `tests/gui/test_monte_carlo_results_widget.py` (8). The golden files run a 2-run batch of 0.05 days for templates 09 and 25 and keep `final_spread`, `run_table` and `summary_lines`. | `tests/golden_capture.py:124-125`, `:310-327` |
| Run time | The example's 20 runs of template 25 (3 days) took 126 s in the documentation audit; the how-to says 2 to 3 minutes. | `docs/DOCS_AUDIT.md:196`; `docs/user-manual/monte-carlo.md` |

### 1.2 What is good and stays

- The draws are made by Basilisk's own dispersion classes. The app's
  subclasses only fix two known traps (dry mass plus propellant, rate
  added to the nominal rate).
- Every run flies what `run` flies (Mission Sequence included, audit H1).
- The summary never unpickles a file it did not write (S-04).
- The orbit spread is curvilinear, so a large along-track spread does not
  show up as a false radial one.
- Cancel keeps the finished cases. A reused folder never shows an older
  batch as the new one (M10).
- The statistic is a declared model with a source, and a batch keeps the
  one it was run with.

## 2. An engineer's walk-through, on paper

The task: a 3-day LEO case like template 25. The engineer wants to know
three things. Does the spacecraft stay above an altitude and meet a link
and a battery requirement? With what confidence? Why do some runs not
meet them?

| Step | What the engineer can do today | Evidence | Gap |
|---|---|---|---|
| Disperse the initial state | Yes: orbital elements (normal or uniform per element), starting attitude (uniform Euler angles, in rad), starting body rate. | `schema/scenario.py:292-302` | The attitude unit (rad) differs from the rest of the GUI (deg): `gui/monte_carlo_editor.py:85`. |
| Disperse mass properties | Dry mass, inertia (diagonal plus a small rotation). | same | No centre-of-mass offset, no propellant load. Dry mass, Cd and Cr are absolute values: when the user edits the spacecraft's mass, the dispersion does not follow it, and no check warns (`engine/scenario_checks.py:745-755` has only the process check). |
| Disperse actuator errors | No. | `DISPERSION_QUANTITIES`, `schema/scenario.py:292` | No maneuver execution error, no thruster magnitude or misalignment, no reaction-wheel friction or bias. Sensor noise differs per run only through the dispersed `RNGSeed`s. |
| Disperse drag | The drag coefficient, for a spacecraft without facets. | `schema/scenario.py:3965-3967` | No density or solar-activity dispersion. A faceted spacecraft (the 3D-model templates) cannot disperse drag at all. |
| Run N cases | Yes, in parallel processes, with progress and cancel. | `engine/monte_carlo.py:520-546` | The default is one process (`schema/scenario.py:3038`); the field is called "Thread count" but means processes (`gui/monte_carlo_editor.py:503`). The CLI cannot change N or the processes without editing the file. |
| See which cases fail a requirement | No. "Failed" means only "the run raised an error". | `engine/monte_carlo_results.py:79-107` | No requirement exists in the schema. Each run's `ResultSet` is built and thrown away (`engine/monte_carlo.py:437-439`): no per-run altitude minimum, link margin, battery charge, delta-V. |
| Know why a run crashed | Partly: Basilisk prints the traceback to the child's stdout. | Basilisk 2.12.0 `Controller.py:894-897` | The summary drops a failed run's drawn values (`engine/monte_carlo.py:682-683`, `:692-694`), so the Runs table cannot show what it drew. A `TypeError` inside a run makes Basilisk call the execution function again with two arguments (`Controller.py:865-867`); that call fails at once, so the log shows a second, misleading error after the first. |
| Get percentiles and a confidence on a probability | No. One statistic: the 1-sigma at the end. Thermal and operations add "mean ± 3 sigma" lines, which suggest a normal distribution that nothing checks. | `engine/monte_carlo_results.py:291-296`, `:337-339`, `:348-350` | No percentile, no exceedance count, no confidence bound. The orbit tiles show the end only, not the largest spread during the run. |
| Find which inputs drive a result | Only by sorting the Runs table by hand. | `gui/monte_carlo_results_widget.py:113` | No correlation or sensitivity measure, no scatter plot. |
| Reproduce one case | No. `run<N>.json` holds that case's draws and seeds, but nothing reads it back. Basilisk's `reRunCases` keeps no data. | Basilisk 2.12.0 `Controller.py:333-379` | The user cannot open case 7 as a normal run with every series, events and the Overview. |
| Compare against a requirement | No (see above). | | |
| Export a report | The Runs table as CSV, with the batch's provenance beside it (GUI only). | `gui/monte_carlo_results_widget.py:264-287` | No CSV from the CLI. No report of the batch (settings, draws, statistics, failures, provenance). |
| Trust what is shown | Partly. | | Two batches of one scenario draw the same samples (K-24; `docs/reference/limitations.md:120-122`). An opened batch is not checked against the open scenario's hash, although `archive.provenance.json` has it (`engine/monte_carlo.py:590`). |
| Thermal Monte Carlo | Seeded, reproducible, in the same view. | `thermal/sweeps.py:188-227` | The node limits exist (`schema/thermal.py:112-113`), but the batch does not say how many runs leave them. |

## 3. Gaps, ranked

Value: what a user gains (H high, M medium, L low). Cost: realistic
hours for this project, with tests and the records CLAUDE.md asks for
(decisions, CHANGELOG, user manual and `sync_help.py`, ICD, test
specifications).

| # | Gap | Evidence | Value | Cost [h] | Phase |
|---|---|---|---|---|---|
| G1 | No per-run outcomes other than position and velocity. | `engine/monte_carlo.py:437-446` | H | 3 | A1 |
| G2 | No requirement, no pass or fail per run, no probability with a confidence bound. | `schema/scenario.py:3028-3058` | H | 4.5 | A2 |
| G3 | A case cannot be reproduced and opened as a normal run. | §2 "Reproduce one case" | H | 3 | A3 |
| G4 | A crashed run's draws are dropped from the summary. | `engine/monte_carlo.py:682-694` | M | 1 | A4 |
| G5 | No sensitivity (which input drives an outcome). | §2 | H | 3 | B2 |
| G6 | One statistic only; no percentiles; "± 3 sigma" lines assume a normal distribution. | `engine/monte_carlo_results.py:291-350` | M | 2.5 | B3 |
| G7 | Two batches of one scenario draw the same samples; `sim_settings.seed` has no effect (K-24). | `Controller.py:790` | M | 2 | B1 |
| G8 | Thermal Monte Carlo does not count runs outside the node limits. | `schema/thermal.py:112-113` | M | 2 | B4 |
| G9 | No batch report; no CSV or summary from the CLI; no CLI overrides of runs and processes. | `cli.py:567-608` | M | 4.5 | B5, B7 |
| G10 | Absolute dispersion values do not follow an edit of the nominal; an opened batch is not checked against the scenario. | §2 | M | 1.5 | B6 |
| G11 | Few dispersions: no maneuver execution error, thruster, wheel, density, propellant load, centre of mass. | `schema/scenario.py:292` | H | 8 to 12 | C1 |
| G12 | Outcomes only from the run summary's figures; no user-chosen outcome (pointing error, wheel speed). | `engine/run_summary.py:22-43` | M | 4 | C2 |
| G13 | No convergence view; a batch cannot be extended with more cases. | — | M | 4 (with a spike) | C3 |
| G14 | No percentile bands over time for retained series. | `engine/monte_carlo_results.py:329-350` | L | 3 | C4 |
| G15 | Small labels: "Thread count" for processes; the "Failed" tile lists every index as text; the attitude in rad. | `gui/monte_carlo_editor.py:85`, `:503`; `gui/monte_carlo_results_widget.py:234` | L | 1 | B8 |
| G16 | No other sampling than simple random sampling (no Latin hypercube). | `Controller.py:790` | L | 10 (with a spike) | C5 |

Not a gap: speed. A case costs about 6 s for 3 days of template 25
(126 s for 20 cases, `docs/DOCS_AUDIT.md:196`). The batch runs one
process for each CPU when the user asks. The default of one process is a
usability point (G15, B8), not a speed problem of the engine.

## 4. Phase A: outcomes, requirements, reproduce a case

**Goal:** after phase A the engineer can do these things:

- state a requirement and see how many runs meet it;
- read the probability of not meeting it, with an exact upper bound at
  a confidence that the engineer chose;
- see what a failed or crashed run drew;
- open any case as a normal run.

**Size:** about 11.5 hours, in two pull requests:

| PR | Items | Hours |
|---|---|---|
| A-1 | A1 outcomes, A4 draws of crashed runs, A2 requirements | 8.5 |
| A-2 | A3 reproduce one case | 3 |

Commits name `SRS-F-13` (Monte Carlo dispersions,
`compliance/docs/SRS.md:162`).

### A1. Per-run outcomes (3 h)

**What.** Each run computes its headline figures, the same as
**Results › Overview** for a single run
(`engine/run_summary.overview_figures`):

- run length, delta-V, propellant used, mean semi-major axis change;
- lowest link margin, lowest battery charge;
- passes, contact time, eclipses, eclipse time, data downlinked;
- lowest and highest altitude, orbital period.

A figure appears only when the run recorded its source, as for a single
run.

**How.**
- `_execute_sim` keeps the `ResultSet` that `service.run()` or
  `MissionEngine.run()` returns (today it is dropped,
  `engine/monte_carlo.py:437-439`). It stores the figures' keys, values
  and units on the sim object.
- A module-level retention function, added with
  `RetentionPolicy.addRetentionFunction` (Basilisk 2.12.0
  `RetentionPolicy.py:250-258`, called at `:372-374`), returns them.
  Basilisk puts them in the run's retained `custom` data, in the same
  `run<N>.data` file the app already reads back (S-04 unchanged).
- `collect_batch` reads them. `MonteCarloBatch` gets `outcomes` (one
  dict per successful run) and `outcome_units`.
- The altitude can be constant. The figure is then "altitude", not
  "lowest altitude" and "highest altitude"
  (`engine/run_summary.py:376-383`). The outcome then keeps its value as
  both lowest and highest. So every run has the same keys.
- The summary JSON gains the optional keys `outcomes` and
  `outcome_units` (MC-3: format stays 1).
- GUI: the Runs table gets one column per outcome, after the drawn
  values; units in the headers. CSV export follows the table.
- CLI: `monte-carlo` prints, per outcome, the lowest and the highest
  value over the runs (a short table, not a sentence).
- `run_table(batch)` keeps its default columns: a new argument
  (`outcomes=True`) adds them. The golden files call the default.

**File format.** Summary JSON: two optional keys. No scenario change.

**Acceptance.**
- Take a 2-run batch of template 25 (0.05 days). Each run has the same
  figures as `run_summary.overview_figures` of a plain run with that
  case's draws (A3 makes that run).
- An older summary without `outcomes` still opens; the Runs table has no
  outcome columns then.
- The golden files are byte-identical.
- The extra time per case is measured on template 25 and recorded in
  HISTORY (no target number is invented; see risk R4).

**Tests.** `tests/test_monte_carlo.py`: outcomes present for every
successful run, keys and units; `tests/test_monte_carlo_results.py`:
save and load round trip with and without outcomes, `run_table` default
unchanged; `tests/gui/test_monte_carlo_results_widget.py`: outcome
columns and CSV.

### A2. Requirements and the probability of not meeting them (4.5 h)

**What.** The scenario can state requirements on the outcomes. For each
requirement the batch shows:

- the runs evaluated, and the runs that do not meet it;
- the estimated probability of not meeting it (k/N);
- an exact one-sided upper bound on that probability, at the confidence
  that the user gave.

The user can also give an allowed probability. Then the batch shows a
verdict: "met" when the upper bound is at or below it, else "not shown".

**Schema** (`MonteCarloRequirementConfig`, in
`monte_carlo.requirements`, a list):

| Field | Type | Meaning |
|---|---|---|
| `name` | text | The requirement's label, unique in the list (for example "R-ALT-01"). |
| `spacecraft` | text | A spacecraft of the scenario. |
| `outcome` | text | An outcome key of A1 (`lowest_altitude`, `lowest_battery_charge`, ...). The schema keeps the list and each unit (`MONTE_CARLO_OUTCOMES`), in step with `engine/run_summary.py` (a test checks it). |
| `at_least` or `at_most` | number | The limit, in the outcome's unit. Exactly one of the two. |
| `confidence` | number in (0, 1) | The confidence of the bound. Required; no default in the code (MC-5). |
| `max_probability` | number in [0, 1), optional | The allowed probability of not meeting the requirement. |

**Statistics** (MC-5). With N evaluated runs and k runs that do not
meet the requirement:
- the estimate is k/N;
- the bound is the one-sided Clopper-Pearson upper limit. It is the
  probability p at which the binomial probability of k or fewer failures
  in N runs equals 1 - C.

  Source: C. J. Clopper and E. S.
  Pearson; "The use of confidence or fiducial limits illustrated in the
  case of the binomial"; Biometrika 26(4), 1934, pp. 404-413. It is
  computed by bisection on the binomial sum (`math.lgamma`, no table, no
  SciPy). For k = 0 it equals 1 - (1 - C)^(1/N), which a test checks.
- The method is registered as a model choice,
  `monte_carlo.probability_bound`, with one model, `clopper_pearson`
  (`config/models.py`), so a later model can be added.

**Crashed runs** (MC-6). A run that raised an error has no outcome. It
counts as not meeting every requirement, and the table shows how many of
the k are crashed runs. This is the conservative reading; question Q1
asks the owner.

**Missing outcomes.** A successful run without the outcome (the run did
not record its source) is "not evaluated" and is shown in its own
column; it is not in N.

**GUI.**
- Scenario tree › Monte Carlo: a "Requirements" list under the
  dispersions, with the same list-and-form pattern
  (`gui/monte_carlo_editor.py`). The outcome is a combo box of the
  outcome labels with units.
- **Results › Monte Carlo**: a "Requirements" tab, a `DataTable`. Its
  columns: requirement, limit with unit, evaluated, not met (of which
  crashed), estimate, upper bound at C, allowed, verdict (icon and text,
  never colour alone). A tile "Requirements met: m of r" when any has an
  allowed probability.
- Runs table: a column "Meets all requirements" (yes, no, not
  evaluated).

**CLI.** `monte-carlo` prints the requirements table. The exit code is 5
(ICD-02 "the command ran and its check did not pass") when a requirement
with `max_probability` is not shown met; 3 (a run failed) still comes
first (MC-10).

**File format.**
- Scenario schema 5 to 6: the optional `monte_carlo.requirements` list.
  The migration only sets the version, as B-01 did for 5 (commit
  `9bc3937`). The templates' `schema_version` line changes;
  `tests/data/scenario_hashes.json` is recorded again;
  `docs/changes.md` says why; the golden outputs do not change.
- Summary JSON: the optional key `requirements` (the definitions the
  batch was run with), so an opened batch reads the same later, as
  `spread_statistic` does. The verdicts are computed when the batch is
  read, from the stored outcomes.

**Acceptance.**
- A version 5 file opens unchanged and records no migrated value.
- A message that names the field refuses a requirement with one of
  these: an unknown spacecraft or outcome; both or neither of
  `at_least` and `at_most`; a confidence outside (0, 1).
- The bound for (k, N, C) matches the closed form for k = 0, is
  monotonic in k and C, and equals 1 for k = N.
- A batch with a crashed run counts it in k and shows it apart.
- Golden files byte-identical (templates 09 and 25 have no
  requirement).

**Tests.** `tests/test_scenario_schema.py` (fields, validation,
migration 5 to 6); a new `tests/test_monte_carlo_requirements.py`
(evaluation, bound, crashed and not-evaluated runs, the summary round
trip); `tests/test_model_registry.py` (the new model);
`tests/test_cli.py` (exit codes 0, 3 and 5);
`tests/gui/test_monte_carlo_editor.py` and
`tests/gui/test_monte_carlo_results_widget.py` (form round trip, the
Requirements tab, an empty state with its action).

### A3. Reproduce one case (3 h)

**What.** Any case of a batch, successful or crashed, runs again as a
normal run. It opens in **Results** with every series, the events and
the **Overview**. A crashed case shows its error in full.

**How** (MC-7).
- `engine.monte_carlo.replay_case(scenario, archive_dir, case,
  allow_scripts)`: build the run as `_create_sim` does, read
  `run<case>.json` (JSON, written by Basilisk before the case ran; never
  the pickles), apply each entry in the file's order with Basilisk's
  `SimulationExecutor.applyModification` (2.12.0
  `Controller.py:1076`; the same call the controller makes), then
  `SimulationService.initialize()` and the run or the Mission Sequence.
  It returns the `ResultSet`.
- It refuses when the scenario's hash differs from the batch's
  (`archive.provenance.json`, `scenario_sha256`), naming both (Q3).
- The run's provenance gets `monte_carlo_case`: the batch folder, the
  case number and the batch's scenario hash.
- GUI: "Run this case" on the Runs table (button and context menu,
  shortcut in the tooltip). It runs in the normal run worker (no
  `Controller`, so the signal limit of `gui/monte_carlo_process.py` does
  not apply) and opens like any run.
- CLI: `monte-carlo SCENARIO --archive-dir DIR --case N [--out-dir D]`
  runs that case only and writes what `run --out-dir` writes.
- API: `api.monte_carlo_case(scenario, archive_dir, case)`.

**File format.** CLI flag `--case`; the run record's new
`monte_carlo_case` key. No scenario change.

**Acceptance.**
- Take a 2-run batch of template 25 (0.05 days). The position of the
  replayed case agrees with the batch summary at every kept sample to
  1e-6 m. This is true for both cases (`thread_count` 1 and 2).
- A changed scenario is refused with both hashes in the message.
- A crashed case (forced in a test) raises its own error.

**Tests.** `tests/test_monte_carlo.py` (replay equals the batch, hash
refusal, missing case file); `tests/test_cli.py` (`--case`);
`tests/test_api.py`; `tests/gui/test_monte_carlo_results_widget.py`
(the action is there, disabled without a selection).

### A4. Draws of crashed runs (1 h)

**What.** `collect_batch` also reads `run<N>.json` of each crashed or
unfinished run (JSON, safe) and keeps its drawn values as
`failed_drawn`. The Runs table lists those runs with their draws and the
status "crashed", outcomes empty. A cancelled batch's unfinished cases
stay out (they did not fail).

**File format.** Summary JSON: the optional key `failed_drawn`.

**Acceptance and tests.** A forced crash in a 2-run batch shows its
draws in the table and the CSV (`tests/test_monte_carlo.py`,
`tests/gui/test_monte_carlo_results_widget.py`); `run_table`'s default
output is unchanged.

### Phase A records

- `docs/DECISIONS.md` (the MC section, updated with what was built);
- CHANGELOG "Unreleased";
- User Manual section 10 and the how-to (then `scripts/sync_help.py`);
- `docs/models/monte-carlo-statistics.md` (the bound);
- the outputs of `scripts/build_field_help.py` and
  `scripts/build_config_defaults.py`;
- the ICD (scenario fields, CLI, ICD-02);
- `compliance/tools/build_test_specs.py`;
- HISTORY.

## 5. Phase B: insight and trust (about 18 hours)

| Item | What | Acceptance | Hours |
|---|---|---|---|
| B1 Batch seed (K-24) | Optional `monte_carlo.seed`. Empty: today's draws (golden files unchanged). Set: the creation function reseeds NumPy and `random` from the seed and the value Basilisk's own seeding gives that run, before the service is built. Recorded in the provenance. | Two seeds give different draws; one seed gives the same draws twice; no seed gives today's draws; replay (A3) still matches. | 2 |
| B2 Sensitivity | Rank correlation of each drawn value with each outcome, a table sorted by its size, a scatter plot of the selected pair. Model choice `monte_carlo.sensitivity_measure`: `spearman` (C. Spearman, "The proof and measurement of association between two things", American Journal of Psychology 15(1), 1904, pp. 72-101) and `pearson`. NumPy only, ties ranked by their mean rank. | Known monotonic and unrelated inputs give values near +1, -1 and 0 in a synthetic test; the plot follows the theme. | 3 |
| B3 Outcome statistics | Per outcome: minimum, percentiles, maximum, and the empirical distribution as a step plot. Percentile method as a model choice `monte_carlo.percentile_method`, first model NumPy's default `linear` (R. J. Hyndman and Y. Fan, "Sample quantiles in statistical packages", The American Statistician 50(4), 1996, pp. 361-365, definition 7). Which percentiles to show is a parameter with a value from the owner (TBD). The "mean ± 3 sigma" lines of the thermal and operations batches get a label that says what they are, or give way to percentile lines (Q8). | Percentiles equal `numpy.percentile` with the chosen method; the step plot ends at 1. | 2.5 |
| B4 Thermal against node limits | For each node with limits, the runs that leave the operating and the survival range, the estimate and the A2 bound at a confidence the user gives in `thermal.monte_carlo`. | A synthetic batch with known exceedances gives the expected counts. | 2 |
| B5 Batch report | "Export report..." and `monte-carlo --report FILE`: JSON (and Markdown) with the settings, the dispersions, the requirements and verdicts, the outcome statistics, the sensitivity, the crashed cases and the provenance. | The report's numbers equal the view's; a test reads it back. | 3 |
| B6 Trust checks | A finding when a dispersion's mean or bounds do not contain the spacecraft's nominal value (dry mass, Cd, Cr). Opening a batch whose scenario hash differs from the open scenario says so. | Both shown in tests; no false finding on the templates. | 1.5 |
| B7 CLI | `monte-carlo --summarize DIR` (print and write the Runs CSV of an earlier batch), `--runs N`, `--processes N` (they override the file for this batch and are recorded in the provenance). | Tests for each flag; the file is not changed. | 1.5 |
| B8 Small fixes | "Thread count" becomes "Processes"; the "Failed" tile shows a count, the indices go to the table; the starting attitude in deg in the form (the file keeps rad, the form converts). | GUI tests; `docs/ui/TEST_CHANGES.md` if a test reaches a widget another way. | 1 |
| B9 A template | A requirement on template 25, or a new template 37 that shows the phase A and B features (Q7). | Golden files: as the owner decides. | 1 |

**File format in phase B.** Scenario: `monte_carlo.seed` (optional) and
the thermal Monte Carlo's `confidence` (optional). They need one schema
step, 6 to 7, version only. The owner can also fold B1 into phase A's
step (Q2).

Summary JSON: optional `seed`. A new report file (`kind:
monte_carlo_report`). CLI: `--summarize`, `--report`, `--runs`,
`--processes`. Parameters and models: `monte_carlo.sensitivity_measure`,
`monte_carlo.percentile_method`, the percentiles shown.

## 6. Phase C: more dispersions and outcomes (about 30 hours, each with a spike)

| Item | What | Hours |
|---|---|---|
| C1 More dispersions | Maneuver execution errors of the Mission Sequence's impulsive and Lambert burns (magnitude and direction), thruster force and misalignment, reaction-wheel friction and bias, propellant load, centre-of-mass offset, atmospheric density (a scale on the density or on F10.7 and Ap). Each mapped to a path or a setting that Basilisk 2.12.0 and the app's own models provide, checked by reading the code first. Maneuver errors need the Mission Sequence to draw them, as the Controller cannot reach a command. | 8 to 12 |
| C2 Custom outcomes | `monte_carlo.outcomes`: any recorded series of a spacecraft with a reduction (minimum, maximum, maximum of the magnitude, final, mean), for example the largest pointing error or wheel speed. Usable in requirements. | 4 |
| C3 Convergence and more cases | The running estimate and bound against the number of runs; "add M cases" to a batch. Basilisk numbers the cases from 0, so adding cases needs a spike (`runInitialConditions`, `Controller.py:381`, or a second batch merged by case number). | 4 |
| C4 Envelopes over time | Percentile bands of a retained series over time (the thermal and operations batches first). | 3 |
| C5 Other sampling | Latin hypercube or other stratified designs. The app would draw the values and give them to Basilisk as initial conditions. Needs a spike; value only for expensive runs. | 10 |

**File format in phase C.** New dispersion quantities and
`monte_carlo.outcomes` in the scenario (a schema step: an older version
refuses an unknown quantity). The summary NPZ may hold per-run reduced
series. Each with its own decisions.

### 6.1 C1 density spike (2026-11-24)

The first item of C1, by the owner's order (Q6, MC-36). The spike read
the code of the app and of the installed Basilisk 2.12.0 wheel before
any design. Decisions: MC-37 to MC-40.

**How the app sets the atmosphere** (`engine/service.py`, "Phase 4:
atmospheric drag"). A run with drag (`enable_drag` on a spacecraft)
builds one atmosphere module for every spacecraft with drag. The module
comes from `space_weather.atmosphere_model`:

| Model | Basilisk module | Inputs |
|---|---|---|
| `nrlmsise00` (default) | `msisAtmosphere.MsisAtmosphere` | 23 space-weather messages from `spaceWeatherData`, filled from the real CelesTrak and MSFC files (`engine/spaceweather.py`) |
| `exponential` | `exponentialAtmosphere.ExponentialAtmosphere` | `baseDensity` and `scaleHeight` from `simSetPlanetEnvironment.exponentialAtmosphere(..., "earth")` |
| `tabular` | `tabularAtmosphere.TabularAtmosphere` | `altList`, `rhoList`, `tempList` from one of Basilisk's published tables (`engine/atmosphere_tables.py`) |

Each spacecraft with drag gets a geodetic proxy state
(`engine/geodetic_atmosphere.py`, a Python `SysModel` at priority 395).
Then the model (390) writes `envOutMsgs[i]` (`AtmoPropsMsg`:
`neutralDensity`, `localTemp`). The drag effector reads it through
`atmoDensInMsg` (priority 100).

The sphere drag
(`dragDynamicEffector`) and the facet drag (`facetDragDynamicEffector`)
both read it. With `model_analyses.surface_exposure`, a recorder keeps
the same message for the atomic-oxygen fluence. Drag is Earth only.

**What Basilisk 2.12.0 offers for a scale.**
- `AtmosphereBase` has no density scale.
- `ExponentialAtmosphere.baseDensity` and `TabularAtmosphere.rhoList`
  scale the density exactly, but only for their own model.
- `MsisAtmosphere` has no density parameter. It reads F10.7 and Ap from
  the space-weather messages.
- `DragDynamicEffector.densityCorrection` multiplies the density, but it
  is a state of the dynamics (`densityCorrectionStateName`, for a
  stochastic integrator), not a parameter. The facet drag has none.

**How a dispersion reaches Basilisk** (`engine/monte_carlo.py`). The
Controller sets a path of attributes, indices and zero-argument calls
on the sim object. The creation function attaches one accessor per
spacecraft (`get_spacecraft_<name>()`, `get_drag_<name>()`,
`get_srp_<name>()`), and `_QUANTITY_PATHS` names the attribute after
it. `schema.scenario.DISPERSION_QUANTITIES` and
`DISPERSION_KINDS_BY_QUANTITY` list what the schema accepts; the
cross checks in `Scenario.validate` refuse a dispersion that cannot act
(for example `drag_coeff` without drag). `_drawn_values` reads each
run's `run<N>.json` back into labelled values for the summary, the Runs
table, its CSV and the report.

**The options.**

| Option | Exponential | NRLMSISE-00 | Tabular | Verdict |
|---|---|---|---|---|
| A module parameter (`baseDensity`, `rhoList`) | exact | none | exact | refuses the default model |
| A scaled table | no | no | exact | one model only |
| Scaled F10.7 and Ap | no effect | changes the density, not by a fixed factor (non-linear, altitude dependent) | no effect | not a density scale; it makes synthetic space weather, which the user requirement "real data only" forbids |
| The drag coefficient as a proxy | same force on the sphere | same | same | a proxy: it is not the density, it multiplies with a Cd dispersion, it does not reach the facets' coefficients or the atomic-oxygen recorder |
| A scale on the density message, between the model and the drag | exact | exact | exact | **chosen** (MC-37) |

**The chosen design.** A Python `SysModel`, `engine/density_scale.py`
(priority 385, after the model, before the drag), reads each `envOutMsgs[i]`
and writes a copy with `neutralDensity` times `scale` (no unit). The
drag effectors, and the atomic-oxygen recorder, read the copy. The
service builds it only for a Monte Carlo run whose scenario has the new
quantity `density_scale`; every other run is built as before. The
Controller's path is `get_density_scale().scale`. No change to Basilisk.

**Measured here** (template 25, Linux container).
- Over 0.05 day at 400 km (NRLMSISE-00), the run at scale 2 is
  18.36 m from the run without drag (scale 0). The run at scale 1 is
  9.18 m from it: a ratio of 2.00001.
- For each model, the density that drag reads is the model's times the
  scale, to the last bit, at every step; at scale 1 the run is
  identical to a run built without the module.
- A 0.5-day run took 0.80 and 0.81 s with the module and 0.73 and
  0.75 s without it: about 0.06 s, or 8 %, more. These are the second
  and third of three runs each; the first includes the start-up. A batch without
  the quantity does not build the module.

### 6.2 C1 maneuver execution error spike (2026-12-07)

The second item of C1 by the owner's order (MC-36). The spike read the
code of the app and of the installed Basilisk 2.12.0 wheel before any
design. Decisions: MC-42 to MC-44.

**How the Mission Sequence burns** (`engine/mission_engine.py`). A
`maneuver` reads the hub's position and velocity state objects. It turns
`delta_v_m_s` into the inertial frame (from inertial, VNB or RTN). Then
it adds that delta-V to the velocity state.

A `lambert_transfer` solves
the delta-V from the true state in a small separate simulation
(`lambertPlanner`, `lambertSolver`, `lambertValidator`). It sets the
velocity the same way. Both burn at once, between two
`propagate` commands. A burn can be in an `if` or a `while`, so a run can
execute a different number of burns.

**What the Controller can reach.** `Controller.SimulationExecutor`
(Basilisk 2.12.0) first calls the creation function. Then it draws the
`RNGSeed` of each model in a task that has one
(`random.randint(0, 2**32 - 1)`). Then it draws each dispersion
(`generateString`) in the order they were added. It writes all draws to
`run<N>.json`.

It sets each one on the simulation object through a path
of attributes, indices and zero-argument calls (`applyModification`).
It sets the values once, before the execution function starts.

A command of the Mission Sequence
is not on that path, and the number of burns is not known before the
run.

**The options.**

| Option | Per burn | Loops | In `run<N>.json` | Verdict |
|---|---|---|---|---|
| The Controller draws one error per spacecraft, the same for each burn | no | yes | yes | a fixed bias only, not an execution error |
| The Controller draws an error for each burn command of the file | yes | no: a burn in a `while` runs several times | yes | breaks on loops |
| The Controller draws a seed per run; the Mission Sequence draws each executed burn's error from it | yes | yes | the seed | **chosen** (MC-42) |
| A model with `RNGSeed` in a task, seeded by `setShouldDisperseSeeds` | yes | yes | the seed | one more seed among the models' seeds moves the seeds of the models drawn after it, so adding the error would change the other draws of the batch |

**The chosen design.** `engine/burn_errors.py`: one `BurnErrors` per
spacecraft with a burn error, attached as `sim.get_burn_errors_<name>()`
and as `service.burn_errors`. The Controller draws `magnitude_seed` and
`direction_seed` with `_BurnErrorSeed` (one `random.randint`, as a
model's `RNGSeed`). `MissionEngine` passes each burn's inertial delta-V
through `executed_delta_v`, which asks the spacecraft's `BurnErrors`, when
there is one, for the next draw. Each executed burn is recorded; the
retention function keeps the drawn errors with the outcomes, and the
batch summary shows them as drawn values. No change to Basilisk.

**Measured here** (Linux container, tests in `tests/test_monte_carlo.py`).
- The magnitude error of one batch can only be +10 %. Its run agrees
  with a plain run with an 11 m/s burn in place of 10 m/s to 1e-6 m at
  every kept sample. Without the error the two runs are 59.8 m apart
  after a minute.
- A Lambert transfer with +10 % and a direction error executes 1.1 times
  the solved delta-V, turned by the recorded angle.
- The same batch seed gives the same errors and positions; another seed
  gives other errors; each case runs again to 1e-6 m.

### 6.3 C1 thruster force and misalignment spike (2026-12-07)

The third item of C1 (MC-36), backlog item MC-C1b. Decision: MC-45.

**How the app builds thrusters** (`engine/service.py`, `engine/fsw.py`
`build_thrusters`). A spacecraft with `thruster` actuators and a flight
software mode gets one `ThrusterDynamicEffector`. Without reaction
wheels, the thrusters control the attitude (`thrForceMapping`,
`thrFiringSchmitt`); with wheels, they fly only with `momentum_dumping`.
`simIncludeThruster.thrusterFactory` makes one `THRSimConfig` per
actuator, in actuator order, and `addToSpacecraft` adds them to the
effector. The flight software's `THRArrayConfigMsg` is a copy, made from
the factory at build time.

**The Basilisk 2.12.0 path.** The effector keeps `thrusterData`, a
vector of `shared_ptr<THRSimConfig>`: the factory's own objects, not
copies. The Controller sets
`get_thrusters_<name>().thrusterData[i].MaxThrust` and `.thrDir_B`
before the run. So these are the values that fly (checked: a value set through the Controller's path reads back from
the effector and from the factory). In `ComputeForceTorque` the force of
thruster i is `MaxThrust * ThrustFactor * thrustBlowDownFactor * (1 +
thrusterMagDisp)` along `thrDir_B`; the mass flow of the fuel tank
(`computeStateContribution`) is `MaxThrust * ... / (g0 * steadyIsp)`,
without `thrusterMagDisp`.

**The options.**

| Option | Force | Mass flow | Verdict |
|---|---|---|---|
| `thrusterMagDisp` (Basilisk's own field) | scaled | not scaled: the specific impulse changes with the error | rejected: a thrust error with a free gain of propellant |
| `MaxThrust` times `1 + e / 100` | scaled | scaled: the specific impulse is kept | **chosen** |
| `NormalThrusterUnitDirectionVectorDispersion` for the direction | turned | — | rejected: its turn axis comes from `np.random.random(3)`, the positive octant only |
| The nominal direction turned about the two axes across it | turned | — | **chosen**, as the burn direction error (MC-42) |

A thruster with `thrBlowDownCoeff` has a thrust from the tank pressure:
`thrustBlowDownFactor` is that thrust over `MaxThrust`, so a scaled
`MaxThrust` cancels out. Such a thruster is refused for a force error.

### 6.4 C1 reaction-wheel friction and bias spike (2026-12-07)

The fourth item of C1 (MC-36), backlog item MC-C1c. Decision: MC-46.

**How the app builds wheels** (`engine/fsw.py` `build_reaction_wheels`).
A spacecraft with `reaction_wheel` actuators and a flight software mode
gets one `ReactionWheelStateEffector`, built by
`simIncludeRW.rwFactory`, wheels in actuator order. `rwMotorTorque` turns
the control torque into one torque per wheel (`ArrayMotorTorqueMsg`) and
the effector reads it at `rwMotorCmdInMsg`; with magnetic momentum
management, `mtbMomentumManagement` writes that command instead.

**The friction path.** `RWConfigPayload` has `fCoulomb` [N*m],
`fStatic`, `betaStatic` and `cViscous`. The effector keeps
`ReactionWheelData`, a vector of `shared_ptr<RWConfigPayload>`: the
factory's own objects. The Controller's path
`get_wheels_<name>().ReactionWheelData[i].fCoulomb` sets the value that
flies (checked by a script, as for the thrusters). The flight software's
`RWArrayConfigMsg` holds no friction.

**The bias path.** `RWConfigPayload` has no bias on the motor torque. A
small Python module, `engine/wheel_torque_bias.py`, runs at priority 21,
immediately before the wheel effector at 20. It reads the command and
writes a copy with a constant torque added per wheel. The effector reads
the copy.

In a step, the effector runs before the flight software. So it
read the command of the previous step before, and it reads that command
plus the bias now: the timing does not change.

A first version changed
the reader's payload in place: the reader returns the command message's
own payload, so the flight software's command itself became biased. The
module now writes a new payload; a test checks that the command stays
unbiased.

**What is not dispersed.** The static (Stribeck) and the viscous
friction: the Coulomb friction is the term every wheel has, and the other
two are zero in every template.

### 6.5 C1 propellant load and centre of mass spike (2026-12-07)

The fifth and last item of C1 (MC-36), backlog item MC-C1d. Decision:
MC-47.

**The tank's mass.** `engine/fsw.py` `build_fuel_tank` builds
Basilisk's `fuelTank.FuelTank` only for a spacecraft with a `fuel_tank`
whose thrusters fly. Its `FuelTankModelUniformBurn` has the configured
load as `propMassInit`. The tank registers its mass state from
`propMassInit` when the run starts. So a value that the Controller sets
before the run is the starting load. `FuelTank` has no accessor for its
model, and a SWIG proxy takes no new attribute.

So `build_fuel_tank`
gives the model to the caller (`models=`), and the service keeps it on
the handle of the spacecraft. The station-keeping and
constant-thrust propellant is a number in the app's own controllers
(`engine/orbit_maintenance`), not a Basilisk tank; it is not dispersed.

**The hub's centre of mass.** The service sets `hub.r_BcB_B` from
`center_of_mass_b_m`. The Controller sets the same attribute before the
run. The flight software's vehicle configuration (`VehicleConfigMsg`)
holds only the inertia, so the flight software does not change.

### 6.6 C2 custom outcomes spike (2026-12-07)

Backlog item MC-C2. Decision: MC-48.

**What a run records.** A run's `ResultSet` holds every series the run
recorded, named `"<spacecraft>.<series>"` with its columns and unit (for
example `sat-1.rw_speeds`, columns per wheel, rad/s). The batch keeps,
per run, only the outcomes: `_execute_sim` computes them from the
`ResultSet` (`run_outcomes`), and the retention function hands them to
the Controller. A requirement is judged on those per-run numbers
(`engine/monte_carlo_requirements.py`), with the unit from the built-in
outcome table.

**The design.** `monte_carlo.outcomes` names a series and a reduction;
`run_outcomes` adds each custom outcome the run can give, keyed
`"<spacecraft>.<name>"` like the built-in ones, with the unit of its
series. The per-run outcome table, the Runs table, the summary, the
statistics and the requirements then carry it without a change of
format.

A requirement takes the unit of a custom outcome from the
batch's `outcome_units`. The app knows the series only when it builds a
run. So the schema checks only the form of an outcome. A run without the
series has no value (logged, and "not evaluated" for a requirement).

### 6.7 C3 convergence and more cases spike (2026-12-07)

Backlog item MC-C3. Decision: MC-49.

**How Basilisk numbers and seeds a case.** In Basilisk 2.12.0,
`Controller.generateSims` gives each case its index and its file name
`run<index>`. `SimulationExecutor` seeds NumPy and `random` with the
index times 10 before it builds the case. With a batch seed,
`engine/monte_carlo.py` `_reseed` reads that index back and reseeds from
the batch seed and the index. So the draws of a case depend only on its
index, not on the size of the batch.

**Why not `runInitialConditions`.** It runs cases again from their
`run<N>.json`: it can repeat a case, not draw a new one.

**Why not a second batch merged by case number.** A second batch
numbers its cases from 0 again. Its case 0 draws what case 0 of the
first batch drew.

**The design.** A subclass of the Controller adds an offset to the case
indices in `generateSims`. It runs cases N to N + M - 1 in a hidden
folder inside the batch folder, because `executeSimulations` empties its
archive folder first. Then the run files move into the batch folder.

The message files of the data writer (pandas tables by run and
component) are joined. The summary and `archive.provenance.json` are
written again for N + M cases. The provenance lists the addition
(`added_cases`).

**The failed cases.** Run one by one, the Controller reports a failed
case by its loop position. From a pool of processes, it reports the
index of the case. `_execute_batch` turns both into case numbers.

**Convergence.** `monte_carlo_statistics.requirement_convergence` judges
a requirement on the first n cases for each n, with the rules of
`monte_carlo_requirements.evaluate`. `runs_to_show` gives the fewest
runs whose exact bound is at or below the allowed probability.

### 6.8 C4 envelopes over time spike (2026-12-07)

Backlog item MC-C4. Decision: MC-50.

**What a batch keeps over time.** The summary of a thermal batch keeps
each node's temperature per run and sample (`temperatures_c`, shape
runs by samples). An operations batch keeps each profile the same way
(`profiles`). An orbit batch keeps the positions and velocities, from
which the app computes the altitude and the offsets. All runs share one
time grid (`collect_batch` strides them to the same samples).

**What the view plots now.** For a node or a profile,
`monte_carlo_results.to_result_set` gives every run's curve and the
`.spread` series. That series holds the mean, the mean plus and minus 3
standard deviations (decision MC-27), and the lowest and highest run.

**The design.** A new `.envelope` series per node or profile. It holds
the runs' percentiles at each sample, by `numpy.percentile` over the
runs. The percentiles and the method are the batch's own
(`percentiles`, `percentile_method`), the same as the **Statistics**
tab. So the summary format does not change: the envelope is computed
when the batch is read. The view offers it beside the band.

**What is left.** An orbit batch has no envelope yet. Its altitude and
offsets would need their own series, and a test fixes the series list
of an orbit batch. It is in "Later".

### 6.9 C5 other sampling spike (2026-12-07)

Backlog item MC-C5a. Decision: MC-51.

**Where a value comes from.** In Basilisk 2.12.0,
`SimulationExecutor` calls the creation function first. Then it calls
`generateString(sim)` of each dispersion, with the simulation that the
creation function returned. `UniformDispersion` draws with
`random.uniform`; `NormalDispersion` draws with `random.gauss` and clips
the value to its bounds. The Controller writes each value to
`run<N>.json`, and `--case` takes the values from that file again.

**How the app gives its own values.** `_create_sim` notes the case index
on the simulation (`basilisk_run_index`). A wrapper dispersion reads the
index and takes the value of that case from a design. So the Controller,
`run<N>.json` and `--case` stay as they are. The app makes no initial
conditions file and does not use `runInitialConditions`.

**The design.** A Latin hypercube of N points (McKay, Beckman and
Conover, 1979), one dimension per one-number uniform or normal
dispersion. The design comes from the batch seed alone, so each worker
process computes the same design. A uniform value is low + (high - low)
u. A normal value is mean + sigma times the inverse normal of u,
clipped as Basilisk clips.

**What stays random.** The vector dispersions (orbit elements,
attitude, inertia, rate, centre of mass) and the per-thruster and
per-wheel errors. Each draws several numbers in its own way.

**Adding cases.** A design is for N runs. A case added after it would
fall outside its strata, so `add_cases` refuses a designed batch.

## 7. File format changes, per phase

| Phase | Scenario file | Batch summary | Other outputs | CLI and API |
|---|---|---|---|---|
| A | Schema 6: `monte_carlo.requirements` (optional). Version-only migration. | Format 1 kept; optional keys `outcomes`, `outcome_units`, `requirements`, `failed_drawn`. | Runs CSV: outcome and status columns. Run record: `monte_carlo_case`. | `monte-carlo --case`, `--out-dir`; exit code 5; `api.monte_carlo_case`. |
| B | Schema 7 (or 6, Q2): `monte_carlo.seed`; thermal Monte Carlo `confidence`. | Optional `seed`; thermal limit counts. | The batch report (JSON, Markdown). | `--summarize`, `--report`, `--runs`, `--processes`. |
| C | New dispersion quantities; `monte_carlo.outcomes`. Schema 8 (C-1): the dispersion `density_scale`, with an empty `spacecraft`. Version-only migration. Schema 9 (C-2, C-3): the dispersions `burn_magnitude_error`, `burn_direction_error`, `thruster_force_error`, `thruster_misalignment`, `wheel_coulomb_friction`, `wheel_torque_bias`, `propellant_mass_kg` and `center_of_mass_b_m`. Version-only migration. The optional `monte_carlo.outcomes` (C2), saved only when set. | Reduced series per run. C-1: the drawn label `atmospheric density scale [-]`. C-2: the drawn labels `<name> burn <n> magnitude error [%]` and `<name> burn <n> direction error [deg]`. C-3: `<name> thruster <thruster> force error [%]` and `<name> thruster <thruster> misalignment [deg]`. C-4: `<name> wheel <wheel> Coulomb friction [N*m]` and `<name> wheel <wheel> torque bias [N*m]`. C-5: `<name> propellant mass [kg]` and `<name> centre of mass x [m]` (y, z). | — | as needed. |

**Why each change.** A requirement belongs to the scenario, so it is
shared and kept with the dispersions it is judged against. A version
step marks files that older versions would refuse by an unknown key, as
5 did. The summary keeps format 1 because each new key is optional. An
older version opens a new batch and ignores what it does not know. A
new version opens an old batch without them.

## 8. Risks

- **R1 Basilisk's Monte Carlo internals.** Phase A uses three public
  points of Basilisk 2.12.0: `addRetentionFunction`, the order of
  `run<N>.json` entries, `SimulationExecutor.applyModification`. B1 also
  relies on the order "seed, create, disperse" (`Controller.py:790-830`).
  A new Basilisk can change them. The tests in A1, A3 and B1 fail if
  they do; `docs/developer/upstream-sync.md` should name them.
- **R2 Missing outcomes.** A figure exists only when the run recorded
  its source. A requirement on it is then "not evaluated" for that run;
  the view must show it, or users read a too-small N.
- **R3 Golden files.** `run_table`'s default, `final_spread` and
  `summary_lines` must not change; the outcomes and requirements are
  added beside them. A test guards each.
- **R4 Run time.** Each case now extracts events and figures. No target
  is set from thin air: A1 measures the time per case on template 25
  before and after and records both.
- **R5 Misreading few runs.** With 20 runs and no failure the estimate
  is 0, but the 95 % bound (if the user picks C = 0.95) is about 0.139
  (1 - 0.05^(1/20)). The view must put the bound next to the estimate.
- **R6 Unattended backlog runs.** An item that needs an owner's choice
  stops in "Needs human". The phase A items name their defaults (MC-5 to
  MC-10) so that they can run; Q1 to Q5 change them only if the owner
  answers before.
- **R7 Replay across processes and platforms.** A3's identity check
  runs on Linux in the suite; Windows CI runs it too. A difference there
  is a finding, not a tolerance to widen.

## 9. Open questions for the owner

- **Q1** A crashed run: count it as not meeting every requirement
  (proposed, MC-6), or leave it out of N?
- **Q2** One schema step for phase A (requirements) and B1 (the seed),
  by doing B1 in phase A (+2 h), or two steps (proposed)?
- **Q3** Replaying a case when the scenario changed since the batch:
  refuse (proposed, MC-7), or run it with a warning?
- **Q4** The confidence of a bound: does the user give it for each
  requirement, with no default (proposed, MC-5)? Or is it a project
  parameter with a default that the owner names?
- **Q5** Exit code 5 from `monte-carlo` when a requirement is not shown
  met (proposed, MC-10): acceptable for scripts that call it today?
- **Q6** Phase C: which dispersions first (maneuver errors, thrusters,
  wheels, density)? *Answer (the owner, 2026-11-24; MC-36): in this
  order:*

  1. *atmospheric density (a scale on the density, or on F10.7 and Ap);*
  2. *maneuver execution errors of the Mission Sequence's impulsive and
     Lambert burns, magnitude and direction (the Mission Sequence draws
     them);*
  3. *thruster force and misalignment;*
  4. *reaction-wheel friction and bias;*
  5. *propellant load and centre-of-mass offset.*

  *Each item starts with a short spike.*
- **Q7** A template for the new features: change template 25 (its
  golden file changes) or add template 37? *Provisional answer (MC-34):
  template 37 is added; template 25 and every golden file stay as they
  are.*
- **Q8** Thermal and operations batches: keep the "mean ± 3 sigma"
  lines with a clear label, or replace them by percentile lines (B3)?
  Which percentiles should the view show?
- **Q9** The density dispersion (C1): a scale on the density, the same
  for every atmosphere model, is built (MC-37, provisional). Is a
  dispersion of F10.7 and Ap (NRLMSISE-00 only, as solar-activity
  uncertainty) also wanted? It would scale real space-weather data, so
  the "real data only" requirement must allow it first. *Answered by
  the owner (2026-11-24, "as per your recommendation"): the density
  scale only; no F10.7 and Ap dispersion. MC-37 is final.*

**The owner's answers are final (2026-11-24):** "as per your current
answer" to each of Q1 to Q8. Q1: MC-11; Q2: MC-12; Q3: MC-17; Q4:
MC-13; Q5: MC-14; Q6: MC-36; Q7: MC-34; Q8: MC-15 and MC-27. None of them
is provisional any more.

## 10. Progress

| Step | State |
|---|---|
| 0 Investigation, plan, decisions, backlog | done (this page) |
| A-1 Outcomes, draws of crashed runs, requirements | done (`feature/monte-carlo-outcomes`, 2026-11-21; DECISIONS MC-11 to MC-16) |
| A-2 Reproduce one case | done (`feature/monte-carlo-rerun-case`, 2026-11-21; DECISIONS MC-17, MC-18 and MC-19) |
| B-1 Batch seed (B1), thermal node limits (B4), small fixes (B8) | done (`feature/monte-carlo-seed`, 2026-11-23; DECISIONS MC-20 to MC-25) |
| B-2 Sensitivity (B2), outcome statistics (B3), trust checks (B6) | done (`feature/monte-carlo-insight`, 2026-11-23; DECISIONS MC-26 to MC-31; Q8 answered provisionally by MC-27) |
| B-3 Batch report (B5), command line (B7), template 37 (B9) | done (`feature/monte-carlo-report`, 2026-11-23; DECISIONS MC-32 to MC-35; Q7 answered provisionally by MC-34: a new template 37, template 25 unchanged). |
| Phase B | published in 2.15.0 (2026-11-24, tag `spacemissionstudio-v2.15.0` on `5ebbd3b`, SRelD issue 56): B-1, B-2 and B-3 merged into `develop` (#313, #314, #316); release prepared 2026-11-23 (`release/2.15.0`, #318). MC-27 and MC-34, and the answers to Q1 to Q8, were provisional; the owner confirmed them on 2026-11-24. |
| C order of the dispersions | decided (the owner's answer to Q6, 2026-11-24; DECISIONS MC-36): density, maneuver execution errors, thrusters, reaction wheels, propellant load and centre of mass, each with a spike first |
| C-1 Atmospheric density dispersion | done (`feature/monte-carlo-density`, 2026-11-24; spike §6.1; DECISIONS MC-37 to MC-40; schema 8; MC-37 confirmed by the owner, Q9) |
| C, other items | done on `feat/mc-phase-c` (PR #374, 2026-12-07): C1 maneuver, thruster, wheel, propellant and centre-of-mass errors, C2 custom outcomes, C3 convergence and added cases, C4 envelopes, C5 Latin hypercube sampling; spikes §6.2 to §6.9; DECISIONS MC-42 to MC-52 |

---

**Next:** [Decisions](../DECISIONS.md) · [Backlog](../../BACKLOG.md) ·
[Developer guide](README.md)
