# Dynamics: integration and run control

This page tells how the app integrates a run and watches it while it
runs:

- the error tolerances of the integrator;
- the rates of the environment and the flight software;
- the order of the gravity field and the planetary ephemeris;
- the checks for re-entry;
- the bodies that shadow a spacecraft from the Sun, and the models
  that a page lets you choose in place;
- the energy and momentum check of two-body runs;
- the pipeline: the modules that a run builds, their order and links,
  and the build journal of their settings.

**Code:** `spacemissionstudio/engine/service.py`, `engine/results.py`,
`engine/shadows.py`, `engine/integrators.py`, `engine/mid_step.py`,
`engine/planet_rotation.py`.

**How to set the integrator and the step:** the User Manual, chapter 12
(the scenario pages), **Environment**.

The models themselves are Basilisk's: gravity, drag, solar radiation
pressure, third bodies and the rest. The transparency audit's Appendix A
lists their settings and constants. SpaceMissionStudio's own calculations
use one set of physical constants, Basilisk's set
([Physical constants](constants.md)).

## Integration

The scenario chooses the integrator (`sim_settings.integrator`) and the
dynamics step (`sim_settings.dynamics_task_rate_s`). The integrators are
Basilisk's:

- **Euler (`euler`) and RK2 (`rk2`)** take one fixed step per dynamics
  step. They are far less accurate for an orbit. The test below (one
  day, 7000 km, against Kepler) gave these errors (audit SIM-01). RK2:
  130 km at the default 10 s step, 1.05 km at 1 s, 10 m at 0.1 s and
  0.9 m at 0.03 s. Euler: 8 900 km even at 0.1 s.

  The run's energy check for these two
  (`conservation_tolerance_fixed_step`, 1 %) catches Euler but not RK2. So the pre-run checks flag RK2 above
  `checks.long_step_rk2_s` (0.03 s, `step.low_order`) and Euler at every
  step (`step.euler`) ([Pre-run checks](pre-run-checks.md)).
- **RKF45 (`rkf45`) and RKF78 (`rkf78`, the default)** are adaptive. They
  split a dynamics step until the estimated error of every state is
  within

      absolute + relative * |state|

  RKF78 takes `integrator_relative_tolerance` (1e-10) and
  `integrator_absolute_tolerance` (1e-8, in the state's own unit: m, m/s,
  rad, ...). RKF45 takes its own pair, `rkf45_relative_tolerance`
  (1e-12) and `rkf45_absolute_tolerance` (1e-8), since 2026-12-25
  (decision RKT-1).

  **A run with pulsed thrusters uses RKF45 when the scenario chooses
  RKF78** (`Scenario.run_integrator`, decision TPI-1). RKF78 estimates its
  error from four derivatives: two at the start of the step and two at its
  end. The flight software opens a valve at the start of a step. When the
  pulse ends inside the step, the two derivatives at the start cancel, and
  the two at the end are zero. The estimate is then zero for any pulse
  length, and the pulse counts as 41/840 of the step. RKF45 weighs the
  start of the step on its own, so it sees the pulse and splits the step.

  Measured on template 11 of release 2.35.0, at a 0.5 s step. The attitude
  error at 60 s was 37.56° with RKF78 and 20.21° with RKF45. A run with a 0.05 s step gave
  20.20°.

- **Prince-Dormand 8(7) (`dp87`, orbit-only runs, schema 16)** is the
  integrator for long runs. It is the 13-stage embedded pair RK8(7)13M
  of Prince and Dormand (Journal of Computational and Applied
  Mathematics 7(1), 1981). It keeps an 8th-order solution, and a 7th-order one estimates the
  error.

  Basilisk 2.13 runs it with its own generic class,
  `svIntegratorAdaptiveRungeKutta`. The app gives it only the table
  (`engine/integrators.py`, decision LRI-1). Its tolerances are its own
  parameters: `prince_dormand_relative_tolerance` (1e-12) and
  `prince_dormand_absolute_tolerance` (1e-8).

  RKF78 is also an 8(7) pair, but its error estimate belongs to the
  7th-order solution. A test ran ten two-body days at 7000 km with a
  600 s step and a relative tolerance of 1e-12. Against Kepler's
  solution, RKF78 was 20 m off and Prince-Dormand 0.40 m off, in the
  same time.

