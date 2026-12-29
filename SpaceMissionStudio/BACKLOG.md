# Backlog

## Next release

Nothing waits here. Transparency R1a to R6, Monte Carlo phase C and the
firmware section's form are done (in "Done"), and so are the items of
release 2.36.0, which was prepared on 2026-12-29.

## Later

Not for an unattended run. The project's backlog check of 2026-12-26
compared the backlog, the known limitations and the December 2026
reviews with the code. It found no other item that is not built than
those here and in "Next release".

The rebuild of the app's own part in C++ is in release 2.35.0 as far as
the plots, the 3D views, the look, the scenario's forms and the slow
calculations. The rest of the window stays in Python until the owner says
what still feels slow (2026-12-27).

### Not started

- **Remove the workarounds that Basilisk 2.13.0 no longer needs**
  (decision B213-6, SMP 8.1). For F-01, the planet turns inside a step:
  without the app's copy of the orientation, a degree 10 orbit at a 60 s
  step is 0.8 mm from its reference after 6 h, and with it 0.53 m. For
  F-07, Basilisk computes geodetic altitudes itself. For F-16, it no
  longer asks github.com at import. The first two move results a little.
- **The weather profiles of a payload from an almanac** (decision PAY-18).
  The navigation satellites are in their nominal slots. To predict single
  profiles, read a YUMA or SEM almanac file into the scenario.
- **More of the payloads** (decisions PAY-1 to PAY-30):
  - **Orbit › Coverage** with the field of view of a payload.
  - Beams that hop, or that follow a place on the ground.
  - An altimeter in delay-Doppler (SAR) mode, and one around another body.
  - The page **Payloads** in C++, with the other forms.
- **More of the radiation dose.** Solar protons, and the thickness in each
  direction from the 3D model. A review of clause 9 of
  ECSS-E-ST-10-04C, which the tailoring leaves out: it needs the
  standard's text.
- **More integrators, and more data of each Monte Carlo run.** The other
  Runge-Kutta variants of Basilisk, and a choice of the series that a
  batch keeps for each run.

- **Mesh a thermal node whose parts do not touch.** The avionics of a
  detailed satellite are several units in one node. A mesh cuts each unit
  into elements, and nothing links them, so the case has no solution. The
  message says so. To do: link the units through the panel they sit on.
  Generate leaves such a node in one piece already.
- **A better conditioned command for the torque rods** (decision CI-12,
  2026-12-29). Basilisk's `mtbMomentumManagement` solves the field-rod
  system with `svdcmp`, and in templates 33, 34 and 51 that system is
  ill-conditioned. Some steps do not converge, and the last bits decide
  the result. So the rod command of template 51 differs between
  computers, and with the last bits of its start, by up to 1.86e-3 of
  its scale. The tests allow for it (`CROSS_LIBRARY_TOLERANCES`, `CROSS_LIBRARY_SERIES` and
  `SPIKED_SERIES` in `tests/golden_capture.py`).
  - To do: compute the command with a regularized least-squares solve.
    The place is the app or the fork's copy of the module. The rest of
    Basilisk stays as it is.
  - It changes the rod command and the wheel speeds of the templates with
    rods. These are 13, 21, 23, 26, 27, 33 to 36, 48, 51, 52 and 55. Their
    baselines are recorded again, so the owner has to agree first. The
    wider tolerances can then go.

### After the rebuild in C++

- **More of the multi-body simulation.** Arms and booms, deployment,
  separation, docking and contact studies are done (decisions MB-1 to
  MB-41, templates 53 and 54). These parts are not in it:
  - Contact in a full run. A contact study is beside the run, because
    the wheels, the thrusters and the control of the app cannot act on
    the bodies of Basilisk's `MJScene`.
  - An arm that has branches, or hinges and sliders in one chain
  - A port on an arm of the second spacecraft, and a gripper with fingers
  - Drag, solar pressure and shadows of the parts that move
  - Control gains that change when two spacecraft join

