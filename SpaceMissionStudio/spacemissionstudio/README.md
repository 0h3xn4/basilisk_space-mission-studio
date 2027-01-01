# Code map

This folder is the Python package of the app. Use this page to find the
code of a feature. [Architecture](../docs/developer/architecture.md)
tells how the parts work together.

**The main idea:** a scenario file goes into `schema/`, `engine/` runs it
in Basilisk, and `gui/` or the command line shows the results. The app
and the command line use the same engine.

## Start with these files

| To understand | Read |
|---|---|
| What a scenario can hold | [`schema/scenario.py`](schema/scenario.py) |
| How a run is built in Basilisk | [`engine/service.py`](engine/service.py) |
| What a run gives back | [`engine/results.py`](engine/results.py) |
| How the window is made | [`gui/main_window.py`](gui/main_window.py), [`gui/shell.py`](gui/shell.py) |
| The smallest use of the engine from Python | [`examples/run_a_template.py`](../examples/run_a_template.py) |

## The folders

| Folder | What it holds |
|---|---|
| [`schema/`](schema/) | The scenario: its data, its checks, and the update of older files |
| [`engine/`](engine/) | The simulation in Basilisk, the results, and most analyses: lifetime, link, Monte Carlo, orbit files |
| [`gui/`](gui/) | The desktop app. The colours, the type and the icons are in [`gui/theme/`](gui/theme/). |
| [`commands/`](commands/) | The commands of the command line, in groups. `cli.py` brings them together. |
| [`config/`](config/) | The named parameters with their units and sources, and the project configuration files |
| [`scenarios/`](scenarios/) | The [templates](scenarios/templates/README.md) and their order on **Home** |
| [`model3d/`](model3d/) | The 3D model of a spacecraft and its mass properties |
| [`analyses/`](analyses/) | The design checks and the analyses that use the 3D model |
| [`thermal/`](thermal/) | The thermal model and its solver |
| [`payloads/`](payloads/) | What the payloads of a scenario give, from their design and along a run |
| [`operations/`](operations/) | The planner of images, passes and calibrations |
| [`fsw_export/`](fsw_export/) | The export of the flight software as a C project |
| [`sil/`](sil/) | Software in the loop: your flight software against the simulation |
| [`fil/`](fil/) | Firmware in the loop: your device firmware against a simulated device |
| [`ground_link/`](ground_link/) | The ground link: a run's packets and their description for a ground tool |
| [`cfs/`](cfs/) | The link to NASA cFS: a run's flight software on its Software Bus |
| [`idm/`](idm/) | The reader of IDM-CIC models |
| [`data/`](data/) | Data files that come with the app: gravity, radiation, space weather |
| [`help/`](help/) | A copy of the User Manual for the app. A script writes it: change [`USER_MANUAL.md`](../USER_MANUAL.md) instead. |

## Single files

| File | What it does |
|---|---|
| [`cli.py`](cli.py) | The `spacemissionstudio` command |
| [`api.py`](api.py) | The stable Python API ([reference](../docs/api.md)) |
| [`network.py`](network.py) | The only code that can use the network |
| [`number_locale.py`](number_locale.py) | Keeps the decimal point in compiled code on a system with a decimal comma |
| [`plugins.py`](plugins.py) | Models and rules that an organization adds |
| [`dependencies.py`](dependencies.py) | The version of Basilisk that the app is verified with |
| [`native.py`](native.py), [`engine_host.py`](engine_host.py) | The link to the parts in C++ ([`cpp/`](../cpp/README.md)) |
| [`page_values.py`](page_values.py), [`form_fields.py`](form_fields.py) | What a form shows beside the scenario's own values, and the values back from it |

The first lines of each file tell what the file does.
[Architecture](../docs/developer/architecture.md#layers) describes the
other files.

---

**Next:** [Architecture](../docs/developer/architecture.md) ·
[Tests](../tests/README.md) ·
[Contributing](../CONTRIBUTING.md)
