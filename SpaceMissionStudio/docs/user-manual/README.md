# How-to guides

Short pages for one task each, with the clicks and the commands. New to
the app? Read [Start here](../start-here.md) first.

- [Start](#start)
- [Orbits and maneuvers](#orbits-and-maneuvers)
- [Pointing and navigation](#pointing-and-navigation)
- [The spacecraft: 3D model, power, radio, heat](#the-spacecraft-3d-model-power-radio-heat)
- [Operations planning](#operations-planning)
- [Many runs: vary, compare, solve](#many-runs-vary-compare-solve)
- [Flight software and firmware](#flight-software-and-firmware)
- [Check a number](#check-a-number)
- [Work without the forms: text, command line, Python](#work-without-the-forms-text-command-line-python)
- [Projects and settings](#projects-and-settings)

Each page links to the section of the [User Manual](../../USER_MANUAL.md)
that gives the details. The app shows the same manual: click **Help** on
the navigation rail, or press `F1`.

## Start

| Task | Page |
|---|---|
| Run a ready-made mission and look at the result | [Run a template](run-a-template.md) |
| Change some settings of a template | [Customize a template](customize-a-template.md) |
| Build a mission of your own | [Build your own scenario](build-your-own-scenario.md) |
| Read the plots, the events and the exports | [Read the results](read-the-results.md) |
| Start from a satellite of the examples, or swap one for another | [The satellite gallery](satellite-gallery.md) |
| Save a satellite of your own, and use it in each new scenario | [Save your own satellite](satellite-gallery.md#save-your-own-satellite) |
| See the run in 3D | [3D View](3d-view.md) |

## Orbits and maneuvers

| Task | Page |
|---|---|
| Find a repeating, Sun-synchronous, frozen, Molniya or geostationary orbit | [Find an orbit](orbit-keeping-and-formations.md#find-an-orbit) |
| Keep an orbit, fly a formation or a constellation | [Orbit keeping and formations](orbit-keeping-and-formations.md) |
| Fly a formation set by relative orbital elements, passively safe | [ROE formations](roe-formation.md) |
| Plan burns and transfers in steps | [Mission Sequence](mission-sequence.md) |
| Find when the spacecraft comes down, and how much propellant it needs | [Lifetime and propellant budget](lifetime-and-budget.md) |
| Exchange orbits with other tools (CCSDS, TLE) | [Orbit files](orbit-files.md) |

## Pointing and navigation

| Task | Page |
|---|---|
| Point the spacecraft, with real sensors and actuators | [Attitude and hardware](attitude-and-hardware.md) |
| Choose the attitude controller, and compare it with others | [Choose a controller and test it](attitude-and-hardware.md#choose-a-controller-and-test-it) |
| Navigate from camera images of a planet | [Optical navigation](optical-navigation.md) |
| Fly around an asteroid and navigate from its landmarks | [Small bodies and landmark navigation](small-body-navigation.md) |

## The spacecraft: 3D model, power, radio, heat

| Task | Page |
|---|---|
| Build the spacecraft in 3D, or import it from CAD, with its mass properties | [3D model](3d-model.md) |
| Import a spacecraft from an IDM-CIC model, and its later versions | [Import from IDM-CIC](idm-cic.md) |
| Check fields of view, thrusters, mass and launcher fit; analyse disturbances, blinding, shading and re-entry | [Analyses built on the 3D model](model-analyses.md) |
| Keep an equipment list and get the power budget of each system mode | [Equipment list and power budget](budgets.md) |
| Fly the system modes as the load of a run | [Use the system modes in a run](budgets.md#use-the-system-modes-in-a-run) |
| Write all the budgets to one PDF, Markdown or CSV report | [Export one budget report](budgets.md#export-one-budget-report) |
| Model the power, the radio link and the data | [Power, link and data](power-link-and-data.md) |
| Give an Eb/N0 table and an attenuation table to a radio link | [Eb/N0 and attenuation tables](power-link-and-data.md#use-an-ebn0-table-and-an-attenuation-table) |
| Find the temperatures, heater power and radiator heat on the 3D model | [Thermal analysis](thermal.md) |
| Find the trapped radiation along the orbit, and its dose behind a shield | [Radiation belts](lifetime-and-budget.md#radiation-belts) |

## Operations planning

| Task | Page |
|---|---|
| Plan a week of operations: images, passes, calibrations | [Plan a week of operations](operations.md#plan-a-week-of-operations) |
| Fly a plan in the simulation and compare it with the plan | [Fly and verify a plan](operations.md#fly-and-verify-a-plan) |
| Export the pass schedule, activities, command schedule, OEM and AEM | [Export operations products](operations.md#export-operations-products) |
| Plan again after a lost pass | [Replan after a lost pass](operations.md#replan-after-a-lost-pass) |

## Many runs: vary, compare, solve

| Task | Page |
|---|---|
| Fly a scenario for each value of an input, and compare the outcomes | [Sweep a value over a range](sweep.md) |
| Find the burns or other values that meet goals after labelled commands | [Solve for burns and other values](solve.md) |
| Run many variations at once | [Monte Carlo](monte-carlo.md) |

## Flight software and firmware

| Task | Page |
|---|---|
| Add flight-software modules, or change the pointing mode during a run | [Choose the modules and pointing modes](flight-software-and-sil.md#choose-the-modules-and-pointing-modes) |
| Write a complete attitude flight software in C for your spacecraft, and fly it | [Write your flight software in C](flight-software-in-c.md) |
| Export the flight software, or fly your own in C, C++ or Python in the loop | [Flight software and SIL](flight-software-and-sil.md) |
| See the telemetry of a run in Yamcs, AIT-Core or another ground tool, and send commands to the run | [See a run in a ground tool](ground-link.md) |
| Put the flight software of a run on the Software Bus of NASA cFS, and command it from there | [Connect a run to NASA cFS](cfs.md) |
| Send the messages of a run to ground software | [Watch the run in ground software](flight-software-and-sil.md#watch-the-run-in-ground-software) |
| Test your own device firmware, such as a wheel's, the torque rods', the thruster valves', a Sun sensor's, magnetometer's, IMU's or star tracker's, the battery charger's, the heaters' or the data store's | [Test your own firmware](firmware-in-the-loop.md) |
| Build that firmware with your own Makefile or CMake project | [Your own build](firmware-in-the-loop.md#build-with-your-own-makefile-or-cmake-project) |

## Check a number

| Task | Page |
|---|---|
| Find how any number was computed, and where its inputs came from | [Trace a number](trace-a-number.md) |
| See how a number was computed, or run a result again | [Show calculation](../models/README.md), [Reproduce a result](command-line.md#reproduce-a-result) |
| See the modules that a scenario builds, their order and links, and where each setting came from | [See the pipeline](see-the-pipeline.md) |
| Stop a run at a time or an event, step it and read its messages and states | [Step and inspect a run](step-and-inspect.md) |

## Work without the forms: text, command line, Python

| Task | Page |
|---|---|
| Edit the scenario as text, with completion, help, rename and quick fixes | [The JSON page](../../USER_MANUAL.md#edit-the-scenario-as-text-the-json-page) (**Scenario › JSON**) |
| Do the work without the GUI | [Use the command line](command-line.md) |
| Export a scenario as a Python script, change its values, bring them back | [Scenario scripts](scripts.md) |
| Write a Python script | [The Python API](../api.md) |

## Projects and settings

| Task | Page |
|---|---|
| See what changed in a scenario, when, by whom and why | [The change history](change-history.md) |
| Send all the scenarios of a folder as one file, or receive one | [Send or receive a project](project-file.md) |
| Change a rule or a margin of an analysis for your project | [Change a parameter](project-configuration.md) |
| Add the models, checks and parameters of your organization | [Add your own models and rules](plugins.md) |
| Replace a value, a message or a module of the simulation, with a reason | [Override a value, a message or a module](overrides.md) |
| Show the 3D View, Thermal or the map in a window of its own | [Open a view in its own window](../../USER_MANUAL.md#open-a-view-in-its-own-window) (`Ctrl+Shift+D`) |
| Manage the reference data, or work offline | [Reference data](reference-data.md) |

---

**Next:** [Run a template](run-a-template.md) ·
[Documentation index](../README.md)