**Long steps with dp87, rkf78 and rkf45 (decisions LRI-2, MSE-1, MSE-4).** The dynamics task runs at
`t`, and Basilisk then integrates from `t - h` to `t`. The models
before the spacecraft on the task hold their output for the step. With
a long step, two of them move the orbit:

- *The eclipse and the air density.* They come from the state of
  `t - h`, so they lag the orbit by half a step. The lag is a bias: the
  eclipse arc moves along the orbit, and the work of SRP and drag
  changes in one direction. For dp87, rkf78 and rkf45, three models read the
  state moved half a step forward on a Kepler orbit (`engine/mid_step.py`). They are
  the eclipse model, the atmosphere and the wind model.
  The held value then belongs to the middle of the step.

**The turning planet (decision B213-12).** Basilisk turns the planet
under its gravity field to the time of each stage inside a step. So a
two-body day with dp87 is within 1 cm of Kepler's solution at 600 s and at
1800 s. Up to Basilisk 2.12 it did not turn the planet right. The app then
gave it the orientation of the middle of the step, up to release 2.39.0.
The Moon's and Mercury's gravity fields have axes of their own:
`engine/planet_rotation.py` turns SPICE's orientation into them.

A test ran thirty days in a 700 km Sun-synchronous orbit. It had
degree-8 gravity, drag at the 95th percentile, SRP, the Sun and the
Moon. The table gives the largest position difference from dp87 at a
10 s step. It was measured again on 2027-01-01, with the planet turned
by Basilisk. Before, dp87 was 380 m off at 300 s and 14.5 km at 900 s.

| Integrator | Step | Off after 30 days | Run time per simulated day |
|---|---|---|---|
| rkf78 | 10 s | under 0.1 m | 0.66 s |
| rkf78 | 60 s | 6.5 m | 0.13 s |
| dp87 | 120 s | 11 m | 0.08 s |
| dp87 | 300 s | 29 m | 0.08 s |
| dp87 | 600 s | 289 m | 0.06 s |
| dp87 | 900 s | 304 m | 0.06 s |

Ten years of the same orbit ran on 2026-12-19, four at once on a 4-CPU
container, with the app's older orientation.
dp87 took 13.5 min at 300 s and 9.0 min at 600 s; rkf78 at 60 s took
29 min. The reference was dp87 at 60 s; its semi-major axis decays
33.5 km in the ten years. dp87 at 300 s was 4.4 km off along the orbit
after one year. At the end its semi-major axis was 0.2 km off (at
600 s: 8.0 km and 0.8 km). rkf78 at 60 s was 499 km off along the orbit
after one year, from the half-step lag of its eclipse and density.

With the mid-step environment, rkf78 at 60 s was 0.7 km off after one
year.

The pre-run checks flag dp87 above `checks.long_step_prince_dormand_s`
(600 s). rkf78 took the mid-step environment on 2026-12-20, when Burki
agreed that its results may move (decision MSE-1). Ten days of a 700 km
orbit at a 60 s step were then 0.5 m from dp87 at 10 s, against 338 m
before. RK2 and Euler keep the
start-of-step environment, so their results do not change.

rkf45 took the mid-step environment the same day (decision MSE-4). Ten
days of the test orbit at a 10 s step were then 1.2 m off dp87 at
10 s, against 55 m before. At 30 s and 60 s it is now about 300 m off,
against 118 m and 33 m before. That is rkf45's own error at the
relative tolerance of 1e-10 (0.7 m at 30 s and 4.2 m at 60 s with
1e-13); the half-step lag pulled the other way and hid part of it.

So rkf45 got its own relative tolerance of 1e-12 on 2026-12-25, with
Burki's yes (decision RKT-1). In the same ten days it is now 2.5 m off
at 30 s and 1.5 m at 60 s; at 10 s it stays 1.2 m. A run takes about
1.3 times as long at 30 s and 60 s, and 1.07 times at 10 s. rkf78 keeps
1e-10, so its results do not change.

dp87 is refused for full-attitude runs (decision LRI-4). The attitude
controllers and sensors run once per dynamics step, so a long step
would skip them.

**Why 1e-10:**

- Basilisk's own default relative tolerance, 1e-4, lets a long step pass
  unsplit. With it, a one-day two-body run at a 300 s step was 384 m off
  Kepler's solution. At 1e-10 it is 4.8 m off (audit E3).
- Above a 60 s step, the remaining error comes from the tolerance and from
  what the run refreshes only once per step. Thus Explain and `validate` give a warning there
  (for RKF45 and RKF78). RKF45 was 3.8 m off at 60 s at 1e-10; at its
  own 1e-12 it is 5 cm off at 60 s and 2 cm at 10 s.
