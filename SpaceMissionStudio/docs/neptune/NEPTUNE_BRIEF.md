# Brief: NEPTUNE as a second orbit propagator in SpaceMissionStudio

You are working in `0h3xn4/basilisk_space-mission-studio`. I am the repository owner. Read `SpaceMissionStudio/CLAUDE.md`, `SpaceMissionStudio/CONTRIBUTING.md` and `SpaceMissionStudio/docs/developer/README.md` first. They apply to this task, except where this brief says otherwise.

## 1. Goal

SpaceMissionStudio (SMS) propagates every orbit with Basilisk's numerical integrators. Add NEPTUNE (https://github.com/Space-Systems/neptune, Apache-2.0, Fortran 2008) as a second propagator that a user can select, with three capabilities:

1. **Orbit-only runs.** In a scenario with `simulation_mode: orbit_only`, the user can choose NEPTUNE instead of Basilisk to propagate the trajectory. The results appear in SMS like any other run.
2. **Covariance propagation.** NEPTUNE propagates a 6x6 position and velocity covariance together with the state. SMS has no covariance propagation today, so this is a new feature: inputs, result series, plots and exports.
3. **Cross-check.** Basilisk stays the propagator, NEPTUNE propagates the same initial state with matched force models, and SMS reports the differences between the two trajectories.

Why: NEPTUNE has a variable-step Störmer-Cowell integrator, force models that SMS lacks (more Earth gravity fields, JB2008, horizontal wind, albedo, solid and ocean tides) and covariance propagation. An independent second propagator also gives users a way to check an orbit result.

The Basilisk path must stay exactly as it is. A user who never selects NEPTUNE must see no change in any result.

## 2. How this task runs: an approval gate

This task has two phases. **The gate between them overrides the "Work until the task is complete" rule of `CLAUDE.md`.**

- **Phase 1: investigation and design.** You read both codebases, build NEPTUNE in a scratch folder, run small prototypes to remove the main risks, and write the design and the milestone plan (section 8). You open one documentation-only pull request with them, do not merge it, and stop. Phase 1 adds no production code, no schema change and no dependency.
- **Phase 2: implementation.** It starts only after I approve the design in writing. Then the autonomous workflow of `CLAUDE.md` applies again, milestone by milestone (section 9).

## 3. Decisions already made

Do not reopen these. If one proves unworkable, stop and tell me why, with the alternatives (section 10).

| Topic | Decision |
|---|---|
| Roles | Orbit-only runs and the cross-check. No hybrid mode (NEPTUNE trajectory with Basilisk attitude) and no new planner geometry source in this work. |
| Interface | In-process: SMS loads NEPTUNE as a native library and calls it directly. Not a subprocess that runs `neptune-sa`. |
| NEPTUNE source | Unmodified and pinned to a release. Any wrapper or binding code lives in SMS and links against the unmodified library. |
| Distribution | Bundled in the SMS installers (Linux `.deb`, Windows setup program), with the data files NEPTUNE needs. |
| Covariance | Part of the first version, not a later extension. |
| Scenario settings | The existing gravity, drag and radiation-pressure fields are mapped to NEPTUNE's nearest equivalent, so one scenario can run on either propagator. An optional NEPTUNE block holds the settings that only NEPTUNE has. |
| Workflow | Design first, then stop for my approval (section 2). |

## 4. Owner authorisations

These are exceptions or clarifications to the hard rules of `CLAUDE.md`. Record each one you use in the decisions file.

- **Dependencies.** The rule says a new dependency goes in the `gui` extra only. NEPTUNE and what it needs (libslam, possibly OPI, the Fortran runtime libraries, its data files) are allowed as an optional engine component. They must be pinned to an exact commit, and every licence must be checked from the actual licence text, not assumed (section 6.6).
- **Workflows.** You may change the SMS workflows in `.github/workflows/spacemissionstudio*.yml`. Everything else outside `SpaceMissionStudio/` stays untouched, as the rule says. NEPTUNE's source, build scripts and binding code go under `SpaceMissionStudio/`. Prefer fetching NEPTUNE by pinned commit in a build script over a git submodule, because a submodule needs a `.gitmodules` file in the repository root. If a submodule is clearly better, propose it at the gate.
- **The statement "Every number comes from Basilisk".** With NEPTUNE this is no longer true for every run. Update the README and the documents that repeat it so that they stay accurate, and make every run say which propagator produced its numbers.
- **Golden files.** No exception. The golden files of the existing templates stay byte-identical. New templates for NEPTUNE get their own golden files.