- **The body rate in the 3D View while a run goes on.** The view shows it
  once the run has finished (decision VAL-6). To show it live, the probe of
  the live view must move from Python to C++, as a Basilisk module. That is
  part of the migration of the time-critical paths (decision NP-2), which
  the owner has not approved yet.

- **Tutorial videos.** The owner asked for them on 2026-12-27. They come
  after the refresh of the repository, so that they do not show an old
  window.
  - Who: beginners and experts. Each video is for one of the two.
  - Length: 3 to 5 minutes, with one task in each video.
  - Language: English only, with captions on the screen.
  - Voice: the one of the owner's lecture videos, "Preston" of the model
    Phonon 31M by gradium. Before the first video, check its licence at
    the source: a note of that project says Apache-2.0.
  - Where: in this repository on GitHub, with links from the front page
    and from Help in the app. Before the first video, decide how to store
    the files, because videos make each clone of the repository larger.

  The first five, for beginners:
  1. Install the app and do the first run
  2. Build a mission from a template
  3. Read the results
  4. Attitude and pointing
  5. Thermal analysis

  Then the more complex tasks, for experts. The owner did not name them.
  This list is a proposal:
  1. A Mission Sequence with burns, and a goal that the app solves for
  2. Station keeping and formations
  3. Monte Carlo batches and requirements with a confidence bound
  4. Power, radio link and data in one mission
  5. A 3D model from parts or from CAD, up to its meshed thermal model
  6. Your own flight software and firmware against the simulation
  7. Trace a number, and compare it with another tool
  8. The command line and Python scripts

### After all of the above

The owner put three items here on 2026-12-27, to start after the
multi-body simulation. The first one, the rule on Python in time-critical
features, is in "Done". These two follow, in this order.

- **Ground link, phase 2: in work.** The owner gave a brief
  on 2026-12-27. It comes after the rule on Python (decision NP-1).
  - Goal: a ground tool shows a run and commands it. A run sends its
    telemetry as CCSDS space packets. These are the ports of the flight
    software, the state of the spacecraft and the events. Today only the
    ports go out, and nothing comes in.
  - Commands: a ground tool sends CCSDS command packets. SMS records each
    one with its simulation time, so that a replay gives the same run.
  - Neutral: SMS depends on standards, not on one ground tool. One XTCE
    file describes all packets and commands. An optional writer makes the
    configuration files of a tool, Yamcs first.
  - Limits: SMS contains no code of a ground tool. The link is C++, on
    this computer only. Without the link, no result changes.
  - Result of phase 1: one pull request with the brief, the trial and the
    design. It has no production code.
  - Approved: on 2026-12-29 the owner approved the design with all its
    recommendations (decisions GL-11 to GL-20). Phase 2 builds it in six
    milestones: `docs/ground-link/GROUND_LINK_PLAN.md`, section 12.

  The C++ code for packets and transport must also fit the link to cFS below.
- **An interface to NASA's core Flight System (cFS).** The owner gave a brief
  on 2026-12-27. It comes after the ground link, with the same gate.
  Phase 1 is a trial and a design in one pull request, and it waits for
  the owner's approval in writing.
  - Goal: a user connects a run to a cFS that they build and start. The
    flight software of the run is then a node on the cFS Software Bus. It
    takes commands from cFS and sends its telemetry there.
  - In the window: the apps, messages, tables, commands, events and time
    of cFS are visible, and the user can operate it.
  - SMS writes the cFS configuration for a scenario, and each entry names
    its source in the scenario.
  - Limits: SMS does not change, build or ship cFS. A run with cFS takes
    as long as its simulated time. Without cFS, no result changes.
  - Later than this: cFS on a flight computer in an emulator (QEMU)

  - Result of phase 1: the design with its questions for the owner is
    `docs/cfs/CFS_PLAN.md`, the trial is `docs/developer/cfs-trial/`.
    The owner approved it with all its recommendations on 2026-12-29
    (decisions CFS-11 to CFS-19). Phase 2 builds it in eight milestones,
    after the ground link is in `develop`.