- Steps of 30 s or less, which every template uses, met the Basilisk
  default in one step already. Thus 28 of the 31 templates of 2.0.0 gave
  the same results to the last digit with the new tolerance.
- The three templates that fire attitude thrusters (11, 12, 17) changed.
  Their 20 to 40 ms pulses fall inside a 0.5 to 1 s step, and the
  Basilisk default stepped over most of them. The fuel tank of template
  17 in release 2.35.0 drained about 14 g, not 0.3 g.

The run's `provenance.json` records the tolerances that it used
(`integrator_relative_tolerance`, `integrator_absolute_tolerance`; with
dp87 the values of its own two parameters).

**Recording.** Results are recorded on dynamics steps only. So the
run rounds `sim_settings.record_interval_s` up to whole steps: 45 s at
a 30 s step records every 60 s (audit SIM-10). The
pre-run checks say so (`recording.rounded`), and `provenance.json`
records both values (`record_interval_s`, `effective_record_interval_s`).

## Task rates

`sim_settings.environment_task_rate_s` and `sim_settings.fsw_task_rate_s`
are empty by default: every model runs in the dynamics task `dynTask`.
A longer rate, a whole number of dynamics steps, makes a task of its own
(decisions TRATE-1 to TRATE-7).

- **`envTask`** (priority -2) runs the eclipse, the atmosphere, the space
  weather, the wind, the magnetic field and the albedo.
- **`fswTask`** (priority -3) runs the guidance, the attitude
  controller, the wheel and thruster commands, momentum management and
  the Sun estimator.

Both run after `dynTask` on the ticks that they share, and hold their
outputs in between. Their recorders sample at their own rate. The
flight-software export and SIL read their modules from `fswTask`. The
control margins analysis takes its rate as the sample time. Equal rates
give the run of the dynamics task alone, bit for bit.

## Gravity order

`gravity.central_body_order` stops the field at an order below its
degree (decision GO-1). The field model sets each coefficient of a
higher order to 0 in memory, after the scaling to the body's radius. No
copy of the coefficient file is written: the provenance keeps the hash
of the one file read. Empty, or an order equal to the degree, gives the
full field, bit for bit.

## The planetary ephemeris

`sim_settings.ephemeris` is `DE430` (the default) or `DE440` (decisions
EPH-1 to EPH-5). With DE440 the SPICE interface loads the cached kernels
without `de430.bsp`, then NAIF's `de440.bsp` from where the user
installed it (`engine/ephemerides.py`). The provenance records the file
and its hash. A missing file stops the build and says how to get it.
The libration-orbit design tools keep DE430.

## Re-entry

The app runs a run with drag in chunks. Between the chunks, it checks the
altitude of each spacecraft:

- every `reentry_check_s` (6 h) while every perigee is high;
- every `reentry_near_check_s` (300 s) when a perigee is below
  `reentry_near_perigee_km` (200 km).

When a spacecraft is below `reentry_altitude_km` (100 km), the run stops
there and says so. The re-entry time is known to within one check.

- **Why the run stops:** an integration on through the atmosphere would
  give non-physical results and could lose the whole run.
- **The chunks do not change the trajectory:** Basilisk integrates the
  same steps in both cases.