## 5. What I already know (verify it, the code moves)

I read both repositories on 2026-12-09. Treat this as a starting point, check each item, and correct the design where the code says otherwise.

**SpaceMissionStudio** (version 2.24.0, Basilisk 2.12.0, Python 3.14, `CURRENT_SCHEMA_VERSION = 9`):

- `spacemissionstudio/engine/service.py`: `SimulationService` builds and runs every simulation. `_INTEGRATORS` maps `sim_settings.integrator` to `euler`, `rk2`, `rkf45`, `rkf78`. `_orbit_ic_to_rv` turns classical elements, a Cartesian state or a TLE (SGP4, then TEME to EME2000) into the initial position and velocity.
- `spacemissionstudio/schema/scenario.py`: `SimSettings`, `SUPPORTED_INTEGRATORS`, `SUPPORTED_SIMULATION_MODES = ("full_attitude", "orbit_only")`, `GravityConfig` (`central_body_degree`, `third_body_perturbers`), and `Scenario.validate()`, which mirrors the engine's refusals. Migrations are in `schema/migrations.py`.
- A run longer than 100 days is split into segments (`engine/long_run.py`) because of a Basilisk time limit. That limit does not apply to NEPTUNE.
- Existing building blocks to reuse: `engine/run_comparison.py` and the Results > Compare page (cross-check), `engine/ccsds_odm.py` (exports), `engine/findings.py` and `engine/scenario_checks.py` (rules and pre-run checks), `engine/build_journal.py`, `engine/effective_config.py`, `output_provenance.py` and `dependencies.py` (provenance), `config/` (parameters and the model registry), `engine/monte_carlo.py`, `temp_folders.py`, and `compliance/validation/make_gmat_references.py` (an earlier comparison with an external tool).
- SMS frame and time conventions: inertial frame EME2000 (SPICE `J2000`), SI units (m, m/s, kg), scenario epoch in UTC, simulation time in TDB seconds.
- Platforms: Linux x86_64 (`.deb`), Windows x86_64 (setup program), a wheel, and Linux aarch64 from source only. The installers work offline. The release workflow checks a fixed set of release files.

**NEPTUNE** (head `9c4b4ca` of 2026-07-01, CHANGELOG version 1.2.0, latest tag `v2026-06-30`):

- `src/numint.f90`: the state integrator is the variable-step Störmer-Cowell method (`varstormcow`). The fixed-step Gauss-Jackson option is not implemented and calls `stop`. Covariance uses the state transition matrix, integrated with RK4 by default (Taylor and RK8 also exist).
- Interfaces: a Fortran API on `Neptune_class` (`setNeptuneVar`, `getNeptuneVar`, `initNeptune`, `propagate`, `getNeptuneData`), and an OPI plugin with C bindings (`src/propagatorschnittstelle.f90`) that also passes covariance. There is no other C interface.
- Units are km, km/s and km² (surface areas too). The inertial frame is GCRF. Covariance output exists in the inertial and the UVW frame.
- Limits: Earth-centred (plus Moon-centred input and output), geopotential degree at most 85, third bodies Sun and Moon only.
- Hazards for in-process use: `stop` statements in library code (`numint.f90`, `hwm07.f90`), module-level `save` variables, log files written to the current directory, and text written to standard output.
- Build: gfortran 8 or newer, CMake 3.12 or newer, MSYS2 MinGW64 on Windows. Dependencies come as submodules: libslam, OPI, pFUnit (tests only).
- Data: `work/data` is about 104 MB (gravity fields, DE ephemerides, EOP, space weather, tide and wind files).

**Not verified by me. Find out in Phase 1:**

- the licences of libslam, OPI, each NEPTUNE data file, the bundled model code (NRLMSISE-00, JB2008, HWM07) and the Fortran runtime libraries;
- whether NEPTUNE builds and gives the same results on Windows with a toolchain the SMS release workflow can use;
- whether SMS runs a simulation in the GUI process (a thread) or in a child process;
- which frames and units NEPTUNE accepts for an input covariance;
- whether propagating in several consecutive calls without a reset gives the same result as one call (needed for progress and cancel);
- what `engine/ccsds_odm.py` already does with covariance.

## 6. Requirements

Names of new fields and files below are suggestions. Choose names that fit the existing schema and say so in the design.

### 6.1 Orbit-only runs with NEPTUNE