### Drop unless a user asks

- Sliding joints in the 3D model. Today a joint is a hinge.
- Faces on both sides of an open single-layer mesh (decision OP-3).
- Burns of a planned rendezvous flown in the run. Results › Relative
  Motion plans them only.
- A thermal margin per node. Today the margins are per spacecraft.
- Lengths shown in mm in the 3D model editor. You can already type
  "12 mm".

### Parked, blocked or waiting for an answer

- **SIM-14, option B: one solar flux.** The pressure on a spacecraft with
  facets uses the 1368 W/m² of Basilisk's binary, and the rest of the
  app 1361 W/m². This is documented (option A, chosen). To use 1361 for
  all changes the results of 16 templates.
- **A centre of mass off the origin in an orbit-only run.** Template 50
  with a centre of mass 0.24 m off the origin gave no numbers from the
  middle of its long run on. The probable cause: a station-keeping burn
  pushes at the origin of the body axes, and nothing holds the attitude
  in such a run. The template's origin is at its centre of mass now. To
  do: find the cause, then push at the centre of mass or warn.
- **A report to Basilisk.** Its `GetMessageConnectionGraph` can skip a
  module's outputs when Python uses an `id()` again (decision TR-131).
  The app works around it (decision PG-1). A post outside the project
  needs the owner.
- **CIC ephemeris and attitude export.** It needs a description of the
  CIC formats.
- PDF editions: the owner's questions (decision PDF-14). Does the
  release attach the PDFs (today they are built on request into
  `build/pdf/`)? Does a restructured document get a new issue number
  (H01; each keeps its issue today)? Do the three analyses without a
  DRD (the coding standard, the dependability and safety analysis, the
  security analysis) get PDFs too (in `LEFT_OUT` today)? About 2 hours
  for each yes. The owner answered the first question on 2026-12-01:
  the release attaches the PDFs (REL-PDF-01 and REL-PDF-02 in
  "Done"), and the PDFs are in the repository, in `docs/pdf/`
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

- **The rule: no Python in time-critical features.** Recorded on
  2026-12-29 (decisions NP-1 and NP-2): one item in the hard rules of
  `CLAUDE.md`, the definition in `docs/developer/architecture.md`, and the
  list of the time-critical paths that are Python today. Documents only.
  The measurement of these paths and the proposal to migrate them are a
  later task.

- **A refresh of the whole repository, before the videos.** Done after
  the detailed satellites (2026-12-28, decisions PIC-1 to PIC-3). Every
  screenshot is new, with the look of the released app. Eight guides got
  a first picture, and the front page starts with the 3D View.

- **Better 3D models of the spacecraft.** Done in pull request #626
  (2026-12-28, decisions SM-1 to SM-10). Every template, each new
  spacecraft and the presets have a detailed satellite of the project's
  own design. The parts have the sizes and masses of published units,
  and `docs/sources.md` names them. The results of the templates with an
  attitude changed (`docs/changes.md`).

- **Flight software and SIL, SW-17 to SW-25.** Done in pull request #581
  (2026-12-26, for release 2.34.0, scenario schema 36, decisions FSX,
  CMD, OBC, TLM, FCM, SSC, SMC and RNT). Starters in C++ and Python, the
  interfaces as JSON and XTCE, commands and events, your own build
  commands, telemetry packets, modules and pointing modes, a trial of
  the Renode emulator, Monte Carlo batches and several spacecraft in one
  run. SW-16, a flight software period of its own, was done before
  (TR-R4-06 and TR-R4-07). Golden files unchanged.

- **Magnetometers and gravity beyond Earth (LIM-1).** Done in pull
  request #584 (2026-12-26, for release 2.34.0, scenario schema 35,
  decisions GF-1 to GF-6). The Moon, Venus, Mercury and Jupiter have a
  gravity field, and Mercury and Jupiter a magnetic dipole. Tests:
  `tests/test_gravity_field.py`, `tests/test_magnetic_dipole.py`. Golden
  files unchanged.

