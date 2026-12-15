# Thermal analysis: review and roadmap (December 2026)

Asked by Burki on 2026-12-15: thermal engineers find the thermal features
hidden away and not user friendly, and want the richness, customisability
and flexibility of STK and Thermal Desktop. This review changes no code.

- **Code reviewed:** `develop` at `a7f5324` (2.26.0 + release guard).
- **How:** code and documentation reading; the real GUI run offscreen at
  1440 x 900, light theme, with two probe scripts (`thermal-2026-12/probes/`,
  logs beside them); templates 33 (thermal microsat), 22 (starter) and 20
  ("Thermal simulation"). Screenshots are in `thermal-2026-12/`.
- **Public sources** for the gap analysis are listed at the end.

## Summary

The thermal engine is better than its reputation. It is a sourced,
verified lumped-parameter network (BDF2 solver, orbit-periodic start, heat
pipes, MLI, temperature-dependent properties, heater sizing, NASA hot/cold
environments, sweeps, sensitivity and a thermal Monte Carlo). The
complaints are mostly about the workflow around it, plus three real
modelling gaps.

1. **It is hard to find.** The model editor is the last group at the
   bottom of *Spacecraft › name › 3D model*. The results are tab 4 of 7 in
   the *Run* area, not in *Results*. The command palette has no entry that
   opens the editor. In orbit-only scenarios (22 of 47 templates, the
   starter included) the thermal group is hidden with no reason given.
2. **The edit-solve loop is broken.** After an edit, **Solve** silently
   solves the model as it was at the last run. Reproduced: a radiator
   absorptance edit that takes the battery to 31.1 °C (above its 30 °C
   limit) still shows 22.5 °C "Within limits" until a full re-run.
3. **The editor is a set of free-text tables.** Ranges are typed as
   `low, high`, case overrides are raw JSON paths, faces are named in text,
   and the values the solver will use (capacitance, conductance, optics)
   are not shown.
4. **Engineering gaps against Thermal Desktop and ESATAN-TMS:** no
   radiation exchange or shading between parts (view factors are typed by
   hand), one node per part (no meshing), and hot and cold cases share one
   orbit, epoch and attitude (the worst-case beta is left to the user).
   Dissipation is constant only, heaters are simple thermostats, results
   have no worst-case envelope or uncertainty margin, and nothing imports
   or exports a thermal network.

**Recommended first wave** (three threads, no file overlap, see section
4): R1 "Solve uses the current thermal model", R2a+R3 "Find it" (tree
node, palette, empty-state actions, orbit-only explanation), and R4
"Editor shows what the solver uses". Then R5 (review-ready results), R6
(hot/cold cases with their own orbit and attitude) and R2 (a Thermal
workspace). Radiation between parts (R8) is the largest engineering gain
and the largest effort. It should start once the workflow is fixed.

---

## 1. Inventory of today's thermal features

### 1.1 Where it lives in the GUI

| What | Where | Code |
|---|---|---|
| Thermal model editor | *Scenario › Spacecraft › name › 3D model*, checkable group **Thermal model**, below **Model analyses**, after scrolling (group at y = 295 px of a 931 px page at 1440 x 900). Six tabs: Nodes, Faces, Couplings, Heat loads, Cases, Solver. **Generate from the 3D model** button | `gui/thermal_editor.py` (`ThermalGroup`, 883 lines), placed by `gui/spacecraft_editor.py:2433-2439` |
| Hidden when | Simulation mode `orbit_only` (group off and hidden) | `gui/spacecraft_editor.py:1976-1980` |
| Solve and results | *Run* area, tab **Thermal** (4th of 7). Spacecraft, **Size the heaters**, **Solve**, **Save...**; Case and Node pickers; tabs Temperatures, Heat flows, Summary, Heaters and radiators, 3D model, Studies, Notes | `gui/thermal_widget.py` (1,344 lines), `gui/main_window.py:367` |
| Menus | *Run › Thermal*; *View › Own Windows › Open Thermal in Own Window* (`Ctrl+Shift+D`) | `gui/main_window.py:765`, `gui/menu_bar.py:57,72` |
| Command palette ("thermal") | Analyses › Thermal; Go to › Run › Thermal; Export › Thermal analysis; Open Thermal in Own Window; 8 templates (6 of them have no thermal model) | screenshot 02 |
| Other places | Results › 3D View colours by a case's temperatures during playback; Timeline "Thermal limits" events; Problems panel findings; Reports › Exports row | `gui/mission_view_widget.py`, `gui/event_timeline_widget.py` |
| JSON page | The spacecraft's `thermal` section, with completion and help | `schema/thermal.py` |

