# How SpaceMissionStudio computes

This page tells how the app goes from a scenario to the numbers that
you read. Each step names the model pages that give the details. Every
number of a run can tell how it was computed: select it and press
`Ctrl+Shift+I`, or right-click it and choose **How was this computed?**.
The **Trace** panel then shows the equation, the inputs and their
sources.

## 1. The scenario

The scenario file holds every input: the spacecraft, their orbits and
devices, the ground stations, the environment, the run's settings and
the mission sequence.

- The app checks the file before a run. The limits are on
  [The scenario file's limits](scenario-limits.md); the checks before a
  run are on [Pre-run checks](pre-run-checks.md).
- A value that the app computed for you (a Sun-synchronous inclination,
  for example) is marked. See
  [Computed and overridden values](value-marks.md).
- Each rule and margin is a named parameter, with its value and source.
  **Scenario › Assumptions** lists them.
- The **Inspector** shows the selected field: its unit, its default,
  its allowed values, its help and where its value came from.

## 2. The build

The app turns the scenario into a Basilisk simulation. Each spacecraft
gets its dynamics, its environment models, its sensors, actuators and
flight software, each in a task at a rate.

- The integrator and its tolerances:
  [Dynamics: integration and run control](dynamics-run-control.md).
- The atmosphere, space weather, Earth orientation and other data:
  [Environment data](environment-and-data.md).
- Orbit control and formations: [Orbit control](orbit-control.md) and
  [ROE formation guidance](roe-formation.md).
- Flight software and navigation:
  [Flight software and navigation](flight-software-and-navigation.md).

## 3. The run

Basilisk steps the simulation. Recorders log the output messages of the
modules, and the app's own modules log what they compute. Each logged
quantity becomes a series.

- A series knows what made it: the module, the message and its field,
  the task and its rate. The **Trace** panel shows this as the series'
  lineage.
- The mission sequence runs its steps in order. See
  [Explain and the mission sequence](explain.md).

## 4. The results

After the run, the app computes the figures that you read from the
series: the headline figures, the events, the budgets and the analyses.

- A run's figures, events and badges:
  [Reading a run's results](reading-results.md).
- The link, data and power figures:
  [RF link, data handling and power](link-data-and-power.md).
- The propellant budget and the lifetime:
  [Propellant budget](propellant-budget.md) and
  [Orbital lifetime](lifetime.md).
- The analyses on the 3D model, thermal, re-entry and operations:
  [Analyses built on the 3D model](model-analyses.md),
  [Thermal model](thermal.md),
  [Preliminary re-entry casualty estimate](reentry.md),
  [Operations planning](operations.md).
- A batch of runs: [Monte Carlo statistics](monte-carlo-statistics.md).

## 5. What is kept

Each run folder holds `provenance.json` (the versions and the data files
used) and `trace.json` (each figure's trace and each series' lineage).
**Exports › All exports › Calculation report...** writes the same facts as
a Markdown file and an HTML file. Physical constants are on
[Constants](constants.md).