- A scenario setting selects the propagator, for example `sim_settings.propagator` with `"basilisk"` (default) and `"neptune"`. It needs a schema version step and a migration that gives every older file `"basilisk"`.
- NEPTUNE is accepted only where it can model the scenario. Refuse every other case in `Scenario.validate()` and in the engine, with a message that names the field and the fix, in the style of the existing rules. At least: `full_attitude` mode, mission sequences, station keeping and other orbit control, formation control, a central body other than Earth, polyhedral gravity, a gravity degree above 85, third bodies other than Sun and Moon. Never clamp or drop a setting silently.
- Fields that do not apply to NEPTUNE (for example `sim_settings.integrator`) are shown as not applicable, not silently ignored.
- Convert the initial orbit to a Cartesian state with the existing SMS code, then hand that state to NEPTUNE. Both propagators must start from the identical state vector. A TLE is still converted by SMS.
- A scenario with several spacecraft propagates each one independently.
- Do not segment NEPTUNE runs at 100 days. Before a run, check that NEPTUNE's data (EOP, space weather, ephemerides) covers the whole span, and refuse the run if it does not.
- A re-entry ends the run cleanly, as it does today.
- **Result series.** List every series that a Basilisk `orbit_only` run records (position, velocity, elements, mean elements, altitude, ground track, eclipse, ground-station access and the rest). For each one, the design says how a NEPTUNE run produces it, or that it is absent. Derive series from the NEPTUNE trajectory with existing SMS code where that code does not need a running Basilisk simulation. An absent series is named in the run summary. I decide on this list at the gate.
- Decide in the design whether Monte Carlo batches work with NEPTUNE in the first version or are refused.

### 6.2 Mapping of settings and conventions

Write the mapping as a table in the design, one row per quantity, with the SMS field, the NEPTUNE variable, the unit conversion and a test. It must cover:

- **Frames:** EME2000 in SMS, GCRF in NEPTUNE. The frame bias is about 23 mas, which is about 0.8 m in low Earth orbit. Decide how to handle it, and write the decision down. `engine/tle.py` already documents how SMS treats this bias.
- **Time:** UTC epochs, TDB simulation time, leap seconds, and the Earth orientation data each side uses.
- **Units:** m, m/s, kg, m² in SMS; km, km/s, km² in NEPTUNE.
- **Gravity:** SMS uses GGM03S, and NEPTUNE offers EGM96, EGM2008 and EIGEN-GL04C. The shared degree field maps directly. The gravity model is a NEPTUNE-block setting. State the Earth gravitational parameter and radius each side uses.
- **Drag:** the atmosphere model, the space-weather data, drag coefficient, area and mass. Check the definition of each coefficient on both sides instead of copying numbers. Where possible, feed NEPTUNE the same space-weather and Earth orientation data that SMS uses, so that the cross-check compares propagators and not input files.
- **Radiation pressure:** area, coefficient definition, and the shadow model.
- **Third bodies:** the ephemerides each side uses.
- **Output:** how `dynamics_task_rate_s` and `record_interval_s` map to NEPTUNE's output step.
- **The NEPTUNE block:** gravity model, atmosphere model (including JB2008), horizontal wind, albedo, solid tides, ocean tides, integrator tolerances, re-entry altitude and the covariance settings of 6.3. Its defaults give the closest match to what the Basilisk run models (the extras off), so that a difference between the two propagators can be explained. Each setting has a unit, a default, help text and an entry in the generated field documentation.

### 6.3 Covariance propagation

- **Input:** an initial 6x6 covariance per spacecraft, with its frame and units stated. Validate that it is symmetric and positive semi-definite. Allow at least a full matrix and a diagonal given as standard deviations.
- **Settings:** the integration method and step, the gravity degree for the variational equations (not above the degree of the state propagation), and the switches for drag, Sun, Moon and radiation-pressure partial derivatives.
- **Output:** the covariance as result series in the inertial frame and in the radial, along-track, cross-track frame, with the one-sigma position and velocity per axis, plots for them, and export in the CCSDS formats SMS already writes, where the format has a covariance block.
- Covariance exists only for NEPTUNE runs. A Basilisk run says that it has none.
- Document the limits plainly: it is a linearised, Gaussian, 6x6 propagation.

### 6.4 Cross-check