- **Earth albedo and infrared pressure on the orbit.** Done in pull
  request #585 (2026-12-26, for release 2.34.0, scenario schema 34,
  decisions ERP-1 to ERP-8). Off by default. Basilisk computes the flux,
  and the app turns it into a force
  (`docs/models/environment-and-data.md`). Tests:
  `tests/test_earth_radiation_pressure.py`. Golden files unchanged.

- **System Budget Studio merge, phases 2 to 7.** Done for release 2.34.0
  (2026-12-26). Decisions B-27 to B-40
  (`docs/developer/system-budget-decisions.md`). Tests:
  `tests/test_power_modes.py`, `tests/test_link_tables.py`,
  `tests/test_budget_report.py`. Golden files unchanged.
  - phase 2: the power modes are the bus load of a run, when the scenario
    says so, and a Mission Sequence step switches them;
  - phase 3: Eb/N0 values and attenuation tables for the downlink;
  - phase 4: the hold power of each attitude mode;
  - phase 5: one budget report in CSV, Markdown and PDF. XLSX and DOCX
    are left out;
  - phase 6, the import of a System Budget Studio project, is dropped.
    The repository of the old tool is deleted, and no project is left;
  - phase 7: the documents say that the old tool no longer exists.

- **Solar arrays that a drive turns, in the thermal model.** Done in pull
  request #589 (2026-12-26, for release 2.34.0, thermal section 12,
  decisions MA-01 to MA-04). With **Driven arrays** on, the heat and the
  shading of an array follow its drive. Off by default. Golden files
  unchanged.

- **Dose behind a shield.** Done in pull request #583 (2026-12-26, for
  release 2.34.0, decisions DOSE-1 to DOSE-10). **Orbit › Radiation
  belts** gives the dose of the trapped particles behind an aluminium
  shield (`docs/models/radiation-dose.md`). Golden files unchanged.

- **FIL-09b: The firmware section's form.** Done in pull request #587
  (2026-12-26, in release 2.33.0, decisions FE-1 to FE-6). **Software ›
  Firmware** has the tab **Setup** for a project's source, bus, plant
  values and own cases, and **Software › SIL criteria** edits the
  criteria and the boundary faults of the `sil` list. Tests:
  `tests/gui/test_firmware_editor.py`,
  `tests/gui/test_field_editability.py`.

- **Transparency R6: override anything.** Done in pull request #576
  (2026-12-26, scenario schema 33, decisions OV-1 to OV-26,
  MCA-1 to MCA-4, MCP-1 and MCP-2). This is the last release of
  `docs/developer/transparency-design.md`. How-to:
  `docs/user-manual/overrides.md`. Tests: `tests/test_overrides.py`,
  `tests/gui/test_override_consent.py`, `tests/test_monte_carlo.py`,
  `tests/gui/test_pipeline_view.py`. Golden files unchanged:
  - TR-R6-01: Overrides section
  - TR-R6-02: Overrides as value marks
  - TR-R6-03: Message from a file: reader
  - TR-R6-04: Message playback module
  - TR-R6-05: Consumers subscribed again
  - TR-R6-06: Payload type check
  - TR-R6-07: Message overrides: end to end
  - TR-R6-08: Plugin API: add_module_override
  - TR-R6-09: Adapter module: inputs
  - TR-R6-10: Adapter module: outputs
  - TR-R6-11: Force models through extForceTorque
  - TR-R6-12: Consent and records
  - TR-R6-13: Module overrides: end to end
  - TR-R6-14: Module overrides: errors
  - TR-R6-15: Edit effective defaults in place
  - TR-R6-16: Override from the Trace panel
  - TR-R6-17: Message and module overrides in the app
  - TR-R6-18: Marks in views and traces
  - TR-R6-19: Monte Carlo: disperse any attribute
  - TR-R6-20: Monte Carlo: the paths shown
  - TR-R6-21: Documents of R6

