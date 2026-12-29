# Models, rules and assumptions

One page per model. Each page gives:

- what the model computes, and how;
- every rule and margin that it applies, with its value, unit and source;
- the assumptions that it makes;
- what it does not cover.

Each rule is a named parameter.

- `spacemissionstudio assumptions` lists the parameters with the values in
  effect. **Scenario › Assumptions** shows them in the app.
- A project configuration file changes them without a change to the code
  ([Change a parameter](../user-manual/project-configuration.md)).

| Model | Page | Parameters |
|---|---|---|
| Delta-V and propellant budget (ESA AD10) | [Propellant budget](propellant-budget.md) | `propellant_budget.*` |
| Orbital lifetime, disposal rules and drag make-up | [Orbital lifetime](lifetime.md) | `lifetime.*` |
| RF link budget, onboard data and power | [RF link, data handling and power](link-data-and-power.md) | `link.*`, `data_handling.*`, `power.*` |
| A run's figures, events, critical marks and dashboard badges | [Reading a run's results](reading-results.md) | `results.*` |
| The integrator's tolerances, the re-entry checks, the shadows, the conservation check | [Dynamics: integration and run control](dynamics-run-control.md) | `dynamics.*` |
| The atmosphere models and tables, space weather past the prediction, Earth orientation, TLEs, mean elements | [Environment data](environment-and-data.md) | `space_weather.*`, `tle.*` |
| Altitude station keeping, the thruster's firing model, phasing keeping, GEO station keeping, libration station keeping | [Orbit control](orbit-control.md) | `orbit_control.*`, `geo_station_keeping.*`, `libration_station_keeping.*` |
| Finite burns of the Mission Sequence: burn time, propellant, steering, gravity loss; and the events at which a propagate stops | [Finite burns and stop events](finite-burns.md) | none (the fields of the step) |
| The orbits that repeat their ground track, are Sun-synchronous or frozen, dwell or are geostationary: the rates, the start of a run, the accuracy | [Orbit design](orbit-design.md) | none (the choices of the page) |
| Sun outages: the noise of the Sun at a ground station, the limit angle, the two seasons of a geostationary satellite | [Sun outages](sun-outages.md) | none (the choices of the page) |
| ROE formation guidance: decisions, drifts, eclipse retries, differential drag | [ROE formation guidance](roe-formation.md) | `roe_formation.*` |
| The attitude thrusters' Schmitt trigger, optical and landmark navigation's filters | [Flight software and navigation](flight-software-and-navigation.md) | `flight_software.*`, `navigation.*` |
| The pre-run checks: pass prediction, recording, step, late pass, sun sensor | [Pre-run checks](pre-run-checks.md) | `checks.*` |
| Explain's labels and notes; the mission sequence's numerical settings | [Explain and the mission sequence](explain.md) | `explain.*` |
| A Monte Carlo batch's offsets, the statistic of its spread, the bound on the probability of not meeting a requirement, its outcome statistics and its sensitivity | [Monte Carlo statistics](monte-carlo-statistics.md) | `monte_carlo.*` |
| Analyses built on the 3D model: fields of view, thrusters, mass budget, launcher, disturbance torques, blinding, shading, exposure, brightness | [Analyses built on the 3D model](model-analyses.md) | `analyses.*` |
| The pointing jitter of the reaction wheels' imbalance: the model, the rigid-hub swing, the check run | [Wheel imbalance jitter](wheel-jitter.md) | none (the wheels' `U_s`, `U_d` and speeds) |
| The B-dot detumble with the torque rods: the law, its gain, the discrete step, the hand-over to the wheels | [B-dot detumble](detumble.md) | none (the spacecraft's `detumble` section) |
| Payloads: the design case, the way along a run, and passing the values on to the memory, the battery, the thermal model and the planner | [Payloads](payloads.md) | none (the scenario's `payloads`) |
| A thermal infrared camera, cooled or uncooled: the smallest temperature difference and fire, its sharpness, its data and the power of its cooler | [Payload: thermal infrared camera](payload-infrared.md) | none (the scenario's `payloads`) |
| An imaging radar (SAR) in strip and spotlight mode: its resolution, noise, false images, pulse repetition and data | [Payload: imaging radar (SAR)](payload-radar.md) | none (the scenario's `payloads`) |
| A receiver for the signals of ships, aircraft or devices on the ground: who is in reach, the messages lost in collisions, and the transmitters noticed in a pass and in each region | [Payload: signal receiver](payload-receiver.md) | none (the scenario's `payloads`) |
| A receiver of weather profiles from navigation satellites: when, where and how many it measures in a day and along a run | [Payload: weather profiles from GNSS](payload-occultation.md) | none (the scenario's `payloads`) |
| A radar or laser altimeter: the error of the height, the footprint, and when and how densely its ground track repeats | [Payload: radar or laser altimeter](payload-altimeter.md) | none (the scenario's `payloads`) |
| A camera that watches other satellites and debris: the faintest and the smallest target, and which targets it detects along a run | [Payload: camera for other satellites and debris](payload-surveillance.md) | none (the scenario's `payloads`) |
| A broadband antenna with several beams: the beams on the ground, the capacity of each, and when a place has a link along a run | [Payload: broadband antenna with several beams](payload-broadband.md) | none (the scenario's `payloads`) |
| A camera for reflected sunlight, its ground resolution, strip, signal-to-noise ratio, sharpness and data, from the design and along a run | [Payload: camera for reflected sunlight](payload-camera.md) | none (the scenario's `payloads`) |
| Contact studies: two spacecraft that touch at their ports, or one that touches flat ground, the spring, the damper and the latch | [Contact studies](contact.md) | none (the scenario's `contact_studies`) |
| Docking and separation: two spacecraft joined at their ports, the capture, the stiffness of the port, the push | [Docking and separation](docking-and-separation.md) | none (the scenario's `dockings`) |
| Arms and booms: segments that turn or slide during the run, their motors and plans, the reaction on the body | [Arms and booms](arms-and-booms.md) | none (the spacecraft's `hinged_segments` and `sliding_segments`) |
| The flux of the trapped protons and electrons along a run: the AP8 and AE8 maps, the magnetic coordinates, the choices | [Trapped radiation belts](trapped-radiation.md) | none (the choices of the page) |
| Coverage and revisit: what sees a place, the gaps, the checks against known constellations | [Coverage and revisit](coverage.md) | none (the choices of the page) |
| Orbit knowledge: how well tracking gives the orbit, how fast it is lost, the noise and the drag error | [Orbit knowledge](orbit-knowledge.md) | none (the choices of the page) |
| A TLE from a run: the fit, the drag term, how far the TLE is from the run | [A TLE from a run](tle-from-a-run.md) | none (the choices of the page) |
| The dose of the trapped protons and electrons behind an aluminium shield: what it covers, the method, the accuracy | [Radiation dose behind a shield](radiation-dose.md) | none (the choices of the page) |
| The preliminary re-entry casualty estimate: break-up, demise, casualty area, risk | [Preliminary re-entry casualty estimate](reentry.md) | `reentry.*` |
| The ground link: the packets of a run, their time and limits, the XTCE file | [The ground link](ground-link.md) | `ground_link.*` |
| cFS on the Software Bus: the messages, the commands, the time | [cFS on the Software Bus](cfs.md) | none (the options of the run) |
| Firmware in the loop: the wheel bench and how each test metric is computed | [Firmware in the loop](firmware-in-the-loop.md) | none (the scenario's `firmware` section) |
| The thermal model: nodes, conductors, heat pipes, heaters, the environment on every face, cases, the solver | [Thermal model](thermal.md) | none (the scenario's `thermal` section) |
| Operations planning: geometry, opportunities, slews, resources, the scheduler and its score, flying and verifying a plan, the plan file, activity timeline and command schedule | [Operations planning](operations.md) | `results.pointing_converged_deg` (and the scenario's `operations` section) |
| The material library the 3D model's parts and faces name, each value with its source | [The material library](materials.md) | none (a library: `config/materials.py`) |
| The scenario file's limits: run length, step, counts, sizes, names | [The scenario file's limits](scenario-limits.md) | none (constants) |
| Computed and overridden values: what is marked, its status, where it is recorded | [Computed and overridden values](value-marks.md) | none |
| How the app goes from a scenario to a number: the scenario, the build, the run, the results | [How SpaceMissionStudio computes](how-spacemissionstudio-computes.md) | none |

## How a number was computed

These numbers have their calculation trace:

- the numbers of the propellant budget, of the orbital lifetime and of
  the link budget;
- the figures of the mass, power and pointing error budgets;
- the summary values of a thermal analysis;
- the headline figures of a run, its data totals and its power at the
  time cursor;
- the events of a run.

A trace gives the equation, the inputs with their units and sources, and
the clause of the standard.

**On the command line:** `budget --explain`, `lifetime --explain`,
`link-budget --explain`, and `run --explain` for the headline figures of a
run.

**In the app**, the **Trace** panel shows the trace (up to 2.20.0 its name was **Calculation**):

| Where | What to do |
|---|---|
| **Orbit › Delta-V and propellant** | Click **Show calculation** |
| **Orbit › Lifetime and disposal** | Click **Show calculation** |
| **Results › Dashboard** | Click **Show calculation** (the link, the **Power** card) |
| **Timeline** | Select an event and click **Show calculation** |
| **Power › Power budget**, **Spacecraft model › Mass budget**, **Attitude › Pointing budget** | Right-click a figure and click **How was this computed?**, or press `Ctrl+Shift+I` |
| **Run › Thermal** | Right-click a cell of a table and click **How was this computed?**, or press `Ctrl+Shift+I` |
| **Results › Overview** | Click a card |

Each page has a section "How each ... was computed":
[Reading a run's results](reading-results.md),
[Propellant budget](propellant-budget.md),
[Orbital lifetime](lifetime.md),
[RF link, data handling and power](link-data-and-power.md),
[Analyses built on the 3D model](model-analyses.md) and
[Thermal model](thermal.md). The other
models have no trace yet (the transparency plan, Phase 4).

**One set of physical constants:** every calculation uses Basilisk's
set ([Physical constants](constants.md)). Each page names the values
that its model uses that are not parameters and not constants. The
[transparency audit](../transparency_audit.md), Section 4, lists all of
them with file and line.

## Selectable models

Where an analysis can be done in more than one way, each way is a model.
`spacemissionstudio/config/models.py` declares each model one time,
with:

- its **name** (the value that selects it) and its **title**;
- its **method**: what it computes and how, with the formula;
- its **inputs** and **outputs**;
- its **assumptions**;
- its **references**;
- its **evidence**: the tests that check it. A test checks that they
  exist.

A choice between models is a parameter like the others. Its kind is
"model".

- A project configuration file sets it by the name of the model.
- **Scenario › Assumptions** and `spacemissionstudio assumptions` list it.
- The app refuses a name that is not one of its models when it reads the
  file.
- The default is the model that the tool used before it had the choice.
  Thus no result changes until a project chooses another model.
- The results record the model in effect, and the app names it where it
  shows them.

| Choice | Models | Page |
|---|---|---|
| `monte_carlo.spread_statistic` | `population` (default), `sample` | [Monte Carlo statistics](monte-carlo-statistics.md) |
| `monte_carlo.probability_bound` | `clopper_pearson` (default, the only one) | [Monte Carlo statistics](monte-carlo-statistics.md#the-probability-of-not-meeting-a-requirement-probability_bound) |
| `monte_carlo.sensitivity_measure` | `spearman` (default), `pearson` | [Monte Carlo statistics](monte-carlo-statistics.md#sensitivity-sensitivity_measure) |
| `monte_carlo.percentile_method` | `linear` (default, the only one) | [Monte Carlo statistics](monte-carlo-statistics.md#outcome-statistics-percentile_method-and-percentiles) |
| `propellant_budget.margin_policy` | `ad10_equations` (default), `ad10_summary_table` | [Propellant budget](propellant-budget.md#the-margin-policy-margin_policy) |
| `dynamics.shadowing_bodies` | `central_body` (default), `tracked_bodies` | [Dynamics: integration and run control](dynamics-run-control.md#shadows-shadowing_bodies) |
| `link.atmospheric_loss` | `none` (default), `itu_r_p676` | [RF link, data handling and power](link-data-and-power.md#the-atmospheric-gases-atmospheric_loss) |
| `power.degradation` | `none` (default), `yearly_rate`, `radiation_dose` | [RF link, data handling and power](link-data-and-power.md#solar-array-degradation-degradation) |

**The atmosphere is not a choice of the registry.** The scenario itself
chooses it: `space_weather.atmosphere_model` (`nrlmsise00`, `exponential`
or `tabular`), with the profile of the tabular model in
`space_weather.atmosphere_table`. It is part of what the scenario
describes, and the scenario file saves it
([Environment data](environment-and-data.md#the-atmosphere)).

**A model can also set other parameters.** For example, a margin policy is
the set of margins that it gives. A value that the project file sets
itself replaces the value of the model. The records say which values a
model set.

**The re-entry criterion and the debris rules are parameters already,**
each with its own criterion:

- `lifetime.reentry_altitude_km` (120 km, on the orbit-averaged perigee)
  for the lifetime;
- `dynamics.reentry_altitude_km` (100 km, on the simulated altitude) for
  a run;
- every lifetime is checked against the two disposal rules,
  `lifetime.zero_debris_years` (5) and `lifetime.iadc_years` (25).

A choice of model would add nothing that a project file cannot already
set.

### Models of your own (plugins)

A plugin is a Python package installed next to SpaceMissionStudio.

- It can add models to `link.atmospheric_loss`, `power.degradation` and
  `propellant_budget.margin_policy`, with the same declaration as the
  models above.
- It can add parameters and pre-run rules of its own.
- Each run records the plugins loaded, and names the plugin of a plugin's
  model.
- A plugin cannot add what Basilisk simulates: a sensor, an actuator, a
  flight-software mode, an atmosphere or a shadow model.

The package of a plugin documents its models, not this page:
[Add your own models and rules](../user-manual/plugins.md).

## Not yet covered

Every area of parameters has its page here (`tests/test_config.py` checks
it). The audit's Appendix B, Sections 1.3 to 1.8, and Appendix A,
Sections 1h and 1i, list the values with file and line.

Numerical settings that set no result are not parameters: download
limits, timeouts, task priorities, iteration caps, plotting limits. The
tables of the audit mark them "own" or "Internal".