- Available for `orbit_only` scenarios that NEPTUNE can model. Basilisk produces the run. NEPTUNE propagates the same initial state with the mapped settings.
- Report the position and velocity differences over time: magnitude, and radial, along-track and cross-track components, with the largest and the final values. Build on the existing run comparison.
- The report lists every known modelling difference between the two runs (gravity field, constants, frame bias, shadow model, atmosphere inputs, integrator), so the user can interpret the numbers. It does not call the difference an error of either tool.
- Offer it on the command line, in the Python API and in the GUI.

### 6.5 In-process binding and safety

- Compare the two ways to reach the unmodified library: NEPTUNE's OPI plugin, or a thin Fortran wrapper with C bindings that is built inside SMS and linked to NEPTUNE. Consider the extra dependency, access to covariance and the ephemeris table, error reporting, and build effort. Recommend one.
- The Python binding module is free of Basilisk and of the GUI, like the other engine helpers.
- **A NEPTUNE failure must not take SMS down.** A Fortran `stop`, a crash or a hang in the library must not close the GUI, lose unsaved work or corrupt a result. Show how the design guarantees this. If it cannot be guaranteed with the library loaded in the GUI process, load it in a worker process, and tell me at the gate.
- NEPTUNE writes no file outside an SMS temporary folder and prints nothing to the user's console.
- State the concurrency model: one NEPTUNE instance per process or per thread, and how this works with Monte Carlo batches and with the parallel tests.
- A NEPTUNE run has progress and cancel, and never blocks the GUI thread. Show that the way you split a propagation for progress and cancel does not change the result, or state the measured effect.
- NEPTUNE error codes become SMS errors with a clear message.
- Where the library is absent (a source install, Linux aarch64), SMS still works. The NEPTUNE choice is disabled with a reason and a pointer to the build instructions.

### 6.6 Build, bundling and licences

- Pin NEPTUNE and its dependencies to exact commits. Use the latest release tag unless you have a reason for another commit, and record the reason.
- Build NEPTUNE in CI for Linux x86_64 and Windows x86_64, and bundle the library, its runtime libraries and its data files in both installers. Decide what the wheel contains, and say how the release file checks change.
- Bundle only the data files the supported options need. Report the size added to each installer.
- NEPTUNE fetches nothing at run time. Updates of its Earth orientation and space-weather data go through the existing reference-data mechanism of SMS, with the user's consent.
- **Licences.** Check the licence of NEPTUNE, libslam, OPI (if used), every bundled data file, the atmosphere and wind model code, and the Fortran runtime libraries. Record each in `THIRD_PARTY_NOTICES` through the existing generator and in `docs/THIRD_PARTY_ASSETS.md`. If a licence does not allow bundling, or you cannot determine it, do not bundle that item: stop and report it.
- The installers still install and run offline. The release workflow runs one NEPTUNE scenario from each installed package.

### 6.7 Front ends

- **Command line and Python API:** the propagator choice, the NEPTUNE settings, the covariance and the cross-check are all usable without the GUI.
- **GUI:** the propagator choice, the NEPTUNE settings, the covariance input, the covariance results and the cross-check, by the design rules of `CLAUDE.md`. A matrix is a `ValueTable`, never a sentence of numbers. Run the screenshot harness at the end of the GUI milestone.
- At least one new template shows a NEPTUNE run with covariance.

### 6.8 Records and transparency

Follow the hard rules of `CLAUDE.md`. In particular:

- the schema version step and the migration;
- a decisions file for this feature, and `docs/changes.md`;
- a page in `docs/models/` for the NEPTUNE propagator (method, inputs, outputs, assumptions, limits, references, evidence) and an entry in the model registry, so that a run records the model it used;
- provenance of every NEPTUNE run: the propagator, NEPTUNE's version and commit, every NEPTUNE setting in effect, and a hash of every data file used;
- the user manual (then `scripts/sync_help.py`), the field help, the CHANGELOG, and the compliance documents through their generators;
- every number a NEPTUNE run shows can be traced, as the definition of done requires (`docs/definition-of-done.md`).

## 7. Verification

Set every tolerance from a measurement, and write the measured value next to it. Do not claim an accuracy you have not measured.