- **Transparency R5: step and inspect in a debug run.** Done in pull
  requests #543 (`e958e642`) and #557 (`79e3ffb1`), 2026-12-25, in
  release 2.32.0. Decisions DR-1 to DR-27. How-to:
  `docs/user-manual/step-and-inspect.md`. Tests:
  `tests/test_run_control.py`, `tests/test_watch_probe.py`,
  `tests/gui/test_inspect_panel.py`. Golden files unchanged. The slices
  of #543:
  - TR-R5-01: Debug run mode
  - TR-R5-02: Pause and continue
  - TR-R5-03: Step and run to
  - TR-R5-04: Segmented runs and cancel
  - TR-R5-05: Inspect: message reader
  - TR-R5-06: Inspect: states
  - TR-R5-07: Inspect: request queue
  - TR-R5-08: Watch probe
  - TR-R5-09: Watch: fields
  - TR-R5-10: Watch: live plot
  - TR-R5-11: Breakpoints: time and event
  - TR-R5-12: Breakpoints: conditions
  - TR-R5-13: Breakpoints: list and persistence
  - TR-R5-14: Run controls in the app
  - TR-R5-15: Inspect panel
  - TR-R5-16: Breakpoints in the app
  - TR-R5-20: Replayed Monte Carlo cases

  The slices of #557:
  - TR-R5-17: Decision logs of the controllers
  - TR-R5-18: Decision logs in the trace
  - TR-R5-19: Set a value while paused
  - TR-R5-21: Documents of R5

- **Transparency R4: model options in the app.** Done in three pull
  requests. The golden files stay identical with the defaults.

  #537 (`bdb873a0`, 2026-12-25, release 2.31.0, decisions PF-1 to PF-6).
  Tests: `tests/test_plot_frames.py`, `tests/gui/test_plot_frame_choice.py`:
  - TR-R4-17: Plot views: ECEF
  - TR-R4-18: Plot views: RTN/LVLH
  - TR-R4-19: Plot views in the app

  #551 (`fabbca2d`, 2026-12-26, release 2.32.0, scenario schema 27,
  decisions DM-1 to DM-5, TRATE-1 to TRATE-7, GO-1, AT-1 and AT-2).
  Tests: `tests/gui/test_dynamics_model.py`, `tests/test_task_rates.py`,
  `tests/test_gravity_order.py`, `tests/test_user_atmosphere.py`:
  - TR-R4-01: Dynamics model page: integrator and tolerances
  - TR-R4-02: Dynamics model page: step and recording
  - TR-R4-03: Force-model summary and Not modelled
  - TR-R4-04: Task rates: schema step
  - TR-R4-05: Task rates: the build
  - TR-R4-06: Task rates: flight software
  - TR-R4-07: Task rates: SIL timing
  - TR-R4-08: Task rates: in the app
  - TR-R4-09: Task rates: golden check and tests
  - TR-R4-10: Gravity order below degree: the file
  - TR-R4-11: Gravity order: schema and page
  - TR-R4-12: User atmosphere table
  - TR-R4-13: Constant density

  #571 (`ebcc4361`, 2026-12-26, scenario schema 30, decisions EPH-1 to
  EPH-5 and MIP-1 to MIP-4). Tests: `tests/test_ephemerides.py`,
  `tests/gui/test_model_choice.py`:
  - TR-R4-14: Ephemeris: DE440 download
  - TR-R4-15: Ephemeris: choice in the scenario
  - TR-R4-16: Ephemeris: in the app
  - TR-R4-20: A selectable model in place
  - TR-R4-21: Documents of R4

- **Parameter sweeps and solving for values.** Sweeps in #570
  (`187548a9`, 2026-12-26, scenario schema 29, decisions PS-1 to PS-12).
  The solver and the `solve` command in #575 (`c7fec2cb`, 2026-12-26,
  scenario schema 31, decisions TG-1 to TG-8). The Solve page is pull
  request #579.

