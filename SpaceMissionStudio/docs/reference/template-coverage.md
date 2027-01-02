# Template coverage

Each feature of the tool and the templates that show it. The owner asks
for at least one template for every feature. This page shows the
templates of each feature, and the three features that no template can
carry.

The feature list comes from [Capabilities and verification](capabilities.md)
and from the spacecraft and scenario sections of the scenario schema
(`spacemissionstudio/schema/scenario.py`). A template "shows" a feature
when the template file uses it as shipped. A feature that only a
template's "Try changing" uses is marked so. The
[template catalog](../../spacemissionstudio/scenarios/templates/README.md)
says what each template teaches.

**No template** marks a feature that a scenario template cannot carry.
The row gives the reason and the place that shows the feature instead.
Every other feature has a template.

## Scenario and environment

| Feature | Where | Templates |
|---|---|---|
| Orbit only | Scenario › General | 01-05, 08, 09, 16, 18, 22, 24, 25, 29-31, 37, 39, 40, 42, 45, 46 |
| Full attitude | Scenario › General | 06, 07, 10-15, 17, 19-21, 23, 26-28, 32-36, 41, 43, 44, 47, 53, 54, 57, 58 |
| Earth as the central body | Scenario › Environment | all except 30 and 31 |
| Mars as the central body | Scenario › Environment | 30 |
| A small body (433 Eros) with polyhedral gravity | Scenario › Environment | 31 |
| Spherical-harmonics gravity | Scenario › Environment | 02-08, 15, 18-29, 32-37, 39-45, 58 (45: J2 only) |
| Sun and Moon as third bodies | Scenario › Environment | 02-08, 14, 15, 18-37, 39-44, 47, 52, 54, 58 (14, 47, 52 and 54: the Sun only) |
| Drag, NRLMSISE-00 with real space weather | Scenario › Environment | 04, 05, 07, 08, 18, 21-29, 32-37, 40, 43-45, 58 |
| Drag, tabular atmosphere (a published profile) | Scenario › Environment | 42 |
| Drag, exponential atmosphere | Scenario › Environment | 42 ("Try changing" only) |
| Solar activity at the 95th or 5th percentile, or a local space-weather file | Scenario › Environment | 45 (the 95th percentile; the 5th and a local file in its "Try changing") |
| Solar radiation pressure | Mass and drag | 03-05, 07, 08, 21-24, 26-29, 32-36, 43, 44, 58 |
| Sunlight that Earth reflects onto the sun sensors (albedo) | Scenario › Environment | 07, 23, 26, 58; 14 in its "Try changing" |
| Ground stations and passes | Ground stations | 04, 19, 22, 23, 26, 35, 36, 56 |
| Random seed of the noise | Scenario › Environment | 41 (navigation error seed), 47 (seed 47: the magnetometer's spikes); the other templates with sensors use the default |
| Long runs chained past Basilisk's 104 days | Scenario › Environment, Duration | 45 (110 days: 90 and 20) |

## Orbits

| Feature | Where | Templates |
|---|---|---|
| Orbit as classical elements, true anomaly | Orbit | all but 39's first two spacecraft |
| Orbit as classical elements, mean anomaly | Orbit | 04, 05, 24 |
| Orbit as a Cartesian state vector | Orbit | 39 |
| Orbit as a TLE | Orbit | 39 |
| Orbit from a CCSDS OPM or OMM | Import CCSDS OPM/OMM..., `ccsds-import` | 39 (its description points to it) |
| Orbits written as CCSDS OPM, OMM and OEM | Export orbits as CCSDS..., `ccsds-export`, `run --oem` | any template |
| A Sun-synchronous orbit | Orbit, Compute inclination | 01, 05-10, 12, 15, 18-29, 32-37, 39-45, 58 |
| Walker constellation generator | Generate Walker constellation... | 04 |
| Phasing formation generator | Generate phasing formation... | 05 |

## Orbit control and propulsion

| Feature | Where | Templates |
|---|---|---|
| Altitude station keeping | Orbit control and propulsion | 05, 18, 24, 29, 32 |
| GEO station keeping | Orbit control and propulsion | 03 |
| Phasing keeping (drift orbit, mean elements) | Orbit control and propulsion | 05, 24 |
| Formation in relative orbital elements | Orbit control and propulsion | 29 |
| Continuous low thrust (`constant_thrust`) | Orbit control and propulsion | 40, 46 |
| Thrusters and a fuel tank | Sensors and actuators (thrusters), Orbit control and propulsion (tank) | 11, 12, 17 |
| Mission Sequence: propagate, maneuver, report | Mission sequence | 08, 16, 23, 46 (propagate and report) |
| Mission Sequence: Lambert transfer | Mission sequence | 16 |
| Mission Sequence: stop at a pass | Mission sequence | 23 |
| Mission Sequence: assignment, if, while, script block | Mission sequence | 46 |

## Attitude, sensors and actuators

| Feature | Where | Templates |
|---|---|---|
| `inertial3D` pointing | Attitude | 11, 12, 13, 17 |
| `hillPoint` pointing | Attitude | 06, 26, 35, 36, 53, 54, 58 |
| `velocityPoint` pointing | Attitude | 41 |
| `sunSafePoint` pointing | Attitude | 07, 14, 20, 21, 23, 27, 28, 32-34, 44, 47, 57 |
| `locationPointing` at a body | Attitude | 15 |
| Sun pointing that turns to a ground station in a pass | Communications, Comms pointing | 19 |
| Control gains set by hand | Attitude | 35, 36 |
| A controller chosen for the spacecraft: a steering law with a rate limit | Attitude | 57 |
| A complete flight software in C that the app writes for the spacecraft, with commands, a fault and criteria for its SIL run | Software › Firmware, Create Starter Files; Software › SIL criteria | 58 |
| Navigation error | Navigation | 07, 23, 26, 35, 36, 41, 57, 58 |
| Star tracker | Sensors and actuators | 07, 20, 23, 26-28, 32-36, 41, 56, 57, 58 |
| IMU | Sensors and actuators | 07, 20, 23, 26-28, 32-36, 41, 57, 58 |
| Coarse sun sensors, and the Sun heading estimated from them | Sensors and actuators | 07, 14, 20, 21, 23, 26-28, 32-36, 47, 57, 58 (the sensors) |
| Magnetometer | Sensors and actuators | 07, 23, 26, 27, 35, 36, 41, 47, 57, 58 |
| Thermal sensor | Sensors and actuators | 20, 47 |
| Sensor faults | Sensors and actuators | 47 (a sun sensor stuck at its largest output, a spiking magnetometer axis, a thermal reading stuck at a value) |
| Reaction wheels | Sensors and actuators | 07, 12-14, 20, 21, 23, 26-28, 32-36, 41, 44, 47, 53, 54, 56, 57, 58 |
| Wheel motor temperature | Sensors and actuators | 20 |
| Magnetic torque rods and momentum management | Sensors and actuators; Attitude (momentum management) | 13, 21, 23, 26, 27, 33-36, 58 |
| Momentum dumping with thrusters | Attitude | 12 |
| Gravity-gradient torque | Mass and drag | 10 |
| Surface facets (drag and sunlight torques) | Mass and drag | 21, 23, 26-28, 32-36, 43 |
| Flexible solar arrays | Power | 06, 26, 27, 34-36, 48, 51, 52 |
| Solar array drives that follow the Sun | Power | 06, 26, 35, 36, 48, 51, 52; 51 has a two-axis drive |
| Solar arrays on drives, drawn only (a run without attitude) | 3D model | 03, 49 |

## Moving parts, docking and contact

| Feature | Where | Templates |
|---|---|---|
| Hinged segments: a robotic arm with motors | Mass and drag, Arms and booms | 53 |
| Sliding segments: a telescopic boom with latches | Mass and drag, Arms and booms | 53 |
| Spring hinges and latches that open a folded solar array, and its power | Mass and drag, Arms and booms | 54 |
| The force and the torque that each joint carries | Results › Plots | 53, 54 |
| Docking, with a port on an arm | Scenario › Docking | 53 |
| Separation with a push | Scenario › Docking | 54; 53 lets go without one |
| Guided approach to a port | Scenario › Docking | 53 |
| Contact study of two bodies that touch | Scenario › Contact | 54 |

## Power, link, data and operations

| Feature | Where | Templates |
|---|---|---|
| Power: panels, battery, eclipses | Power | 07, 19, 20, 23, 26-28, 32-36, 54, 56, 58 |
| Radio link margin | Communications | 19, 23, 26, 35, 36, 56 |
| Instruments, memory and downlink | Data handling | 26, 35, 36, 56 |
| Payloads: a camera, a thermal infrared camera, an imaging radar, a receiver for ships, one for weather profiles, an altimeter, a camera for debris and a broadband antenna, from their design and along the run | Scenario › Payloads | 55 |
| Operations planning (targets, passes, scheduler, flying the plan) | Run › Plan | 35, 36 |
| Equipment list and power budget | Spacecraft model › Equipment list, Power › Power budget | 23, 26, 38 |

## The spacecraft as designed

| Feature | Where | Templates |
|---|---|---|
| 3D model from boxes, prisms, cones and panels | 3D model | 28, 32-34 |
| 3D model from cylinders and spheres | 3D model | 43 |
| 3D model from an imported `.obj` mesh | 3D model | 43 (a synthetic camera in millimetres, `scenarios/meshes/43_synthetic_camera.obj`) |
| Import from IDM-CIC (synthetic file only) | 3D model, `idm-import` | No template: the import reads a model file of another format into a scenario, and a template is the scenario itself. Shown by the importer's synthetic test fixtures (`tests/idm_fixtures.py`) and [Import a spacecraft from IDM-CIC](../user-manual/idm-cic.md) (decision TPL-B6) |
| Design checks: fields of view, plume, mass budget, launcher envelope | Spacecraft model › Design checks | 32 |
| Model analyses in a run: disturbance torques, shading | Attitude › Actuator sizing, Power › Results | 32 |
| Thermal analysis | Run › Thermal | 33, 34 |
| Pointing error budget | Attitude › Pointing budget, `budgets --pointing` | 38 |
| The system modes as the run's load, hold power per attitude mode | Power › Power modes | No template: with it, the results of the templates that have a budget (03, 23, 26, 38) would change. Choose it in one of them |
| Eb/N0 table and attenuation table of a downlink | Comms › Eb/N0 and attenuation | No template, for the same reason. Choose one in 19 or 26 |
| Budget report (PDF, Markdown, CSV) | File › Export budget report..., `budgets --report` | any template; 26 and 38 have the most to show |

## Navigation

| Feature | Where | Templates |
|---|---|---|
| Optical navigation from a planet's disk | Navigation | 30 |
| Landmark navigation around a small body | Navigation | 31 |

## Uncertainty

| Feature | Where | Templates |
|---|---|---|
| Monte Carlo batch | Monte Carlo | 09, 25, 37, 44 |
| Dispersion of dry mass, orbit elements, drag coefficient | Monte Carlo | 09, 25, 37 |
| Dispersion of attitude, inertia, body rate, SRP coefficient, density scale | Monte Carlo | 44 |
| Batch seed, requirements, statistics, sensitivity, report | Monte Carlo | 37 (all), 44 (seed, statistics, sensitivity) |
| Thermal Monte Carlo | Run › Thermal | 34 |

## End of life, budgets and traceability

| Feature | Where | Templates |
|---|---|---|
| Lifetime estimate | Orbit › Lifetime and disposal, `lifetime` | any template with drag; 22 and 42 describe it |
| Lifetime with the tabular atmosphere | Orbit › Lifetime and disposal | 42 |
| Re-entry casualty estimate | Orbit › Lifetime and disposal | 28, 32-34 (any template with a 3D model) |
| Propellant budget (ESA AD10) | Orbit › Delta-V and propellant, `budget` | 18 (the User Manual's example), 38 (a tank and a specific impulse) |
| Pointing modes that change during the run | Software › Modules and modes | 56 |
| Messages for NASA cFS, other ones than the default | `cfs describe`, `cfs files`; the block `cfs` of the scenario file | 56 |
| Flight-software export and software in the loop | Software › Projects and SIL runs, `export-fsw`, `sil` | 58; any template with an attitude mode |
| Assumptions: named parameters and a project configuration | Scenario › Assumptions | 44 ("Try changing" only). No template carries a configuration file: it is named relative to the scenario's folder, so a template saved elsewhere or customized would lose it and no longer validate. Shown by [Change a parameter](../user-manual/project-configuration.md) and its tests (decision TPL-B6) |
| Plugins | Scenario › Assumptions, `plugins` | No template: a plugin is a Python package installed next to the app, which a scenario file cannot carry. [Add your own models and rules](../user-manual/plugins.md) has a complete example that `tests/test_plugins.py` runs (decision TPL-B6) |

## Without a template

Three features have no template, because a scenario template cannot
carry them (decision TPL-B6):

- an IDM-CIC import: the import makes a scenario's 3D model from a file
  of another format; the importer's synthetic test fixtures and its
  how-to page show it;
- plugins: a plugin is a Python package installed next to the app;
- a project configuration: a file named relative to the scenario's
  folder, which a template saved elsewhere or customized would lose.
  Template 44's "Try changing" sets a parameter in one after Save As.

Only a "Try changing" shows these features:

- the exponential atmosphere (42);
- the 5th percentile and a local space-weather file (45);
- a project configuration (44).
