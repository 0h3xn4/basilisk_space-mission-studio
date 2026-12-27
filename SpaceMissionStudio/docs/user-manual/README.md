# How-to guides

Short pages for one task each, with the clicks and the commands.

Each page links to the section of the [User Manual](../../USER_MANUAL.md)
that gives the details. The app shows the same manual: click **Help** on
the navigation rail, or press `F1`. New to the app? Read
[Getting started](../getting-started.md) first.

## Run and read

| Task | Page |
|---|---|
| Run a ready-made mission and look at the result | [Run a template](run-a-template.md) |
| Change some settings of a template | [Customize a template](customize-a-template.md) |
| Build a mission of your own | [Build your own scenario](build-your-own-scenario.md) |
| Edit the scenario as text, with completion, help, rename and quick fixes | [The JSON page](../../USER_MANUAL.md#edit-the-scenario-as-text-the-json-page) (**Scenario › JSON**) |
| Read the plots, the events and the exports | [Read the results](read-the-results.md) |
| Show the 3D View, Thermal or the map in a window of its own | [Open a view in its own window](../../USER_MANUAL.md#open-a-view-in-its-own-window) (`Ctrl+Shift+D`) |
| Do the work without the GUI | [Use the command line](command-line.md) |
| Fly a scenario for each value of an input, and compare the outcomes | [Sweep a value over a range](sweep.md) |
| Find the burns or other values that meet goals after labelled commands | [Solve for burns and other values](solve.md) |
| Change a rule or a margin of an analysis for your project | [Change a parameter](project-configuration.md) |
| See what changed in a scenario, when, by whom and why | [The change history](change-history.md) |
| Send all the scenarios of a folder as one file, or receive one | [Send or receive a project](project-file.md) |
| Export a scenario as a Python script, change its values, bring them back | [Scenario scripts](scripts.md) |
| Add the models, checks and parameters of your organization | [Add your own models and rules](plugins.md) |
| Replace a value, a message or a module of the simulation, with a reason | [Override a value, a message or a module](overrides.md) |
| See how a number was computed, or run a result again | [Show calculation](../models/README.md), [Reproduce a result](command-line.md#reproduce-a-result) |
| Write a Python script | [The Python API](../api.md) |

## Mission features

| Task | Page |
|---|---|
| Plan burns and transfers in steps | [Mission Sequence](mission-sequence.md) |
| Keep an orbit, fly a formation or a constellation | [Orbit keeping and formations](orbit-keeping-and-formations.md) |
| Fly a formation set by relative orbital elements, passively safe | [ROE formations](roe-formation.md) |
| Navigate from camera images of a planet | [Optical navigation](optical-navigation.md) |
| Fly around an asteroid and navigate from its landmarks | [Small bodies and landmark navigation](small-body-navigation.md) |
| Point the spacecraft, with real sensors and actuators | [Attitude and hardware](attitude-and-hardware.md) |
| Build the spacecraft in 3D, or import it from CAD, with its mass properties | [3D model](3d-model.md) |
| Import a spacecraft from an IDM-CIC model, and its later versions | [Import from IDM-CIC](idm-cic.md) |
| Check fields of view, thrusters, mass and launcher fit; analyse disturbances, blinding, shading and re-entry | [Analyses built on the 3D model](model-analyses.md) |
| Model the power, the radio link and the data | [Power, link and data](power-link-and-data.md) |
| Keep an equipment list and get the power budget of each system mode | [Equipment list and power budget](budgets.md) |
| Fly the system modes as the load of a run | [Use the system modes in a run](budgets.md#use-the-system-modes-in-a-run) |
| Give an Eb/N0 table and an attenuation table to a radio link | [Eb/N0 and attenuation tables](power-link-and-data.md#use-an-ebn0-table-and-an-attenuation-table) |
| Write all the budgets to one PDF, Markdown or CSV report | [Export one budget report](budgets.md#export-one-budget-report) |
| Find the temperatures, heater power and radiator heat on the 3D model | [Thermal analysis](thermal.md) |
| Plan a week of operations: images, passes, calibrations | [Plan a week of operations](operations.md#plan-a-week-of-operations) |
| Fly a plan in the simulation and compare it with the plan | [Fly and verify a plan](operations.md#fly-and-verify-a-plan) |
| Export the pass schedule, activities, command schedule, OEM and AEM | [Export operations products](operations.md#export-operations-products) |
| Plan again after a lost pass | [Replan after a lost pass](operations.md#replan-after-a-lost-pass) |
| Find how any number was computed, and where its inputs came from | [Trace a number](trace-a-number.md) |
| See the modules that a scenario builds, their order and links, and where each setting came from | [See the pipeline](see-the-pipeline.md) |
| Stop a run at a time or an event, step it and read its messages and states | [Step and inspect a run](step-and-inspect.md) |
| Run many variations at once | [Monte Carlo](monte-carlo.md) |
| Find when the spacecraft comes down, and how much propellant it needs | [Lifetime and propellant budget](lifetime-and-budget.md) |
| Find the trapped radiation along the orbit, and its dose behind a shield | [Radiation belts](lifetime-and-budget.md#radiation-belts) |
| See the run in 3D | [3D View](3d-view.md) |
| Add flight-software modules, or change the pointing mode during a run | [Choose the modules and pointing modes](flight-software-and-sil.md#choose-the-modules-and-pointing-modes) |
| Export the flight software, or fly your own in C, C++ or Python in the loop | [Flight software and SIL](flight-software-and-sil.md) |
| Send the messages of a run to ground software | [Watch the run in ground software](flight-software-and-sil.md#watch-the-run-in-ground-software) |
| Test your own device firmware, such as a wheel's, the torque rods', the thruster valves', a Sun sensor's, magnetometer's, IMU's or star tracker's, the battery charger's, the heaters' or the data store's | [Test your own firmware](firmware-in-the-loop.md) |
| Build that firmware with your own Makefile or CMake project | [Your own build](firmware-in-the-loop.md#build-with-your-own-makefile-or-cmake-project) |
| Exchange orbits with other tools (CCSDS, TLE) | [Orbit files](orbit-files.md) |
| Manage the reference data, or work offline | [Reference data](reference-data.md) |

---

**Next:** [Run a template](run-a-template.md) ·
[Documentation index](../README.md)