### 1.2 The model (`spacemissionstudio/thermal/`, ~3,400 lines)

- **Network:** isothermal nodes; by default one node per 3D-model part
  (`generate.py`). Capacitance given, or mass × cp (part mass, material cp,
  or Al 6061-T6), or a cp(T) table with enthalpy integration.
- **Faces:** the outer faces of the 3D model (curved faces segmented),
  minus contact areas. Optics per face from a coating, the part's
  material, or typed α/ε. MLI as e\* under an outer layer. Radiator faces
  flagged and reported. Flexible solar arrays are nodes of their own
  that turn with the recorded hinge angle.
- **Couplings:** conductors of kind `value`, `material` (k A / L, k or
  k(T)) or `contact` (area × h; bare bolted joint 136 W/(m² K) by default,
  contacts found from the meshes); heat pipes (on/off by operating range);
  radiative links (a typed effective area ε A F).
- **Loads:** sunlight from the run's position, attitude and eclipse;
  albedo through Basilisk's `albedo` module (CERES/TES maps, or a
  constant); planetary IR (plate-to-sphere view factor); constant
  dissipation or a power-budget load by name; thermostatic heaters
  (on below / off above).
- **Solver:** BDF2 + Newton on the whole network, steps on eclipse
  transitions; start `periodic` (repeat orbits until periodic, slow modes
  extrapolated), `steady` or `fixed`; half-step check and energy balance on
  every solve; heater sizing by regula falsi.
- **Cases:** presets nominal / hot / cold from NASA/TM-2001-211221 by
  inclination band with beta correction; overrides of any thermal
  parameter by path. Default: the three presets.
- **Studies:** sweep of one parameter; one-at-a-time sensitivity (±10 %);
  thermal Monte Carlo (seeded; node-limit exceedance with an exact upper
  bound).
- **Library:** 57 materials in `config/materials.py` (optics from
  Henninger RP-1121, three UV-aged coatings, cp from NASA DAS 3.0). No
  conductivities.
