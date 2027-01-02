# Capabilities and verification

Each feature of SpaceMissionStudio, the Basilisk modules that do the
work, and what has been verified.

## Contents

- [Capabilities](#capabilities)
  - [Scenario model & data](#scenario-model--data)
  - [Orbit files (CCSDS)](#orbit-files-ccsds)
  - [Orbital dynamics & propagation](#orbital-dynamics--propagation)
  - [Attitude, sensors & actuators](#attitude-sensors--actuators)
  - [3D spacecraft models](#3d-spacecraft-models)
  - [Analyses built on the 3D model](#analyses-built-on-the-3d-model)
  - [Thermal analysis](#thermal-analysis)
  - [Equipment list and power budget](#equipment-list-and-power-budget)
  - [Operations planning](#operations-planning)
  - [Flight-software export](#flight-software-export)
  - [Software in the loop](#software-in-the-loop)
  - [Mission planning](#mission-planning)
  - [Mission analysis](#mission-analysis)
  - [Automatic Sun-pointing / ground-station-pointing attitude switching](#automatic-sun-pointing--ground-station-pointing-attitude-switching)
  - [Orbit maintenance](#orbit-maintenance)
  - [Fuel tank](#fuel-tank)
  - [3D view](#3d-view)
  - [Reusable starting points](#reusable-starting-points)
  - [Safe cancellation](#safe-cancellation)
  - [Long runs and end of life](#long-runs-and-end-of-life)
  - [Propellant budgets (ESA AD10 style)](#propellant-budgets-esa-ad10-style)
  - [Traceability and reproducibility](#traceability-and-reproducibility)
  - [GUI & CLI](#gui--cli)
- [Verification status](#verification-status)

## Capabilities

What the tool does, in groups. [`HISTORY.md`](../../HISTORY.md) gives
the design rationale and the order in which each feature was added.

### Scenario model & data

A scenario is a JSON file with a version. A person can read it. It
holds these items:

- the spacecraft;
- the initial orbit in one of three forms: classical elements with true
  or mean anomaly, a Cartesian state, or a TLE;
- the gravity, the ground stations, the space weather and the
  simulation settings;
- the Monte Carlo dispersions;
- a **Mission Sequence**, in the style of GMAT and FreeFlyer.

The tool also has these parts:

- its own validation, with specific error messages (no third-party
  schema library);
- a registry of schema migrations;
- reference-integrity checks. When you rename a spacecraft, each
  reference to it changes in one step. The tool refuses to delete a
  spacecraft that something still refers to, and it lists each
  reference.

### Orbit files (CCSDS)

The tool reads and writes CCSDS 502.0-B-3 orbit data messages in KVN
(`engine.ccsds_odm`). The app and the command line use one module
(`spacemissionstudio.ccsds_files`), so both write the same bytes. It
does not support the OCM and the XML form.

| Task | In the app | Command |
|---|---|---|
| Set the orbit of a spacecraft from an OPM or a TLE-based OMM | **Import CCSDS OPM/OMM...** on its **Orbit** page | `ccsds-import` |
| Write the starting orbits as OPMs (OMMs for TLE spacecraft) | **Export orbits as CCSDS...** | `ccsds-export` |
| Write the trajectory of a run, one OEM for each spacecraft | **Results › Plots › Export... › Export all › CCSDS ephemeris (OEM)...** | `run --oem` |
| Find how well an orbit can be known with ground stations or GNSS, and how fast it is lost ([Orbit knowledge](../models/orbit-knowledge.md)) | **Orbit › Orbit knowledge** | `orbit-knowledge` |
| Make a TLE that stays close to a run, with its distance from the run ([A TLE from a run](../models/tle-from-a-run.md)) | **Orbit › TLE from a run** | `make-tle` |
| Check an OPM, OMM or OEM against the standard, each issue with its line and clause | **Check a CCSDS file...** | `ccsds-validate` |

See [Exchange orbits with other tools](../user-manual/orbit-files.md).

### Orbital dynamics & propagation

- **Gravity of the central body:** a point mass, or spherical
  harmonics. The fields and their highest degrees:
  - Earth: GGM03S, 180;
  - Moon: GRGM900C, 180;
  - Mars: GGM2B, 80;
  - Mercury: HgM008, 100;
  - Venus: MGNP180U, 70;
  - Jupiter: JUP365, 10.

  Each uses the reference radius of its own file (`engine.gravity_field`).
- **Magnetic field:** the World Magnetic Model for Earth, and a centred
  dipole for Mercury and Jupiter (`engine.magnetic_dipole`).
- **Third bodies:** point-mass perturbers.
- **Atmospheric drag,** for Earth only. You select NRLMSISE-00, a simple
  exponential model, a published density table, your own table, one
  constant density or Jacchia-Roberts. Basilisk has no Jacchia-Roberts,
  so SMS ports GMAT's (schema 21).
- **SRP,** for each spacecraft, on its own **Mass and drag** page.
- **Earth albedo and infrared pressure,** for each spacecraft with SRP
  around the Earth (schema 34, off by default). Basilisk's
  `earthRadiationModel` gives the fluxes; see
  [Environment data](../models/environment-and-data.md#earth-albedo-and-infrared-pressure).
- **The integrator:** `euler`, `rk2`, `rkf45`, `rkf78`, or
  `dp87` for orbit-only runs. A run with pulsed thrusters uses `rkf45`
  in place of `rkf78`.
- **Osculating Keplerian elements,** computed and exported with the
  inertial position and velocity at each sample.

When the run models a real J2 term (Earth with spherical-harmonics
degree >= 2), the tool also gives MEAN elements (first-order J2,
osc -> mean):

- They come from Basilisk's own `orbitalMotion.clMeanOscMap`, the tool
  that its `meanOEFeedback` FSW module uses. They are not a separate
  implementation.
- Around the critical inclinations (63.435 and 116.565 deg), they are
  blended across 1 deg bands. They are calculated at the edge of the
  band near the equator, so that the elements stay finite there.

NRLMSISE-00 drag takes its solar activity at one of three levels:

| Level | Solar activity |
|---|---|
| Nominal | NASA MSFC's 50th-percentile prediction |
| Conservative | Its 95th percentile, ESA AD10's operations case |
| Low | Its 5th percentile |

The conservative case follows the predicted solar cycle. It is not a
constant.

### Attitude, sensors & actuators

- **Flight software:** each `fsw_mode` maps to a real Basilisk FSW module
  chain (attitude navigation, guidance and control). Two modes have SMS's
  own controllers. `spinStabilised` holds a spin rate, damps nutation and
  turns the spin axis. `momentumBias` holds nadir with a biased pitch
  wheel, and torque rods steady roll and yaw.
- **Actuation:** idealized, reaction wheels, thrusters or control moment
  gyros (Basilisk's VSCMG with its velocity steering law).
- **Controllers:** MRP feedback, two steering laws with a rate limit, or a
  design of your own without code. Your design has gains for each axis, a
  gain matrix or a state space, with filters and limits. You can also write the
  law in C and fly it in its own process. The controller test flies a turn
  with each. Control margins draws the frequency response of the loop.
- **Sensors:** star tracker, IMU, coarse sun sensor, magnetometer, GNSS
  receiver, fine sun sensor and accelerometer. The magnetometer and the
  GNSS receiver are for Earth only.
- **Star tracker blinding in the loop** (optional,
  `navigation_error.blinded_drift_deg_h`). While every star tracker is
  blinded, the flight software's attitude drifts at the gyros' rate.
- **Coarse sun sensors** read zero in the shadow of a planet. With
  **Reflected sunlight on the sun sensors**, they also see the sunlight
  that Earth or Mars reflects. This uses Basilisk's `albedo` module,
  with the CERES 2018 map of Earth or the TES map of Mars.

A `"thermal"` sensor (`sensorThermal.SensorThermal`) models the real
temperature of a flat-plate component:

- radiative absorption and emission, from the simulated attitude;
- the solar flux at the distance of the spacecraft from the Sun at the
  start of the run;
- the real eclipse state, when it shares a spacecraft that has power and
  eclipse;
- an optional internal power draw;
- its own measurement noise, bias and fault layer
  (`tempMeasurement.TempMeasurement`).

`"reaction_wheel"` actuators can also have an OPTIONAL motor-thermal
model for each wheel (`motorThermal.MotorThermal`). It balances the heat
from motor inefficiency and friction against the dissipation to the
surroundings.
Set it with the `motor_thermal_*` params. See template 20.

Deployed solar arrays can be flexible (`SpacecraftConfig.solar_arrays`).
Each array is a panel on a spring-damper hinge
(`hingedRigidBodyStateEffector`). Its motion acts back on the attitude.
Its cells feed the power budget at the deflected attitude of the panel.
See template 27 and the User Manual, chapter 12.

Propellant can slosh (`SpacecraftConfig.slosh`, schema 20). Each mode is
a spring-mass (`linearSpringMassDamper`) or a pendulum
(`sphericalPendulum`) on the hub. Its motion acts back on the attitude.

A spacecraft can have arms and booms (`SpacecraftConfig.hinged_segments`
and `sliding_segments`, schema 39). Each is a chain of rigid segments
(`spinningBodyNDOFStateEffector`, `linearTranslationNDOFStateEffector`).
You plan the moves of each joint. The body turns and shifts with them.
A joint can also open on a released spring and latch, and a segment can
carry solar cells (`simpleSolarPanel`, schema 40). Thus a folded solar
array opens during the run.

Each joint records the force and the torque that it carries. See [Arms and booms](../models/arms-and-booms.md).

Two spacecraft can be joined at their ports (`Scenario.dockings`, schema
41, `constraintDynamicEffector`). They start joined, or join during the
run when the ports are near enough. They can separate with a push. One can
fly to the port of the other by itself (`DockingConfig.approach`, schema
43, `inertialCartFeedback`), with an ideal force. The port can be on an arm
or a boom that moves (`DockingConfig.port_1_segment`, schema 44). See
[Docking and separation](../models/docking-and-separation.md).

A contact study (`Scenario.contact_studies`, schema 42, `MJScene`) shows
how two spacecraft touch at their ports, or how one touches flat ground.
It is beside the run and leaves out all devices. See
[Contact studies](../models/contact.md).

### Payloads

A scenario can hold the payloads of its spacecraft (`Scenario.payloads`,
schema 45). A payload is beside the run and changes nothing in it. The app
computes what it gives in a design case, and along a run with the recorded
position and attitude. You can pass its data, power, heat and detector on
to the parts that a run and a plan count with. See
[Payloads](../models/payloads.md).

- **Camera for reflected sunlight:** a line scanner or a frame camera with
  one band or more. The image: ground resolution, strip, signal-to-noise
  ratio, full well and sharpness (MTF). The operation: data, area in a day
  and mean power. See
  [Payload: camera for reflected sunlight](../models/payload-camera.md).
- **Thermal infrared camera:** with a cooled detector or a
  microbolometer. The image: the smallest temperature difference (NEdT),
  the smallest fire, saturation and sharpness. The operation: data and the
  power of the cooler. See
  [Payload: thermal infrared camera](../models/payload-infrared.md).
- **Imaging radar (SAR):** one beam to the side, in strip or spotlight
  mode. The image: resolution, strip, noise (NESZ) and false images. The
  operation: pulse repetition, data, area in a day, power and heat. See
  [Payload: imaging radar (SAR)](../models/payload-radar.md).
- **Signal receiver:** for ships (AIS), aircraft (ADS-B) or devices on the
  ground (IoT). The radio link, the area in reach, the messages lost in
  collisions, and the transmitters noticed in a pass. Along a run, the same
  for each region that you type. See
  [Payload: signal receiver](../models/payload-receiver.md).
- **Weather profiles from GNSS (radio occultation):** a receiver that hears
  GPS, Galileo, GLONASS or BeiDou satellites rise and set. The profiles in a
  day, their time, movement and resolution. Along a run, a map and a file
  with each profile. See
  [Payload: weather profiles from GNSS](../models/payload-occultation.md).
- **Altimeter:** with radar for the sea or a laser for ice and land. The
  error of the height, the footprint, and the distance between the ground
  tracks when they repeat. Along a run, a map of the track and the gaps at
  five latitudes. See
  [Payload: radar or laser altimeter](../models/payload-altimeter.md).
- **Camera for other satellites and debris:** the faintest and the smallest
  target that it detects. Along a run, which of the other spacecraft and of
  your own targets are in sunlight, over the limb, in the picture and
  bright enough. See
  [Payload: camera for other satellites and debris](../models/payload-surveillance.md).
- **Broadband antenna with several beams:** up to 127 beams, drawn on the
  ground. The capacity of each one counts with the disturbance by the beams
  of the same colour. Along a run, how long each of your places has a
  link and how fast it is. See
  [Payload: broadband antenna with several beams](../models/payload-broadband.md).

### 3D spacecraft models

A spacecraft can have a 3D model (`SpacecraftConfig.model`). You build
it from these parts:

- boxes, n-sided prisms (an octagonal bus), cylinders, cones, spheres
  and thin panels;
- the groups of imported files: `.obj`, `.stl`, `.glb`, `.gltf`, STEP
  and Nastran.

The tool computes the mass, the center of mass and the inertia from the
parts. You can also type them, or read them from a JSON or CSV file. The
outer faces of the parts become the drag and solar-pressure facets. With
facet shadowing, the parts shade each other's facets from the Sun and the
flow (schema 22). The 3D views draw the model.

The center of mass is Basilisk's hub offset (`hub.r_BcB_B`). Thus drag,
sunlight and thrust act about it, not about the body origin. The **3D
model editor** shows the model as you build it.
`spacemissionstudio model` reports, applies and exports it. See template 28 and
[Build a 3D model](../user-manual/3d-model.md).

You can also **import a model from IDM-CIC** (`.idm` files; IDM-CIC is
© CNES). SpaceMissionStudio's own code reads the file
(`idm-import`, `idm-info`, **Import IDM-CIC model...** in the editor):

- It reads the units of a selected configuration in the frame of one
  element. It takes the masses of the shapes, typed-in masses as point
  masses, the tank propellant, and the stowed poses of a second
  configuration.
- It reports each approximation. It records each value with the SHA-256
  of the file and the identifier of the source object.
- A new import keeps the edits of the user.

The import can also do these steps:

- It adds the sensors and actuators that the equipment of the model
  names. These are star trackers, gyros, sun sensors, magnetometers,
  reaction wheels and magnetorquers. It only lists solar arrays and
  batteries.
- It puts each device where its equipment is. The device points along
  the axis that its shapes show (a field-of-view cone, the cylinder of a
  wheel or magnetorquer). The values come from a catalog product, or
  from the mapped properties of the team.
- It adds the thrusters whose plume is drawn as a cone to the equipment
  of the 3D model, for the design checks. Each is where the plume starts
  and pushes against it. It has its half-angle and the thrust of a
  product or of a mapped property.
- It sets the bus load of the power budget from one system mode of the
  model, or from the duty-cycle average. It sets the panel from the
  panels of the solar arrays.
- It puts the origin of the body frame at the centre of gravity of the
  model. Everything on the spacecraft moves with it.

The import estimates nothing. When the file does not give a value, the
value of the catalog product, of Basilisk or of the editor stays. The
pre-run checks tell you so. The import is checked against hand
calculations on a synthetic model. See
[Import a spacecraft from IDM-CIC](../user-manual/idm-cic.md).

### Analyses built on the 3D model

The analyses use these inputs:

- mounted equipment (the sensors, actuators and antenna, or items of the
  model: cameras, nozzles, solar cells, units), with boresights, fields
  of view and exclusion angles;
- a stowed configuration with its own mass properties;
- a material library with a NASA source for each value;
- maturity categories.

The analyses use ray casting against the parts. It is exact for each
shape, and uses a bounding-volume hierarchy for meshes, with a stated
sampling error:

- **design checks** (**Spacecraft model › Design checks**, `check-design`):
  - field-of-view obstruction;
  - thruster torque arms and authority, with the drift of the centre of
    mass;
  - plume impingement (geometry);
  - the mass budget, with AIAA S-120-2006 growth allowances;
  - the stowed spacecraft against a launcher envelope;
- **in and after a run** (the **Results** pages of the **Attitude**,
  **Power**, **Comms** and **Spacecraft model** areas, `model-analyses`):
  - the disturbance torques (aerodynamic and SRP as Basilisk computes
    them, gravity gradient, residual dipole), with the momentum and the
    wheel and magnetorquer sizing;
  - sensor blinding by the Sun, Earth and Moon;
  - antenna obstruction during passes;
  - array shading and its power;
  - atomic-oxygen fluence and sun hours for each face;
  - the visual magnitude from the ground;
  - as series, **Timeline** events and tables;
- **a preliminary re-entry casualty estimate** (**Orbit › Lifetime and disposal**,
  `reentry`).

Findings go to the **Problems** panel. Each table exports with its
provenance. See template 32 and
[Analyses built on the 3D model](../user-manual/model-analyses.md).

### Thermal analysis

A lumped-parameter thermal model on the 3D model, solved after a run
(**Run › Thermal**, `thermal`, `api.thermal`), for Earth and Mars
orbits:

- **generated from the model**: a node for each part, with its mass and
  specific heat; each outer face with the optics of its material;
  contact conductors over the exact touching areas of the parts (NASA
  GSFC's bare-joint coefficient); internal parts mounted on the part
  around them;
- **what a thermal engineer adds**:
  - optics for each face and for each side of a thin panel (a library of
    coatings with their sources);
  - MLI as an effective emittance, and radiators;
  - conductors with a calculator (`k A / L`, or contact area times
    coefficient, with the inputs stored);
  - heat pipes and radiative links;
  - dissipation (constant or a power-budget load);
  - thermostatic heaters;
  - operating and survival limits;
- **the environment on each face**, from the orbit, attitude and
  eclipses of the run:
  - sunlight at the actual distance;
  - albedo from Basilisk's `albedo` module (CERES or TES map, or a
    constant);
  - planetary infrared by the plate-to-sphere view factor;
- **cases**: nominal, hot and cold from NASA/TM-2001-211221 by
  inclination band and beta, and any parameter overridden by its path;
- **temperature-dependent properties**: the specific-heat table of a
  node, and the conductivity table of a conductor. The solver works on
  the enthalpy, so that the stored heat stays exact;
- **flexible solar arrays as nodes**: their faces turn with the hinge
  angle that the run records;
- **studies on the same run**, without a new Basilisk run:
  - sweeps of any parameter;
  - a one-at-a-time sensitivity, ranked by effect;
  - a seeded thermal Monte Carlo that opens in the Monte Carlo view;
- **the 3D model coloured by temperature** (hottest, coldest, mean, or
  at a time);
- **an implicit second-order solver** with its own step, a step check
  and an energy balance. Its orbit-periodic start does not depend on a
  starting temperature;
- **results**:
  - temperatures with limit bands;
  - heat flows for each node by kind (series and orbit averages);
  - heater duty, energy and sized power, and radiator heat;
  - limit violations on the **Timeline**;
  - the checks in the **Problems** panel (with a warning for faces that
    other parts can shade);
  - exports (JSON record, CSV, SVG and PNG) with provenance.

See templates 33 and 34, [Thermal analysis](../user-manual/thermal.md)
and [the thermal model](../models/thermal.md).

### Equipment list and power budget

The `budgets` section of a spacecraft (scenario schema version 5) holds
these items:

- an equipment list, with a sourced mass and a sourced power for each
  power mode;
- system modes that give each item a power mode;
- sourced power margins for each maturity category, and a system margin;
- a converter efficiency for each bus, and a distribution loss.

A placeholder ("TBD") makes each result that needs it unknown, never
zero. The section gives these results:

- **the static power budget for each system mode** (`budgets`,
  `api.power_budget`). It gives the duty-cycle average. For each item,
  subsystem and bus, it gives the load, the load with unit and system
  margins, the power at the source and the peak. This is the
  calculation of System Budget Studio, the tool that came before, checked
  against its 17 reference cases and its 250 kg example;
- **the mass budget** (**Spacecraft model › Design checks**): each item whose mass
  is not in the 3D model is a line. The line has the S-120 growth
  allowance of its maturity;
- **the IDM-CIC import** fills it from the power modes and system modes
  of the model (`idm-import --budgets`);
- **findings** for placeholders, items that a mode leaves out, missing
  margins, duty cycles that do not add up, and unknown masses;
- **the bus load of a run**, when you choose it: the load of the system
  mode, with a hold power for each attitude mode;
- **an Eb/N0 value and an attenuation table for the downlink**, when you
  choose them, with published values for the common codes;
- **Sun outages:** when the Sun behind a spacecraft takes the downlink,
  in a run or for a geostationary satellite a year ahead
  ([Sun outages](../models/sun-outages.md));
- **one budget report** of the mass, power, pointing and link budgets, as
  PDF, Markdown or CSV (`budgets --report`, `api.budget_report`).

Without those choices, no run uses the section. Template 38 has a complete section to try.
See [Equipment list and power budget](../user-manual/budgets.md).

### Operations planning

A plan of what one or more spacecraft do over a horizon of up to 104
days. It comes from the `operations` section of the scenario
(**Run › Plan**, `plan`, `api.plan_*`), and the simulation flies and
checks it:

- **targets** as points or polygons (also from CSV and GeoJSON), with
  priorities, the number of acquisitions wanted, and off-nadir,
  elevation, Sun-elevation and validity limits;
- **activity types** (acquisition, contact, calibration, maneuver,
  momentum management, user), with their pointing mode, setup, devices
  and power;
- **requests** for the horizon, for each day or for each orbit;
- **geometry** from a finished run, an orbit-only Basilisk propagation
  or an analytic model;
- **opportunities**:
  - target windows with their off-nadir angle, Sun elevation, ground
    sample distance and polygon coverage;
  - station passes with azimuth masks and predicted link margins;
  - eclipses;
- **a deterministic, seeded scheduler**:
  - slews from a model of the attitude controller;
  - the battery floor and the memory, checked sample by sample;
  - limits for each orbit and each day, and contact time for each day;
  - exclusions, star-tracker exclusion and locked activities;
  - stations shared between spacecraft (capacity, setup, handover,
    priority then fairness);
  - a lexicographic or weighted score, and a large-neighbourhood
    improvement;
  - the reason for each request that it does not place;
- **flying the plan** in Basilisk: a plan executor switches pointing and
  devices at the planned times. It has contingency rules (safe mode on
  low charge, no low-priority images on a full memory);
- **verification** of the flight against the plan;
- **products** with provenance: passes (CSV, iCalendar), activities
  (CSV, JSON), a time-tagged command schedule (JSON, CSV), pointing
  predictions, CCSDS OEM and AEM 2.0, and a report;
- **what-if events, replanning from a time, a seeded robustness batch**
  in the Monte Carlo view, and **plan comparison**;
- **the GUI**: a Gantt chart with lock, move, delete and lose-a-pass;
  the status of the plan at the time cursor; the **Timeline** and the
  **Problems** panel.

See templates 35 and 36, [Operations planning](../user-manual/operations.md)
and [the operations model](../models/operations.md).

### Flight-software export

The **Flight Software** page (**Software › Projects**) and
`spacemissionstudio export-fsw` write the attitude flight software of a
spacecraft as a standalone C11 project (`spacemissionstudio.fsw_export`).
The project has these parts:

- the Basilisk C modules that it runs, copied without change from
  Basilisk 2.13.0;
- each parameter, traced to its scenario field and GUI control;
- a scheduler;
- a CMake build of a static library and a host program;
- an interface control document, also as JSON and as XTCE 1.2 (CCSDS
  packets, for ground software);
- unit and replay tests, recorded from the simulation.

The export of each attitude template builds and reproduces the flight
software of the simulation exactly (GCC and Clang, Linux). The scenario
records each export. It flags the export as stale when the
flight-software settings change. See the User Manual, chapter 16,
"Exporting the flight software".

### Ground link

A run can send its telemetry to a ground tool on the same computer while it
goes on. It can take commands from the tool (`spacemissionstudio.ground_link`,
C++ in `cpp/ground_link`). It uses CCSDS space packets over TCP or UDP and an XTCE
1.2 file, so it works with each tool that reads them.

- The packets hold the ports of the flight software, the state of the
  spacecraft and its parts, the events and the limits.
- The commands act on the wheels' availability, the instruments, the
  transmitter and a flight software program in a SIL run.
- The app writes the configuration files of Yamcs and of AIT-Core
  (telemetry only), and a plugin can add a writer for another tool.
- Each command is recorded, and a repeat of the run with the record gives the
  same bits. See [The ground link](../models/ground-link.md).

### NASA cFS

A run can put the flight software of a spacecraft on the Software Bus of a
NASA cFS (`spacemissionstudio.cfs`, C++ in `cpp/cfs`). It runs on the same
computer.
The user builds and starts the cFS.

- The apps of cFS get the messages of the flight software at real time.
- cFS commands the flight software: reset, on and off, parameters, modes, the
  wheels and the instruments.
- The clock of cFS shows the time of the scenario.
- The app SC of cFS flies the commands of an operations plan.
- The app LC of cFS decides the mode changes, when the scenario says so.
- A run writes its messages to a file. A repeat from this file needs no cFS,
  and gives the same bits.
- The window shows the messages with their values, the commands and the
  events while the run goes on. It writes C headers, tables and an XTCE file
  for the scenario.
- See [Connect a run to NASA cFS](../user-manual/cfs.md) and
  [cFS on the Software Bus](../models/cfs.md).

### Software in the loop

The run mode **SIL (flight software in the loop)** (or
`spacemissionstudio sil`) flies a spacecraft with an external
flight-software program in lock-step (`spacemissionstudio.sil`):

- The transport is a local socket, with a contract that has a version
  (`SIL_CONTRACT.md` in each export).
- The run compares each command with the modules of the simulation:
  residuals for each signal, round-trip and execution time, jitter,
  dropped steps.
- The run can send its messages live as CCSDS space packets to ground
  software on the same computer (`sil --telemetry-port`).
- A ground tool can send commands to the program and get its events
  (`sil --ground-link tcp:10015 --ground-commands`).
- One run can hold the programs of several spacecraft, each with its own
  comparison (`sil --also`).
- A Monte Carlo batch can fly each case with the programs, and gives the
  residuals and the criteria as outcomes (`monte-carlo --sil`).
- Each export includes the host harness and starters for third-party
  flight software in C, C++ and Python. The Python one needs no build.
- The app can write a complete attitude flight software in C, for the
  user to change. It has an attitude filter, a detumble, a safe mode and
  Earth pointing ([how to](../user-manual/flight-software-in-c.md)).
- A program built in the app can read the sensors of the spacecraft.
- The exported flight software in the loop reproduces the normal run bit
  for bit.

See the User Manual, chapter 16, "Running the flight software in the
loop".

### Mission planning

The architecture has Resources, a Mission Sequence and Output, in the
style of GMAT and FreeFlyer. The Mission Sequence has these commands:

| Command | What it does |
|---|---|
| `propagate` | Propagates for a duration, to an epoch, or to a stop condition: an apsis, a node, a true anomaly, an altitude, a distance, a latitude, or the start or end of the next ground-station pass or eclipse |
| `maneuver` | An impulsive delta-V (inertial, VNB or RTN), or a finite burn: thrust over time, with its propellant and its gravity loss ([Finite burns](../models/finite-burns.md)) |
| `lambert_transfer` | Solves for the impulsive delta-V that reaches a target position after a given time of flight, with Basilisk's own `lambertPlanner`, `lambertSolver` and `lambertValidator` |
| `assignment`, `report` | Set a value, write a report |
| `if`, `while` | Conditionals |
| `script_block` | Commands in Python |

A real execution engine (`engine.mission_engine.MissionEngine`) runs
them. The **Mission sequence** page in the **Scenario** area edits them
and shows their output.

### Mission analysis

- **Ground-station access:** has-access, slant range, elevation and
  azimuth for each pair of station and spacecraft.
- **A real power budget:** solar panel, battery and eclipse, from the
  simulated attitude and eclipse state, not a flat duty cycle.
- **A downlink RF link margin,** from the simulated slant range. It can
  include the oxygen and water-vapour attenuation of ITU-R P.676-13
  (`link.atmospheric_loss`), and solar panels that degrade with time in
  orbit (`power.degradation`). See
  [RF link, data handling and power](../models/link-data-and-power.md).
- **Orbit design:** finds Earth orbits by what they do, with their ground
  track on a map. They can repeat their ground track, be Sun-synchronous
  or frozen, or be Molniya, Tundra or geostationary orbits. See
  [Orbit design](../models/orbit-design.md).
- **Coverage and revisit:** how often one spacecraft or a constellation
  sees each place on the Earth. The field of view is a cone, or that of a
  payload, a camera or an antenna. A map and a table show the mean and the
  longest gap. See [Coverage and revisit](../models/coverage.md).
- **Trapped radiation belts:** the flux and the fluence of the protons
  along the orbit (NASA AP8), on a map with the South Atlantic Anomaly.
  The electrons (AE8) need a download, because of their licence. See
  [Trapped radiation belts](../models/trapped-radiation.md).
- **Radiation dose behind a shield:** the dose of these trapped
  particles behind aluminium, for each thickness, in silicon and ten
  other materials (NIST SHIELDOSE-2). Solar particles and cosmic rays
  are not in it. See
  [Radiation dose behind a shield](../models/radiation-dose.md).
- **Onboard data handling:** instruments fill a memory, and a
  transmitter empties it while the link to a station is closed. The gain
  pattern of a patch antenna applies to the real attitude (template 26,
  User Manual chapter 14).
- **Monte Carlo batches** (`Basilisk.utilities.MonteCarlo`). They
  disperse:
  - the orbital elements, the attitude and the body rate;
  - the dry mass, the inertia, the centre of mass and the propellant;
  - the drag and SRP coefficients, and the density of the atmosphere;
  - the size and the direction of the burns;
  - the force and the direction of the thrusters;
  - the friction and the torque bias of the wheels;
  - any number of a module of the simulation.

The batch results open in **Results › Monte Carlo** (template 37):

- each run, the spread along, across and out of the orbit, and a table
  of what each run drew;
- requirements with their exact bounds, and outcome statistics;
- the sensitivity of each outcome to each drawn value;
- a batch report in Markdown or JSON.

### Automatic Sun-pointing / ground-station-pointing attitude switching

`SpacecraftConfig.comms_pointing` (`engine.fsw.build_comms_pointing`) is
a small arbitrator `SysModel`:

- By default, it holds the spacecraft Sun-pointing, for solar-panel
  power.
- It switches the spacecraft to point a body-fixed antenna boresight at
  a named ground station. The REAL `groundLocation.GroundLocation`
  access state of that station drives the switch, never a time window
  that you type.
- Only the attitude REFERENCE switches. The integrated attitude state of
  the spacecraft stays the same. Thus the closed-loop `mrpFeedback`
  controller slews across the transition, and does not jump.
- An optional `comms_power_w` takes extra battery power only while the
  spacecraft points at the station.
- `RFLinkConfig.antenna_beamwidth_deg` (when set) adds the achieved
  pointing error of the spacecraft to the margin of `engine.link_budget`,
  as a parabolic-pattern antenna-pointing-loss term.

Thus the link margin needs both real access AND the switch of mode. It
can show a real period at each transition in which the station is
visible but the link is not yet closed. See template 19.

### Orbit maintenance

- **Station keeping:** altitude and semi-major axis; GEO east-west
  (longitude box) and north-south (inclination limit), measured in the
  rotating frame of the Earth.
- **Phasing maintenance** for a whole constellation.
- Both have real delta-V and propellant bookkeeping. The rocket equation
  depletes the simulated mass of the spacecraft at each tick. The burns
  occur only out of eclipse.
- **A continuous-thrust maneuver mode** in a constant frame (VNB or RTN).
- **A Walker-pattern constellation generator:** from the satellite
  count, planes, phasing factor, altitude and inclination, it makes a
  full set of spacecraft with their orbital elements. With J2 in the
  gravity, it places them by their mean elements. As an option, phasing
  keeping from the first satellite of each plane holds the spacing of
  the plane.
- **A Generate phasing formation...** wizard (`engine.formation`). It
  turns a chief spacecraft and a Radial/Transverse/Normal (Hill-frame)
  offset at epoch into a new follower spacecraft. The follower has
  `phasing_keeping` and `station_keeping` already set.
  - The along-track (T) component becomes the separation that the
    follower holds.
  - The radial and cross-track (R/N) components only set the starting
    geometry. The phasing controller cannot control radial or
    cross-track motion, and the wizard says so.

**Optical navigation** (`SpacecraftConfig.optical_navigation`):

- A camera sees the central body: Earth, the Mars barycentre or the
  Jupiter barycentre.
- The centre and size of the disk in each image come from the true
  geometry with pixel noise (the tool's own `engine.opnav`; no image is
  rendered).
- Basilisk's `pixelLineConverter` turns them into a position. Basilisk's
  `relativeODuKF` filters those into a position and velocity estimate,
  with its covariance.
- The phase angle leaves out night-side images. The camera points
  perfectly in an orbit-only run, and through the attitude of the
  spacecraft otherwise.

See template 30 and [Navigate from camera images of a
planet](../user-manual/optical-navigation.md).

**Small bodies** (`gravity.central_body = "eros"`):

- Asteroid 433 Eros is the central body. Its position comes from NAIF's
  `eros_1900_2100.bsp` (a JPL Horizons solution, 1900 to 2100), and its
  rotation from pck00010.
- Its gravity comes from Gaskell's NEAR shape model, through Basilisk's
  `polyhedralGravityModel` (`gravity.polyhedral_gravity`).
- Positions are in its frame, and an impact check uses the shape.

**Landmark navigation** (`SpacecraftConfig.landmark_navigation`):
Basilisk's `pinholeCamera` sees landmarks on the shape. The tool's own
Kalman filter predicts with the gravity of the shape. It estimates the
position and velocity from the pixels of the landmarks. See template 31
and [Fly around an asteroid and navigate from its
landmarks](../user-manual/small-body-navigation.md).

**Formations in relative orbital elements** (`SpacecraftConfig.roe_formation`):

- A follower holds a target, or moves through a schedule of targets.
  Each target is the six quasi-nonsingular relative orbital elements
  (D'Amico).
- A helper gives a passively safe target (parallel eccentricity and
  inclination vectors). Each place that shows a target also shows the
  closest radial and cross-track approach.
- There are two laws:
  - Impulsive burns, planned by the tool's own guidance (`engine.roe`).
    It uses the J2 state transition matrix of Koenig, Guffanti and
    D'Amico 2017, closed-form along-track and cross-track burns, and a
    drift for the along-track offset. The burns occur only in sunlight.
    A differential-drag compensation estimates the decay of the relative
    semi-major axis from the measurements, and plans the hold around it.
  - Basilisk's `meanOEFeedback`, aimed at the elements that the target
    gives.
- The **Generate ROE formation...** generator and the
  `generate-roe-formation` command place the follower with Basilisk's
  mean-to-osculating J2 mapping.

See template 29 and [Fly a formation with relative orbital
elements](../user-manual/roe-formation.md).

### Fuel tank

`"thruster"` actuators have real propellant depletion
(`SpacecraftConfig.fuel_tank`, `engine.fsw.build_fuel_tank`):

- It uses Basilisk's own `fuelTank` state effector
  (`FuelTankModelUniformBurn`), connected to the thruster hardware.
- Thus it reads the SAME mass-flow rate that the thruster computes
  (`mDot = F / (steadyIsp * g0)`).
- It includes the shift of the center of mass as the propellant
  depletes.

This mechanism is different from the bookkeeping of the orbit
maintenance above, and more physical. That bookkeeping is a Python
estimate for station-keeping, phasing and constant-thrust burns only.
The fuel tank is Basilisk's own effector.

### 3D view

**Results › 3D View** shows a run in 3D in the app:

- the Earth (NASA's Blue Marble, turning, lit by the Sun) under NASA's
  star map, and the Moon;
- paths, trails and ground tracks;
- spacecraft models, turned by their attitude, with their fields of view
  and thruster plumes;
- arms and booms that move with their joints;
- ground stations with their line of sight;
- targets, and the ground that a camera sees;
- a flat map of the ground tracks, alone or beside the globe;
- a card with the values that fit the scenario: altitude, speed,
  attitude, pointing error, battery, data, propellant and more.

It also shows a run while it goes on, as fast as possible or at a pace
from real time to 1000 times real time. The playback uses the shared time
cursor. The view can show:

- the whole orbit;
- a spacecraft at its true size, which the view follows;
- the frame of the Earth;
- the view along an axis or an instrument of a spacecraft.

### Reusable starting points

- Four spacecraft "bus" templates: 100 kg ESPA-class, 150 kg
  microsatellite, 300 kg and 500 kg small satellites.
- The satellite gallery: every satellite of the examples with its 3D
  model, to add to a scenario ([how to use it](../user-manual/satellite-gallery.md)).
- Your own satellites in the same gallery: save a spacecraft one time and
  use it in each new scenario
  ([how to save one](../user-manual/satellite-gallery.md#save-your-own-satellite)).
- 58 complete example scenarios. Most show one concept each,
  several show a whole system, and four are starting points for your own
  mission. See the
  [template catalog](../../spacemissionstudio/scenarios/templates/README.md).
  [Template coverage](template-coverage.md) lists each feature with the
  templates that show it.
- Five Python scripts in [`examples/`](../../examples/README.md) use the
  same layer from code.

### Safe cancellation

**Cancel run** (`Esc`) stops a run, a Mission Sequence or a SIL run
between simulation chunks or commands. The run keeps the partial
results that it already has. It is never a forced kill that could leave
the C++ state of Basilisk in the middle of a change.

To stop a Monte Carlo batch, the app ends the processes that run it
(**Cancel run** or `Esc`). The runs that are already finished stay in
the archive folder, and the Monte Carlo view opens on them.

### Long runs and end of life

- **Runs of up to about 10 years,** chained past the ~104-day limit of
  Basilisk. The **Record every [s]** setting keeps them in memory.
- **The End of Life page** (**Orbit › Lifetime and disposal**, and
  `spacemissionstudio lifetime`) estimates when a spacecraft re-enters,
  with or without a deorbit burn. It checks the result against the
  5-year and 25-year disposal rules.
- The estimate takes seconds. It agrees with full Basilisk decay runs to
  within ~3% (`tests/test_lifetime.py`), also at the critical
  inclinations.

### Propellant budgets (ESA AD10 style)

The page **Orbit › Delta-V and propellant** and
`spacemissionstudio budget` give these results:

- delta-V and propellant for each mission phase, with the margins,
  residuals and iteration of the guideline. The propellant of each
  contributor comes from the mass before its burn,
  `m * (1 - exp(-dV / Ve))`;
- simulated orbit control, from the last run (or estimated from the
  drag);
- the disposal burn, sized for a 5-year lifetime;
- a launch-delay sweep for launches up to 5 years late
  (`budget --launch-delays`);
- an altitude trade of that sweep against the tank
  (`budget --altitudes`, in parallel processes).

The solar activity comes from NASA MSFC's prediction at the 95th or
50th percentile. The templates use AD10's operations drag coefficient,
3.0.

### Traceability and reproducibility

You can trace each figure to its calculation. You can reproduce each
result from the files that were exported with it
([definition of done](../definition-of-done.md)):

* **Show calculation** (the **Trace** panel; `--explain` on the
  command line) is for a budget, a lifetime, a link, an event or a
  headline figure. It gives the equation, the inputs with unit and
  source, and the rule that it applies
  ([Models, rules and assumptions](../models/README.md)).
* **Parameters:** the rules and margins of the analyses are named
  parameters. **Scenario › Assumptions** and `assumptions` list them. A
  project configuration file changes them without a change to the code
  ([Change a parameter](../user-manual/project-configuration.md)).
  **Plugins** add their own parameters, pre-run rules and models
  ([Add your own models and rules](../user-manual/plugins.md)).
* **Value marks:** the scenario file marks the values that
  SpaceMissionStudio computed. It also marks the values that you edited
  or overrode, with a reason
  ([Computed and overridden values](../models/value-marks.md)). A change
  history beside the scenario records each save (`history`).
* **Reproduction:** a run keeps `scenario_as_run.json`, the SHA-256 of
  each data file, and the values that it used that the file did not
  give. `run --bundle` makes a folder that `reproduce` runs again and
  compares.
* **Trajectory differences:** how far apart a spacecraft is in two runs.
  A CCSDS ephemeris of another tool can take the place of a run
  ([How far apart two runs are](../models/reading-results.md#how-far-apart-two-runs-are)).
* **A Python API,** `spacemissionstudio.api`, gives scripts the same
  numbers ([The Python API](../api.md)).

### GUI & CLI

**The desktop app** is a full PySide6 shell:

- the **Scenario** area, with the JSON page beside the forms. The JSON
  page is a code editor: colours, problems marked in place, completion
  and help from the schema, rename, go to definition, quick fixes;
- Monte Carlo, live progress, a visual theme and icons;
- a navigation rail and a command palette.

**The command line** does the same work without a window: 62 commands
(see [Use the command line](../user-manual/command-line.md)).
[Feature access](feature-access.md) gives the place in the app of each
feature and each command. The app and the command line use the same
`schema` and `engine` layer. Neither is a thin wrapper around the
other.

**Result plots** have:

- a validated, colorblind-safe categorical palette;
- one hover tooltip for all series;
- plain decimal axis ticks, never the scientific or offset notation of
  matplotlib;
- a shared x-axis (elapsed time, calendar date or orbit number), and a
  conversion to km for each series.

In the installers, C++ code draws the plots, the 3D views, the look of
the app and most of its forms. An installation from source draws the
plots with Plotly and the 3D views with three.js, in an embedded web
view (`QWebEngineView`). The numbers are the same.

**Results › Dashboard** (`mission_dashboard_widget.py`) shows the same
live run as groups of status readouts (operating state, attitude, power,
RF link), not as a plot. It is for a spacecraft with `comms_pointing`.
It uses the same `RunWorker.progress`, `finished_ok` and `cancelled`
signals as the **Results** area. Thus it changes live during a run.

## Verification status

What has been run, and where. [`compliance/`](../../compliance/README.md)
has the detailed records: the software verification report, the
validation runs against GMAT, IERS and SOFA, and the compliance matrix.
[Validation against other programs](../validation.md) compares each feature
with GMAT, Orekit, Tudat and other outside programs.

- **CI (GitHub Actions) tests each commit to the tool,** with Basilisk
  2.13.0 installed and the reference data downloaded:
  - on Ubuntu 24.04: lint, and the full test suite with coverage. The
    coverage must be at least 90 % of statements and 80 % of branches.
    CI also runs the offline tests with no network at all, and the
    document and traceability checks;
  - on `windows-latest`: the full test suite.
- **The GUI is tested for real,** headless, with `pytest-qt`. The tests
  cover the forms, the areas and commands of the shell, the dialogs, and
  the plots. Other tests cover the C++ widgets of the installers.
- **The tests check the claims of the templates again.**
  `tests/test_template_claims.py` runs most of them in Basilisk (03, 04,
  06-08, 10-14, 16, 17, 19-24, 26-48 and 50-57). It checks the headline numbers that
  their descriptions quote. Template 25 runs in `tests/test_examples.py`,
  and template 58 flies in `tests/test_flight_software_in_c.py`.
  `tests/test_golden_outputs.py` checks that all 58 templates still give
  the outputs recorded in `tests/golden/`.
- **The thermal model** is verified against closed forms, hand
  calculations and Basilisk's own `sensorThermal` module
  ([compliance/validation/thermal-vv.md](../../compliance/validation/thermal-vv.md)).
- **Operations planning** is verified by plans flown in Basilisk
  ([compliance/validation/operations-vv.md](../../compliance/validation/operations-vv.md)).
  It is also verified against closed forms, Basilisk's own access
  analysis and `C2EP`, a brute-force optimum, RFC 5545 and the CCSDS
  schema.
- **Long runs:** a real 5-year LEO station-keeping run and a 7-day run
  of template 05 ran to completion.
- **Packaging:**
  - For 1.0.0, the Linux `.deb` and `install.sh` were built and
    installed end to end with Basilisk 2.12.0 on Linux. For 1.1.0, the
    `.deb` was built and installed as an upgrade from 1.0.0.
  - From 1.1.1, the two installers contain everything that they need.
    The `.deb` was installed and run offline in a container, also over a
    1.1.0 package.
  - The release workflow builds, installs and runs both installers.
  - CI installs the Windows setup program without questions and runs the
    app. It also runs `install.ps1`. Nobody has tried the setup program by
    hand yet.
  - [`packaging/README.md`](../../packaging/README.md) tells exactly what
    was run where.
  - An installation from source on a minimal Linux needs more system
    libraries for the web view of the plots
    ([Troubleshooting](../troubleshooting.md#the-results-plot-stays-blank)).

---

**Next:** [Known limitations](limitations.md) ·
[Data, standards and the offline policy](data-and-standards.md) ·
[Documentation index](../README.md)