- **The slices of the December 2026 reviews.** Done 2026-12-20 to
  2026-12-26, each with its decisions in `docs/DECISIONS.md`:
  - Workspaces, wave 3 (O-2 to O-4, A-2 to A-4, P-2 to P-4, C-2, C-3,
    M-3, M-4, X-1): #542 and #546
  - Thermal (TH-10, R7, R10 to R14, S5, S6 and the rest of R8): #538,
    #549 and #562. The meshed models of #492 cover R9
  - 3D model editor (the rest of S4, S13 to S15, default masses): #536,
    #548 and #563
  - Ideas from 42 (I42-07 to I42-11, I42-14, I42-16, I42-19 to
    I42-22): #545. The trapped radiation belts (I42-15): #555
  - Follow-ups for libration orbits, proximity operations, links, wheel
    jitter, array drives and template 03, and the pointing error budget
    over a Monte Carlo batch (scope D): #559, merged with #551
  - Audit remnants: #544 (CQ-04, CQ-10) and #561 (SIM-07, BLD-01 and the
    rest)

- **Monte Carlo: orbit envelopes, Add cases and the series list.** Done
  in #541 (`4b4d4f9c`, 2026-12-25, release 2.31.0, decisions MC-54 to
  MC-57). Tests: `tests/test_monte_carlo_results.py`,
  `tests/gui/test_monte_carlo_results_widget.py`.

- **Pipeline view: outputs that Basilisk's graph missed.** Done in #549
  (`f84b35b7`, 2026-12-26, decision PG-1).

- **Firmware in the loop, phase 1 and the later device slices.** Done
  in pull request #540 (2026-12-25), with the SIL slices SW-11 to SW-14
  and I42-23. The design is
  `docs/developer/firmware-in-the-loop-design.md`. Each slice has its
  decisions in `changes/decisions/`. The slices:
  - FIL-03: Spike: the bundled compiler
  - FIL-06: The pipe transport
  - FIL-07: The process guard
  - FIL-08: Your own attitude flight software, built in the app
  - FIL-09: The Firmware tab
  - FIL-10: The New Firmware Test wizard
  - FIL-11: The scenario section `firmware`
  - FIL-12: The interface framework
  - FIL-13: The reaction-wheel interface, version 1
  - FIL-14: The wheel's motor drive
  - FIL-15: The wheel bench
  - FIL-16: Cases, profiles and metrics
  - FIL-17: The standard wheel cases and two reference firmwares
  - FIL-18: The report and the evidence
  - FIL-19: The closed loop
  - FIL-20: Monte Carlo of bench cases
  - FIL-21: The command line
  - FIL-22: The compiler in the installers
  - FIL-23: The transparency hooks
  - FIL-24: The User Manual
  - FIL-25: Phase 1 acceptance
  - FIL-30: Magnetorquer PWM
  - FIL-31: Thruster valve timing
  - FIL-32: Sensor processing
  - FIL-33: Battery and solar charge control
  - FIL-34: Heater control
  - FIL-35: Data handling
  - FIL-40: 32-bit and fixed-point checks
  - FIL-41: Step-time budget
  - FIL-42: Fault injection
  - FIL-43: Bus frame encoding
  - SW-11 to SW-14: requirement criteria, debug telemetry, a Python test
    API and faults at the SIL boundary
  - I42-23: real-time pacing for SIL runs

- **Compare and Monte Carlo: Copy as script.** Done on
  `claude/project-thread-fo118a` (2026-12-26). Results › Compare runs
  the ticked runs again and calls `api.compare`; Results › Monte Carlo
  runs the batch of its own scenario again with `api.monte_carlo`
  (decision TR-135). Tests: `tests/gui/test_copy_as_script.py`.

- **TR-R3-22: Documents of R3.** Done on
  `claude/project-thread-fo118a` (2026-12-25). `docs/user-manual/scripts.md`
  (the whole build, the check, `--plan`, Copy as script), `docs/api.md`,
  the User Manual, feature access. R3 is done.