- **Checks and V&V:** rules `thermal.*` in the Problems panel; shading
  screen (ray cast) warns where a part can shade a face;
  `compliance/validation/thermal-vv.md` and `tests/test_thermal_vv.py`
  (against Basilisk's sensorThermal, thin panel, faceted cylinder).

### 1.3 Inputs (scenario file, spacecraft `thermal`, version 1)

`nodes`, `faces`, `conductors`, `heat_pipes`, `radiative_links`,
`dissipations`, `heaters`, `environment` (solar flux, albedo, planet IR,
albedo model), `solver` (time step, start, tolerance, max orbits, initial
temperature), `cases` (name, preset, overrides), `monte_carlo` (runs,
seed, case, confidence, dispersions). Schema: `schema/thermal.py`
(`THERMAL_VERSION = 1`).

### 1.4 Outputs

Per case: node temperatures with operating and survival bands; heat flows
by kind and by item, orbit averages; summary (min, max, mean, margins,
status); heaters (duty, energy, orbit-average and sized power);
radiators (area, emitted, absorbed, rejected); limit violations as
Timeline events; solution notes (start, orbits, energy residual, half-step
change, beta range). **Save...**: `thermal.json` (`kind:
thermal_analysis`, with provenance), CSV tables and series, SVG and PNG
plots, each with a `.provenance.json`. Studies are shown on screen; the
Monte Carlo batch is saved and opens in Results › Monte Carlo.

### 1.5 Command line and Python

`spacemissionstudio thermal scenario.json` with `--spacecraft`, `--case`
(repeatable), `--no-sizing`, `--out`, `--tables`, `--generate OUT
[--replace]`, `--sweep PATH=V1,V2`, `--sensitivity [PATHS] --relative`,
`--monte-carlo DIR` (`cli.py:1370-1395`). Python: `api.thermal`,
`api.thermal_model`, `api.thermal_sweep`, `api.thermal_sensitivity`,
`api.thermal_monte_carlo`.

### 1.6 Two other features named "thermal"

- **Thermal sensor** (Basilisk `sensorThermal`), a sensor kind on
  *Sensors / actuators*: a single plate's temperature during the run.
- **Reaction-wheel motor heat** (`motor_thermal_*` parameters).

Template 20 "Thermal simulation" shows these two. It has no thermal
model, and neither feature talks to the thermal network.

### 1.7 Coverage in templates

Only templates 33 and 34 have a thermal model. 22 of 47 templates are
orbit-only, where the thermal group is hidden.

---

## 2. UX findings (human factors format)

Severity scale as in AUDIT.md. "Reproduced" means seen in the running
GUI with the probe scripts; numbers come from the probe logs.

### TH-01 (High): Solve after an edit solves the old thermal model

- **Where:** `gui/thermal_widget.py:897-905` (`set_run` keeps the run's
  scenario), `:943-955` (`solve` passes `self._scenario`);
  `gui/main_window_run.py:661`.
- **Confirmed:** reproduced (template 33, probe 2). Baseline battery max
  22.47 °C. Radiator absorptance set to 0.9, **Solve** stays on (tooltip
  "Solve the spacecraft's thermal cases on the last run") and gives
  22.47 °C again, "Within limits". After **Re-run** and **Solve**: 31.08 °C,
  above the battery's 30 °C operating limit. The run-level stale banner
  shows, but it does not say that Solve ignores the edit (screenshot 10).
- **Task:** iterate on coatings, conductors and heaters, the core loop of
  thermal design.
- **Likely error:** the engineer edits, presses Solve (enabled, seconds),
  and reads the new numbers as the result of the edit.
- **Consequence:** an out-of-limits unit is reported within limits, and a
  wrong design decision follows. Even when understood, every iteration
  costs a full Basilisk run.
- **Proposed fix:** when only the spacecraft's `thermal` section differs
  from the run's scenario, Solve uses the editor's thermal section on the
  recorded run, and the status line says "Solved with the current thermal
  model on Run N". When anything else differs (orbit, attitude, mass
  properties, the 3D model), Solve is off with the reason "The run is older
  than the scenario: re-run first". GUI test: edit an absorptance, Solve,
  assert the temperatures change. **Changes public behaviour (ask).**

### TH-02 (High): the thermal model editor is buried and the results are in the wrong area

- **Where:** `gui/spacecraft_editor.py:2433-2439` (last group of the 3D
  model tab), `:307-309` (`TAB_TITLES`: no Thermal tab);
  `gui/main_window.py:367` (Run area tab); palette entries from
  `gui/main_window.py:765`.
- **Confirmed:** reproduced. The editor is five levels down (Scenario ›
  Spacecraft › name › 3D model › scroll › group) under an unrelated
  "Model analyses" group (screenshot 01). The palette search "thermal"
  gives no entry that opens the editor, and lists six templates without a
  thermal model before the two with one (screenshot 02). Results are in
  *Run*, while every other result is in *Results*.
- **Task:** start or resume thermal work on a spacecraft.
- **Likely error:** the engineer looks in Results, the tree or the palette,
  does not find a thermal entry, and concludes the feature is missing or
  minimal. This matches the feedback "inconveniently hidden away".
- **Consequence:** the analysis is done in another tool on another orbit
  and attitude, and the mission and thermal models drift apart.
- **Proposed fix:** short term (R2a): a "Thermal model" node under each
  spacecraft in the tree, palette entries "Edit thermal model of <sc>" and
  "Solve thermal", and a Thermal entry in Results that shows the same page.
  Long term (R2): a Thermal workspace on the navigation rail, with model,
  cases, solve and results on one page.