This is the criterion of the run, on the simulated altitude. The
criterion of the lifetime estimate is different: the orbit-averaged
perigee reaches `lifetime.reentry_altitude_km` (120 km). From there, an
orbit lasts days at most ([Physical constants](constants.md), "The
re-entry altitudes").

## Shadows: `shadowing_bodies`

This choice sets which bodies shadow a spacecraft from the Sun. Thus it
sets the spacecraft's sunlight (`<spacecraft>.eclipse.illumination_factor`).
These use the sunlight:

- the eclipse events;
- the solar panels and solar radiation pressure;
- the sun sensors and the thermal sensors;
- the eclipse-gated thrusters.

`dynamics.shadowing_bodies` chooses the model by name
([Selectable models](README.md#selectable-models)):

```yaml
parameters:
  dynamics.shadowing_bodies: tracked_bodies   # [-] or central_body (default)
```

- **The central body** (`central_body`, the default). One Basilisk
  eclipse module with the central body. This is the model that the app
  used before it had the choice.
  - In a heliocentric run, that one module has every tracked body but the
    Sun, and takes the shadow of the body nearest the spacecraft.
  - Thus no other body shadows an Earth orbiter: there is no lunar
    eclipse.
  - Checked against `tests/test_shadows.py`: a spacecraft in the Moon's
    umbra is lit.
- **Every tracked body** (`tracked_bodies`). The module of the central
  body, and one more eclipse module for each other tracked body but the
  Sun, each with that one body.
  - One module with several bodies takes only the shadow of the nearest
    body: around the Earth, always the Earth's shadow.
  - A spacecraft's sunlight is the product of the fractions that each
    body leaves.
  - Checked against `tests/test_shadows.py`: a spacecraft 20 000 km
    behind the Moon, away from the Sun, is in its umbra throughout
    (sunlight 0).

**Assumptions of the two models:** the bodies are spheres of their
equatorial radius. The umbra and the penumbra are conical, and a partial
shadow is the overlap with the Sun's disk (Basilisk's eclipse module,
`src/simulation/environment/eclipse`).

**Time of the sunlight series:** the eclipse module runs before the
spacecraft in each step. So at a step it reads the spacecraft's state of
the step before. The run stamps `<spacecraft>.eclipse.illumination_factor`
with the time of that state, one step earlier than the step that
computed it. So the sunlight at a time is that of the position recorded
at that time, and an eclipse starts and ends with the position. The
series ends one step before the end of the run. The forces, the solar
radiation pressure and the power use the same sunlight as before.

With dp87, rkf78 and rkf45 the eclipse reads the state moved half a step on
(see "Long steps" above). So the run stamps the series half a step
before the step that computed it (decision MSE-2). The first sample
stays at the start: at t = 0 the state is not moved. The density and the power series
take the same stamps. The panels' Sun angle comes from the attitude at
the start of the step, which changes slowly.

**Assumptions and limits of every tracked body:**

- Two bodies that shade the Sun at the same time are combined as
  independent: the product of their fractions. The result is exact when
  no more than one body shades.
- A tracked body whose radius Basilisk's eclipse does not know by name
  cannot shadow. That is a small body other than the central one. The
  run gives a warning. The bodies it knows: Mercury, Venus, the Earth,
  the Moon, Mars (and its barycenter), Jupiter's barycenter, Saturn,
  Uranus, Neptune.
- Each extra body adds one Basilisk module, and one Python module per
  spacecraft: the run is slower.

A run with every tracked body records `models` in its provenance. The
record holds the model, its method and references, the bodies that
shadow, and the bodies that cannot. A run with the default records no
`models`.

### A model chosen where it is used

The shadowing bodies are a choice of model in the project configuration
file. **Scenario › Environment** offers it under the third bodies.
**Comms › Link budget** offers the atmospheric gases, and the propellant
budget the margin policy (decisions MIP-1 to MIP-4). A choice there
writes the configuration file, as **Scenario › Assumptions** does.

## The conservation check

A spacecraft whose run is two-body only conserves its energy and angular
momentum exactly. Two-body only means:

- no perturbation;
- no thrust;
- a point-mass central body.

The check takes the specific orbital energy and the angular momentum at
each sample. When one of them drifts from its first value by more than
the tolerance, the run gives a warning. The tolerance depends on the
integrator (decision DEC-11445):

- `conservation_tolerance` (1e-6) for RKF45, RKF78 and DP87. A drift of
  1e-6 is about 14 m of semi-major axis at 7000 km. Thirty two-body days
  drifted 2.7e-7 with RKF78 at a 600 s step and 1.5e-10 with DP87 at
  900 s. So the warning means a real loss of accuracy, for example a
  long run at a long step.
- `conservation_tolerance_fixed_step` (1 %) for Euler and RK2. This
  finds a numerical blow-up only; the pre-run checks grade their steps.

## The pipeline

The pipeline is what the build makes from the scenario: the Basilisk
modules, the tasks that run them, and the messages between them.

**Code:** `spacemissionstudio/engine/pipeline.py`,
`engine/build_journal.py`, `engine/pipeline_export.py`.

### Modules, tasks and order

- **A task** runs its modules once a period. The dynamics task
  `dynTask` runs at the dynamics step (`sim_settings.dynamics_task_rate_s`).
  The flight software has tasks of its own.
- **The order in a task:** Basilisk runs the module of the higher
  priority first, then the modules in the order the build added them.
  The execution index (`#`) counts the modules of all tasks in that order.
- **The class** of each module comes from the task list that Basilisk
  keeps, not from the message graph.
- **The owner** of each module comes from its tag. The spacecraft's name
  alone is its hub; `<name>_<device>` is one of its devices. A module
  that every spacecraft uses is `shared`: SPICE, eclipse, atmosphere,
  space weather, magnetic field, wind, planet orientation and ground
  stations.
- **A connection** is an output message linked to an input. An input
  that is linked to no module's output is "without a source module".
  In the templates, these are configuration messages that the build
  writes once.

### Overrides

The scenario's `overrides` list replaces parts of the built pipeline on
purpose (schema 32, decisions OV-1 to OV-9, `engine/overrides.py`).
Each override names its target as Run › Pipeline does, and gives its
reason. The build applies them last, before the simulation starts.

- **A value** (`"kind": "value"`) sets a module's attribute, for example
  `sat-1_mrpFeedback.K`. The attribute must hold a number, or a list of
  numbers of the same length. The build reads the value back after it
  sets it.
- **A message** (`"kind": "message"`) comes from a CSV file. A playback
  module takes the place of the producer in its task. It runs the
  producer, then writes the file's row into the producer's message. So
  every reader and recorder gets the file's value, in the same order.
- **A module** (`"kind": "module"`) names a plugin's function. The build
  refuses it until the plugin interface is in place.

The message file starts with `# payload: AttRefMsgPayload` (the type of
the message). Then come `time_s` and one column per payload field, such
as `sigma_RN[0]`, in Basilisk's units. Each row holds until the next.
The rows start at time 0 and reach the end of the run. A message that
no module reads through a subscription is refused: the module uses that
value inside itself.

The build journal records each override with the source `override` and
its reason. The run's provenance lists them, with the SHA-256 of each
file, and Explain shows an Overrides section.

### The build journal

The build journal has one entry for each module attribute that the
build sets. An entry gives the module, the attribute, the value, the
unit and the source of the value:

| Source | What it means | Detail |
|---|---|---|
| Scenario field (`field`) | A field of the scenario sets the value | The field paths, then a note |
| Parameter (`parameter`) | A named parameter sets the value ([Rules and parameters](#rules-and-parameters)) | The parameter's name |
| Engine default (`engine_default`) | SpaceMissionStudio chose the value, for example a control gain computed from the inertia | The formula and its inputs |
| Basilisk default (`basilisk_default`) | The build did not set it: the value is Basilisk's own | The factory or the class |

- **When the journal is on:** a run in the app, on the command line
  or from the Python API; `spacemissionstudio pipeline`; and the build
  of the Pipeline page before a run. The lineage of each series takes
  the module settings from it.
- **When it is off:** a Monte Carlo case, and a run over 100 days,
  which builds each segment again. Off, the journal costs no time.
- **Coverage:** in each template that builds without a download, the
  journal names each attribute that the build sets
  (`tests/test_build_journal.py`).
- **Not in the journal yet:** the Monte Carlo dispersions, and the
  landmark navigation of template 31.
- **No seeds before a run:** the build sets the seeds when the run
  starts, so a build without a run has no seed entries.

### The pipeline record: `pipeline.json`

The pipeline command, the file and the Pipeline page show one record
(format 1, ICD section 5.3.3.12). It holds:

- the scenario and its spacecraft;
- the counts (modules, tasks, spacecraft, flight software modules,
  connections, inputs without a source module);
- the tasks and the modules, in execution order, with the owner of each
  module;
- the connections, the inputs without a source module, and the build
  journal (`null` when the build kept none).

`run --out-dir` and `monte-carlo --case --out-dir` write `pipeline.json`
into the run folder. A run over 100 days keeps the record of its first
segment. The app's saved runs do not keep it.

When a run starts, **Run › Log** gets a one-line build summary: the
counts of the record. A Monte Carlo case logs it at the DEBUG level
only, so that the log does not get one line for each case.

### The Pipeline page

**Run › Pipeline** shows the record as a table or as a lane graph
([See the pipeline](../user-manual/see-the-pipeline.md)).

- **After a run:** the record of the last run, with its journal. A
  Monte Carlo case and a run over 100 days keep no journal: for them,
  the module inspector has no parameters as built.
- **Before a run:** the page builds the scenario without a run, 250 ms
  after the last change, only while the page shows. The build runs in a
  child process with the journal on, so the window does not wait for
  SPICE. **Cancel** stops it. A run's record replaces it.
- **The graph:** one lane for each spacecraft and task. Above 300
  modules, the graph shows one spacecraft at a time, with the shared
  modules. The table always lists every module.

### Where a scenario field is used

`schema/field_usage.json` lists, for each scenario field, the module
attributes that the field sets in the templates' builds. It comes from
the build journals of the templates (`scripts/build_field_usage.py`).
The **Inspector**'s **Used by** table shows it for the field in focus.

## Rules and parameters

Each rule is a named parameter, `dynamics.<name>`.

- `spacemissionstudio assumptions --area dynamics` lists the values in
  effect.
- A project configuration file changes them
  ([Change a parameter](../user-manual/project-configuration.md)).

| Parameter | Default | Unit | What it changes | Source |
|---|---|---|---|---|
| `integrator_relative_tolerance` | 1e-10 | [-] | The relative tolerance of rkf78 | SpaceMissionStudio's own choice (audit E3) |
| `integrator_absolute_tolerance` | 1e-8 | [m, m/s, rad] | Its absolute tolerance, one value for every state | Basilisk's default |
| `rkf45_relative_tolerance` | 1e-12 | [-] | The relative tolerance of rkf45 | SpaceMissionStudio's measurement (decision RKT-1): ten days of a 700 km orbit with drag, SRP, the Sun and the Moon were 305 m off at a 60 s step at 1e-10 and 1.5 m at 1e-12, for about 1.3 times the work |
| `rkf45_absolute_tolerance` | 1e-8 | [m, m/s, rad] | Its absolute tolerance, one value for every state | Basilisk's default |
| `prince_dormand_relative_tolerance` | 1e-12 | [-] | The relative tolerance of dp87 (Prince-Dormand 8(7)) | SpaceMissionStudio's measurement (decision LRI-3): ten two-body days at a 600 s step were 24 m off Kepler at 1e-10 and 0.40 m at 1e-12, for about 1.5 times the work |
| `prince_dormand_absolute_tolerance` | 1e-8 | [m, m/s] | Its absolute tolerance, one value for every state | Basilisk's default |
| `reentry_altitude_km` | 100 | [km] | The altitude below which a run counts a spacecraft as re-entered. The Moon and Mercury have no atmosphere: there a run looks for an impact on the surface | SpaceMissionStudio's own choice |
| `shadowing_bodies` | `central_body` | [-] | The bodies that shadow a spacecraft from the Sun (above) | SpaceMissionStudio's own choice |
| `reentry_check_s` | 21 600 | [s] | The re-entry check's interval while perigees are high | SpaceMissionStudio's own choice |
| `reentry_near_perigee_km` | 200 | [km] | The perigee below which the checks come often | SpaceMissionStudio's own choice |
| `reentry_near_check_s` | 300 | [s] | The re-entry check's interval near re-entry: the precision of the re-entry time | SpaceMissionStudio's own choice |
| `conservation_tolerance` | 1e-6 | [-] | The energy and momentum drift a two-body run with rkf45, rkf78 or dp87 warns at | SpaceMissionStudio's measurement (decision DEC-11445): thirty two-body days drifted 2.7e-7 with rkf78 at a 600 s step |
| `conservation_tolerance_fixed_step` | 0.01 | [-] | The energy and momentum drift a two-body run with euler or rk2 warns at | SpaceMissionStudio's own choice |

**Not parameters:**

- **The physical constants** ([Physical constants](constants.md)).
- **The segment length of runs over 100 days** (90 days): Basilisk's
  clock holds about 104 days, and the segments must fit in it.
- **The order of the modules in a step:** what each module reads sets
  the order. **Run › Pipeline** and `spacemissionstudio pipeline` show
  it ([The pipeline](#the-pipeline)).

## Assumptions

- One absolute tolerance for every state, whatever its unit.
- The re-entry check uses the geocentric altitude above the equatorial
  radius of the central body.

## Checked against

- `tests/test_two_body_validation.py`: a one-day run at a 300 s step
  within 50 m of Kepler's solution, and the tolerances in its provenance.
- `tests/test_config.py`: each parameter changes what it controls.
- `tests/test_pipeline.py`: the classes, the owners and the order of
  the modules.
- `tests/test_build_journal.py`: the journal names each attribute that
  the build sets, in each template.
- `tests/test_cli.py`: the `pipeline` command's three formats, the
  record of `pipeline.json`, and the file in a run folder.
