# SpaceMissionStudio

[![CI](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/workflows/spacemissionstudio.yml/badge.svg?branch=develop)](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/workflows/spacemissionstudio.yml)
![Version 2.40.0](https://img.shields.io/badge/version-2.40.0-blue)
![Basilisk 2.13.0](https://img.shields.io/badge/Basilisk-2.13.0-informational)
![Licence EUPL-1.2](https://img.shields.io/badge/licence-EUPL--1.2-green)

SpaceMissionStudio is a desktop app for satellite mission analysis. You
design a mission in forms, run it and read the results, without code.
[Basilisk](https://avslab.github.io/basilisk/), the astrodynamics
framework of the AVS Lab (University of Colorado Boulder), calculates
every number. SpaceMissionStudio adds the windows, the scenario files,
the plots, the checks and the analyses.

**New here?** Read [Start here](docs/start-here.md). New to satellites
too? Read [Space basics](docs/space-basics.md) first.

![The 3D View of template 35: a satellite over Egypt, the ground that its camera sees, and the target in it](docs/images/mission_view.png)

## Install

| System | Get | Install |
|---|---|---|
| Windows 10 or 11, x86_64 | `spacemissionstudio-<version>-setup.exe` from the [releases page](https://github.com/0h3xn4/basilisk_space-mission-studio/releases) | Double-click it |
| Linux x86_64 | The `.deb` from the [releases page](https://github.com/0h3xn4/basilisk_space-mission-studio/releases) | `sudo apt install ./spacemissionstudio_<version>_amd64.deb` |
| From source, Python 3.14 | A clone of this repository | The commands below |

The installers contain Python 3.14, Basilisk 2.13.0 and most of the
reference data. On the first start, the app asks to download, one time,
the files whose licence does not let us pass them on (see
[Getting started](docs/getting-started.md)).

To install from source on Linux, use these commands. For Windows, and
for each step, see [Getting started](docs/getting-started.md).

```bash
git clone https://github.com/0h3xn4/basilisk_space-mission-studio.git
cd basilisk_space-mission-studio/SpaceMissionStudio
python3 -m venv .venv
source .venv/bin/activate
pip install -c packaging/constraints.txt "bsk[all]==2.13.0" -e ".[gui]"
spacemissionstudio kernels-status
spacemissionstudio earth-orientation --fetch
spacemissionstudio gui
```

`kernels-status` and `earth-orientation --fetch` download the reference
data one time. If a command says that Basilisk is not installed, activate
the environment and type `pip install -c packaging/constraints.txt "bsk[all]==2.13.0"`.
`-c packaging/constraints.txt` installs the versions that the tests use.

## Your first mission

1. Start the app. It opens on **Home**.
2. Click the card **22 - Starter: your first LEO satellite**. Then click **Open template**.
3. Click **Run** (`Ctrl+R`). After a few seconds, the **Results** area opens.
4. Open the **Timeline** (`Ctrl+6`). It shows four passes over Berlin.

The next steps are in [Run a template](docs/user-manual/run-a-template.md).

## What you can do

| Area | What | How-to |
|---|---|---|
| Scenarios | A scenario is a JSON file. Edit it in forms, or as text with completion and quick fixes. Start from 58 templates. | [Build your own scenario](docs/user-manual/build-your-own-scenario.md) |
| Orbits | Detailed gravity of the Earth, the Moon, Mars, Venus, Mercury and Jupiter. The Sun and the Moon, drag from real space weather, solar pressure, the Earth's albedo and infrared. Runs of up to about 10 years. | [Orbit keeping and formations](docs/user-manual/orbit-keeping-and-formations.md) |
| Orbit keeping | LEO and GEO station keeping, formations, Walker constellations | [Orbit keeping and formations](docs/user-manual/orbit-keeping-and-formations.md) |
| Maneuvers | Burns, Lambert transfers, reports and conditions in a Mission Sequence | [Mission Sequence](docs/user-manual/mission-sequence.md) |
| Attitude | Pointing modes, star trackers, IMUs, sun sensors, magnetometers, reaction wheels, thrusters, torque rods, navigation errors, flexible arrays. Attitude controllers to choose, to design without code or to write in C, and a test that compares them | [Attitude and hardware](docs/user-manual/attitude-and-hardware.md) |
| Power, link, data | Battery, power modes that change the load of a run, radio link margin with Eb/N0 and attenuation tables, onboard data and downlink | [Power, link and data](docs/user-manual/power-link-and-data.md) |
| Budgets | Equipment list, power, mass, pointing error and propellant budgets; one report as PDF, Markdown or CSV | [Budgets](docs/user-manual/budgets.md) |
| Lifetime | Orbital lifetime, deorbit, an ESA AD10-style propellant budget | [Lifetime and propellant](docs/user-manual/lifetime-and-budget.md) |
| Radiation | The trapped protons and electrons along the orbit, and their dose behind an aluminium shield | [Radiation belts](docs/user-manual/lifetime-and-budget.md#radiation-belts) |
| Satellites | A gallery with the satellites of all templates and the ones that you save yourself, for a new spacecraft or in place of another one | [Satellite gallery](docs/user-manual/satellite-gallery.md) |
| 3D model | The spacecraft from shapes, `.obj` meshes or an IDM-CIC model, with its mass properties and equipment | [3D model](docs/user-manual/3d-model.md), [IDM-CIC](docs/user-manual/idm-cic.md) |
| Design checks | Fields of view, thrusters, mass budget, launcher fit; disturbance torques, blinding, shading, re-entry | [Model analyses](docs/user-manual/model-analyses.md) |
| Thermal | A thermal model on the 3D model: hot, cold and nominal cases, ray-traced radiation with arrays that turn, sweeps, a thermal Monte Carlo | [Thermal analysis](docs/user-manual/thermal.md) |
| Payloads | What a camera, a radar, an altimeter, a signal receiver or a broadband antenna delivers, with its data, power and heat; the ground that it sees | [Payloads](docs/models/payloads.md) |
| Operations | Plans of images, calibrations and passes within the battery, the memory and the slews | [Operations planning](docs/user-manual/operations.md) |
| Monte Carlo | Many runs with dispersed inputs, statistics, requirements with a confidence bound | [Monte Carlo](docs/user-manual/monte-carlo.md) |
| Results | Plots, the Timeline, the 3D View, run comparison, CSV, PNG and SVG; provenance on every output | [Read the results](docs/user-manual/read-the-results.md) |
| Transparency | **Show calculation** beside a number, parameters in a project file, a change history, plugins | [Change a parameter](docs/user-manual/project-configuration.md) |
| Exchange | CCSDS OPM, OMM and OEM files, TLEs, IDM-CIC models (read only) | [Orbit files](docs/user-manual/orbit-files.md) |
| Flight software | Export as a C project, with starters for your own software in C, C++ and Python, or let the app write a complete one in C to change. Software-in-the-loop tests with one or more spacecraft and in Monte Carlo batches | [Flight software and SIL](docs/user-manual/flight-software-and-sil.md) |
| Ground link | The telemetry of a run in a ground tool on the same computer, for example Yamcs, and commands from it to the run (from the installers only) | [Ground link](docs/user-manual/ground-link.md) |
| NASA cFS | The flight software of a run on the Software Bus of a cFS that you built and started on the same Linux computer (from the installers only) | [Connect a run to NASA cFS](docs/user-manual/cfs.md) |
| Firmware | Tests of your own device firmware against the simulation, built by the app or by your own Makefile or CMake project | [Firmware in the loop](docs/user-manual/firmware-in-the-loop.md) |
| Automation | A command line for every analysis, and a Python API | [Command line](docs/user-manual/command-line.md), [Python API](docs/api.md) |
| Offline | Nothing downloads without your consent. The app sends no data about its use. | [Reference data](docs/user-manual/reference-data.md) |

[Capabilities and verification](docs/reference/capabilities.md) gives
the Basilisk module of each feature.

**Can I trust the results?** [Validation against other programs](docs/validation.md)
compares the app with GMAT, Orekit, Tudat and other established programs.
It shows each difference, the faults that the comparison found, and what
could not be compared. The [disclaimer](docs/disclaimer.md) applies.

## Requirements

| | |
|---|---|
| System | Linux x86_64 or aarch64 with glibc 2.34 or newer; Windows 10 or 11, x86_64 |
| Python | None for the installers. From source: Python 3.14 |
| Basilisk | 2.13.0, in the installers or from PyPI (`bsk`) |
| Disk | About 1.7 GB with the reference data |
| Internet | None for the installers. From source: one time, to install and to get the reference data |

Linux on ARM (aarch64) has no installer: install from source. The
installers and the install scripts are in [`packaging/`](packaging/README.md).

## Where to go next

| To | Read |
|---|---|
| Learn the app, step by step | [Start here](docs/start-here.md) |
| Install, step by step | [Getting started](docs/getting-started.md) |
| Do a task | [How-to guides](docs/user-manual/README.md) |
| Read everything about the app | [User Manual](USER_MANUAL.md), also in the app (**Help**, `F1`) |
| Learn from examples | [Template catalog](spacemissionstudio/scenarios/templates/README.md), [Python examples](examples/README.md) |
| Solve a problem | [Troubleshooting](docs/troubleshooting.md), [FAQ](docs/faq.md) |
| Find a term | [Glossary](docs/glossary.md) |
| See all documents | [Documentation index](docs/README.md) |
| Read or print a document as a PDF | [PDF editions](docs/pdf/README.md): 22 PDFs, from the User Manual to the ECSS documents |

## What is in this folder

| Path | What it holds |
|---|---|
| [`docs/`](docs/README.md) | The documents, in groups |
| [`examples/`](examples/README.md) | Python scripts that use the engine |
| [`spacemissionstudio/`](spacemissionstudio/README.md) | The code of the app |
| [`tests/`](tests/README.md) | The tests |
| [`cpp/`](cpp/README.md) | The parts in C++ |
| [`scripts/`](scripts/README.md) | Tools for developers: generated files, screenshots, measurements |
| [`packaging/`](packaging/README.md) | The installers, the install scripts and the release tools |
| [`compliance/`](compliance/README.md) | The ECSS and CCSDS records |
| [`changes/`](changes/README.md) | The records of the next release, one file for each change |
| [`CHANGELOG.md`](CHANGELOG.md) | What changed in each release |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | How to propose a change |
| [`BACKLOG.md`](BACKLOG.md), [`HISTORY.md`](HISTORY.md) | The planned work, and the development log |
| [`CLAUDE.md`](CLAUDE.md) | The rules for the AI model that writes the code |

## Status and licence

- **Version:** 2.40.0 ([release](https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.40.0), [changelog](CHANGELOG.md)). The scenario format is version 49. Version 2.37.0 and older cannot open it. A spacecraft's budgets section is at its own version 4, which 2.33.0 and older cannot open. A thermal model has its own section version, 1 to 12, set by the options that it uses. The [ICD](compliance/docs/ICD.md) says what each version adds and which release opens it.
- **Platforms:** the Linux `.deb`, the Windows setup program and the wheel. The release workflow builds, installs and runs the two installers offline ([`packaging/README.md`](packaging/README.md)). CI runs the tests on Linux and Windows. macOS is not supported.
- **Licence:** the European Union Public Licence v. 1.2 (EUPL-1.2, [`LICENSE`](LICENSE), German text [`LICENSE.de`](LICENSE.de)), from the release after 2.6.0. Releases 1.0.0 to 2.6.0 stay under the ISC licence.
- **Basilisk** keeps its ISC licence and its copyright holders. The EUPL covers only the work in `SpaceMissionStudio/`. [`THIRD_PARTY_NOTICES`](THIRD_PARTY_NOTICES) lists each bundled component with its licence.
- **AI authorship:** Claude (Anthropic's AI model) wrote the code, the tests, the documentation, [`HISTORY.md`](HISTORY.md) and the commits, through Claude Code. A person reviewed the work, chose what to build and approved each merge. The person did not write the code or the text.
- **Copyright:** no copyright is claimed in the app's own code, which an AI model wrote. 0h3xn4 publishes it under the EUPL-1.2 as its licensor.
- **Independence:** this is an independent personal project. It is not affiliated with the organisations that its documentation names, and they do not endorse it. Examples are NASA, ESA, the AVS Lab of the University of Colorado Boulder, CNES and The Qt Company.
- **No warranty:** the app is free of charge and has no warranty (EUPL-1.2, Articles 7 and 8). Check its results independently before you use them for a real mission. Read the full [disclaimer](docs/disclaimer.md).
- **Sources:** [Sources and credits](docs/sources.md) names the engine, the data, the methods, the books and the libraries of others that the app uses.
- **Known gaps:** [Known limitations](docs/reference/limitations.md).
- **Standards:** the ECSS and CCSDS records are in [`compliance/`](compliance/README.md). They are the project's own records, not a certification.

## Related tools

| Tool | Relation |
|---|---|
| [Basilisk](https://github.com/AVSLab/basilisk) | The simulation engine. This repository is a fork of it. |
| [GMAT](https://sourceforge.net/projects/gmat/) | NASA's mission analysis tool. The tests use it as a reference: time scales, propagation, CCSDS files. |
| Other established programs | [Validation against other programs](docs/validation.md#the-outside-programs) names each one, and what it checks. |

A run can send its telemetry to a ground tool and take its commands
([See a run in a ground tool](docs/user-manual/ground-link.md)). Its flight
software can work on the Software Bus of NASA cFS
([Connect a run to NASA cFS](docs/user-manual/cfs.md)). With other
mission tools, SpaceMissionStudio exchanges data through files:
[Tips](docs/tips.md#files-the-app-reads-and-writes) lists them.

---

**Next:** [Getting started](docs/getting-started.md) ·
[Documentation index](docs/README.md)
