# SpaceMissionStudio – Software Requirements Specification (SRS)

DRD: ECSS-E-ST-40C Annex D
Document: SMS-SRS, issue 1 (draft), 2026-10-08; Python 3.14 only from 2026-10-27. Remediation R14.

**Status:** draft, written by the supplier, not reviewed.
- No customer requirements baseline (SSS, IRD) exists for this tool.
  Thus this SRS is derived from the software as implemented (version
  2.40.0) and from the user's recorded decisions
  (`compliance/PROGRESS.md`).
- No requirements baseline will be written: the user waived it
  (decision 9, deviation D-11), and reviews are waived too (D-08). The SRS
  is the only specification of the tool.

## 1 Introduction (D.2.1<1>)

This SRS states what SpaceMissionStudio, a desktop mission-analysis tool
built on the Basilisk astrodynamics framework, shall do.

It was prepared during the ECSS/CCSDS compliance audit because the tool had
no written requirements (`compliance/gap_analysis.md`, R14). It serves:

- as the technical specification against which the tool is verified and
  validated (SVS, SVR);
- as the starting point for the customer's review.

## 2 Applicable and reference documents (D.2.1<2>)

| Ref. | Document |
|---|---|
| AD1 | ECSS-E-ST-40C Rev.1, Software |
| AD2 | ECSS-Q-ST-80C Rev.2, Software product assurance |
| AD3 | ECSS-E-ST-10-09C, Reference coordinate systems |
| AD4 | ECSS-E-ST-10-04C, Space environment |
| AD5 | CCSDS 502.0-B-3, Orbit Data Messages |
| AD6 | ESA AD10, EOP-FM/2024-07-177 v3.0 (cited only by identifier) |
| RD1 | `compliance/phase0_tailoring.md`: criticality category C tailoring |
| RD2 | `compliance/deviations.md`: deviations D-01 to D-07 |
| RD3 | `compliance/docs/ICD.md`: interface control document |
| RD4 | `compliance/docs/SDD.md`: software design document |
| RD5 | `compliance/docs/CSD.md`: coordinate systems document |
| RD6 | `compliance/docs/coding_standard.md` |
| RD7 | `USER_MANUAL.md`, `README.md` |

## 3 Terms, definitions and abbreviated terms (D.2.1<3>)

| Term | Meaning |
|---|---|
| Scenario | The JSON file describing one simulation: epoch, spacecraft, gravity, ground stations, space weather, settings, mission sequence |
| Run | One execution of a scenario by the simulation service (Basilisk) |
| Series | A named time history in a run's results, with units and frame |
| EOP files | IERS-based NAIF Earth orientation PCKs (ITRF93) |
| ODM | CCSDS Orbit Data Message: OPM, OMM, OEM |
| MSFC | NASA Marshall solar-activity prediction |

Other terms are as in AD1–AD5 and the `USER_MANUAL.md` glossary. This
SRS also uses these abbreviated terms:

| Term | Meaning |
|---|---|
| CCSDS | Consultative Committee for Space Data Systems |
| CI | Continuous integration (GitHub Actions) |
| FSW | Flight software |
| GMAT | NASA's General Mission Analysis Tool |
| IRD | Interface requirements document |
| OEM, OMM, OPM | Orbit Ephemeris Message, Orbit Mean-Elements Message, Orbit Parameter Message (AD5) |
| PCK | SPICE planetary constants kernel |
| ROE | Relative orbital elements |
| SIL | Software in the loop |
| SSS | System specification (the customer requirements baseline) |
| TLE | Two-line element set |

## 4 Software overview

### 4.1 Function and purpose (D.2.1<4.1>)

SpaceMissionStudio lets a mission analyst prepare and run spacecraft
mission simulations without writing code, and turn the results into
analysis products. The products are:

- orbits and attitude;
- ground-station access;
- power and thermal;
- delta-V and propellant budgets;
- orbital lifetime and disposal checks;
- Monte Carlo dispersions;
- CCSDS orbit data messages.

The physics is Basilisk's. The tool configures it, checks inputs, runs it,
post-processes it and presents the results. It is a ground tool for mission
analysis. It is not flight software and is not operational ground-segment
software.

### 4.2 Environmental considerations (D.2.1<4.2>)

- **Physical environment:** office desktop or laptop.
- **Hardware:** x86-64 PC with at least 8 GB RAM (16 GB for multi-year
  runs). Basilisk and its data files need about 2 GB of disk.
- **Operating environment:**
  - Linux (Ubuntu 22.04/24.04 tested) or Windows 10/11;
  - Python >= 3.14 (3.14 tested; older versions are not supported);
  - Basilisk 2.13.0, pinned;
  - Qt (PySide6) for the GUI.
- **Network:** none is needed at run time. Downloads happen only on explicit
  user consent (SRS-S-01).

### 4.3 Relation to other systems (D.2.1<4.3>)

The tool is standalone. It is not a component of an integrated
hardware/software product. It uses or exchanges data with:

- **Basilisk 2.13.0:** reused, unmodified simulation framework (SRF).
- **SPICE kernels:** DE430, NAIF leap seconds and PCKs.
- **IERS-based NAIF Earth orientation files.**
- **CelesTrak space weather and NASA MSFC prediction files.**
- **Other tools, through CCSDS OPM/OMM/OEM files** (for example GMAT) and CSV
  results.

Block diagram:

```
 user ──► GUI / CLI ──► schema (scenario JSON, validation)
                         │
                         ▼
                 engine (service, analyses) ──► Basilisk 2.13 (SPICE, gravity, drag, FSW, ...)
                         │                      ▲
                         │                      └─ data files: DE430, GGM03S, GGM2B, data/gravity, WMM2025, EOP, space weather
                         ▼
         results: CSV, provenance.json, CCSDS OEM/OPM, plots, 3D view
```

### 4.4 Constraints (D.2.1<4.4>)

1. **Basilisk is reused unmodified.** It is not edited, patched or
   monkey-patched (user constraint).
   - Its shortcomings are corrected outside it, where needed (R06, F-01,
     F-07).
   - Basilisk's own limits stay limits of the tool. There is no
     thermospheric wind, no tides, no IGRF and no Jacchia model
     (deviations D-02 to D-05). A single run is at most 100 days; longer
     runs are segmented.
2. **Real data only:** no synthetic space weather (user rule).
3. **Offline by design:** no network access without consent.
4. **Criticality category C** (RD1).

## 5 Requirements

### 5.1 General (D.2.1<5.1>)

- **Identifiers:** each requirement has a unique identifier,
  `SRS-<group>-<nn>`.
- **Traceability:**
  - "Source" names the requirement it derives from: a clause of AD1–AD5, a
    deviation (RD2), or a user decision (UD-n = decision n in
    `compliance/PROGRESS.md`). "Tool" means the requirement states existing
    behaviour, not a higher-level requirement.
  - Section 6 gives the validation approach.
- **Priority:** every requirement is "essential" unless marked "(desirable)".

### 5.2 Functional requirements (D.2.1<5.2>)

Grouped by the logical model of section 8. The tool has no operational
states or modes beyond those in 5.5.