### TH-03 (High): orbit-only scenarios hide thermal with no reason

- **Where:** `gui/spacecraft_editor.py:1976-1980` (`_ORBIT_ONLY_GROUPS`
  hides `thermal_group`).
- **Confirmed:** reproduced (template 22: the 3D model tab shows only
  "Build a 3D model...", screenshot 12). 22 of 47 templates are orbit-only.
- **Task:** add a thermal model to an existing mission.
- **Likely error:** the engineer does not know that the simulation mode
  must change to an attitude mode first, and gives up.
- **Consequence:** the feature looks unavailable for most starter missions.
- **Proposed fix:** show the group off, with "Thermal needs the attitude:
  switch the simulation mode to *Attitude*" and a button that does it. A
  later option: allow an assumed attitude law (nadir or Sun pointing) for
  thermal in orbit-only mode.

### TH-04 (High): hot and cold cases share one orbit, epoch and attitude

- **Where:** `thermal/cases.py` (presets change S, albedo and OLR only);
  `schema/thermal.py:359-378` (overrides reach the thermal section only).
- **Confirmed:** reproduced. The Notes tab gives one beta range, -16.9° to
  -16.9°, for nominal, hot, cold and cold safe mode (screenshot 09). The
  manual asks the user to run again at the epoch of the highest and lowest
  beta, but the app gives no help to find those epochs.
- **Task:** define the design hot and cold cases.
- **Likely error:** the engineer takes the "hot" case as the hot design
  case, although the run's beta is mild.
- **Consequence:** hot temperatures are under-predicted and the radiator is
  sized too small (or the cold case too warm and heaters too small).
- **Proposed fix:** R6, a case matrix in which a case can name an epoch or
  a beta target and an attitude mode, with a "mission beta range" helper.
  At least: show the mission's beta range over a year and warn when the hot
  case's beta is far from the maximum (or the cold case's from the
  minimum).

### TH-05 (Medium): results have no worst-case envelope and no uncertainty margin

- **Where:** `gui/thermal_widget.py:216-233` (`summary_rows`).
- **Confirmed:** reproduced (screenshot 08: 24 rows for 6 nodes × 4 cases,
  sorted by case). The battery shows "Within limits" with a 5.8 K hot
  margin; ECSS-E-ST-31C notes that uncertainties below 10 K are normally
  not applied before a thermal balance test.
- **Task:** report predicted temperatures against limits at a design
  review.
- **Likely error:** reading "Within limits" as compliant without an
  uncertainty margin, or missing the case that drives a node.
- **Consequence:** an unqualified margin goes into a review.
- **Proposed fix:** a worst-case table per node (lowest over the cold
  cases, highest over the hot cases, the case that drives each), a
  configurable uncertainty margin and acceptance/qualification bands, and
  a status that uses them. **Changes outputs and the file format (ask).**

### TH-06 (Medium): the editor hides the values the solver will use

- **Where:** `gui/thermal_editor.py:63-80` (node and conductor columns),
  `:867-883` (conductance on button press only).
- **Confirmed:** reproduced (screenshot 03: C, mass and cp blank on every
  node; screenshot 04: the contact conductance appears only after
  selecting a row and pressing **Conductance**). Face optics show only the
  coating name.
- **Task:** check the model before solving.
- **Likely error:** a node with a tiny capacitance or a wrong conductance
  goes unnoticed.
- **Consequence:** wrong transients, or a step-check finding the engineer
  cannot trace.
- **Proposed fix:** read-only computed columns beside the inputs (C used,
  G used, α and ε used, each with its source on hover).

### TH-07 (Medium): structured data is typed as free text

- **Where:** `gui/thermal_editor.py:63-95` (column kinds `R`, `L`, `J`),
  `:88` (`_CASE` overrides as JSON).
