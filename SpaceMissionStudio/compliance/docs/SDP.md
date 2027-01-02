# SpaceMissionStudio: Software Development Plan (SDP), with the configuration management description

DRD: ECSS-E-ST-40C Annex O
Document: SMS-SDP, issue 1 (draft), 2026-10-08; release lines updated 2026-10-14; Python 3.14 only from 2026-10-27. Remediation R14.

**Status:** draft.
- It describes how the tool is developed now, after the audit introduced
  CI, a coding standard, traceability and these documents.
- Organisation, schedule, reviews and risk management need people: H01,
  H02, H05.

**SCMP:**
- E-ST-40C refers to a software configuration management plan (SCMP)
  (for example 5.3.2.4e).
- The SCMP DRD is in ECSS-M-ST-40C, which is **not among the supplied
  documents**. Its required contents could therefore not be checked.
- Section 6 of this SDP describes the configuration management that is
  in place. It does not claim to meet an SCMP DRD.

## 1 Introduction (O.2.1<1>)

This plan describes how SpaceMissionStudio is developed and maintained:
- objectives;
- life cycle;
- methods;
- environment;
- documentation;
- configuration management.

It applies from the ECSS/CCSDS audit (2026-10-08) onwards.

## 2 Applicable and reference documents (O.2.1<2>)

| Ref. | Document |
|---|---|
| AD1 | ECSS-E-ST-40C Rev.1; ECSS-Q-ST-80C Rev.2 |
| RD1 | `compliance/phase0_tailoring.md`: category C tailoring |
| RD2 | `compliance/compliance_matrix.csv`: the coverage matrix of the tailored requirements |
| RD3 | `coding_standard.md`; SVerP; SValP; SUITP; SMP; SPAP |
| RD4 | `compliance/human_actions.md` |

## 3 Terms, definitions and abbreviated terms (O.2.1<3>)

