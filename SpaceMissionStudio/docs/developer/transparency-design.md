# Transparency, part 2: design and phased plan

**Date:** 2026-12-01. **Base:** `develop` at `ac2fd0767` (2.18.0 and "Unreleased").
**Status:** the owner answered the open questions on 2026-12-01 (section 1).
Every release, R1a to R6, is built (2026-12-26). The decisions are
TR-1 to TR-8 in [`docs/DECISIONS.md`](../DECISIONS.md). Each release is
a list of slices of at most about 8 h in the backlog (section 9).

Paths are relative to `SpaceMissionStudio/` unless they start with
`src/` (the Basilisk framework).

**The problem.** Engineers and scientists say that the app is a black
box in all four stages: setup, run, results and analyses, Monte Carlo and
flight software. Release 2.0.0 ("A glass box") added traces, provenance,
parameters, plugins and an API. Testers did not find these tools. They
found them shallow. The tools also stop at the edge of the simulation:
nothing explains what Basilisk was told to do.

**Size scale:** S is 16 h or less, M is 16 h to 60 h, L is more than 60 h.

**Contents**

1. [The owner's decisions](#1-the-owners-decisions)
2. [Summary](#2-summary)
3. [What exists today](#3-what-exists-today)
4. [Gap matrix](#4-gap-matrix)
5. [Trace every number: design](#5-trace-every-number-design)
6. [Phased plan](#6-phased-plan)
7. [Discoverability](#7-discoverability)
8. [R1a: how the work is cut into pull requests](#8-r1a-how-the-work-is-cut-into-pull-requests)
9. [The slices in the backlog](#9-the-slices-in-the-backlog)

---

## 1. The owner's decisions

The plan had five open questions. The owner answered them on
2026-12-01.

| Decision | Question | Answer | Effect on the plan |
|---|---|---|---|
| TR-1 | What comes first? | "Trace every number" (R1a, then R1b) | R1a starts now. The other releases follow in the order of section 6 |
| TR-2 | The script's level, and the order of R2 and R3 | The exported script shows the real Basilisk calls (R3b) | The R2 pipeline with its build journal comes before the R3 script. R3a (the marked values) is a step inside R3, not a release of its own |
| TR-3 | How exact must a script or a deep trace be? | Within 1e-6, relative to the scale of each series, as `reproduce` compares | The script need not follow the build's exact call order. A deep trace accepts a sample within this tolerance |
| TR-4 | May a normal run carry debug overhead? | No. Step and inspect is a separate debug-run mode | A normal run stays as it is. The watch probe and the decision logs of the controllers record only in a debug run (R5). R1a records the lineage of each series, which costs nothing per step |
| TR-5 | Where do Python overrides live? | In installed plugins only | The scenario file holds no override code. A script's edits to the scenario values in its marked section come back into the app. Other custom code stays in a plugin or a script block |

---

## 2. Summary

1. **The tools exist, but they sit around the simulation, not in it.**
   Traces cover 9 analysis engines (about 56 `Trace(` sites). No plotted
   series, no plot point and no Basilisk module has a trace.
2. **Nobody can see the pipeline.** A run has one process and one task
   with every model in it (`engine/service.py`, `build()`). The app never
   shows the modules, the messages, the priorities or the rates. Basilisk
   2.12.0 already gives the graph (`SimBaseClass.GetMessageConnectionGraph`,
   added in 2.11).
3. **The tools are hard to find.** The Calculation panel stays hidden
   until a page asks for it. An Overview card opens a trace on a click,
   with no visible sign. The Inspector shows only the label, the value,
   the range and the tooltip. A window narrower than 1440 px starts
   without it.
4. **There is no script export, no pause or step, and no override below
   the scenario level.**
5. **Phase 1 (R1a and R1b)** is about 336 h (R1a, the core: 208 h). It
   gives a trace record version 2, series lineage and a trace for each
   plot point. It also gives "How was this computed?" everywhere, a
   deeper Inspector, `trace.json` in each run folder, and traces for the
   pages that have none.
6. **All six releases:** about 1230 h, or about 1400 h with 15 %
   contingency.

---

## 3. What exists today

"Depth" is how far a tool goes into the calculation. "Coverage" is the
numbers or stages that it covers. "Discoverability" is how a user gets to
it.

### 3.1 Explain, Inspector, Calculation panel

| Tool | Files | How a user gets to it | Depth | Coverage | Discoverability |
|---|---|---|---|---|---|
| **Explain** | `engine/scenario_explainer.py`, `gui/scenario_explainer_widget.py` | Scenario tree › **Overview**; View › Explain | Stat tiles, badges and notes per section; pre-run checks with rule, reason and fix; computed and overridden values | Formation, attitude, environment, power and comms, arrays, data, optical navigation, small body, stations, Monte Carlo. No section for the integrator, the step, the tasks, the recording or the modules built | Good in the Scenario area; not visible from Run and Results |
| **Inspector** | `gui/workspace_panels.py` (`InspectorWidget`) | View › Inspector, `Ctrl+I`; right dock | Label, value text, allowed range, tooltip | Each focused form field. No unit (unless the label has it), no default, no source, no model, no equation | Weak. Hidden on windows narrower than 1440 px (`theme.INSPECTOR_MIN_WINDOW_PX`); empty for buttons and results |
| **Calculation panel** | `gui/calculation_panel.py` over `engine/trace.py` | **Show calculation** on a page; View › Calculation (no shortcut) | Equation, reference, inputs with unit and source, intermediates, notes; **Open** a sub-trace; **Back**; **Copy** | Propellant budget, End of Life, Dashboard link and power, link budget window, Timeline events, Overview cards | Weak. Hidden until asked. Cards open it on a click with no visible sign. Text only: a source does not go to what it names |
| **Trace data** | `engine/trace.py` (`Quantity`, `Trace`) | `--explain` and `--out` of `run`, `budget`, `lifetime`, `link-budget`; `api.record` | One equation per trace; no id, no code location, no model version, no data file link | Producers: `propellant_budget` (22), `link_budget` (13), `lifetime` (6), `events` (5), `power_state` (3), `data_budget` (3), `run_summary` (2), `mean_elements` (1), `solar_degradation` (1). None in `analyses/`, `thermal/`, `operations/`, `pointing_budget`, `monte_carlo_statistics` | Users of the command line find `--explain`. Users of the app do not |
| **Assumptions page** | `gui/assumptions_page.py`, `config/registry.py`, `config/parameters.py`, `config/models.py` | Scenario › Assumptions; `spacemissionstudio assumptions` | Value, unit, controls, source, rationale; editable into the project file | Named rules and model choices; not scenario fields, not Basilisk defaults | Medium: one page, with no link from the numbers that it controls |
| **Value marks** | `schema/scenario.py` (`value_marks`), `gui/value_mark_note.py`, `docs/models/value-marks.md` | Note under a computed field; Explain; provenance | Computed, edited or overridden, with what computed it and the reason | SSO inclination, LTAN RAAN, Walker, presets, imports | Good where shown |

### 3.2 Provenance and reproduction

| Tool | Files | Content | Gaps |
|---|---|---|---|
| **Run provenance** | `engine/results.py` (`RunProvenance`); Results › Overview › **Provenance** › **Show everything recorded**; `provenance.json` | Versions, integrator, step, tolerances, seeds, scenario hashes, data files with SHA-256, time scales, frames per series, `effective_defaults`, `device_parameters`, migrations, configuration, value marks, presets, imports, models, plugins, Monte Carlo case | Per run, not per number. A user cannot go from a number to the data file or the seed that made it |
| **Output provenance** | `output_provenance.py` | Summary lines and the full record in PNG, SVG and CCSDS files; `<file>.provenance.json` sidecars | Table copies have none |
| **Reproduction bundle** | `reproduction.py`; `run --bundle`, `reproduce`; File › Export Reproduction Bundle | The run folder, copies of its inputs and `bundle.json`; runs again and compares within 1e-6 of each series' scale | Strong, but not linked to the traces |
| **Effective configuration** | `engine/effective_config.py` | Each open `params` key with its default; the Basilisk factory values of wheels and thrusters | Not shown next to its field |
| **Change history** | `history.py`, `gui/change_history_dialog.py` | Old and new value, author, reason | Good |

### 3.3 Documents

| Document | State |
|---|---|
| `docs/models/explain.md` | Explain's 4 parameters and the mission sequence's numerical settings. Correct, short, for developers. |
| `docs/transparency_audit.md` | The Phase 0 code audit of 2026-10-29, for developers. Release 2.0.0 did most of its section 9. Its header said that nothing was done; R1a's first pull request corrects this. |
| `docs/transparency_audit_constants.csv` | Each numeric literal of the code with file and line (3074 rows). For developers. No number in the app links to it. |
| `docs/definition-of-done.md` | The "trace any number" walkthrough: one row per output class. The timed check with an outside engineer is still to do. |
| `docs/models/` (21 pages) | One page per model with its parameters and checks. Good content, but the app does not open a page next to a number. |
| `docs/api.md` | The Python API reference. The tests run its examples. |

### 3.4 The engine: how a scenario becomes a Basilisk simulation

- **Entry:** `engine/service.py: SimulationService.build()`, about 1300
  lines. The command line, the app, Monte Carlo and SIL all use it.
  `MissionEngine` (`engine/mission_engine.py`) runs a mission sequence on
  top of it.
- **Tasks and rates:** one process, `dynProcess`, and one task at
  `sim_settings.dynamics_task_rate_s` (default 10 s). Each model,
  environment, sensor, flight software module, controller and recorder
  is in that task, in the order of its priority.
- **Integrator:** `euler`, `rk2`, `rkf45` or `rkf78` (default `rkf78`).
  The tolerances come from the parameters
  `dynamics.integrator_relative_tolerance` (1e-10) and
  `dynamics.integrator_absolute_tolerance` (1e-8). The adaptive integrator
  takes sub-steps only inside a task step.
- **Force models:** point mass or spherical harmonics, point-mass third
  bodies, polyhedral small bodies, drag, solar radiation pressure,
  gravity gradient and albedo. The eclipse is by the central body or by
  each tracked body.
- **Environment:** SPICE (DE430), Earth orientation, space weather, the
  WMM magnetic field.
- **Flight software and control:** `engine/fsw.py` builds the Basilisk
  `fswAlgorithms` modules for each spacecraft. Orbit and formation
  control are SpaceMissionStudio's own Python `SysModel`s.
- **Python `SysModel`s in the simulation:** 25 classes, for example the
  orbit controllers, `data_handling._DownlinkGate`, `shadows.CombinedEclipse`,
  `solar_degradation` and `live_view.LiveProbe`.
- **Model tags:** 93 `ModelTag =` assignments. Most have the name of the
  spacecraft as a prefix. Thus a map from module to spacecraft is
  possible.
- **Introspection in the code today:** `engine/seeds.py` walks
  `TaskList[i].TaskModels`. `fsw_export/capture.py` reads the order of the
  flight software modules, their struct fields and their connections. The
  app shows neither.
- **Basilisk API that the app does not use yet:**
  `GetMessageConnectionGraph`, `ShowExecutionOrder`,
  `GetMessageConnectionDot` (`src/utilities/SimulationBaseClass.py`).
- **Run loop:** `run_live` runs about 60 chunks with
  `ConfigureStopTime` and `ExecuteSimulation`. A cancel stops the run at
  the next chunk. Runs longer than 100 days are in segments
  (`engine/long_run.py`). The app runs a single run in a `QThread` and a
  Monte Carlo batch in a child process.

### 3.5 Results: what is recorded and what is computed

| Kind | Examples | Where | What a user sees today |
|---|---|---|---|
| **Recorded from a Basilisk message** | `position_N`, `velocity_N`, attitude, sensors, wheel speeds, thruster on-times, fuel, battery, density, illumination, access | `_extract_results` in `engine/service.py` (about 80 `TimeSeries(` sites) | Name, unit, frame (provenance). Not the module, the message or what fed it |
| **Computed in Python after the run** | osculating and mean elements, geodetic elevation, small-body relative state, navigation errors | `engine/service.py`, `engine/mean_elements.py` | Only the mean-element trace from the Overview card |
| **Logged by a SpaceMissionStudio module during the run** | station keeping, GEO keeping, phasing, constant thrust, link margin, data ledger, degradation factor | each module's own log lists | The series only. Not the decisions (why a burn started) |
| **Post-run analyses** | run summary, events, lifetime, budgets, link budget, pointing budget, thermal, design checks, model analyses, re-entry, operations plan, Monte Carlo statistics | `engine/`, `analyses/`, `thermal/`, `operations/` | Traces for 9 engines, none for the others |

`engine/series_names.py` gives the name of each series from the scenario.
`plot_categories.py` holds the title, axis and display unit of each
series. Neither tells how a series is made.

### 3.6 Python API, command line, script blocks, plugins

- **API** (`api.py`, `docs/api.md`): the same numbers as the app. There
  is no export from a scenario to a script, and no import back.
- **Command line** (`cli.py`): `run --explain --bundle --save`,
  `budget`, `lifetime` and `link-budget` with `--explain --out`,
  `assumptions`, `plugins`, `history`, `compare`, `reproduce`.
- **Script blocks** (`schema/command.py`, `mission_engine.py`): Python in
  the mission sequence. The app refuses them without consent.
- **Plugins** (`plugins.py`): parameters, pre-run rules and models for
  three choices. A plugin cannot add to what Basilisk simulates.

### 3.7 Monte Carlo, flight software, run log

- `engine/monte_carlo.py` wraps Basilisk's `MonteCarlo.Controller`. Each
  dispersion writes to a Basilisk path in `_QUANTITY_PATHS`. The user
  never sees these paths.
- `engine/seeds.py` gives each model its `RNGSeed` from
  `sim_settings.seed` and the model tag. `run<N>.json` holds the seeds
  and the drawn values of each run.
- No trace goes from a statistic to its runs and their drawn values.
- `fsw_export/` exports a C project with `TRACEABILITY.md`. The module
  chain, its order and its messages are visible only in an export.
- The run log has the start, the end, the warnings and the output
  folder. It never lists what the build made.

### 3.8 Why testers still see a black box

1. The answers stop at "the run gave this series". The step from the
   inputs to the series is Basilisk's work, and nothing shows it.
2. Traces are text in a hidden panel. A source such as
   "scenario: spacecraft.dry_mass_kg" does not open what it names.
3. Half of the pages with numbers have no trace: system budgets,
   Thermal, design checks, model analyses, re-entry, Plan, Monte Carlo
   statistics.
4. A run cannot pause, and nobody can look into it. A script cannot be
   seen or sent back.
5. The documents are for developers.

---

## 4. Gap matrix

Insight kinds: **E** explain in place, **P** see the pipeline, **T**
trace every number, **X** exact script export. Control kinds: **O** model
options, **S** step and inspect, **V** override anything, **Q** script
and app as equals.

### 4.1 Scenario setup

| Kind | Exists | Missing | Size |
|---|---|---|---|
| E | Inspector; units in labels; Explain; `field_help.json`; Assumptions page; value-mark notes; `docs/models/` | Inspector with unit, default, allowed values, source, docs page and the model that uses the field. Widgets do not know their scenario path | M (40 h) |
| P | Explain sections; Propagation setup | A model graph before the run; an Explain section "Simulation" | L (R2) |
| T | Value marks, presets, imports with SHA-256, change history | One chain per field (template, preset, edit, override, project parameter) and what it feeds | M (R1a, R2) |
| X | Scenario JSON; JSON page | A script | L (R3) |
| O | Integrator, step, duration, recording, gravity degree, third bodies, atmosphere, shadowing bodies, drag and SRP; tolerances in the project file only | Tolerances on the page, task rates, order below degree, ephemeris, frames, a "not modelled" list | L (R4) |
| S | none | A preview of what the build makes | S (R2) |
| V | Overridden values with reason; project parameters; 3 pluggable models | Edit the engine defaults and the Basilisk factory values | M (R6) |
| Q | JSON page, API, command line | Script values back into the app | L (R3) |

### 4.2 Simulation run

| Kind | Exists | Missing | Size |
|---|---|---|---|
| E | Run page; progress in the status bar; Log | What runs now: segment, mission command, step, integrator | S |
| P | Live 3D view | The graph during the run | M (R2, R5) |
| T | Provenance, seeds, effective defaults, `CommandSummary` rows | Provenance per segment; the mission sequence's decisions | M |
| X | none | The run loop and the mission sequence in the script | L (R3) |
| S | Cancel at a chunk boundary | Pause, step, run to, inspect, watch, breakpoints (a debug run, TR-4) | L (R5) |
| V | Mission sequence assignments and script blocks | Set a state or a message value while paused | M (R5, R6) |
| Q | Script blocks in the Mission Sequence editor | Their output in the Log and in the trace | S |

### 4.3 Results and analyses

| Kind | Exists | Missing | Size |
|---|---|---|---|
| E | Cards, **Show calculation** on 6 pages, plot titles with units, `docs/models/reading-results.md` | "How was this computed?" on each number; "what is this series" on each plot; traces for the pages that have none | L (R1) |
| P | none | Series to producing module and its upstream (lineage) | M (R1a) |
| T | 9 trace producers; provenance view; bundles | Traces of series and plot points; trace id, code, model version and data files per trace; `trace.json`; sources that open what they name | L (R1) |
| X | API functions and JSON records | "Copy as script" for an analysis | S (R3) |
| O | Analysis options; models on the Assumptions page | The model choice on the page that uses it | M (R4) |
| S | Time cursor; readout | The upstream message values at a sample (deep trace) | M (R1b) |
| V | Lifetime "Set to"; overridden marks | What-if from the Trace panel | M (R6) |
| Q | The API gives the same numbers | A script that gives an analysis again | S (R3) |

### 4.4 Monte Carlo and flight software

| Kind | Exists | Missing | Size |
|---|---|---|---|
| E | The page names the statistic; Explain's Monte Carlo section; applied gains; `TRACEABILITY.md` | What each dispersion writes in Basilisk; how seeds are made; the module chain in the app | M |
| P | `fsw_export/capture.py`, for the export only | The flight software subgraph in the app | M (R2) |
| T | `run<N>.json`, Run This Case, Sensitivity tab | Statistic to runs to drawn values and seeds to replay, in one trace | M (R1b) |
| X | Basilisk's `MonteCarlo.Controller`; the C export | Batch script; flight software in the script | M (R3) |
| O | Spread model; batch seed; dispersion kinds | Disperse any module attribute | M (R6) |
| S | Replay a case | Step and inspect in a replayed case | M (R5) |
| V | `DISPERSION_QUANTITIES` only | Replace a flight software module with a plugin's Python function or a file | L (R6) |
| Q | API `monte_carlo`, SIL | Dispersions in the script's marked section | S (R3) |

---

## 5. Trace every number: design

### 5.1 The five kinds of number

| Kind | Example | Where computed | How traced | Cost |
|---|---|---|---|---|
| **A. Input value** | `dry_mass_kg`, Cd, a parameter | scenario, project file, engine default | Field record: value, unit, default, source chain, docs page, users (R2) | none during the run |
| **B. Analysis figure** | budget row, lifetime, link margin, card | Python (`engine/`, `analyses/`, `thermal/`, `operations/`) | A `Trace` that the calculation builds from the values it uses | already paid where present |
| **C. Series from a Basilisk C module** | `position_N`, density, sensor output | in Basilisk | **Lineage:** module class, model tag, message and field, recorder interval, frame, what configured the module, upstream modules. **Per point:** the sample, its time and index, the interpolation of the readout. **Deep trace (R1b):** a run again to that time with recorders on each upstream message | lineage: one table per run |
| **D. Series computed in Python after the run** | osculating and mean elements, elevation | `engine/service.py` | A scalar function per derivation that computes one sample again from the recorded inputs and gives a `Trace` | microseconds per click |
| **E. Series logged by a SpaceMissionStudio module** | station-keeping burn, link margin, data stored | `orbit_maintenance.py`, `data_handling.py` and others | Lineage. The decision log of the module records only in a debug run (TR-4) | none in a normal run |

Monte Carlo statistics and events are kind B with series inputs.

### 5.2 The trace record, version 2

`engine/trace.py` keeps `Quantity` and `Trace` and adds fields with
defaults. Thus each existing producer still works, and the `--explain`
text stays the same. The golden fingerprints do not hold traces
(`tests/golden_capture.py`), so the golden files do not change.

```json
{
  "trace_version": 2,
  "id": "summary/sat-1.delta_v",
  "kind": "analysis",
  "quantity": "Total delta-V", "symbol": "dV", "value": 12.34, "unit": "[m/s]",
  "equation_id": "run_summary.total_delta_v",
  "equation": "dV = sum_k dV_k",
  "reference": "SpaceMissionStudio's own",
  "model": {"name": "dynamics.shadowing_bodies", "choice": "central_body", "plugin": null},
  "inputs": [
    {"name": "station-keeping delta-V", "symbol": "dV_sk", "value": 10.0, "unit": "[m/s]",
     "source": "last run: sat-1.station_keeping.delta_v",
     "ref": {"kind": "series", "name": "sat-1.station_keeping.delta_v", "column": 0, "index": 8639}}
  ],
  "intermediates": [],
  "data_files": ["gravity_field", "space_weather"],
  "code": {"module": "spacemissionstudio.engine.run_summary", "function": "_summarize_spacecraft",
           "version": "2.19.0"},
  "lineage": null,
  "notes": []
}
```

- **`ref`** makes a source navigable. Its kinds:
  - `field`: a scenario path, as `schema.fields.record_at` reads it;
  - `parameter`: a registry name;
  - `constant`: a `constants.py` name;
  - `series`: the name, the column and the index;
  - `trace`: an id;
  - `data_file`: a provenance key;
  - `run_input`: a Monte Carlo run and its drawn value.
- **Data files** are keys into the run's `provenance.data_files`, which
  holds the path, the size and the SHA-256. A trace does not copy the
  hashes. Thus the record stays small, with one source of truth.
- **Model and version:** the active choice from `config/models.py`, the
  plugin if there is one, the module and function of the producer, and
  the app's version. A line number is not stored: it changes with each
  edit.
- **Equation catalogue:** `engine/equations.py` maps an `equation_id` to
  its text, its symbols with units, its reference and the anchor of its
  page in `docs/models/`. Each producer names an id. The text comes from
  the catalogue, so each equation is written once.
- **Lineage** (kinds C, D and E) is `engine/lineage.py: SeriesLineage`.
  Its producer is `basilisk_message`, `python_post` or `sms_module`. The
  other fields: `module_class`, `model_tag`, `message`, `field`, `task`, `priority`,
  `recorder_interval_s`, `frame`, `units`, `configured_by` (a list of
  refs), `derived_from` (series names), `function` and `docs`.

### 5.3 How the engine makes it at low cost

1. **Lineage at extraction.** `_extract_results` makes each series in
   one place. Each series gets its lineage next to it. For a Basilisk
   series, the recorder knows its message. `ResultSet.lineage` holds the
   records. No series data changes.
2. **Upstream modules.** After `build()`, one call to
   `GetMessageConnectionGraph` (the public API of Basilisk 2.12.0; no
   change to the framework) gives the modules with task, period,
   priority, execution order and connections. `engine/pipeline.py:
   snapshot(scSim)` makes plain data from it. If it costs more than 2 %
   of the run, it is made only when the pipeline or a trace asks.
3. **Configured by.** R1a fills `configured_by` from a table per series
   family (`engine/lineage.py`). R2's build journal replaces the table
   with what the build really read.
4. **Point traces (kind D).** `engine/point_trace.py` has one scalar
   function per derivation. The function reads the recorded inputs at one
   index. It computes again with the same code (shared helpers, not a
   copy). The result is a `Trace` with its intermediates.
5. **Decision logs (kind E).** Each controller gets a `DecisionLog`: the
   rule that fired and the values that it compared. It records only in a
   debug run (TR-4), so it moves to R5.
6. **Deep trace (R1b).** `engine/deep_trace.py` makes the run again from
   the scenario as run and the recorded seeds. Recorders go on each
   upstream message of the series' module, and the run stops at the time.
   The target sample must agree within 1e-6 of its scale (TR-3). The
   result is each upstream payload at that time. A worker does the run,
   with progress and cancel.
7. **Analyses without traces (R1b).** The pattern of
   `propellant_budget.py`: the calculation builds a `Trace` from the
   values that it uses.
8. **Monte Carlo statistic trace (R1b).** The statistic model, the runs
   used and left out, the value of each run, and a `run_input` ref to
   `run<N>.json`. **Open** on a run offers **Run This Case**.

### 5.4 How the app shows it

- **One action everywhere:** `gui/trace_affordance.py` adds **How was
  this computed?** to each widget that shows a number. The action is in
  the context menu and on the shortcut `Ctrl+Shift+I`. A 16 px
  `calculator` icon (Lucide, bundled) shows on hover or focus. The icon stays hidden at other times
  (calm by default).
- **Plots:** a point that you click sets the time cursor. The readout row and
  the plot's context menu get **Why this value?**. It opens the trace of
  that series at that sample.
- **The Trace panel** (the Calculation panel, renamed; the same dock):
  - a header with the value, the unit, the quantity, the kind and the
    model with its choice;
  - the equation from the catalogue, with **Open model page**;
  - the inputs as a `ValueSheet` with a source column. Each source is a
    link. A field opens in the Scenario area. A parameter opens its row
    on the Assumptions page. A series opens its plot at the sample. A
    trace opens, and Back returns;
  - the intermediates, the notes and the data files;
  - for a series, the lineage: module class and tag, message, field,
    task, rate, priority, upstream modules;
  - **Copy** (the `--explain` text), **Copy JSON**, **Export...**.
- **A deeper Inspector:** the focused field shows its unit, value,
  default, allowed values, help, source chain, the parameter or model,
  and the docs page. Each form widget carries its scenario path
  (`gui/field_paths.py: tag(widget, path)`). `tests/field_probe.py`
  checks each tag against the field that the widget really changes.
- The design rules apply. The values are in a `ValueSheet`, with units
  in a column and tabular figures. The panel stays in its dock. Colour is
  for status only.

### 5.5 How it is exported

- **Run folder:** `trace.json` next to `provenance.json`. It holds the
  traces of the summary figures, the lineage of each series, and the
  catalogue entries that they use. The command line, the reproduction
  bundles and the app's export write it. Traces of single samples are
  made when asked, not stored.
- **Run store:** `engine/run_store.py` stores the lineage. An older run
  opens with its lineage made again from the series names where
  possible, else "not recorded".
- **Analysis records:** `engine/analysis_records.py` and
  `analyses/records.py` already write `traces`; they take the version 2
  fields.
- **Report:** a **Calculation report** (Markdown and HTML, offline). It
  has each figure of the run, its trace and the lineage table of the
  series.
- **Records:** the ICD describes `trace.json`; a decisions entry;
  `CHANGELOG.md`.

### 5.6 How it is tested

- `tests/test_trace.py`: each trace computes again from its inputs. Each
  trace has an `equation_id` in the catalogue. Each `ref` resolves.
- `tests/test_equations.py`: each catalogue entry has its anchor in
  `docs/models/`.
- `tests/test_lineage.py`: for each template, each series has a lineage,
  and a Basilisk lineage names a module of the graph.
- `tests/test_point_trace.py`: for each kind D derivation, the scalar
  value equals the series value within 1e-12, relative.
- `tests/gui/test_trace_affordance.py`: a table of each page that shows
  computed numbers; each number widget has the action, or a reason why
  not. `Ctrl+Shift+I` opens the panel; each source link goes to the
  right widget.
- Golden files: no change. A test checks that `trace.json` is written and
  agrees with its schema.
- **The human check** (`docs/definition-of-done.md`): 5 testers, one per
  role, 12 outputs each. The target: less than 60 s to name the equation
  and the origin of each input. Do it before and after R1a.

---

## 6. Phased plan

Each release is a minor version (new features). The order follows TR-1
and TR-2. Each release keeps the hard rules:

- the Basilisk framework is not changed;
- the golden files stay byte-identical unless the owner decides;
- a file format change has a schema step with a migration;
- each change has a decisions entry;
- PySide6 only, offline, and no new dependency unless recorded.

### R1a: Trace every number, core (208 h)

**Result:** each number on Results, the propellant budget, End of Life,
the Dashboard and the Timeline, and each plot point, has **How was this
computed?**. The sources in the Trace panel open what they name. The
Inspector explains each field. `trace.json` is in each run folder.

| Item | Main files | Hours |
|---|---|---|
| Trace version 2 fields, `ref`, equation catalogue | `engine/trace.py`, `engine/equations.py`, producers | 16 |
| Series lineage and graph snapshot | `engine/lineage.py`, `engine/pipeline.py`, `engine/service.py`, `engine/results.py` | 28 |
| Point traces (kind D) | `engine/point_trace.py` | 32 |
| Trace panel with sources that open what they name | `gui/calculation_panel.py`, `gui/main_window.py`, `gui/value_sheet.py` | 24 |
| The action everywhere, plots and readout | `gui/trace_affordance.py`, the Results pages | 24 |
| `trace.json`, run store, bundle, ICD | `cli.py`, `engine/run_store.py`, `reproduction.py`, `compliance/docs/ICD.md` | 16 |
| Deeper Inspector, field paths | `gui/workspace_panels.py`, `gui/field_paths.py`, form builders | 40 |
| Discoverability (section 7) | `gui/main_window.py`, `gui/mission_guide.py`, `help/` | 12 |
| Docs, decisions, the walkthrough, the user manual | `docs/models/`, `USER_MANUAL.md`, `docs/user-manual/trace-a-number.md` | 16 |

**Risks:** the lineage drifts from `_extract_results` (a test per
template finds it); the graph call costs time on large constellations
(measured; made only when asked if it costs more than 2 %); the run store
format (a migration and a test with an old run).

### R1b: Trace coverage and deep trace (128 h)

| Item | Main files | Hours |
|---|---|---|
| Traces for the system budgets (mass, power, pointing, data) | `analyses/`, `engine/pointing_budget.py`, `engine/data_budget.py`, `gui/budgets_area.py` | 24 |
| Thermal summary values | `thermal/`, `gui/thermal_widget.py` | 12 |
| Design checks, model analyses | `analyses/design_checks.py`, `analyses/run_analyses.py` | 12 |
| Re-entry, operations plan resources | `analyses/reentry.py`, `operations/` | 16 |
| Monte Carlo statistic to runs to drawn values to replay | `engine/monte_carlo_statistics.py`, `gui/monte_carlo_results_widget.py` | 16 |
| Explain tiles and derived orbit values | `engine/scenario_explainer.py` | 8 |
| Deep trace (a run again to a time, upstream payloads) | `engine/deep_trace.py`, `gui/run_worker.py` | 28 |
| Calculation report export, if R1a does not finish it | `engine/trace_report.py`, `gui/exports_page.py` | 12 |

**Risks:** a deep trace across the segments of a long run (refused with
a reason past a segment boundary); payloads of uncommon SWIG types (the
`repr` with a note).

### R2: See the pipeline (192 h)

**Result:** Run › **Pipeline** shows each module in execution order,
before and after a run. Each module has its task, rate, priority,
messages and connections. The modules are in groups by spacecraft, with
the flight software marked. A module that you click shows its parameters
as built, the source of each and its docs. Explain gets a **Simulation** section. The Inspector says which
module uses a field.

| Item | Hours |
|---|---|
| Pipeline model from `GetMessageConnectionGraph`; spacecraft and device map by model tag | 24 |
| Build journal: module class, attribute, value and source for each attribute that the build sets (`engine/build_journal.py`) | 56 |
| A general reader for attributes and payloads | 16 |
| Pipeline page: lane graph (`QGraphicsView`), module table, module inspector | 48 |
| `spacemissionstudio pipeline` (text, JSON, DOT), build summary in the Log, `pipeline.json` | 12 |
| Explain "Simulation" section | 8 |
| Field-usage map (`schema/field_usage.json`) for the Inspector | 12 |
| Tests, docs, decisions | 16 |

**Risks:** a build before the run loads the SPICE kernels (seconds): do
it in a worker, only when the page shows. The journal must be complete:
a coverage test reports the share of attributes with a known source.

### R3: Exact script export, values back (170 h)

TR-2: the script that a user gets shows the Basilisk calls. R3a (the
marked values and their import) is the first step inside R3, not a
release of its own.

**Result:** File › **Export Script...** writes a Python file in three
parts:

1. a marked block `# >>> SCENARIO VALUES >>>` to
   `# <<< SCENARIO VALUES <<<` with `SCENARIO = {...}` and
   `PARAMETERS = {...}`;
2. the build as explicit Basilisk calls, made from the build journal;
3. the run loop (or the mission sequence as Python) and the recording.

File › **Import Script Values...** reads only the marked block with
`ast.literal_eval`. It never runs the file. It validates the values,
shows the differences and applies them as one edit that Undo reverses.

A script block's code comes back to its script block. Another edit
outside the marked blocks is refused: "move custom code into a plugin or
a script block" (TR-5). The script reproduces the run within 1e-6 (TR-3).

| Item | Hours |
|---|---|
| R3a: the marked values, import of values, command line, app | 40 |
| R3b: Basilisk-level build from the journal; mission sequence as code | 90 |
| Exactness tests: run each template's script in a subprocess and compare | 16 |
| "Copy as script" for an analysis page | 16 |
| Docs, decisions | 8 |

### R4: Model options in the app (176 h)

**Result:** a page Scenario › **Dynamics model** with these settings:

- integrator and tolerances, step, recording interval, task rates;
- gravity degree and order, third bodies, shadowing bodies;
- atmosphere and its table, ephemeris;
- each force term per spacecraft, and a **Not modelled** list.

The plots also get views in ECEF and RTN/LVLH. A page that uses a selectable model offers the choice in place.

| Item | Hours |
|---|---|
| Page: integrator, tolerances, recording, step | 24 |
| Force-model summary and "Not modelled" list | 8 |
| Separate task rates; schema step and migration; default unchanged | 48 |
| Gravity order below degree | 16 |
| User atmosphere table, constant density | 16 |
| Ephemeris choice (DE440, download with consent) | 24 |
| ECEF and RTN/LVLH plot views | 24 |
| Tests, docs, golden check | 16 |

### R5: Step and inspect in a debug run (176 h)

TR-4: this is a separate **Debug run** mode. A normal run does not
change.

**Result:** in a debug run: **Pause**, **Step** (one task step),
**Run to...** (a time, the next event, the next mission command),
**Continue**. While paused, an **Inspect** panel lists each message with
its payload, units and producer. **Watch** adds a field to a live plot.
**Breakpoints** stop on an event, a condition on a field, or a time. The
controllers' decision logs record in a debug run.

| Item | Hours |
|---|---|
| Run controller: pause, step, run to | 32 |
| Inspect: message and state reader on the worker thread | 24 |
| Watch probe, added at build in a debug run only | 24 |
| Breakpoints with Basilisk terminal events | 32 |
| App: run controls, Inspect panel, breakpoints, watch plot; decision logs | 40 |
| Segmented runs, cancel, tests | 16 |
| Docs | 8 |

**Risks:** Basilisk is not thread-safe, so each read happens on the
worker thread while paused. A breakpoint checked at each step costs about
20 µs per step; the page shows that cost. A Monte Carlo batch runs in a
child process: step and inspect apply to single runs and replayed cases.

### R6: Override anything (176 h)

**Result:** the Pipeline view and the Trace panel get **Override...**
on a value, a message or a module. An override is one of these:

- a number, written into the scenario's `params` with a reason;
- a file: a CSV time series that drives a message in place of its module;
- a Python function from an installed plugin (TR-5).

Views, provenance, traces and Explain mark each override.

| Item | Hours |
|---|---|
| `overrides` section in the scenario; schema step and migration | 16 |
| A message from a file (`MessagePlayback`) | 40 |
| A module from a plugin's Python function (`add_module_override`) | 56 |
| Edit effective defaults and factory values in place | 24 |
| Marks in the app, provenance and traces; Monte Carlo dispersion of any attribute | 24 |
| Tests, docs, decisions | 16 |

### Total

| Release | Hours |
|---|---|
| R1a Trace core | 208 |
| R1b Trace coverage, deep trace | 128 |
| R2 Pipeline | 192 |
| R3 Script export and values back | 170 |
| R4 Model options | 176 |
| R5 Step and inspect (debug run) | 176 |
| R6 Overrides | 176 |
| **Total** | **1226** (about 1400 with 15 % contingency) |

---

## 7. Discoverability

These rules agree with the design rules of `CLAUDE.md` and
`docs/DESIGN.md` ("calm by default": transparency one click away, not on
each screen).

- **One name, one key:** "How was this computed?" everywhere, on
  `Ctrl+Shift+I` (next to `Ctrl+I`, the Inspector). It is in the context
  menu of each number. In `Ctrl+K`, the keywords are "why", "trace", "how
  computed", "equation", "source" and "provenance".
- **A quiet visible sign:** a 16 px `calculator` icon on hover or focus
  of cards, table cells and plot titles. The Overview cards get the
  tooltip "Click: how this was computed".
- **The Inspector follows the selection:** a field in the Scenario area;
  a number in Results (the trace, short). The Trace panel stays the full
  view. A window narrower than 1440 px still starts without the
  Inspector (UI-06), but the first **How was this computed?** shows it.
- **Menus:** View › Inspector, View › Trace (the Calculation panel
  renamed, `Ctrl+Shift+I`), Help › **How SpaceMissionStudio computes** (a
  help page: scenario, build, run, results, with links to
  `docs/models/`). Later releases add Run › Pipeline, the debug run's
  controls, and File › Export Script....
- **First use:** the Mission guide lists Trace. After the first run, one
  toast says "Click any number or plot point to see how it was computed
  (Ctrl+Shift+I)". It shows once per user.
- **Documents:** `docs/transparency_audit.md` says what 2.0.0 did; the
  CSV stays for developers; a user page `docs/user-manual/trace-a-number.md`.
- **Checks:** `tests/gui/test_shell_reachability.py` and
  `tests/gui/test_design_rules.py` cover the new commands and keys.

---

## 8. R1a: how the work is cut into pull requests

Each pull request is one slice that passes the checks on its own. A
slice that needs an earlier one starts from its branch.

| Order | Slice | Depends on |
|---|---|---|
| 1 | This document, the decisions TR-1 to TR-5, the backlog items, the audit's header | none |
| 2 | Trace record version 2 and the equation catalogue | none |
| 3 | Series lineage (and the graph snapshot) | 2 |
| 4 | A trace for each plot point (kind D, and the sample of kinds C and E) | 3 |
| 5 | "How was this computed?" and the Trace panel | 4 |
| 6 | The deeper Inspector | 5 |
| 7 | `trace.json` in the run folder and the calculation report | 4 |
| 8 | The existing tools made easy to find | 5 |

---

## 9. The slices in the backlog

The owner's decision TR-8 (2026-12-01): each release R1a to R6 is a list
of slices in `BACKLOG.md`. A slice still to do is under "Next release",
after the items that were there before. A finished slice is in "Done";
since 2026-12-26 that is every slice. The scheduled weekly run worked on
them in order. Each slice:

- is about 8 h or less;
- has an id `TR-<release>-<number>`, for example `TR-R2-03`;
- names its goal, its files, its tests and when it is done;
- names in "After:" the slices that must be in "Done" first.

A slice marked **In progress** belongs to a branch that is in work. The
weekly run skips it (`CLAUDE.md`, "Backlog and release procedure").

### 9.1 Choices made for the slices

These choices are made here, so that no slice waits for the owner. A
slice that finds a reason to change one records a new decision.

| Slice | Choice |
|---|---|
| TR-R1a-14 | The shortcut is `Ctrl+Shift+I`. The icon is Lucide `calculator`, 16 px, shown on hover or focus only. |
| TR-R1a-23 | The file is `trace.json`, format 1, next to `provenance.json`. A run folder without it opens with the lineage "not recorded". |
| TR-R1a-27 | The templates' descriptions do not change, so their scenario hashes stay. The Mission guide names a number to trace. |
| TR-R1b-15 | A deep trace past a segment boundary of a long run is refused, with the reason. |
| TR-R2-12 | The command is `spacemissionstudio pipeline` (`--format text\|json\|dot`). The run folder gets `pipeline.json`. |
| TR-R2-13 | The page is Run › **Pipeline**. |
| TR-R3-01 | The marked block is `# >>> SCENARIO VALUES >>>` to `# <<< SCENARIO VALUES <<<`. A script block has `# >>> SCRIPT BLOCK <name> >>>`. The footer holds the SHA-256 of the generated text. |
| TR-R3-04 | The commands are `export-script` and `import-script` (`--dry-run` shows the differences). |
| TR-R4-04 | The new fields are `sim_settings.environment_task_rate_s` and `sim_settings.fsw_task_rate_s`. Their default is empty, which means the dynamics rate. |
| TR-R4-11 | The new field is `gravity_order`. Its default is empty, which means the degree. |
| TR-R4-15 | The new field is `sim_settings.ephemeris`: `DE430` (the default) or `DE440`. DE440 is a download with consent, as the other reference data. |
| TR-R5-01 | The command is Run › **Debug Run**. A normal run builds no debug part (TR-4). |
| TR-R5-14 | The keys are F5 (Continue), F6 (Pause) and F10 (Step). No action uses them today. |
| TR-R5-13 | Breakpoints are kept in the user's settings for the scenario's path, not in the scenario file. |
| TR-R6-01 | `overrides` is a list. Each entry has `kind` (`value`, `message` or `module`), `target` (a pipeline path), `value`, `file` or `plugin`, and `reason`. |
| TR-R6-08 | A plugin declares `add_module_override(name, function, inputs, output)`. The scenario names the plugin and the name, never code (TR-5). |

---

**Next:** [Developer guide](README.md) ·
[Transparency audit](../transparency_audit.md) ·
[Decisions](../DECISIONS.md)