- **Confirmed:** reproduced (screenshots 03-05). Ranges are typed
  `-30, 50`; the safe-mode case is
  `{"dissipations[avionics].source": "", "dissipations[avionics].power_w": 15.0}`;
  cp(T) and k(T) are JSON in a cell; faces are named `+z` or `side 1`; the
  conductor table has 12 columns, most of them empty for any one kind.
- **Task:** define a safe-mode or end-of-life case; set up a conductor.
- **Likely error:** a misspelt path or name, a swapped range, a value in
  the wrong unit column.
- **Consequence:** a validation error far from the cause, or a case that
  does not change what the engineer intended.
- **Proposed fix:** a case editor with the Studies parameter picker and a
  value column; a form per conductor kind; a small table editor (with a
  plot) for cp(T) and k(T); later, picking faces in the 3D view (depends on
  the 3D model editor review).

### TH-08 (Medium): no way from the empty Thermal page to the model

- **Where:** `gui/thermal_widget.py:913-918`.
- **Confirmed:** reproduced (screenshot 06: plain text "Spacecraft › 3D
  model › Thermal model", an empty Spacecraft list and Solve off).
- **Task:** first use.
- **Likely error:** the engineer cannot follow the text path (see TH-02).
- **Consequence:** first use ends at an empty page.
- **Proposed fix:** buttons "Open the thermal model" and "Run", as other
  empty states have.

### TH-09 (Medium): studies are lost on the next Solve and cannot be saved

- **Where:** `gui/thermal_widget.py:436-445` (Save menu: record, SVG, PNG
  only), `:907-941` (`_clear`).
- **Confirmed:** reproduced (the sensitivity table, screenshot 11, is
  gone after the next Solve, screenshot 10). Code reading: no Save entry
  for a sweep or sensitivity table.
- **Task:** document a trade (radiator coating, isolator conductance).
- **Likely error:** re-solving before copying the table.
- **Consequence:** the trade must be redone or retyped by hand.
- **Proposed fix:** keep the study with its result, add "Study table as
  CSV" to Save, and put studies in `thermal.json`.

### TH-10 (Low): plots are static pictures

- **Where:** `gui/svg_plot.py:80` (`SvgPlotView`), `thermal/plots.py`.
- **Confirmed:** reproduced (screenshot 07: array +y and array -y have the
  same curve, so one hides the other; there is no hover read-out, zoom,
  series toggle or eclipse shading).
- **Task:** relate a peak to eclipse exit, read a value.
- **Likely error:** misreading a value from the axis.
- **Consequence:** small reading errors, slow work.
- **Proposed fix:** hover values and series toggles, eclipse bands on the
  time axis, and orbit phase as an x-axis option.

### TH-11 (Low): two unrelated features are called "thermal"

- **Where:** template `20_thermal_simulation.json`; sensor kind `thermal`.
- **Confirmed:** reproduced (screenshot 13; template 20 has no thermal
  model, and the palette lists it among the thermal templates).
- **Task:** find an example of the thermal analysis.
- **Likely error:** opening template 20 and finding only sensors.
- **Consequence:** confusion, a bad first impression.
- **Proposed fix:** rename template 20 to "Sensor and wheel-motor
  temperatures" and link to templates 33 and 34. Later (R14), a thermal
  sensor can read a thermal-network node.

---

## 3. Gap analysis

Legend for "Gap": **none**, **small** (a form or option), **medium**
(a feature, days), **large** (an engine capability, weeks). Sources:
CRTech product pages for Thermal Desktop, RadCAD and SINDA/FLUINT; AGI
STK SEET help; Airbus and DLR material for ESATAN-TMS / Thermica
workflows (list at the end). Commercial feature lists are summarised from
public pages only.

| Capability | SMS today | Thermal Desktop + RadCAD + SINDA/FLUINT | ESATAN-TMS | STK | Gap |
|---|---|---|---|---|---|
| Geometry source | Own 3D model (shapes, .obj) | CAD import (STEP, Parasolid, CATIA, NX, ...), FD/FE surfaces and solids | Own Workbench geometry, STEP-TAS | 3D model for visuals only | medium (STEP import belongs to the 3D model editor review) |
| Meshing | One node per part | FD/FE meshing, node count by need | Shell meshing per surface | n/a | large |
| User-defined nodes and conductors | Yes (tables), value / material / contact | Arbitrary nodes and conductors, contactors, symbols | Yes, plus thermal network language | n/a | small (UX: TH-06, TH-07) |
| Radiation between parts, view factors | Typed ε A F links only; no exchange computed | Monte Carlo ray tracing or radiosity, oct-tree | Monte Carlo ray tracing (radiative cases) | n/a | **large** |
| Shading of external fluxes | Not modelled (warning only) | Yes, by ray tracing | Yes | n/a | **large** |
| Optical properties | Diffuse grey α/ε; 57-entry library, BOL plus 3 UV-aged | Specular, transmissive, angle and wavelength dependent; user databases | Specular, transmissive, spectral | α, ε only | medium (user library, EOL); large (specular/spectral) |
| Orbit and attitude-driven heating | Yes, from the real mission run (Basilisk), albedo maps | Orbits, vector lists, trackers and articulating assemblies | Orbits, kinematics, articulating parts | Orbit/attitude source; SEET single node | none, a strength (articulation: only flexible hinges) |
| Hot/cold cases | Presets plus overrides; one orbit, epoch and attitude for all | Case Set Manager: per-case orbit, properties, logic | Analysis cases, orbit per radiative case | n/a | **medium-large** (TH-04) |
| Steady state and transient | Periodic, steady and fixed starts | Yes, many routines | Yes | Steady single node | none |
| Heaters and thermostats | Thermostat with hysteresis; sizing | Thermostats plus user logic (any control law) | Thermostats plus user Mortran/logic | Dissipation only | medium (schedules, redundant thermostats, modes) |
| Time-varying dissipation | Constant, or a power-budget load's constant | Arrays, logic | Arrays, logic | n/a | medium (ops-plan driven is a differentiator) |
| Fluid loops, PCM, TEC | No | FloCAD, SINDA/FLUINT fluids | ESATAN-TMS FHTS | n/a | large (low priority for microsats) |
| Parametric and symbols | Overrides by path | Symbols and expressions everywhere | Parameters in the network | n/a | medium |
| Sensitivity, dispersion, Monte Carlo | Sweep, OAT sensitivity, Monte Carlo with exceedance bound | Advanced Design Module: reliability, optimisation | Parametric case runs (e.g. a 30-case RAAN and posture matrix, DLR 2026) | n/a | small (exports, studies across cases) |
| Optimisation and goal seek (e.g. radiator area) | Heater sizing only | Optimisation with constraints, goal seek | Limited | n/a | medium |
| Correlation to test data | No | Automated correlation | Yes (with tools) | n/a | medium-large |
| Model import / export | JSON, CSV out; no network exchange | TRASYS, TSS, NASTRAN, STEP-TAS (third party), temperature mapping to FE | STEP-TAS, TMD; Thermisol conversion | n/a | medium (CSV/TMD network), large (STEP-TAS) |
| Post-processing | Plots, tables, 3D colouring, Timeline events, Monte Carlo view | Contours, movies, XY plots, Excel | Contours, reports | Reports | small-medium (worst-case tables, interactive plots, margins) |
| Coupling with mission | **Native**: one model for orbit, attitude, power, ops | Through an STK plug-in | Through files | STK is the mission tool | none, the main strength |

**Where SMS can lead:** thermal on the actual mission run (real
ephemeris, attitude, eclipses, flexible arrays), one file with power and
operations, and fast, reproducible studies with provenance. The roadmap
keeps that and closes the workflow gaps first.

---

## 4. Roadmap (small, shippable slices)

Effort is in thread-days (one thread, full suite included). "Results
change" means a computed temperature can change for an existing input.
Format changes need a schema version step and a migration (CLAUDE.md hard
rule).

| Slice | What it delivers | Fixes | Effort | Depends on | Main files | Format change | Results change |
|---|---|---|---|---|---|---|---|
| **R1** ★ | Solve uses the editor's thermal section on the recorded run when only `thermal` changed; Solve off with a reason otherwise; status says which model was solved | TH-01 | 2-3 | none | `gui/thermal_widget.py`, `gui/main_window_run.py`, a "scenario hash without thermal" helper in `engine/` | none | no (same inputs, same numbers); **public behaviour changes** |
| **R2a** ★ | "Thermal model" tree node per spacecraft; palette entries to edit and solve; Results shows Thermal too; empty-state buttons; template 20 renamed and cross-linked | TH-02, TH-08, TH-11 | 2 | none | `gui/scenario_editor.py`, `gui/spacecraft_editor.py` (section list), `gui/main_window.py` (palette), template 20 title | none (template title only) | no |
| **R3** ★ | Orbit-only: thermal group shown off with the reason and a "switch mode" action | TH-03 | 1 | none (ships with R2a) | `gui/spacecraft_editor.py` | none | no |
| **R4** ★ | Editor: computed columns (C, G, α, ε used, with source); a form per conductor kind; range pickers; case override editor with a parameter picker; cp(T) and k(T) table editor | TH-06, TH-07 | 4-5 | none | `gui/thermal_editor.py` (+ a new `gui/thermal_case_editor.py`) | none (same JSON) | no |
| **R5** | Review-ready results: worst-case table per node with the driving case; uncertainty margin and acceptance/qualification bands; studies kept and saved (CSV, in `thermal.json`); interactive plots with eclipse bands | TH-05, TH-09, TH-10 | 5-6 | R1 | `gui/thermal_widget.py`, `thermal/results.py`, `thermal/records.py`, `thermal/plots.py`, `schema/thermal.py` | yes: optional `margins` in `thermal` (v1 → v2), new fields in the record and CSV | temperatures no; verdicts change only when a margin is set (default 0 keeps today's) |
| **R2** | Thermal workspace on the rail: model, cases, solve, results and studies on one page with a side list | TH-02 | 6-8 | R2a, R4, R5 | new `gui/thermal_workspace.py`, `gui/main_window.py` | none | no |
| **R6** | Case matrix: a case can set an epoch or beta target and an attitude mode; the app finds the mission's beta range and runs a light orbit and attitude pass per case; "case × parameter" table | TH-04 | 8-12 | R1 | `thermal/cases.py`, `thermal/analysis.py`, `engine/` (light run), `schema/thermal.py`, GUI case editor | yes: case `epoch_utc`, `beta_target_deg`, `attitude` (schema step) | yes for new fields only; existing templates bit-identical |
| **R7** | Time-varying loads and heater control: dissipation profiles (table, eclipse, ops-plan modes, ground contacts), redundant thermostats, per-mode set points, duty-cycled heaters, heater energy reported to the power budget | gap | 6-8 | R4 | `thermal/network.py`, `thermal/solver.py`, `schema/thermal.py`, `operations/` reader | yes: `profile`, `control` (schema step) | only when used |
| **R8** | Radiation between parts and shading: view factors by Monte Carlo ray tracing on the model facets, enclosure exchange (radiosity) replacing typed links, shadowed external fluxes (arrays included) | gap; removes the shading warning | 10-15 | R4; 3D model thread (facets) | new `thermal/radiation.py`, `thermal/environment.py`, `thermal/network.py`, `thermal/geometry.py` | yes: `radiation` options (opt-in first) | **yes** (shading lowers face fluxes); golden files of 33/34 change when turned on there |
| **R9** | Sub-nodes: split a panel or radiator part into N × M nodes for gradients | gap | 6-8 | R8 | `thermal/generate.py`, `thermal/geometry.py`, results views | yes: node `split` | yes when used |
| **R10** | Project optical and material library: user entries (α, ε BOL/EOL, k, cp, density, source), EOL degradation over the mission | gap | 4-5 | R4 | `config/materials.py`, `thermal/library.py`, new library file and editor | yes: new library file, reference from scenario | only when used |
| **R11** | Network exchange: export nodes, GL, GR and loads to CSV and an ESATAN-style TMD/SINDA-style deck; import nodes and conductors from CSV/Excel | gap | 4-6 | R4 | new `thermal/exchange.py`, CLI flags | new export files; CLI flags | no |
| **R12** | Symbols and goal seek: named parameters used in fields, solve for a radiator area or a heater power that meets a limit | gap | 5-6 | R4, R5 | `schema/thermal.py`, `thermal/sweeps.py` | yes: `parameters` (schema step) | only when used |
| **R13** | Correlation: import measured temperatures (TVAC or telemetry), compare, fit chosen parameters | gap | 6-8 | R12 | new `thermal/correlation.py`, GUI | new input file | no (fitting proposes values) |
| **R14** | Tie-ins: thermal sensor and wheel-motor heat read or feed a network node (post-run first) | TH-11 | 3-4 | R2a | `engine/`, `thermal/network.py` | small | only when used |

★ = recommended first wave.

### Recommended first wave

Three threads, no file overlap. None of them changes a computed
temperature or a file format.

1. **R1 Solve uses the current thermal model** (thermal_widget solve path,
   main_window_run, engine helper). It changes public behaviour, which is
   why it is on the decision card.
2. **R2a + R3 Find it** (scenario tree, spacecraft section list, palette,
   template 20 title). The empty-state buttons of TH-08 go with R1 to keep
   `thermal_widget.py` in one thread.
3. **R4 Editor shows what the solver uses** (`thermal_editor.py` and a new
   case editor).

Then wave 2: R5 (results for reviews, needs the margin decision), R6 (case
matrix) and R2 (workspace). R8 (radiation and shading) after that, as the
first results-changing slice, opt-in.

**Overlap with running threads:** the visual comfort fixes touch theme
and sizing (possible conflicts in `gui/main_window.py` for R2a; rebase
before merging). The 3D models thread changes the templates' models and
facets (R8 and R9 depend on it). The 3D model editor review (`model-editor-2026-12.md`) covers face
picking (its S4), STEP import (wave 3), articulation (wave 4) and per-face
optics shared with thermal (wave 4). Face picking for thermal optics should
reuse its S4 rather than build a second picker.

### Decisions needed

- **D-1:** which slices to build first (decision card).
- **D-2 (with R1):** Solve uses the editor's thermal section when only
  that section changed. This is a public behaviour change.
- **D-3 (with R5):** default uncertainty margin (proposal: 0 K, so today's
  verdicts stay, with a per-project setting; ECSS practice is about 10 K
  before a thermal balance test) and the schema step.
- **D-4 (with R8):** shading and radiation on by default for new models,
  and whether templates 33 and 34 switch (golden files change).

---

## Sources

- C&R Technologies, RadCAD: https://crtech.com/products/radcad
- C&R Technologies, Thermal Desktop: https://www.crtech.com/products/thermal-desktop
- C&R Technologies, SINDA/FLUINT: https://www.crtech.com/products/sindafluint
- AGI/Ansys, STK SEET Basic Thermal model: https://help.agi.com/stk/Content/seet/Sat_Basic_Thermal.htm
- STK and Thermal Desktop workflow (LSAS support article): https://lsas-tec.freshdesk.com/support/solutions/articles/150000138602-thermal-modelling-in-stk-and-thermal-desktop
- Airbus, Step-Tas and Thermisol/Esatan model conversion guideline (2024): https://mediaassets.airbus.com/pm_38_679_679495-jur38vxs34.pdf
- ESA Thermal Workshop 2025, ESATAN-TMS 2026 developments: https://indico.esa.int/event/568/contributions/11285
- DLR, ICES-2026-321 (ESATAN-TMS case matrix example): https://elib.dlr.de/226058/1/ICES-2026-321.pdf
- ECSS-E-ST-31C Thermal control (reader copy): https://ecss-reader.pages.dev/docs/standards/engineering/ECSS-E-ST-31C
- In repository: `docs/models/thermal.md`, `docs/user-manual/thermal.md`,
  `docs/developer/thermal-design.md`, `docs/developer/thermal-decisions.md`.
