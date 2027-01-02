<p align="center">
  <img src="SpaceMissionStudio/docs/images/banner.svg" alt="SpaceMissionStudio: satellite mission analysis, built on the Basilisk astrodynamics framework" width="960">
</p>

# SpaceMissionStudio

[![CI](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/workflows/spacemissionstudio.yml/badge.svg?branch=develop)](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/workflows/spacemissionstudio.yml)
[![Version 2.40.0](https://img.shields.io/badge/version-2.40.0-blue)](https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.40.0)
![Basilisk 2.13.0](https://img.shields.io/badge/Basilisk-2.13.0-informational)
![Licence EUPL-1.2](https://img.shields.io/badge/licence-EUPL--1.2-green)

**Design a satellite mission, fly it on your computer and see what
happens.** SpaceMissionStudio is a free desktop app for Linux and Windows.
You work in forms, not in code. It answers questions such as these:

- When can my ground station speak to the satellite?
- How long does the satellite stay in orbit, and how much fuel does it need?
- Do the battery, the radio link and the temperatures stay within their limits?

[**Download**](#install) · [**Start here**](SpaceMissionStudio/docs/start-here.md) (new to the app) · [**Space basics**](SpaceMissionStudio/docs/space-basics.md) (new to satellites) · [**All documents**](SpaceMissionStudio/docs/README.md)

![The 3D View: a satellite over Egypt with a card of its main values, the ground that its camera sees, and the target in it](SpaceMissionStudio/docs/images/mission_view.png)

| | |
|---|---|
| ![Home: the template cards in groups, and the description of the selected template](SpaceMissionStudio/docs/images/load_scenario_tab.png) **1. Open** one of 57 ready-made missions | ![The Timeline: the ground-station passes and the eclipses of one day](SpaceMissionStudio/docs/images/events_tab.png) **2. Run it** and see each pass and eclipse |
| ![The 3D model editor with a satellite that has blankets, solar arrays and a dish](SpaceMissionStudio/docs/images/model_editor.png) **3. Build** your own spacecraft in 3D | ![The temperatures of a satellite as colours on its 3D model](SpaceMissionStudio/docs/images/thermal_map.png) **4. Analyse** it, for example its temperatures |

## Install

| System | Download | Then |
|---|---|---|
| **Windows** 10 or 11 | [Setup program, version 2.40.0](https://github.com/0h3xn4/basilisk_space-mission-studio/releases/download/spacemissionstudio-v2.40.0/spacemissionstudio-2.40.0-setup.exe) (568 MB) | Double-click it. Windows warns about an unknown publisher: click **More info**, then **Run anyway**. |
| **Linux** x86_64 (Ubuntu 22.04, Debian 12 or newer) | [`.deb` package, version 2.40.0](https://github.com/0h3xn4/basilisk_space-mission-studio/releases/download/spacemissionstudio-v2.40.0/spacemissionstudio_2.40.0_amd64.deb) (609 MB) | Type `sudo apt install ./spacemissionstudio_2.40.0_amd64.deb` |
| Other systems, or Python | The source code | [Install from source](SpaceMissionStudio/docs/getting-started.md#5-path-c-from-source-step-by-step) |

You need no Python and no other program. On the first start, the app asks
to download some data files (about 5 MB), one time. After that, it works
offline.

Do you need more help?
[Getting started](SpaceMissionStudio/docs/getting-started.md) has each
step, and how to check a download.

## Your first mission

1. Start the app. It opens on **Home**.
2. Click the card **22 - Starter: your first LEO satellite**. Then click **Open template**.
3. Click **Run** (`Ctrl+R`). After a few seconds, the **Results** area opens.
4. Open the **Timeline** (`Ctrl+6`). It shows four passes over Berlin.

You flew a satellite for one day. [Start here](SpaceMissionStudio/docs/start-here.md)
tells what to try next.

## What you can do

| Subject | Examples |
|---|---|
| **Orbits** | Perturbations, station keeping, burns and transfers, formations, constellations, orbital lifetime |
| **Spacecraft** | A gallery of satellites, 3D model, sensors and actuators, payloads, pointing and your own attitude controller, power, radio links, thermal analysis, mass and power budgets |
| **Operations** | Ground-station passes, plans of images and downlinks, onboard data |
| **Uncertainty** | Monte Carlo batches, sweeps of a value, requirements with a confidence bound |
| **Software** | Tests of your own flight software and device firmware against the simulation, the telemetry of a run in a ground tool, and a run on the Software Bus of NASA cFS |
| **Data exchange** | CSV, CCSDS orbit files, TLEs, a command line and a Python API |

The [full list](SpaceMissionStudio/README.md#what-you-can-do) has a guide
for each feature. [Known limitations](SpaceMissionStudio/docs/reference/limitations.md)
tells what the app does not do.

## Find what you need

| You want to | Go to |
|---|---|
| Learn the app, step by step | [Start here](SpaceMissionStudio/docs/start-here.md) |
| Do one task | [How-to guides](SpaceMissionStudio/docs/user-manual/README.md) |
| Read everything about the app | [User Manual](SpaceMissionStudio/USER_MANUAL.md), also in the app (`F1`) |
| Understand a word | [Glossary](SpaceMissionStudio/docs/glossary.md) |
| Solve a problem | [Troubleshooting](SpaceMissionStudio/docs/troubleshooting.md), [FAQ](SpaceMissionStudio/docs/faq.md) |
| Report a problem, suggest an idea or get help with a mission | [Use a form](https://github.com/0h3xn4/basilisk_space-mission-studio/issues/new/choose) |
| See what changed | [Changelog](SpaceMissionStudio/CHANGELOG.md) |
| See where the data, methods and code come from | [Sources and credits](SpaceMissionStudio/docs/sources.md) |
| Know what the results are not for | [Disclaimer](SpaceMissionStudio/docs/disclaimer.md) |
| Change the code | [Contributing](SpaceMissionStudio/CONTRIBUTING.md), [Code map](SpaceMissionStudio/spacemissionstudio/README.md) |

## What is in this repository

This repository is a fork of [Basilisk](https://github.com/AVSLab/basilisk),
the astrodynamics framework of the AVS Lab. Basilisk calculates every
number in the app. **The app is in one folder,
[`SpaceMissionStudio/`](SpaceMissionStudio/).** Almost all other folders
are Basilisk's, and you do not need them to use the app.

| Path | What it is |
|---|---|
| [`SpaceMissionStudio/`](SpaceMissionStudio/README.md) | **The app:** its code, tests, documents and installers |
| [`SpaceMissionStudio/docs/`](SpaceMissionStudio/docs/README.md) | The documents of the app |
| [`SpaceMissionStudio/examples/`](SpaceMissionStudio/examples/README.md) | Python scripts that use the app's engine |
| [`.github/`](.github/) | The automatic checks and releases: the app's files start with `spacemissionstudio` |
| `src/`, `examples/`, `docs/`, `supportData/`, `libs/`, `externalTools/`, `benchmarks/`, `LICENSES/` | Basilisk's own files. The app does not use them: it installs Basilisk from PyPI. |

## Status and licence

- **Version:** 2.40.0 ([release](https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.40.0), [changelog](SpaceMissionStudio/CHANGELOG.md)).
- **Platforms:** the Linux `.deb`, the Windows setup program and the wheel. The release workflow builds, installs and runs them ([packaging](SpaceMissionStudio/packaging/README.md)). CI runs the tests on Linux and Windows. macOS is not supported.
- **Licence:** [EUPL-1.2](SpaceMissionStudio/LICENSE) ([German](SpaceMissionStudio/LICENSE.de)) from the release after 2.6.0. Releases 1.0.0 to 2.6.0 stay under the ISC licence.
- **Basilisk** keeps its ISC licence and its copyright holders. The EUPL covers only the work in `SpaceMissionStudio/`. The root [`LICENSE`](LICENSE) is Basilisk's. [`THIRD_PARTY_NOTICES`](SpaceMissionStudio/THIRD_PARTY_NOTICES) lists each bundled component with its licence.
- **AI authorship:** Claude (Anthropic's AI model) wrote the code, the tests and the documentation, through Claude Code. A person reviewed the work, chose what to build and approved each merge.
- **Copyright:** no copyright is claimed in the app's own code, which an AI model wrote. 0h3xn4 publishes it under the EUPL-1.2 as its licensor.
- **Independence:** this is an independent personal project. It is not affiliated with the organisations that its documentation names, and they do not endorse it. Examples are NASA, ESA, the AVS Lab of the University of Colorado Boulder, CNES and The Qt Company.
- **No warranty:** the app is free of charge and has no warranty (EUPL-1.2, Articles 7 and 8). Check its results independently before you use them for a real mission. Read the full [disclaimer](SpaceMissionStudio/docs/disclaimer.md).
- **Sources:** the app stands on the work of many others. [Sources and credits](SpaceMissionStudio/docs/sources.md) names the engine, the data, the methods, the books and the libraries.

---

# Original Basilisk README

The rest of this file is the README of upstream Basilisk
([AVSLab/basilisk](https://github.com/AVSLab/basilisk)) at commit
[`c1bf0d7d6`](https://github.com/AVSLab/basilisk/commit/c1bf0d7d67df7ae5bb74cd008d4c79cc3d106063)
(2026-10-02, the fork point). The last sync, with commit `5a0d0a7bb`
(2026-12-26), did not change it. Here it is unchanged except that its headings are one
level lower. An untouched copy is in
[`docs/upstream/README.upstream.md`](docs/upstream/README.upstream.md).

<details>
<summary><b>Show the Basilisk README</b></summary>

<!-- BEGIN UPSTREAM README -->
## README

### Basilisk

* [Summary of Basilisk](docs/source/index.rst)
* [Release Notes](docs/source/Support/bskReleaseNotes.rst)

#### Installation

Basilisk can be installed in two ways, either from PyPI or by building from
source.

For most users, installing from PyPI is the easiest and fastest way to get
started. Building from source is recommended if you need to link to external
C++ modules or want to customize the build configuration.

##### Install from PyPI

The easiest way to get started with Basilisk is to install the prebuilt wheel
from [PyPI](https://pypi.org/project/bsk/):

```bash
pip install "bsk[all]"
```

This installs the latest stable version with the core Basilisk wheel and all
optional Basilisk component wheels. MuJoCo is included in the core wheel, while
optical navigation is installed through the optional component package. See the
[install](docs/source/Install.rst) docs for supported platforms and additional
details about the wheels.

If you need a smaller installation and do not use optional Basilisk components,
install only the core wheel:

```bash
pip install bsk
```

If you also want the optional Python dependencies used by example scripts, install:

```bash
pip install "bsk[all,examples]"
```

##### Build from Source

If you need to use external C++ modules or want to customize the build, follow
the platform-specific setup instructions:

* [Setup a macOS Development Environment](docs/source/Build/installOnMacOS.rst)

* [Setup a Linux Development Environment](docs/source/Build/installOnLinux.rst)

* [Setup a Windows Development Environment](docs/source/Build/installOnWindows.rst)

See the [Build from Source docs](docs/source/Build.rst) for full details.

##### Containers

Basilisk container images are published to:

* [GHCR](https://ghcr.io/avslab/basilisk)

Published tags follow this policy:

* `v*` (for example `v2.9.0`) and `latest` for release tags

Images are multi-architecture (`linux/amd64`, `linux/arm64`).

Quick start:

```bash
docker pull ghcr.io/avslab/basilisk:latest
docker run --rm ghcr.io/avslab/basilisk:latest
```

For more details, see [container docs](docs/source/Build/containers.rst).

#### Basilisk Development guidelines

* [Contributing](CONTRIBUTING.md)
* [Coding Guidelines](docs/source/Support/Developer/CodingGuidlines.rst)

#### Getting Started

To get started with Basilisk (BSK), several tutorial python files are provided in the installed package.  Within this
web page documentation site, they are listed and discussed in the [integrated example script](docs/source/examples/index.rst) page.

The documentation lists the scenarios in an order that facilitates learning basic BSK features. The python scripts
are stored in the repository under `basilisk/examples`. A good start would be to run `scenarioBasicOrbit.py`.

If you downloaded Basilisk through `pip install "bsk[all]"`, then you can download all examples to the local folder using the command line `bskExamples`.

To play with the tutorials, it is suggested the user makes a copy of these tutorial files, and use the copies in order
to learn, test and experiment. Copy the folder `basilisk/examples` into a
new folder, and change to that directory.
To run the default scenario of `scenarioBasicOrbit`, in the directory of the
copied tutorials, execute the python script: `python scenarioBasicOrbit.py`

Now, when you want to use a tutorial, navigate inside that folder, and edit and execute the *copied* integrated tests.

Any new BSK module development should not occur within the BSK folder as this will be updated rapidly.  Rather,
new FSW algorithm or simulation code modules should be created in a custom folder outside of the BSK directory.
See the [building custom modules](docs/source/Build/buildExtModules.rst) web page
for more information.

To use the standalone 3D Visualization, download the [Vizard](docs/source/Vizard/VizardDownload.rst).
This is in development, but does provide a 3D view of many of the simulation states.

#### Who do I talk to?

Questions and answers are fielded in the project's [Github Discussions](https://github.com/AVSLab/basilisk/discussions).
<!-- END UPSTREAM README -->

</details>