| Term | Meaning |
|---|---|
| CI | The GitHub Actions workflows `.github/workflows/spacemissionstudio.yml` (tests and checks on every change), `spacemissionstudio-windows-installer.yml` (the Windows setup program) and `spacemissionstudio-release.yml` (a tag's release files, built, installed and attached) |
| Supplier | The developer: the user, assisted by an AI coding assistant that writes most of the code and documents |
| AR | Acceptance review |
| CDR | Critical design review |
| PDR | Preliminary design review |
| QR | Qualification review |
| SCMP | Software configuration management plan |
| SPA | Software product assurance |
| SRR | System requirements review |

## 4 Software project management approach

### 4.1 Management objectives and priorities (O.2.1<4.1>)

The objectives, in order:
1. **Results the user can trust and trace:** validated models, recorded
   provenance, stated limitations.
2. **No modification of the reused Basilisk framework.**
3. **Offline by design.**
4. **Usability for mission analysts.**

### 4.2 Master schedule (O.2.1<4.2>)

No project master schedule exists. Development is continuous and driven by
the user's requests. Releases are made when the user decides, tagged, not
signed (decision 11). The current release is 2.41.0, published on 2027-01-02; 2.25.0 was prepared on 2026-12-11 and never published.
The table gives each release with its date, newest first.

| Release | Date | Contents |
|---|---|---|
| 2.41.0 | 2027-01-02 | A comparison with 24 outside programs and sources, and its corrections (#690 to #695): the gravity of Jupiter, Mercury, Mars and Venus (K-79), Lambert transfers with whole turns (K-80), the heights of the US Standard Atmosphere 1976 (K-81), the Sun's axes (K-82) and the planner's windows (K-83). These change results. A complete flight software in C that the app writes, with template 58, and settings that change how the app works. Minor release. |
| 2.40.0 | 2027-01-01 | A faster app with a clearer look, and the fixes of a test of the whole app (#682 to #687): runs on a Linux desktop with a decimal comma (K-74), new names that reach every section (K-75), pictures of the satellites on Home, and warnings before a run that cannot work. Three workarounds for Basilisk 2.12 are gone. The results of every scenario change a little, and a Monte Carlo batch draws other cases for the same seed. Minor release. |
| 2.39.0 | 2026-12-31 | Values in the 3D view that fit the scenario, also during a run (#668 to #679): a calm card of six values at most, the pointing error of Target pointing, the pace of the live view and the loops with device firmware in C++, no command to NASA cFS before it is connected, and documents that match the app. No simulation result changes. Minor release. |
| 2.38.0 | 2026-12-30 | A run on the Software Bus of NASA cFS, and attitude controllers (#647, #655 to #658 and #660 to #665): commands, mode changes, plans and events from cFS, the files for it, a record and its repeat, with template 56; a controller to choose, to design without code or to write in C, with a test, the frequency response and template 57; a gallery of all satellites; no JSON boxes in the forms (scenario schema versions 47 to 49); the app's modules of each step in C++, so that long runs take less time. Results change by rounding only, but for a formation with the continuous control law (K-69). Minor release. |
| 2.37.0 | 2026-12-30 | A run connected to a ground tool, and payloads (#637, #640 to #646 and #648 to #653): telemetry and commands over TCP or UDP with files for Yamcs, AIT-Core and XTCE 1.2; eight kinds of payload with template 55 (scenario schema versions 45 and 46); the ground that the cameras see, the times for a picture of a place, a sharper Earth and thicker lines in the 3D view; quaternions with the scalar part last; a faster start and thermal contact search. No result of a run changes. Minor release. |
| 2.36.0 | 2026-12-29 | Spacecraft with moving parts, on Basilisk 2.13.0 (#613 and #623 to #636): arms and booms, solar arrays and booms that open during a run, docking and separation, a guided approach, an arm that catches a spacecraft, contact studies and joint loads, with templates 53 and 54 (scenario schema versions 39 to 44); a detailed satellite in every template, nine of them with solar array drives; the orbit and the attitude in numbers in the 3D view, and a colour of its own for the ground track. Results move a little with Basilisk 2.13.0, those of the templates with an attitude with their new satellites, and those of meshed thermal parts in a moved group (K-61 corrected). Minor release. |
| 2.35.0 | 2026-12-28 | A faster app on Linux and Windows, and tools for the orbit (#596 to #612, #614 to #619): the plots, the 3D views, the look and the scenario's forms in C++, with the ray tracing and the thermal solver; a Windows setup program built with GCC, without Microsoft files; the central bodies' maps and the eclipse light in the 3D view; orbit design, coverage, orbit knowledge, Sun outages, a TLE from a run and the trajectory difference; more stop events and finite burns; the B-dot detumble with template 52 and wheel rotor modes (scenario schema versions 37 and 38); pages for beginners, for the sources and for the disclaimer; the fork's Basilisk folders brought up to the original. Runs with pulsed thrusters give other results (K-59 corrected). Minor release. |
| 2.34.0 | 2026-12-27 | Your own flight software closer to the simulation, and more physics (#581, #583 to #585, #588 and #589, all landed with #592, and #594): starters in Python and C++, commands and events, telemetry packets, several spacecraft in one SIL run and SIL in Monte Carlo batches, modules and pointing modes by choice, and firmware built by its own Makefile or CMake project; the radiation dose behind an aluminium shield; gravity fields for the Moon, Venus, Mercury and Jupiter and magnetic fields for Mercury and Jupiter; the push of the Earth's albedo and infrared; the system modes of the power budget as the load of a run, Eb/N0 and attenuation tables, and one budget report; Sun-tracking arrays in the ray-traced thermal model (scenario schema versions 34 to 36, budgets section 4, thermal section 12); the notices of the libraries inside Basilisk. Ray-traced Arrays with drawn fixed wings gives other temperatures (K-57 corrected). Minor release. |
| 2.33.0 | 2026-12-26 | A quicker window, and values that the app finds or replaces (#570 to #573, #575 to #580, #582, #586 and #587): the window answers during a calculation, right after the start, and when you open, undo or type; parameter sweeps, solving for values and overrides of the built simulation; JPL's DE440 ephemeris; Monte Carlo dispersions of any module attribute; model choices on the page that uses them; Copy as script on Compare and Monte Carlo; the firmware section edited in the app (scenario schema versions 29 to 33). No result changes. Minor release. |
| 2.32.0 | 2026-12-26 | Firmware in the loop, transparency and the rest of the December reviews (#539, #540, #543 to #546, #548, #549, #551, #552, #554, #555, #557, #558 and #560 to #568): your own firmware built and tested in the app with ten device interfaces, SIL criteria, faults and checks, and a C compiler in the installers; the debug run, the script export with the Basilisk calls and Copy as script; more sensors, attitude modes, control moment gyros, slosh, the Jacchia-Roberts atmosphere, facet shadowing, more libration-point orbits with station keeping, task rates and the trapped radiation page (scenario schema versions 17 to 28); thermal profiles, heater control, parameters, material library, correlation and network files (thermal section versions 7 to 11); joints and glTF for STK; the Budgets area folded into the subject areas; rkf45 with its own tolerance, so results of rkf45 runs change slightly. Minor release. |
| 2.31.0 | 2026-12-25 | Longer and more accurate orbit runs and two more subject areas (#520, #522, #524, #526 to #538, #541, #542, #547): the Prince-Dormand 8(7) integrator `dp87` for long orbit-only runs; rkf78 and rkf45 with the eclipse and the air density at mid-step, so results of existing runs can change; attitude gains from a bandwidth and a damping ratio (scenario schema versions 15 and 16); the Orbit area with its sections, lifetime, propellant and results; the Power area; the Model area's Overview, equipment list, mass budget and design checks; the spacecraft form cut by subject; section, labels, grid and handles in the 3D model view; plots in the Earth-fixed or orbit frame; read-out and zoom on the thermal plots; Monte Carlo orbit envelopes, Add cases in the window and the convergence plot; full tests on every push to `develop`. Minor release. |
| 2.30.0 | 2026-12-19 | Thermal you can follow and ideas from NASA's 42 (#500 to #519, #521, #523): the Solve monitor with live progress and Cancel, one Thermal workspace with the workflow strip and kept solves, the 3D views with readouts and one colour scale, the mesh workbench with triangles, face sizes and kept Generate choices (thermal section version 6); Sun-tracking solar arrays, links between two terminals with Doppler and template 49, the attitude timeline, libration-point orbits and template 50 (scenario schema versions 11 to 14); Results › Sky View, Results › Relative Motion, wheel imbalance jitter in the pointing budget, the attitude gains read-out, control margins and actuator sizing; the workspace kit, the rail order and the Model, Comms and Attitude areas; a closed 3D model editor that does not wait for its job; CI shards by measured time. Minor release. |
| 2.29.0 | 2026-12-18 | Meshed thermal, the 3D model editor and flight software in the app (#482 to #499): meshed thermal nodes with a banded temperature map, Generate always meshing through a dialog with a live preview, templates 33, 34 and 48 meshed; the worst case per node with review margins, cases at their own epoch, beta angle or attitude, and opt-in ray-traced radiation (thermal section version 5); placement, groups, multiple selection, measuring, the mass report and STL, glTF and STEP import in the 3D model editor; the exported flight software built in the app, the live SIL panel with Stop above, SIL run records with offline replay and the timing tab; Home in about 1 s; every value a template sets in a form row and Help › Template files; lifetime against altitude on the End of Life page; the meshed thermal solver kept off the BLAS thread pool; the Generate dialog's preview stopped when it closes; the release Windows smoke test stopped from outside. Minor release. |
| 2.28.0 | 2026-12-17 | Templates closer to real missions and a quicker Home (#468 to #480): datasheet sensors, four-wheel pyramids, degree-80 gravity and real power loads in 14 templates and the spacecraft presets; thermal models on templates 23, 26, 35 and 36; template 48 with a 39-node thermal model; Home with Continue, pins, a filter and the recovered-work card; the visual sweep fixes VS-01 to VS-17; one spacing grid, one Export menu on Results › Plots, a plasma scale for temperatures and commands in sentence case; the theme-switch crash fixed; the release guard without Issues. Minor release. |
| 2.27.0 | 2026-12-16 | Thermal, flight software and the 3D model editor (#452 to #465): Thermal and Software areas on the navigation rail; Run › Thermal solves the edited thermal model, and the thermal editor shows the values the solver uses; SIL failure reports, readable signal names and debug mode; undo and redo, part picking and standard views in the 3D model editor; typed units in every number field; a 3D model for every template spacecraft, which sets its mass properties; the visual comfort fixes and a Dim theme; records as one file per change and the release guard. |
| 2.26.0 | 2026-12-15 | The December 2026 audit: 79 of 81 findings fixed in full and 2 in part (#427 to #447, and the density timestamp in the release pull request). Runs whose results are not valid say so (CLI exit 6, `validate` exit 5); stale results and analyses show a banner; event edges midway between samples; eclipse, panel and density series stamped with their state's time; access from the geodetic elevation; OEM segments at impulsive burns; commented CSV headers; scenario IDs (schema version 10), pinned runs and Compare › Environment; packages without data of unclear redistribution right; pinned build tools and Actions; the GUI's worker threads detached; the main window, schema and command line split into modules. Includes the unpublished 2.25.0 (See the pipeline, R2 complete). Minor release. |
| 2.25.0 | 2026-12-11 | See the pipeline, R2 complete: Run › Pipeline with its table, its graph by spacecraft and task, the module inspector and a build before the run; the `pipeline` command and `pipeline.json`; the build journal of every module that a template builds; the field-usage map and the Inspector's Used by table; Explain's Simulation section; "Configured by" from the build journal. The User Manual restructured into 18 task-first chapters, in a redesigned Help window. The PDF editions in the installers, not on the release page (11 files). CI runs once per commit, in shards. The scenario file is still at schema version 9. |
| 2.24.0 | 2026-12-09 | See the pipeline, the engine base of R2: the pipeline model with each module's class, rate, inputs, spacecraft and device; the build journal with the dynamics and the gravity; the reader of a module's attributes and a message's payload, with the C types and units of the vendored headers. Evidence of a crashed test worker on Windows CI. Nothing that users see changes. The scenario file is still at schema version 9. |
| 2.23.0 | 2026-12-08 | Trace every number, the rest of R1b: the traces of the design checks, the model analyses, re-entry, the operations plan's resources, the Budgets area's pages, the thermal summary, the Monte Carlo statistics with their runs and the overview's tiles; the deep trace on the ADCS template. A crash of the Exports page fixed. The space weather refreshed. |
| 2.22.0 | 2026-12-08 | Monte Carlo phase C: the errors of burns, thrusters and reaction wheels, the propellant load and the centre of mass, custom outcomes, cases added to a batch with the convergence of each requirement, percentile envelopes and Latin hypercube sampling. Trace every number: the field paths of every form, the Inspector's field and source sheets, `trace.json` in each run folder, the calculation report, the mass, power and pointing budgets' traces and the deep trace of a sample. The thermal page's fixes on Windows. The scenario file moves to schema version 9. |
| 2.21.0 | 2026-12-08 | Trace every number, the Trace panel: "How was this computed?" on the results pages, the plots and the Dashboard, sources that open, a trace saved as a file, and a test that keeps every number explained. The project file (`.smsproj`) on the command line and in the app. The pointing budget's errors measured from a run (scope C). The PDF editions attached to each release. NASA MSFC's December 2026 prediction, and the bundled space weather refreshed. The scenario file is still at schema version 8. |
| 2.20.0 | 2026-12-07 | Trace every number, first part: trace record version 2 with the equation catalogue, the lineage of every series, the trace of a plot point, "How was this computed?" and "Why this value?" in the Calculation panel. The 22 PDF editions in `docs/pdf`, with the fifteen other ECSS documents. The bundled space weather refreshed. The scenario file is still at schema version 8. |
| 2.19.0 | 2026-12-01 | Sensor faults that reach the flight software. Save As that copies a scenario's own files. The strict field test with its fixes. The documents as PDF editions. The scenario file is still at schema version 8. |
| 2.18.0 | 2026-11-30 | The operations form (Scenario › Operations, no feature hidden). A gyroscope's angle error from the time between attitude fixes in the pointing budget: the budgets section at its own version 3, which 2.17.0 and earlier do not open. The User Manual, the reference pages, the API page and the developer documents in Simplified Technical English. The scenario file is still at schema version 8. |
| 2.17.0 | 2026-11-30 | Every feature in reach of the window: Reports › Reproduce a Bundle, the comparison's JSON export, the link budget at a geometry, the space-weather file of a run, the Tools › Pointing Budget and Tools › Scenario menus. Templates 43 to 47 and documents in Simplified Technical English. The scenario file is still at schema version 8. |
| 2.16.0 | 2026-11-25 | The pointing error budget, the Monte Carlo atmospheric density dispersion, templates 38 to 42 and Home's templates in nine categories. The scenario file is at schema version 8, which 2.15.0 and earlier do not open. |
| 2.15.0 | 2026-11-24 | Monte Carlo phase B: the batch seed, the thermal node limits, outcome statistics, sensitivity, trust checks, the batch report, the `monte-carlo` options `--summarize`, `--report`, `--csv`, `--runs` and `--processes`, and template 37. The scenario file is at schema version 7, which 2.14.2 and earlier do not open. |
| 2.14.2 | 2026-11-23 | A patch release: the Budgets area shows quickly (SRelD K-40). The scenario format is unchanged. |
| 2.14.1 | 2026-11-23 | A patch release: pandas imported off the GUI thread at the first Monte Carlo start, the cause of "Slot '...::' not found" fixed with weak-reference connections, and CI downloads tried again. The scenario format is unchanged. |
| 2.14.0 | 2026-11-22 | Monte Carlo phase A: each run's outcomes, requirements with the Clopper-Pearson bound, the draws of crashed runs and one case run again. The scenario file is at schema version 6, which 2.13.1 and earlier do not open. |
| 2.13.1 | 2026-11-20 | A patch release: garbage collected on the GUI thread only (one cause of the background-thread crashes), grey event bands and Timeline events, short tick labels, wheel names in the plots, and tables that fit at 1280 px. The scenario format is unchanged. |
| 2.13.0 | 2026-11-20 | The UI audit's batches B2 to B12: one primary action per view, empty states, labels instead of codes, value sheets, one form grid and page inset, the Settings page, the top bar, docks, status bar and toasts, one table style, plot colours and display units, the thermal page, and Home, the command palette, the run pages, the log and the dialogs. The space weather is refreshed. The scenario format is unchanged. |
| 2.12.0 | 2026-11-18 | Windows and views: Results › 3D View, Run › Thermal and the Budgets area in windows of their own, ground tracks, ground stations and a live 2D map, the thermal results as tabs and on the 3D View, dialogs that fit a 1280 x 720 screen and a new app icon. The scenario format is unchanged. |
| 2.11.0 | 2026-11-17 | The System Budget Studio merge's phase 1: the equipment list, the static power budget and the Budgets area, at scenario schema version 5. |
| 2.10.0 | 2026-11-17 | Mission operations planning. |
| 2.9.0 | 2026-11-16 | Spacecraft thermal analysis on the 3D model, with NASA's November 2026 solar-cycle prediction. |
| 2.8.0 | 2026-11-16 | A calmer window that is easier to read: a menu bar, a quieter Home and status bar, values as tables and notes as lists. What the tool computes is unchanged. |
| 2.7.0 | 2026-11-11 | The 3D View as a renderer that can show a run live, a start on Home with nothing open, the external viewer support removed, and the EUPL-1.2. |
| 2.6.0 | 2026-11-10 | The run in 3D inside the app, network use enforced and audited, and hash-checked installers with a bill of materials. |
| 2.5.0 | 2026-11-08 | The JSON page as a code editor, and IDM-CIC thrusters on the 3D model. |
| 2.4.0 | 2026-11-05 | Device axes from the IDM-CIC model's shapes, and the body frame's origin at the centre of gravity. |
| 2.3.0 | 2026-11-05 | The satellite's components from IDM-CIC, and a Walker constellation that holds its spacing. |
| 2.2.0 | 2026-11-05 | CCSDS orbit files in the app. |
| 2.1.1 | 2026-11-04 | Fixes to the 3D model editor and the IDM-CIC import. |
| 2.1.0 | 2026-11-04 | The analyses built on the 3D model, and the IDM-CIC import. |
| 2.0.0 | 2026-11-03 | The transparency work and Python 3.14. |
| 1.3.1 | 2026-10-27 | A faster window. |
| 1.3.0 | 2026-10-26 | The UI overhaul. |
| 1.2.0 | 2026-10-21 | Starting a mission from scratch. |
| 1.1.1 | 2026-10-21 | The self-contained installers. |
| 1.1.0 | 2026-10-20 | – |
| 1.0.0 | 2026-10-14 | The first release after the renewal that restarted the numbering (SRelD). |

### 4.3 Assumptions, dependencies and constraints (O.2.1<4.3>)

- **Assumptions:**
  - one user, who is also the customer;
  - category C (decision 1);
  - security assurance level low (D8).
- **Dependencies:**
  - Basilisk releases;
  - the data sources (NAIF, CelesTrak, NASA MSFC);
  - GMAT, for regenerating validation references.
- **Constraints:**
  - Basilisk is reused unmodified (decision D5);
  - only real space-weather data, never synthetic;
  - downloads only with the user's consent.

### 4.4 Work breakdown structure (O.2.1<4.4>)

The audit's remediations R01 to R15 (`gap_analysis.md`) form the current
work breakdown. Later work packages are the items of SRelD section 7.

### 4.5 Risk management (O.2.1<4.5>)

There is no project risk management process: waived by the user
(decision 11, deviation D-12). Technical risks are
recorded where they arise:
- findings F-nn (`phase3_log.md`);
- security risks S-nn (`security_analysis.md`);
- known problems K-nn (SRelD).

### 4.6 Monitoring and controlling mechanisms (O.2.1<4.6>)

- CI on every change.
- The metrics (`compliance/metrics.md`).
- The compliance matrix (RD2).
- `compliance/PROGRESS.md`, the progress log of the audit.

### 4.7 Staffing plan (O.2.1<4.7>)

- **People:** the user (customer, developer, reviewer of decisions) and an
  AI coding assistant (implementation, tests, documents).
- **Missing:**
  - independent review: H06;
  - an SPA manager: H02.
- **Skills:** astrodynamics, Python, Basilisk.

### 4.8 Software procurement process (O.2.1<4.8>)

No software is procured under contract. The reused open-source components
and their evaluation are in the SRF. Their acceptance is H07.

### 4.9 Supplier management (O.2.1<4.9>)

Not applicable: there are no lower-level suppliers. Defects found in
Basilisk are reported upstream (H10).

## 5 Software development approach

### 5.1 Strategy to the software development (O.2.1<5.1>)

Incremental development on the `develop` line.
- Every change goes through CI.
- New features are added behind tests.
- Accuracy-relevant code is validated against external references.

### 5.2 Software project development life cycle

#### 5.2.1 Software development life cycle identification (O.2.1<5.2.1>)

- **Life cycle:** incremental.
  - Each increment is a set of commits on a branch, merged after CI
    passes.
  - Each increment is recorded in `HISTORY.md` with what was found, what
    was changed and how it was verified.
- **Versioning:** semantic version (`MAJOR.MINOR.PATCH`) in
  `spacemissionstudio/__init__.py`, `pyproject.toml` and the Inno Setup
  script, set at release (`docs/developer/releasing.md`); the current
  release is 2.41.0, and the code is at 2.41.0.
- **Processes covered:**
  - requirements: SRS;
  - design: SDD;
  - coding: coding standard;
  - verification: SVerP;
  - validation: SValP;
  - delivery: packaging;
  - maintenance: SMP.

#### 5.2.2 Relationship with the system development cycle (O.2.1<5.2.2>)

The tool is not part of a space system's development. It supports mission
analysis, so there is no system life cycle to phase with.

#### 5.2.3 Reviews and milestones identification and associated documentation (O.2.1<5.2.3>)

**Reviews: none are held.** The user waived them on 2026-10-08 (deviation
D-08, decision 7).
- The documents stay drafts; no review accepts them.
- A reviewer may be named later. If reviews are reinstated, the reduced set
  proposed for category C was:
  - SRR/PDR combined: SRS, ICD, SDD, SVerP, SValP, SDP;
  - CDR/QR combined: the code, SUITP, SVS, SVR;
  - AR: SRelD, SUM, the open items.
- The independent code review (H06) is a separate item.

### 5.3 Software engineering standards and techniques (O.2.1<5.3>)

| Process | Method or standard |
|---|---|
| Requirements analysis | Requirements derived from the implemented functions, the standards' applicable requirements and the user's decisions; recorded in the SRS with sources (SRS section 7) |
| Architectural and detailed design | Layered decomposition (SDD 4.1, 4.7); generated component descriptions |
| Coding | `coding_standard.md` (C-1 to C-15), PEP 8, ruff |
| Automatic code generation | None (SVerP 6.1) |
| Human-machine interface | Qt (PySide6, and C++ parts); the look and the rules are in `docs/DESIGN.md` |
| Delivery format | Wheel, sdist, `.deb`, Windows installer, with SHA-256 checksums |

### 5.4 Software development and software-testing environment (O.2.1<5.4>)

| Item | Tool |
|---|---|
| Languages and interpreter | Python 3.14 (CI: 3.14); C++20 and C99 in `cpp/`, with GCC, CMake, Ninja, SWIG and Basilisk's `bsk-sdk` |
| Requirements analysis | Markdown documents, `compliance/tools/*.py` (CSV extraction, traceability) |
| Design | Markdown; `build_sdd_components.py` |
| Configuration management | git, GitHub |
| Static analysis | ruff (rules of `pyproject.toml`, security rules S included) |
| Testing | pytest, pytest-qt, pytest-xdist, pytest-cov; Qt Test and CTest for `cpp/` |
| Metrics | `compliance/tools/metrics.py` |
| Validation references | GMAT R2026a, ERFA, and the outside programs of [docs/validation.md](../../docs/validation.md) |
| Hardware | x86-64 Linux PCs; GitHub-hosted Ubuntu 24.04 and Windows runners |

**Evidence of suitability:** the tools are standard. The validation results
(SVR) show the toolchain produces correct software for the cases tested.

### 5.5 Software documentation plan

#### 5.5.1 Introduction (O.2.1<5.5.1>)

The documentation consists of:
- the documents in `compliance/docs/` (one per DRD);
- `USER_MANUAL.md`, `README.md`, `HISTORY.md`;
- the docstrings in the code.

#### 5.5.2 Software documentation identification (O.2.1<5.5.2>)

| Document | DRD | Format | Produced | Updated |
|---|---|---|---|---|
| SRS, ICD, SDD, CSD | E-40 D, E, F; E-10-09 A | Markdown | Audit Phase 4 | With every requirement or design change |
| SVerP, SValP, SUITP, SVS, SVR | E-40 I, J, K, L, M | Markdown, partly generated | Audit Phase 4 | Each release |
| SUM, SRelD, SRF, SDP, SMP | E-40 H, G, N, O, T | Markdown | Audit Phase 4 | Each release |
| SPAP, SPAMR | Q-80 B, C | Markdown | Audit Phase 4 | Each release |
| Security analysis | – (no DRD supplied) | Markdown | Audit R15 | Per its section 7 |
| Generated parts (`*_fields.md`, `*_cli.md`, `*_components.md`, `*_test_cases.md`) | – | Markdown | `compliance/tools/` | Every change; CI fails if out of date. `SUITP_test_cases.md`, `SVS_test_cases.md` and `SDD_components.md`: each release (decision REC-4) |

#### 5.5.3 Deliverable items (O.2.1<5.5.3>)

- **Deliverables:**
  - the source repository at the release commit;
  - the wheel, sdist, `.deb` and Windows installer, with checksums;
  - the documents of 5.5.2.
- **Internal items:**
  - the CI artefacts (test report, coverage, metrics, matrices);
  - the GMAT scripts and references.
- **For each delivery:**
  - sender and receiver: the supplier and the user;
  - the version and commit;
  - the SRelD;
  - the checksums.

#### 5.5.4 Software documentation standards (O.2.1<5.5.4>)

- Documents follow their DRDs, section by section.
- `compliance/tools/check_drds.py` checks that every DRD section is present
  and not empty.
- **Tailoring:** a section that does not apply says why; a section that
  waits for a human action names it.

### 5.6 Coverage matrix of the tailoring (O.2.1<5.6>)

`compliance/compliance_matrix.csv` lists every requirement of E-ST-40C clause 5 with its applicability under
the category C tailoring (RD1) and its status. This SDP does not repeat it.

## 6 Configuration management (description, not an SCMP)

| Item | In place |
|---|---|
| Configuration items | `SpaceMissionStudio/` (code, tests, data, documents), `.github/workflows/spacemissionstudio*.yml` |
| Identification | git commits. Release versions are set in `__init__.py` and `pyproject.toml`. Releases are tagged `spacemissionstudio-vX.Y.Z` (decision 11; a `v*` tag would start Basilisk's own publish workflows). 1.0.0 is tagged `spacemissionstudio-v1.0.0` on `f288e0c73`. |
| Baselines | A release commit. The reused baseline is recorded in the SRF (Basilisk 2.13.0 with its published SHA-256). |
| Change control | Branches. CI must pass. Commit messages reference requirement IDs or findings. A change board does not exist: waived (decision 11, D-12). |
| Status accounting | `HISTORY.md`; `compliance/PROGRESS.md`; each run's `provenance.json` records the tool and dependency versions and the data files used |
| Releases | Build scripts with checksums (`packaging/`) |
| Release dependencies | Pinned with the SHA-256 of their files (`packaging/constraints-hashes.txt`; security analysis S-08, done 2026-11-09). Signing is waived (decision 11, D-13). |