- **TR-R3-21: Round trip test.** Done on
  `claude/project-thread-fo118a` (2026-12-25). Export from the app,
  change a number and a script block in their marked blocks, import and
  apply: exactly those two values change, and the app exports the
  edited script again character for character. Tests:
  `tests/gui/test_script_export_gui.py`.

- **TR-R3-20: Copy as script: the other analyses.** Done on
  `claude/project-thread-fo118a` (2026-12-25, decision TR-133). Design
  checks, re-entry, power, mass and pointing budgets, Lifetime against
  altitude, thermal, model analyses, control margins and the plan.
  Tests: `tests/gui/test_copy_as_script.py`.

- **TR-R3-19: Copy as script: budgets and lifetime.** Done on
  `claude/project-thread-fo118a` (2026-12-25, decision TR-133).
  `gui.copy_as_script`, `engine.analysis_script`; the lifetime,
  propellant budget and link budget pages. Tests:
  `tests/gui/test_copy_as_script.py`.

- **TR-R3-18: Exactness: every template.** Done on
  `claude/project-thread-fo118a` (2026-12-25, decision TR-133). Every
  template on a run of 0.02 day, in five groups; no difference. Tests:
  `tests/test_script_export.py` (slow).

- **TR-R3-17: Exactness: first templates.** Done on
  `claude/project-thread-fo118a` (2026-12-25, decision TR-133).
  Templates 01, 05 and 14 over their whole run. Tests:
  `tests/test_script_export.py` (slow).

- **TR-R3-16: Mission sequence as Python.** Done on
  `claude/project-thread-fo118a` (2026-12-25, decision TR-132).
  `engine.script_run.sequence_outline`: the mission sequence as Python
  control flow, printed by the script's `--plan`; the app's
  `MissionEngine` runs it (TR-115). Tests: `tests/test_script_export.py`.

- **TR-R3-15: Run loop and segments.** Done on
  `claude/project-thread-fo118a` (2026-12-25, decision TR-132).
  `engine.script_run.run_plan`: one run, a long run in segments, the
  re-entry checks, the recording; printed by the script before each run
  and with `--plan`. Live probes are left out. Tests:
  `tests/test_script_export.py`.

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
  FIL-02 to FIL-43 followed; all are done. The design document is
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

- The thermal orbit-periodic start stops too early (found 2026-12-29,
  decision TSP-2). `solver._periodic_start` stops when its estimate of
  what is left to go is under `solver.tolerance_k`. The estimate is 3 to
  15 times too small. Measured with the C++ solver on 0.15-day runs: each
  case solved with the template's tolerance and again with 1e-4 K and up
  to 400 orbits; the largest difference of a named node over the run
  window:
  - 26, 35 and 36 (tolerance 0.02 K, reported 0.006 to 0.014 K):
    0.05 to 0.11 K;
  - 33 and 34 (tolerance 0.01 K, reported 0.001 to 0.006 K): 0.03 to
    0.11 K;
  - 48 (tolerance 0.02 K, reported 0.011 to 0.015 K): 0.16 to 0.20 K.
  Needs a human: a fix changes thermal results (by these amounts) and the
  golden files of 26, 33 to 36 and 48, and costs about twice the
  orbits. The owner decides.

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
  - 2026-12-27, job 161109664197 (Windows, #602): the GUI session of
    `scripts/network_audit.py`, 7 s after its start; 0xC0000005; no stack
    (the report did not show the session's log). The session left the
    automatic collection on, so its workers collected. Fixed by decision
    K44-16.
  The other crashes of the audit's list (jobs 148774233369,
  148358077206, 148148334279, 147444611898) are in
  `docs/audit/2026-12/AUDIT.md`. From 2026-12-11 the log has a section
  "crash evidence (SRelD K-44)", and on Windows the native stacks of a
  ProcDump dump (decisions K44-4 to K44-8).