| ID | Requirement | Source |
|---|---|---|
| SRS-F-01 | Scenarios shall be stored as versioned JSON (`schema_version`). Older versions shall be migrated on load. Validation errors shall name the field at fault. | Tool |
| SRS-F-02 | Orbit initial conditions shall be accepted in three forms: classical elements (true or mean anomaly); Cartesian EME2000 state; TLE. A TLE shall be propagated by SGP4 to the scenario epoch and rotated TEME → EME2000 (IAU 1976/1980). The run shall warn when the TLE is more than 3 days from the epoch. | E-ST-10-09C 5.3.1b/c; CCSDS 4.2.4.9 |
| SRS-F-03 | Orbits shall be propagated with Basilisk using: central-body point mass or spherical harmonics (Earth GGM03S up to degree 180, Mars GGM2B up to degree 80, Moon GRGM900C 180, Venus MGNP180U 70, Mercury HgM008 100, Jupiter JUP365 10, at the field's own reference radius); DE430 third bodies; NRLMSISE-00 (default) or exponential drag; cannonball or faceted SRP; a chosen integrator (Euler, RK2, RKF45, RKF78). | E-ST-10-04C 4.2.1a, 4.2.2c, 7.2.1.1a |
| SRS-F-04 | The gravity model shall turn the planet as a rotation inside each integration step (F-01). The atmosphere model shall use the WGS-84 geodetic altitude and latitude (F-07). | Q-ST-80C 7.1.7a; E-ST-10-04C 7.2.1.1a |
| SRS-F-05 | Solar and geomagnetic activity shall come only from real data: CelesTrak observations and forecast; beyond them, NASA MSFC's prediction at the chosen percentile (5, 50 or 95). The run shall report the source it used. | UD-4 (D1), deviation D-01; user rule |
| SRS-F-06 | The Earth-fixed frame shall be ITRF93 from installed IERS-based NAIF files. Without them it shall be IAU_EARTH, with a warning stating the accuracy cost. | E-ST-10-09C 5.4.9f; E-ST-10-04C 4.2.1c |
| SRS-F-07 | Time shall be converted UTC → TAI → TT → TDB with ERFA. The simulation time variable shall be TDB seconds since the scenario epoch. Results shall be convertible to UTC. | E-ST-10-09C 5.4.4 |
| SRS-F-08 | Ground stations shall be WGS-84 geodetic sites. Access shall use the geodetic elevation above a mask. Passes shall be predicted and recorded. | E-ST-10-09C 5.4.6a |
| SRS-F-09 | Attitude guidance and control shall use Basilisk FSW chains for: inertial, Hill, velocity, Sun-safe and location pointing. Sensors and actuators shall be modelled with noise, bias, saturation and faults where Basilisk provides them. Deployed solar arrays may be flexible: a panel on a spring-damper hinge whose motion acts on the attitude. | Tool |
| SRS-F-10 | Orbit maintenance shall be available: LEO station keeping, along-track phasing (by a drift-orbit controller or by Basilisk's `meanOEFeedback` or `hillFrameRelativeControl` formation-flying modules), GEO longitude/inclination keeping, momentum management. | Tool |
| SRS-F-11 | A mission sequence shall run these commands: propagate (duration, epoch or event); impulsive maneuver; Lambert transfer; assignment; report; if; while; script block. | Tool |
| SRS-F-12 | Each run shall produce named series. Each series shall carry units and its frame. Results shall export to CSV with a `provenance.json` recording: tool and Basilisk versions; qualification; dependencies; scenario SHA-256; data files; time system; frames. | E-ST-10-09C 5.4.1a/h, 5.4.2a, 5.4.3; Q-ST-80C 6.2.4 |
| SRS-F-13 | Analyses: orbital lifetime and disposal rules (5-year and 25-year); ESA AD10-style delta-V and propellant budget; launch-delay sweep; altitude trade; Monte Carlo dispersions; RF link budget; onboard data generation, storage and downlink; power and thermal. | AD6; Tool |
| SRS-F-14 | CCSDS OPM, OMM and OEM (KVN) shall be read and validated against 502.0-B-3. Validation errors and warnings shall cite the clause. The tool shall write OPMs of initial states and OEMs of runs (Hermite or Lagrange), convert TLE ↔ OMM, and set orbits from OPM/OMM, from the command line and the GUI. | CCSDS 502.0-B-3 sections 3–5, 7; Annex A (ICS) |
| SRS-F-15 | The GUI shall offer: scenario editing, in forms and as the scenario's JSON text with its syntax highlighted, each problem marked at the key or value it is about, the fields, fixed choices and names that fit at the cursor offered with each field's type, default and description, a spacecraft, ground station or part renamed with every reference to it, and quick fixes for a key, a choice or a name that is wrong; validation feedback; results plots; mission dashboard; mission output; the run's events as a timeline and a sortable, exportable table; one time cursor shared by these views; comparison of a session's runs and their inputs; undo of scenario edits; a command palette; the reference data files with their sources, dates and checksums; explanation of the scenario; end of life; budget; template loading. | Tool |
|  | The CLI shall offer the same functions headless. |  |
| SRS-F-16 | 3D visualisation of a run inside the tool (Results › 3D View; the app's own C++ renderer in the installers, the bundled three.js in an installation from source): the central body (Earth textured and turning), stars, the Moon, paths, spacecraft models turned by their attitude with their fields of view, ground stations with their line of sight and the Sun, played back with the shared time cursor, from the whole orbit, a followed spacecraft, the Earth's frame or an instrument; also live, as the run is computed, optionally held to a multiple of real time, without changing its results. | Tool |
|  | (desirable) |  |
| SRS-F-17 | At start-up the tool shall check the Basilisk version against the qualified one (2.13.0). It shall warn when they differ, and record the outcome in provenance. | Q-ST-80C 6.2.7; UD-4 (D5) |
| SRS-F-18 | The tool shall export a spacecraft's attitude flight software as a standalone C project: the Basilisk C module sources it runs, unchanged and from the qualified Basilisk revision; every module parameter; a scheduler running the modules in the simulation's order and rate; a CMake build of a static library and a host program; an interface control document of every input, output, telemetry and configuration message; a traceability table from each GUI parameter to its configuration symbol and source file; and one unit test per module plus a replay of a recorded run, both passing without changes. | Tool |
|  | Exports of flight software the tool runs in Python shall be refused, with the reason. |  |
|  | The scenario shall record each export with a hash of its flight-software configuration, and the tool shall show when an export no longer matches. |  |
| SRS-F-19 | The tool shall run a spacecraft's flight software as an external program, software-in-the-loop, in lock-step with the Basilisk dynamics, through a versioned, documented transport contract (a local socket; the byte stream replaceable by another link). | Tool |
|  | The exported project shall include a host harness implementing the contract, and an adapter template with a guide for third-party flight software. |  |
|  | For a spacecraft with a star tracker, an IMU and three reaction wheels, the tool shall write a complete example of an attitude flight software in C. A program built in the tool shall be able to read the spacecraft's sensors. |  |
|  | The program's outputs shall drive the actuators in the same step, while the spacecraft's own modules keep running on the same inputs as the reference; the tool shall show, per signal, the residual against that reference, and the round-trip and execution time, their jitter and the dropped steps. |  |
|  | A contract-version, step or port mismatch, a timeout, an exited program and an error from the program shall stop the run with the reason. |  |
|  | The program shall be started only after the user confirmed its path and SHA-256. |  |
| SRS-F-20 | The tool shall build a spacecraft's 3D model from simple shapes (box, n-sided prism, cylinder, cone, sphere, thin panel) and from the groups of imported Wavefront `.obj` files. | Tool |
|  | From the model it shall derive the mass, the center of mass and the inertia, or take them typed in or from a JSON or CSV file, and the facets for drag and SRP. |  |
|  | Applying the model shall write them to the spacecraft, the center of mass as the offset of Basilisk's hub. |  |
|  | The tool shall warn when the stored values differ from the model, and show the model in its 3D views. |  |
| SRS-F-22 | A spacecraft shall estimate its position and velocity from camera images of the central body: each image's disk centre and apparent radius computed from the true geometry with Gaussian pixel noise, turned into a position by Basilisk's `pixelLineConverter` and filtered by Basilisk's `relativeODuKF`. | Tool |
|  | Images from beyond a phase-angle limit, with the body behind the camera, not wholly in the image or too small shall not be used. |  |
|  | The camera shall point perfectly in an orbit-only run and through the spacecraft's attitude otherwise. |  |
|  | It shall be refused for a central body the two modules do not know, without the Sun in the run, or for a run over 100 days. |  |
| SRS-F-23 | A run shall be able to orbit asteroid 433 Eros: its position from NAIF's eros_1900_2100.bsp, its rotation from pck00010, and gravity either as a point mass or from Gaskell's NEAR shape model at constant density (Basilisk's polyhedralGravityModel). | Tool |
|  | Both files shall be downloaded or imported only when the user starts it, the kernel checked against its SHA-256, and a run without them refused naming the download. |  |
|  | A position inside the shape shall be reported as an impact. |  |
|  | A spacecraft shall be able to estimate its position and velocity from surface landmarks: Basilisk's pinholeCamera reports the pixels of the landmarks it sees, and the tool's Kalman filter, predicting with the shape's gravity, estimates the state. |  |
|  | Eros shall be refused as a third body, with ground stations, outside the kernel's span or for a run over 100 days; landmark navigation without the shape's gravity or the Sun. |  |
| SRS-F-24 | With albedo selected, the coarse sun sensors of a spacecraft orbiting Earth or Mars shall receive the sunlight the central body reflects (Basilisk's albedo module with the CERES 2018 map of Earth or the TES map of Mars, from the support data, never downloaded during a run), added to each sensor's output and recorded per sensor. | Tool |
|  | Albedo shall be refused for other central bodies and without the Sun in the run. |  |
|  | In a planet's shadow the coarse sun sensors shall read no direct sunlight. |  |
| SRS-F-25 | A spacecraft's 3D model shall carry mounted equipment (from the existing sensor, actuator and antenna definitions, or as model items), a stowed configuration with its own mass properties, face materials and maturity categories. | Tool |
|  | Part references shall follow a part's rename and a reference to a missing part shall be refused. |  |
|  | The tool shall check, by ray casting the model's parts with a reported sampling error: the obstruction of each mounted field of view, deployed and stowed; the thrusters' force and torque authority at the beginning and the end of life; a thruster plume cone meeting a part (geometry only); the mass budget with the maturity margins of AIAA S-120-2006 and a user mass limit; and the stowed configuration against a user launcher envelope, mass and centre-of-mass limits. |  |
|  | Each problem found shall be a finding with its rule. |  |
| SRS-F-26 | For a spacecraft that asks for them, a run shall record the aerodynamic and SRP torques Basilisk's effectors compute (unchanged, moved to the centre of mass), the gravity-gradient torque and a residual-dipole torque with WMM, and the tool shall give their budget: largest, mean and orbit-average torques, the momentum per orbit and over the run, analytical worst cases, and the wheels' and magnetorquers' capacity against the need. | Tool |
|  | After the run it shall give, from the 3D model by ray casting: when each sensor's exclusion cones hold the Sun, the central body or the Moon; when a part blocks the antenna's line to a station during a pass; the shading of the solar-cell faces and their power; each face's atomic-oxygen fluence (an upper bound) and equivalent sun hours; and the visual magnitude from the ground stations and observer sites in darkness; as series, Timeline events and tables. |  |
| SRS-F-27 | The tool shall give a preliminary re-entry casualty estimate from the 3D model's parts, labelled as such: break-up at a cited altitude, each part's descent, heating (Sutton-Graves) and demise from its material's cited thermal values, bracketed by the re-radiation, the casualty area of the fragments landing with more than a cited energy, and with a population density the user gives the risk against the cited limit. | Tool |
| SRS-F-28 | The tool shall build a spacecraft's 3D model from an IDM-CIC model file (.idm, IDM-CIC (c) CNES) with its own reader, offline and without CNES software: the units of the configuration chosen (or the default values), in the frame of one element with the elements mounted on it, as parts with the shapes' masses, point masses for manual values, propellant from the tank fillings, and the stowed poses of a second configuration. | Tool |
|  | A shape it cannot model shall become a point mass and every approximation shall be reported. |  |
|  | Each imported value shall record the file, its SHA-256 and the source object's fullId. |  |
|  | A re-import shall match on the fullId, update only the values the file set last time, keep the user's edits, and flag rather than delete what the file no longer has. |  |
|  | The tool shall find the model's sensors and actuators by name, offer each with its place and axis (read from its field-of-view cone or, for a wheel or magnetorquer, its cylinder, when its shapes show one) for the user to add, take a device's values only from a catalog product the user confirms (none estimated), and warn before a run about each added device still on Basilisk's defaults. |  |
|  | The tool shall give each system mode's power from the model's power modes, and set, when the user chooses, the power budget's bus load from one system mode (or the duty-cycle average, only when the duty cycles add up to one) and its panel area and normal from the solar arrays' flat panels, the side carrying the cells chosen by the user, and warn before a run while a power budget it made keeps the editor's panel efficiency and battery. |  |
|  | The tool shall read a property of the model's equipment as a device or battery value only through a mapping the user gives (property name, value, unit), offer a unit only when the property's type states its dimension, and keep the mapping for the next import. |  |
|  | The tool shall put the origin of the spacecraft's body frame at the body element's origin, or, when the user chooses, at the imported model's centre of gravity, moving every position of the spacecraft measured from it, and keep the choice for the next import. |  |
|  | The tool shall add a thruster found by name, when the user chooses, to the 3D model's equipment for the design checks: placed at the start of its plume cone, pushing against it, with the plume's half-angle, and a thrust only from a catalog product or a mapped property. |  |
| SRS-F-29 | The tool shall solve a lumped-parameter thermal model of a spacecraft on a finished run, for an Earth or Mars orbit, as a post-processing step that does not change the run: nodes generated from the 3D model's parts (mass, specific heat, faces, contact conductances from the meshes); optics per face and per side of a thin panel, MLI as an effective emittance, radiators, linear conductors with their inputs stored, heat pipes, radiative links, dissipation constant or from a power-budget load, thermostatic heaters with duty, energy and sized power, and operating and survival limits per node. | Tool |
|  | The environment on every face shall come from the run: sunlight at the actual distance, albedo from Basilisk's albedo module, planetary infrared by the plate-to-sphere view factor. |  |
|  | An implicit solver with its own step shall report a step check and an energy balance and start from the orbit-periodic state. |  |
|  | Cases shall combine sourced nominal, hot and cold presets with overrides of any parameter. |  |
|  | The results (temperatures with limits, heat flows per node, limit events, a summary per case) shall export as JSON, CSV, SVG and PNG with provenance, and the checks (incomplete model, no path to space, faces other parts can shade) shall be findings. |  |
|  | On the same run, without a new simulation, the tool shall sweep any parameter, compute a one-at-a-time sensitivity and run a seeded, reproducible thermal Monte Carlo shown in the Monte Carlo view; it shall accept temperature tables for a node's specific heat (conserving the stored energy) and a conductor's conductivity, model flexible solar arrays as nodes whose faces follow the recorded hinge angle, and colour the 3D model by temperature. |  |
| SRS-F-30 | The tool shall plan the operations of one or more spacecraft over a horizon of up to 104 days from the scenario's `operations` section, without changing the Basilisk framework: point and polygon targets (also from CSV and GeoJSON) with priorities, off-nadir, elevation, Sun-elevation and validity limits; activity types (acquisition, contact, calibration, maneuver, momentum management, user) with their pointing mode, durations, devices and power; ground-station passes with azimuth masks, capacity, setup and outages, and their predicted link margins; eclipses. | Tool |
|  | The geometry shall come from a finished run, an orbit-only Basilisk propagation or an analytic model. |  |
|  | A deterministic, seeded scheduler shall respect slews from a model of the attitude controller, the battery floor and the memory sample by sample, per-orbit and per-day limits, exclusions, star-tracker exclusion, locked activities and station contention, and shall say why each request it could not place was not placed. |  |
|  | The plan shall be flown in the simulation by an executor that switches pointing and devices at the planned times, with contingency rules, and checked against the flight (pointing at each activity's start, target geometry, state of charge, memory). |  |
|  | The tool shall export passes (CSV, iCalendar), activities (CSV, JSON), a command schedule (JSON, CSV), pointing predictions, CCSDS OEM and AEM and a report, each with provenance; apply what-if events, replan from a time, run a seeded robustness batch shown in the Monte Carlo view and compare two plans; and show the plan in the GUI as a Gantt chart with edits, the plan's status at the time cursor, the Timeline and Problems. |  |
| SRS-F-31 | The tool shall hold, per spacecraft and in its own versioned section of the scenario file (scenario schema version 5, with a migration from 4), an equipment list (functional subsystem, S-120 mass column, bus, maturity category of the mass policy, mass, power modes with average and peak power and duty cycle) and system modes that give each item one of its power modes. | Tool |
|  | Each number of the section shall carry its source; a number may be a placeholder (no value, or the source "TBD"), which makes every result that needs it unknown, never zero, and a number without a source shall be refused. |  |
|  | From it, without a run, the tool shall compute the static power budget of System Budget Studio (the tool that came before) per system mode (effective power, unit margin by maturity in percent, system margin, source power through the bus converter's efficiency and the distribution loss, the peak with every item at its peak, per subsystem, per bus and in total, and the duty-cycle average when the duty cycles add up to one) with that tool's reference numbers; add each item whose mass the 3D model does not hold to the mass budget; report placeholders, items a mode leaves out, missing margins, duty cycles that do not add up and unknown masses as findings; fill the section from an IDM-CIC model's power modes and system modes; and print the budget on the command line and return it from the API. |  |
|  | By default the run shall not use the section. When the section says so, the run shall draw the load of the system mode the spacecraft is in, with the hold power of its attitude mode, in place of the constant bus load; a Mission Sequence command shall change the mode; a run that needs an unknown load shall not start. |  |
|  | The section can hold the Eb/N0 that a modulation and coding need for an error rate and tables of path loss over elevation, each with its source; the downlink shall use the entries that the section names, in the run and in every link budget. |  |
|  | The tool shall write one report of the mass, power, pointing and link budgets of each spacecraft as CSV, Markdown and PDF, with the scenario's provenance. |  |
| SRS-F-32 | The tool shall hold, per spacecraft in the budgets section (its own version 3, with migrations from 1 and 2), a pointing error budget: requirements (error index absolute, mean, relative, drift or reproducibility; performance or knowledge; a body axis or the line of sight; a limit in arcsec; a probability with no default; the statistical interpretation; the observation and stability windows; the system modes) and contributors (performance, knowledge or both; time behaviour bias, random, periodic, drift or transient; a Gaussian, uniform or sinusoidal spread and a mean per body axis in arcsec; a period; a correlated group). | Tool |
|  | Each number shall carry its source or be a placeholder ("TBD"). |  |
|  | Without a run, the tool shall select the contributors that enter each requirement's index by their behaviour (a periodic one by the share of it that the window sees), add their means linearly and their standard deviations root-sum-square (a correlated group linearly), compute the value at the requirement's probability about an axis and, from the two axes across it, about the line of sight, and the margin against the limit with its status (met, not met, TBD, no contributor). |  |
|  | A placeholder shall make every value that needs it "TBD", never zero. |  |
|  | The angles shall be entered in arcsec and computed in radians, with one conversion. |  |
|  | The tool shall add the scenario's star trackers, gyroscopes and sun sensors as knowledge contributors with the source of their noise (the catalog product, or the scenario), a gyroscope with the angle error that its rate noise builds up over the budget's sourced time between attitude fixes (a random walk, "TBD" while that time is not given), show the budget in the Budgets area's Pointing tab, print it on the command line and return it from the API. |  |
|  | The run shall not use it. |  |
|  | After a run that records the angle of the attitude error, the tool shall show beside the budget's value of each performance requirement its absolute, mean and relative error measured from that run at the requirement's probability, with its margin and status, and otherwise "not measured" or "TBD" with the reason. |  |
| SRS-F-33 | On request, a run shall exchange CCSDS space packets with a ground tool on the same computer over TCP or UDP while it goes on: telemetry of the spacecraft, its parts and its flight software, and the events of the run. | Tool |
|  | The tool shall write an XTCE 1.2 file that describes each packet with its units and limits, and files for the ground tools that it knows or that a plug-in adds. It shall not start a ground tool or have code of one. |  |
|  | The link shall change no result of the run. No step of the run shall call Python for it. |  |
|  | On a second request, the run shall take commands from the ground tool: it shall check each one, answer it with the reason when it refuses it, and write those that acted into a record. A run with this record shall give the same results bit for bit. |  |
| SRS-F-34 | On request, a run shall have the messages of a spacecraft's flight software on the Software Bus of a NASA cFS on the same computer, at real time, with the time of the scenario as the time of cFS. | Tool |
|  | The run shall take commands from that bus, check each one, and answer it with the reason when it refuses it. |  |
|  | Without a command, the link shall change no result of the run, also when no cFS answers or when it stops. No step of the run shall call Python for the link. The tool shall not start a cFS or have code of it. |  |
| SRS-F-21 | A follower shall hold, or move through a schedule of, a formation around a chief given as quasi-nonsingular relative orbital elements, measured from both spacecraft's mean elements. | Tool |
|  | Two laws shall be selectable: impulsive burns planned with a J2 state transition matrix and fired only in sunlight, and Basilisk's `meanOEFeedback`. |  |
|  | The tool shall offer a passively safe formation (parallel eccentricity and inclination vectors) and show each target's closest radial/cross-track approach, and shall place a new follower on a formation from the chief's orbit. |  |
|  | The impulsive law shall estimate the decay of the relative semi-major axis that differential drag causes from the measured mean ROE and, when it would move the mean longitude by more than half its tolerance over the correction window, plan the hold around it (selectable, on by default). |  |
|  | A formation shall be refused for a chief that is not near-circular (eccentricity above 0.01) or not inclined, without Earth's J2, together with phasing keeping, or for a run over 100 days. |  |

There is no safety or dependability function. The software does not command
equipment, and category C does not call for one (RD1). The dependability
analysis is human action H04.

### 5.3 Performance requirements (D.2.1<5.3>)

Accuracy requirements are stated against independent references.

| ID | Requirement | Source |
|---|---|---|
| SRS-P-01 | Two-body propagation at the default 10 s step shall agree with GMAT to 0.05 m per day (implementation difference). | Q-ST-80C 7.1.7a |
| SRS-P-02 | With GGM03S 20 × 20 and IERS EOP files, propagation shall agree with GMAT to 1 m per day. | Q-ST-80C 7.1.7a |
| SRS-P-03 | Sun/Moon third-body propagation shall agree with GMAT to 1 m over 7 days. Cannonball SRP shall agree to 10 m over 7 days. | Q-ST-80C 7.1.7a |
| SRS-P-04 | NRLMSISE-00 drag shall agree with GMAT to 5 % of the drag-induced displacement over 1 day. | Q-ST-80C 7.1.7a |
| SRS-P-05 | Time scales: TAI−UTC and TT−TAI shall agree with GMAT to 2 µs, and TDB−TT to 50 µs. The TDB series shall reproduce SOFA's test value. | E-ST-10-09C 5.4.4b |
| SRS-P-06 | The Earth frame with EOP files shall agree with IERS 20 C04 to 1 m at the Earth's surface. | E-ST-10-09C 5.4.9f |
| SRS-P-07 | Ground-station pass start and end times shall agree with GMAT to 1 s. | E-ST-10-09C 5.4.6a |
| SRS-P-08 | The lifetime estimate shall agree with a full Basilisk decay run to 3 %. | Tool |
| SRS-P-09 | A one-day LEO run with drag and a degree-20 field shall complete in under 5 minutes on the reference PC. (desirable; the reference PC is defined in the SVR, decision 19) | Tool |

### 5.4 Interface requirements (D.2.1<5.4>)

External interfaces are specified in the ICD (RD3), requirements
SRS-I-01 to SRS-I-08:

| ID | Interface |
|---|---|
| SRS-I-01 | Scenario JSON |
| SRS-I-02 | CLI |
| SRS-I-03 | Results CSV and `provenance.json` |
| SRS-I-04 | CCSDS OPM/OMM/OEM |
| SRS-I-05 | Space-weather files |
| SRS-I-06 | SPICE and EOP kernels |
| SRS-I-07 | Basilisk API |
| SRS-I-08 | Retired (2026-11-10): the external 3-D viewer interface was removed. |

Naming conventions for data and commands are those of the CSD (RD5) and of
coding standard rule C-3: units and frames in names. Each data item's
definition (name, type, dimension, range, initial value) is in the ICD.

### 5.5 Operational requirements (D.2.1<5.5>)

| ID | Requirement |
|---|---|
| SRS-O-01 | The tool shall run interactively (GUI) or headless (CLI). A GUI run shall run in a worker thread, show live progress and be cancellable without corrupting the session. |
| SRS-O-02 | Intended use: open a template or a saved scenario; edit; validate; run; inspect and export results; run analyses. |

The GUI's modes are idle and running. Running
disables editing of the running scenario; cancelling returns to idle with
the results so far.

### 5.6 Resources requirements (D.2.1<5.6>)

| ID | Requirement |
|---|---|
| SRS-R-01 | The tool shall run on the hardware of 4.2 without special hardware (no GPU needed). |
| SRS-R-02 | Memory use shall stay below 2 GB for a one-year run recorded at 60 s (desirable). |

### 5.7 Design requirements and implementation constraints (D.2.1<5.7>)

| ID | Requirement |
|---|---|
| SRS-D-01 | Python, following the coding standard (RD6). |
| SRS-D-02 | Basilisk 2.13.0 used through its public Python API only. |
| SRS-D-03 | Engine modules that do not need Basilisk shall import without it (schema, space weather, CCSDS, geodesy, time system, frames). |
| SRS-D-04 | No third-party schema library. JSON is validated by hand-written checks. |

### 5.8 Security and privacy requirements (D.2.1<5.8>)

| ID | Requirement |
|---|---|
| SRS-S-01 | No network access unless the user starts it. Each download states what it fetches and from where, and contacts only the hosts listed for it. |
| SRS-S-02 | Downloaded files shall be checked before use (format, coverage) and recorded with their SHA-256. |
| SRS-S-03 | Scenario files that run Python code (`script_block`) shall not run without the user knowing; see the security analysis (`security_analysis.md`, R15). |
| SRS-S-04 | `if`/`while` conditions from a scenario file shall be evaluated without executing code: only names, numbers, subscripts, arithmetic, comparisons and logical operators (security analysis S-02). |
| SRS-S-05 | The user, or an administrator for every user of a computer, shall be able to switch every download off (offline mode); the tool shall refuse any network use of its Python code that no download the user started permits, keep its web views to its own pages, and log every network use allowed or refused. |

The security assurance level is low (UD-4, D8).

### 5.9 Portability requirements (D.2.1<5.9>)

| ID | Requirement |
|---|---|
| SRS-PO-01 | Linux and Windows (macOS removed on 2026-10-21 by the user's decision). |

### 5.10 Software quality requirements (D.2.1<5.10>)

| ID | Requirement |
|---|---|
| SRS-Q-01 | Statement coverage >= 90 % and decision (branch) coverage >= 80 % (coding standard C-10; agreed with the customer, decision 15). |
| SRS-Q-02 | Zero static-analysis findings for the configured rule set. |
| SRS-Q-03 | Function complexity <= 15 for new code. |

### 5.11 Software reliability requirements (D.2.1<5.11>)

| ID | Requirement |
|---|---|
| SRS-RE-01 | A run that fails inside Basilisk (for example a re-entry, or a non-finite state) shall end with a clear message and keep the results so far. It shall not crash the GUI. |
| SRS-RE-02 | An autosave shall protect unsaved scenario edits. |

### 5.12 Software maintainability requirements (D.2.1<5.12>)

| ID | Requirement |
|---|---|
| SRS-M-01 | Every change shall run the CI workflow (lint, tests, metrics, traceability). |
| SRS-M-02 | Workarounds for Basilisk defects shall be isolated in their own modules and removable when Basilisk is fixed (H10). Since 2027-01-01 there is none for F-01, F-07 and F-16 (Basilisk 2.13.0). |

### 5.13 Software safety requirements (D.2.1<5.13>)

None. Category C ground analysis tool; no safety function (5.2). Results
used for safety-relevant decisions (for example disposal compliance) are
the analyst's responsibility, and the tool states its model limits (SUM).

### 5.14 Software configuration and delivery requirements (D.2.1<5.14>)

| ID | Requirement |
|---|---|
| SRS-DEL-01 | Delivery shall be as a Python package, a Debian package and a Windows installer. Each installer shall pin Basilisk 2.13.0 and offer to pre-fetch the data files (SRelD). |

### 5.15 Data definition and database requirements (D.2.1<5.15>)

| ID | Requirement |
|---|---|
| SRS-DF-01 | CCSDS 502.0-B-3 KVN for orbit data exchange. |
| SRS-DF-02 | CSV with a header row and SI units for results. |
| SRS-DF-03 | JSON for scenarios and provenance. |

There is no database.

### 5.16 Human factors related requirements (D.2.1<5.16>)

| ID | Requirement |
|---|---|
| SRS-H-01 | Every input shall show its unit and, where relevant, its frame or epoch. Errors shall point to the field. |
| SRS-H-02 | Templates shall show worked examples. |
| SRS-H-03 | Explain (Scenario › Overview) shall summarise what a scenario models. |

The UX/UI guidelines applied after this audit (UD-5) will refine these
requirements.

### 5.17 Adaptation and installation requirements (D.2.1<5.17>)

| ID | Requirement |
|---|---|
| SRS-A-01 | Data files shall be installable per user or for the whole installation: Earth orientation, space weather. |
| SRS-A-02 | The Basilisk data files shall come from Basilisk's own data fetcher. |

No other adaptation data exists.

## 6 Validation requirements (D.2.1<6>)

Methods: T = test, A = analysis, I = inspection, R = review of design.

| Requirement | Method | Evidence |
|---|---|---|
| SRS-F-01 | T | `tests/test_scenario_schema.py`, `tests/test_migrations.py`, `tests/test_validation.py`, `tests/test_scenario_robustness.py` |
| SRS-F-02 | T | `tests/test_tle.py`, `tests/test_osculating_elements.py` |
| SRS-F-03 | T | `tests/test_two_body_validation.py`, `tests/validation/test_v04_propagation.py` |
| SRS-F-04 | T | `tests/test_planet_rotation.py`, `tests/test_geodesy.py`, V-04 |
| SRS-F-05 | T | `tests/test_spaceweather.py` |
| SRS-F-06 | T | `tests/test_earth_orientation.py`, `tests/validation/test_v02_earth_orientation.py` |
| SRS-F-07 | T | `tests/test_time_system.py`, `tests/validation/test_v01_time_scales.py` |
| SRS-F-08 | T | `tests/test_geodesy.py`, `tests/validation/test_v05_passes.py` |
| SRS-F-09 | T | `tests/test_device_realism.py`, `tests/test_css_estimation.py`, `tests/test_solar_arrays.py`, `tests/test_navigation_error.py`, FSW tests |
| SRS-F-10 | T | `tests/test_orbit_maintenance*.py`, `tests/test_formation_control.py`, `tests/test_geo_station_keeping.py`, `tests/test_momentum_dumping.py` |
| SRS-F-11 | T | `tests/test_mission_engine.py`, `tests/test_command.py` |
| SRS-F-12 | T | `tests/test_results.py`, `tests/test_frames.py`, `tests/test_dependencies.py` |
| SRS-F-13 | T | `tests/test_lifetime.py`, `tests/test_propellant_budget.py`, `tests/test_monte_carlo.py`, `tests/test_monte_carlo_requirements.py`, `tests/test_monte_carlo_statistics.py`, `tests/test_link_budget.py`, `tests/test_data_handling.py`, `tests/test_thermal_simulation.py` |
| SRS-F-14 | T | `tests/test_ccsds_odm.py`, `tests/test_ccsds_files.py`, `tests/gui/test_ccsds_gui.py`, `tests/validation/test_v06_ccsds_oem.py` |
| SRS-F-15 | T, I | `tests/gui/`, `tests/test_cli.py`, `tests/test_json_positions.py`, `tests/test_json_assist.py`, `tests/test_schema_fields.py`, `tests/test_json_refactor.py` |
| SRS-F-16 | T | `tests/test_scene3d.py`, `tests/gui/test_mission_view.py`, `tests/test_live_view.py` (the run's results unchanged bit for bit with the live probe), `tests/gui/test_live_run_3d.py` |
| SRS-F-17 | T | `tests/test_dependencies.py` |
| SRS-F-19 | T | `tests/test_sil.py` (the exported flight software in the loop reproduces three templates' normal runs bit for bit, over a Unix socket and TCP; the adapter, refusals, a deadline, the C harness's refusals, the CLI, the GUI worker), |
|  |  | `tests/test_sil_contract.py`, `tests/test_sil_report.py`, `tests/gui/test_sil_widgets.py`, |
|  |  | `tests/test_flight_software_in_c.py` and `tests/gui/test_flight_software_from_an_empty_scenario.py` (the example in C built and flown, and written again from an empty scenario) |
| SRS-F-18 | T | `tests/test_fsw_export.py` (every attitude template built with CMake and its CTest suite passing), `tests/test_fsw_export_units.py`, `tests/test_fsw_vendored_sources.py`, `tests/gui/test_fsw_workbench_widget.py` |
| SRS-F-20 | T | `tests/test_model3d.py` (each shape's mass properties against the textbook formulas, mesh integrals, `.obj` reading and writing, facets), |
|  |  | `tests/test_model3d_model.py` (deriving, applying, staleness, mass-property files), |
|  |  | `tests/test_model3d_engine.py` (the center-of-mass offset gives drag its torque in a Basilisk run; the folder meshes are read from; the `model` command), |
|  |  | `tests/gui/test_model_editor.py` (the editor, the 3D view, the spacecraft editor applying and keeping the model), |
|  |  | `tests/test_template_claims.py::test_28_the_model_s_center_of_mass_offset_drives_the_y_wheel` (template 28 in Basilisk: the model's center-of-mass offset drives the wheel drift its description quotes) |
| SRS-F-22 | T | `tests/test_opnav.py` (the camera model against its inverse and, in Basilisk, against pixelLineConverter for Earth, Mars and Jupiter), |
|  |  | `tests/test_optical_navigation_schema.py` (validation), |
|  |  | `tests/test_optical_navigation_run.py` (noise-free images give the true position; the filter converges inside its bounds; the night side is left out; the same seed repeats; attitude pointing), |
|  |  | `tests/gui/test_optical_navigation_editor.py`, `tests/test_scenario_explainer.py::test_optical_navigation_is_explained`, `tests/test_template_claims.py::test_30_the_filter_converges_from_mars_images` and `::test_30_without_pixel_noise_every_image_gives_the_true_position` |
| SRS-F-23 | T | `tests/test_polyhedron.py` (the field against Basilisk's polyhedralGravityModel on the Eros shape, a = grad U and Poisson's equation, volume), |
|  |  | `tests/test_small_bodies.py` (download, import, checksum refusal, schema rules, CLI), |
|  |  | `tests/test_small_body_run.py` (Eros's pole and spin, the Jacobi integral in the shape's field, the impact warning, the missing kernel), |
|  |  | `tests/test_landmarks.py` (camera conventions, pixel Jacobian, gravity gradient, the filter on a cube), |
|  |  | `tests/test_landmark_navigation_run.py` (pinholeCamera against the tool's camera model, convergence and consistency, pixel noise, attitude pointing, refusals), |
|  |  | `tests/gui/test_small_body_editors.py`, `tests/test_scenario_explainer.py::test_the_small_body_section_gives_spin_orbit_and_pixel_size`, `tests/test_template_claims.py::test_31_the_filter_finds_the_orbit_from_eros_landmarks` and `::test_31_one_pixel_of_noise_shows_in_the_residuals_and_the_error` |
| SRS-F-24 | T | `tests/test_albedo.py` (each sensor adds exactly its recorded albedo; the albedo against an independent numpy integral of the CERES and TES maps once a minute over an orbit, within 1 %; refusals), |
|  |  | `tests/gui/test_propagation_setup_dialog.py::test_albedo_is_offered_for_bodies_with_an_albedo_map`, `tests/test_template_claims.py::test_14_earths_albedo_pulls_the_estimate_off_the_sun` and `::test_14_css_estimate_settles_on_the_sun_axis_and_is_lost_in_the_shadow` |
| SRS-F-25 | T | `tests/test_model_raycast.py` (intersections with every primitive and meshes against analytic distances, face areas, shading against hand calculations and its convergence), |
|  |  | `tests/test_model_equipment.py` (round trip, renames, refusals, mounts, stowed mass properties), |
|  |  | `tests/test_design_checks.py` (a panel in a field of view, a symmetric thruster pair, a plume on a panel edge, the mass budget and a known protrusion against hand calculations, findings) |
| SRS-F-26 | T | `tests/test_disturbance_torques.py` (gravity gradient at 45 deg, residual dipole, moment transfer, SRP on an offset flat plate in a run against Basilisk's force, momentum against the integrated torque, sizing findings), |
|  |  | `tests/test_run_analyses.py` (blinding cones, a ray through a panel, array shading and power, atomic oxygen on a ram plate, sun hours, a diffuse sphere against the Lambert sphere, a flat plate, darkness, events and traces), |
|  |  | `tests/gui/test_model_analyses_pages.py` |
| SRS-F-27 | T | `tests/test_reentry.py` (the Sutton-Graves constant, terminal speed, demise and survival, the emissivity bracket, casualty area and risk, parameters), `tests/gui/test_model_analyses_pages.py` |
| SRS-F-28 | T | `tests/test_idm_reader.py` (values, archive refusals, the object graph, all twelve rotation orders and both transformation orders, placement through assemblies and mounted elements, configurations, tank fillings, shape volumes against closed forms), |
|  |  | `tests/test_idm_import.py` (positions and mass properties against hand calculations on a synthetic model, stowed poses, provenance, re-import rules, the commands), |
|  |  | `tests/gui/test_idm_import_dialog.py`, `tests/test_idm_devices.py` (names in English and French, places and axes, catalog products, the defaults warning, re-import), |
|  |  | `tests/gui/test_idm_devices_gui.py`, `tests/test_idm_power.py` (each system mode's power through element modes, direct mappings and custom powers against hand sums, the average, the panel's area and normal, the budget made and its warning, the commands), |
|  |  | `tests/gui/test_idm_power_gui.py`, `tests/test_idm_properties.py` (own and additional properties, the mapping's checks and text form, units offered, conversions, a wheel completed without a product, a product's inertia replaced, the battery capacity, the commands and the mapping reused), |
|  |  | `tests/gui/test_idm_properties_gui.py`, `tests/test_idm_device_axes.py` (axes from field-of-view cones and cylinders against hand-worked rotations, the cone's angle, the default +z, the record and the command), |
|  |  | `tests/gui/test_idm_device_axes_gui.py`, `tests/test_idm_origin.py` (every position moved, the record's, the origin at demosat's centre of gravity against the hand calculation, its re-import and its way back, the devices and the command), |
|  |  | `tests/gui/test_idm_origin_gui.py`, `tests/test_idm_thrusters.py` (a thruster's direction, plume half-angle and start from its plume cone against hand-worked rotations, the thrust from a product or a mapped property, the refusal without a model, the command with both design checks and a re-import, the origin at the centre of gravity), |
|  |  | `tests/gui/test_idm_thrusters_gui.py` |
| SRS-F-29 | T | `tests/test_thermal_schema.py` (the section, validation, references, migration), |
|  |  | `tests/test_thermal_geometry.py` (faces, contacts, generation, the calculator, the library), |
|  |  | `tests/test_thermal_environment.py` (sunlight, view factor against integration, albedo from Basilisk, presets), |
|  |  | `tests/test_thermal_solver.py` (plate and sphere equilibria, two nodes, heat pipe, MLI, energy balance, periodic start, heater sizing, step check), |
|  |  | `tests/test_thermal_cases.py`, `tests/test_thermal_checks.py`, `tests/test_thermal_analysis.py` (a real run, record, CLI), |
|  |  | `tests/test_thermal_vv.py` (Basilisk's sensorThermal regression, thin panel, faceted cylinder, step convergence), |
|  |  | `tests/gui/test_thermal_pages.py`, `tests/test_template_claims.py` (templates 33 and 34), |
|  |  | `tests/test_thermal_tables.py` (flat tables, analytic enthalpy, energy balance), |
|  |  | `tests/test_thermal_studies.py` (sweeps, sensitivity and the Monte Carlo against single cases, reproducible from the seed, in the Monte Carlo view), |
|  |  | `tests/test_thermal_arrays.py` (turning faces, held deflection against a built panel), |
|  |  | `tests/test_thermal_library.py`; `compliance/validation/thermal-vv.md` |
| SRS-F-30 | T | `tests/test_operations_schema.py` (the section, validation, references and renames, recording), |
|  |  | `tests/test_operations_geometry.py` (time, the grid, station views against Basilisk's access analysis, Earth orientation against ITRF93, the analytic geometry against a propagation, the Sun), |
|  |  | `tests/test_operations_opportunities.py` (targets from files, polygons, windows, masks, passes, eclipses), |
|  |  | `tests/test_operations_attitude_resources.py` (pointing, slew models against closed forms, energy and memory), |
|  |  | `tests/test_operations_scheduler.py` (hard constraints over seeded random instances, determinism, locks, reasons, contention, the plan file, brute-force optimum, improvement), |
|  |  | `tests/test_operations_flight.py` (the executor in Basilisk, devices, plan against flight, a soft controller flagged, unchanged runs without a plan, maneuvers, Stop), |
|  |  | `tests/test_operations_exports.py` (iCalendar against RFC 5545, OEM and AEM round trips, quaternions against Basilisk, pointing against the access analysis), |
|  |  | `tests/test_operations_phase3.py` (a lost pass against a hand calculation, what-if, robustness reproducible from the seed, comparison, contingency in the simulation), |
|  |  | `tests/gui/test_plan_page.py`, `tests/test_template_claims.py` (templates 35 and 36), |
|  |  | `tests/test_golden_outputs.py` (their plans); |
|  |  | `compliance/validation/operations-vv.md` |
| SRS-F-31 | T | `tests/test_power_budget_reference.py` (System Budget Studio's reference cases 01 to 17 at a relative tolerance of 1e-12, its 250 kg example's mode totals, buses, subsystems and peaks, unknowns, the duty-cycle average), |
|  |  | `tests/test_budgets_schema.py` (the section, placeholders, refusals, round trip, absence), |
|  |  | `tests/test_power_modes.py` (the system modes and hold powers as the run's bus load), `tests/test_link_tables.py` (the Eb/N0 and attenuation tables), `tests/test_budget_report.py` (the report), |
|  |  | `tests/test_budgets_mass_and_findings.py` (the mass lines by hand, every template unchanged, each finding), |
|  |  | `tests/test_budgets_import_and_cli.py` (the IDM-CIC import on a synthetic model, the commands, the API, the user manual's example), |
|  |  | `tests/test_migrations.py::test_the_step_from_4_to_5_only_sets_the_version`, `tests/gui/test_budgets_kept.py`, `tests/gui/test_budgets_area.py` (the Budgets area: the editable equipment grid into the scenario, saved and undone, placeholders, the Power and Mass pages), |
|  |  | `tests/test_template_claims.py::test_38_the_power_mass_and_pointing_budgets_are_complete` (template 38's complete section: the power per system mode, the duty-cycle average, the mass totals); |
|  |  | `compliance/validation/budgets-vv.md` |
| SRS-F-32 | T | `tests/test_pointing_budget.py` (each cell of the selection table with a hand-computed case, the sum with a correlated group, the probability factor and the margin, the line-of-sight rule, the periodic window shares against a direct search, "TBD", the arcsec-to-radian conversion, the scenario's sensors and their sources, the command line, the API, the absolute, mean and relative errors measured from synthetic series with known values, the errors over a Monte Carlo batch by interpretation with crashed runs, the batch summary round trip), |
|  |  | `tests/test_pointing_budget_schema.py` (round trip, the migration from version 1, each validation rule, a section with only a pointing budget), |
|  |  | `tests/gui/test_budgets_pointing.py` (Attitude › Pointing budget: empty states, edits into the scenario saved and undone, the result's status as an icon and a word, Add Scenario Sensors, Copy as CSV, both themes, 1280 x 720, under 50 ms, the errors measured from the last run and over the Monte Carlo batch shown), |
|  |  | `tests/test_budgets_import_and_cli.py` (`budgets --pointing --run N`: the measured errors as text and CSV, the refusals), |
|  |  | `tests/test_template_claims.py::test_38_the_power_mass_and_pointing_budgets_are_complete` (template 38's three requirements met) |
| SRS-F-33 | T | `cpp/tests/test_native_ground_link.py`, `cpp/tests/test_second_reader.py` (the packets of the templates against the results, read with the XTCE file by two readers), |
|  |  | `cpp/tests/test_ground_link_run.py` (the same results with the link and without, no loss with TCP, the count with UDP, this computer only, a tool that does not read or sends other bytes), |
|  |  | `cpp/tests/test_ground_commands.py` (each command, each refusal, the record and the repeated run), |
|  |  | `cpp/tests/test_ground_tools.py`, `cpp/tests/test_how_to.py` (Yamcs and AIT-Core with the files written for them), |
|  |  | `tests/test_ground_link_description.py`, `tests/test_ground_link_command.py`, `tests/test_ground_tool_writers.py`, `tests/test_schema_ground_link.py`, `tests/test_no_ground_tool.py`, |
|  |  | `tests/gui/test_ground_link_window.py`, `tests/gui/test_ground_link_section.py`, `tests/gui/test_ground_link_view.py`, `tests/gui/test_ground_link_editor.py` |
| SRS-F-34 | T | `cpp/tests/test_cfs_run.py` (with a stand-in for cFS: each command and refusal, the messages, the time, the same results with the link and without, the same bits in 20 repeats from the record, no Python in a step), |
|  |  | `cpp/tests/test_cfs_real.py` (with a NASA cFS: each message comes back with the same octets, the clocks, a command, a cFS that is killed), |
|  |  | `cpp/tests/test_cfs_how_to.py` (the steps of the how-to with a NASA cFS), |
|  |  | `tests/gui/test_cfs_window.py`, `tests/gui/test_cfs_editor.py` (the window, with a stand-in for cFS), |
|  |  | `tests/test_no_python_in_timed_paths.py`, `tests/test_no_ground_tool.py` (no code of cFS in a package) |
| SRS-F-21 | T | `tests/test_roe.py` (the ROE, the J2 state transition matrix against secular J2 propagation, the burns through Gauss's equations, the planner, passive safety against a brute-force minimum), |
|  |  | `tests/test_roe_schema.py` (validation), |
|  |  | `tests/test_roe_formation_run.py` (placement, hold, both laws' reconfiguration in Basilisk; differential drag: the estimate against a left-alone follower's decay, the compensated hold against the uncompensated one, twins compensating nothing), |
|  |  | `tests/test_scenario_explainer.py::test_differential_drag_is_explained`, `tests/test_cli_roe.py`, `tests/gui/test_roe_formation_editor.py`, `tests/gui/test_roe_formation_dialog.py`, |
|  |  | `tests/gui/test_roe_diagram_widget.py`, `tests/test_template_claims.py::test_29_the_follower_moves_to_a_passively_safe_helix_and_holds_it` and `::test_29_continuous_law_and_a_zero_phase_helix` (template 29 in Basilisk: the figures its description quotes) |
| SRS-P-01 to P-07 | T | `tests/validation/` (V-01, V-02, V-04, V-05) |
| SRS-P-08 | T | `tests/test_lifetime.py::test_reentry_date_matches_a_basilisk_decay_run` |
| SRS-P-09, SRS-R-02 | A | `compliance/tools/measure_performance.py` on the reference PC (SVR) |
| SRS-I-01 to I-07 | T | see the ICD validation matrix (SRS-I-08 retired) |
| SRS-O-01, O-02 | T | `tests/gui/test_run_worker*.py`, `tests/test_service_run_live.py` |
| SRS-S-01 to S-04 | T, R | `tests/test_spaceweather.py` (fetch never called by `resolve`), |
|  |  | `tests/gui/test_startup_fetch_dialog.py`; S-03: `tests/test_mission_engine.py`, `tests/test_cli.py`, `tests/gui/test_main_window.py` (script consent); S-04: `tests/test_command.py` (condition evaluator); security analysis |
| SRS-S-05 | T, I | `tests/test_network.py` (the reviewed modules, the gateway, the policy, the guard and its children, the command), |
|  |  | `tests/test_offline.py::test_a_guarded_run_tries_to_reach_nothing`, `tests/gui/test_network_gui.py` (Settings › Network, the locked policy, the web views); |
|  |  | `scripts/network_audit.py` in CI (every network call of every process of a full session; `tests/test_network_audit.py`) |
| SRS-Q-01 to Q-03 | A | CI metrics (`compliance/metrics.md`) |
| SRS-RE-01, RE-02 | T | `tests/test_service_execution_errors.py`, `tests/test_lifetime.py::test_a_run_stops_cleanly_when_its_spacecraft_reenters`, `tests/test_autosave.py` |
| SRS-M-01, M-02 | I | CI workflow; module structure |
| SRS-D-01 to D-04 | I | coding standard checks (ruff); import tests |
| SRS-PO-01 | T | CI (Linux, Windows); Windows installer test (manual, H13) |
| SRS-DEL-01 | T, I | `tests/test_dependencies.py` (installer pins) |
| SRS-DF-01 to DF-03 | T | as SRS-F-12, SRS-F-14 |
| SRS-H-01 to H-03 | I, T | GUI tests; UX review (UD-5) |
| SRS-A-01, A-02 | T | `tests/test_earth_orientation.py`, `tests/gui/test_startup_fetch_dialog.py` |

## 7 Traceability (D.2.1<7>)

- **Backward (SRS → upper level):** the "Source" column of 5.2 and 5.3.
- **Forward:** the upper levels are AD1–AD5 and the user's decisions. For
  each requirement of AD1–AD5, `compliance/traceability_matrix.csv` lists:
  - its status;
  - its code evidence;
  - its tests;
  - its verification method.
- No SSS exists to trace from: the customer baseline is waived (deviation D-11).

## 8 Logical model description (D.2.1<8>)

**Method:** a functional decomposition into data flows, described in text
and the diagram of 4.3.

**Top level:** define → check → run → analyse → exchange.

1. **Define:** `schema`, the scenario data model. The GUI editors and
   the CLI produce and change scenarios. Templates are complete scenarios.
2. **Check:**
   - `schema` validation (field-level);
   - `engine/scenario_checks.py` plausibility (pass prediction, TLE age,
     gravity fidelity);
   - `engine/scenario_explainer.py` (what is modelled).
3. **Run:** `engine/service.py` builds a Basilisk simulation. It contains:
   - SPICE;
   - gravity;
   - atmosphere with the WGS-84 radii;
   - spacecraft, FSW, sensors, actuators;
   - ground stations;
   - recorders.

   It runs the simulation (segmented beyond 100 days,
   `engine/long_run.py`) and collects series into a `ResultSet` with
   provenance. `engine/mission_engine.py` runs a mission sequence on top.
4. **Analyse:**
   - lifetime;
   - budget;
   - Monte Carlo;
   - link budget;
   - formation and constellation design.

   These run on scenarios or on results.
5. **Exchange:**
   - CSV and provenance export;
   - CCSDS ODM read/write.

**Behaviour:** a run is a batch transformation, scenario → results. It
starts on request (Run button or CLI) and ends on completion,
cancellation or error (5.5, SRS-RE-01). The GUI stays responsive
because the run executes in a worker thread.