- All existing tests pass, none is weakened, and the existing golden files are byte-identical.
- **Wrapper fidelity:** for the same inputs, NEPTUNE called from SMS gives the same trajectory and covariance as NEPTUNE's own executable. This proves that the binding adds no error in units, frames or epochs.
- **Two-body:** NEPTUNE in SMS against the analytical Kepler solution, like the existing two-body test.
- **Basilisk against NEPTUNE:** one perturbation at a time (J2, full gravity field, drag, radiation pressure, Sun and Moon), then all together. Record the differences in the models page and the verification report. Investigate every difference you cannot explain. A large unexplained difference is more likely a mapping mistake than physics.
- **Covariance:** it stays symmetric and positive semi-definite; the two-body case agrees with the analytical state transition matrix; the frame transformation round trip is exact to rounding; and one short case is compared with the spread of a Monte Carlo batch, with the measured agreement stated.
- **Refusals:** one test for each unsupported combination of 6.1, and one for the missing library.
- **Platforms:** the tests run on Linux and Windows in CI. Check whether a NEPTUNE run made on one platform reproduces on the other within the tolerance of the existing reproduction test, and report the measured difference if it does not.
- **Robustness:** a forced NEPTUNE failure leaves SMS running, with a clear error.
- **Performance:** the run time of NEPTUNE and of Basilisk on one reference case, measured and recorded.

## 8. Phase 1 deliverables

Follow the pattern of the user-interface overhaul (`docs/ui/UI_OVERHAUL.md` as the brief, `docs/ui/UI_OVERHAUL_PLAN.md` as the plan):

1. `docs/neptune/NEPTUNE_BRIEF.md`: this brief, unchanged.
2. `docs/neptune/NEPTUNE_PLAN.md`, the design, with:
   - the architecture, and where NEPTUNE enters `SimulationService` or sits beside it;
   - the binding choice of 6.5, with the comparison and the crash-safety design;
   - the mapping table of 6.2 and the result-series list of 6.1;
   - the schema changes, with example scenario snippets, and the migration;
   - the covariance design of 6.3 and the cross-check design of 6.4;
   - the build, bundling and licence findings of 6.6, including the Windows result and the installer sizes;
   - the test plan of section 7 with the first measured numbers from your prototypes;
   - the milestones, each with its scope, its pull requests, its acceptance tests and a rough size;
   - the risks, and every question that needs my decision, each with your recommendation.
3. What your prototypes showed. At least: NEPTUNE built at the pinned commit on Linux, called from Python through the candidate binding, and a two-body and a J2 comparison with Basilisk. Keep prototype code out of the pull request, or put it in a clearly marked scratch branch.
4. One documentation-only pull request against `develop` with these files. Do not merge it.
5. A short final message: the recommendation, the open questions, anything you could not verify, and the pull request link. Then stop.

## 9. Phase 2 milestones (after my approval)

This is my proposed order. Change it in the plan if you have a better one, and say why.

1. **Build and binding:** the pinned NEPTUNE build for Linux and Windows in CI, the binding, availability detection, and the wrapper-fidelity tests.
2. **Orbit-only runs:** schema, migration, mapping, refusals, engine integration, provenance, command line and API.
3. **Covariance:** inputs, engine, result series, exports.
4. **Cross-check:** engine, command line and API, report.
5. **GUI:** all of 6.7.
6. **Packaging and records:** installers, licences, notices, release checks, user manual, models page, compliance documents.

Each milestone has its own pull request or pull requests and leaves every test green. Do not let a half-finished feature reach a release: merge the milestones into one integration branch and bring that into `develop` with a final integration pull request, unless the plan proposes a safer way and I approve it. The release rules of `CLAUDE.md` apply after that merge.

## 10. Stop and ask

In addition to the stop conditions of `CLAUDE.md`, stop and report when:

- a decision of section 3 cannot be met (for example, the in-process design cannot be made crash-safe, or bundling is not possible on Windows);
- the work would need a change to NEPTUNE's source, to Basilisk, or to an existing golden file;
- a licence blocks bundling or cannot be determined;
- a difference between Basilisk and NEPTUNE stays unexplained after investigation;
- a hard rule of `CLAUDE.md` conflicts with this brief in a way that section 4 does not cover.

Report what you found, the options and your recommendation. Do not work around the problem.

## 11. Out of scope

- A hybrid mode (NEPTUNE trajectory with Basilisk attitude, power or sensors).
- NEPTUNE as a geometry source of the operations planner.
- Manoeuvres and mission sequences with NEPTUNE.
- Moon-centred NEPTUNE propagation.
- Changes to NEPTUNE itself, and changes to how the Basilisk path computes.

The design should not make any of these harder to add later. Name the ones that would be cheap to add.

## 12. Final report of each phase

As `CLAUDE.md` requires: what changed, the pull request links, the decisions you made, the measured numbers, and anything that was blocked or left unverified.
