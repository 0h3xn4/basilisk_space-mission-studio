# Architecture

This page tells how the code of SpaceMissionStudio is organised. The
full design is in the Software Design Document,
[`compliance/docs/SDD.md`](../../compliance/docs/SDD.md).
[`compliance/docs/SDD_components.md`](../../compliance/docs/SDD_components.md)
lists every module. A script writes it, so it is always complete.

## Layers

The tool is one Python package, `spacemissionstudio`, in three layers.
Each layer uses only the layers below it.

```
   gui/ (PySide6 windows)        cli.py (headless commands)
            \                        /
             v                      v
   engine/  simulation service, analyses, data and exchange
            (imports Basilisk only where a simulation is built)
             |
             v
   schema/  the scenario data model and its validation
   config/  named parameters, selectable models, project configuration files
   data/    bundled data files (space weather)
```

`tests/test_import_layers.py` checks this from the source: `schema/` and
`config/` import no layer above them (one exception: `config/__init__.py`
declares the installed plugins' parameters on first use). It also finds
every import cycle, also through an import inside a function: there is
none (audit CQ-04, closed 2026-12-20). When two modules need each other,
move what both need to a lower module. `model3d/part_frames.py`,
`gui/mission_view_payload.py` and `gui/restart.py` are such modules. Or
hand it in: `long_run.run_segmented` gets the service class from the
service, and the `config` package's `__init__` wires the registry and the
models.

Some packages are beside `engine/`, at its level: `model3d/`,
`analyses/`, `thermal/`, `operations/`, `idm/`, the IDM-CIC mapping
modules and `ccsds_files.py`. The GUI and the CLI both call them. They
use `schema/`, `config/` and parts of `engine/` (results, findings, the
device catalogue, the CCSDS messages). The package also contains the
templates (`scenarios/templates/`) and the copy of the User Manual that
the app shows (`help/`).

| Package | What it holds | Needs Basilisk |
|---|---|---|
| `schema/` | The scenario model (`Scenario`, `SpacecraftConfig`, `OrbitIC`, ...) as dataclasses (`scenario.py`, with sections in their own modules: `model.py` the 3D model, `thermal.py`, `budgets.py`, `operations.py`; `base.py` the error and helpers they share), its validation and its warnings with their rules (`findings.py`; `engine.findings` re-exports it), file migrations, the Mission Sequence commands and reference checks, and what the file can hold at each place for the JSON page's completion and help (`fields.py`, with each field's help generated into `field_help.json` by `scripts/build_field_help.py`, and the module attributes each field sets in the templates' builds into `field_usage.json` by `scripts/build_field_usage.py`) | No |
| `engine/` | `service.SimulationService` builds and runs a Basilisk simulation; `long_run` chains runs past 100 days; `mission_engine` runs a Mission Sequence; analyses (lifetime, budgets, Monte Carlo, link budget, formations, constellations); data and exchange (space weather, Earth orientation, kernels, CCSDS, TLE, results, events) | Only the modules that build a simulation, and they import it inside functions |
| `gui/` | The PySide6 application: the shell (navigation rail, areas, top bar, status bar, command registry), the theme package (`gui/theme/`), the editors (the JSON page's code editor among them: `code_editor.py`, `json_positions.py`, `json_assist.py`, `json_refactor.py`; design: [The JSON page as a code editor](json-editor.md)), the Run, Results, Budgets, Timeline and Reports views, the workers that run things in the background | No (it opens without Basilisk; runs need it) |
| `config/` | The registry of named parameters (value, unit, source, limits: `registry.py`, `parameters.py`), the selectable models (`models.py`), and the YAML project configuration files a scenario names in `config_file` (`files.py`; `defaults.yaml` is generated) | No |
| `engine_host.py` | Basilisk in a process of its own for the C++ window (`cpp/`, not in the app yet): it takes a run over its standard input and sends the samples and the results back over its standard output, with no network | Only to run |
| `native.py` | The C++ calculations (`cpp/core`: ray casting, thermal solver, the samples a plot draws), where the installation has their library; else `core()` is None and the numpy code runs, with the same results (decision CPP-7) | No |
| `engine/step_modules.py` | The app's own modules that work in each step of a run, in C++ (`cpp/step_modules`, an extension of Basilisk), where the installation has it; else the Python versions beside each class run, with the same results (decision STEP-1) | Yes |
| `engine/native_modules.py`, `engine/native_orbit_control.py` | For most of these modules: the C++ class under the names and settings of its Python version, which stays beside it for the settings, the plans and the value overrides (decisions STEP-8 and STEP-11) | Yes |
| `gui/native_plots.py` | The plots drawn by the C++ widget of `cpp/plots`, where the installation has its library; else the page of `gui/plot_page.py` draws them (decision CPP-8) | No |
| `gui/native_widgets.py`, `gui/native_view3d.py` | The loader of the C++ widgets' libraries, and **Results › 3D View** drawn by the C++ widget of `cpp/view3d`, where the installation has its library; else the page `gui/assets/mission_view` draws it (decision CPP-9) | No |
| `gui/native_model_view.py` | The figures of the model editor and of the thermal pages drawn by the same library; else Plotly draws them in the page of `gui/model_view_widget.py` (decision CPP-10) | No |
| `gui/theme/native_style.py` | The app's style sheet (`gui/theme/qss.py`) drawn by the C++ style of `cpp/style`, where the installation has its library; else Qt draws it (decision CPP-11) | No |
| `gui/native_pages.py`, `gui/native_numbers.py`, `gui/spacecraft_native_pages.py`, `gui/model_part_form.py` | The C++ pages of `cpp/pages` in this window: the fields under the names that the spacecraft form has for them, where the installation has their library; else the Python section shows (decision CPP-12) | No |
| `cli.py` | The `spacemissionstudio` command, over the same `engine` calls as the GUI | Only for commands that run something |
| `api.py` | The stable Python API for scripts (`load`, `validate`, `run`, `lifetime`, `budget`, `compare`, ...; reference in [`docs/api.md`](../api.md)), over the same `engine` calls | Only for the functions that run something |
| `network.py` | The only way the tool reaches the network: each download a purpose with its only hosts, the offline policy (the user's, an administrator's), the guard on all Python network use that the CLI and GUI turn on, and the network log ([Network use and offline mode](../reference/network.md)). A test fails if another module imports a networking library | No |
| `plugins.py`, `history.py`, `reproduction.py`, `output_provenance.py` | Plugins found by entry point (`spacemissionstudio.models`); a scenario's change history in a `.history.jsonl` file beside it; reproduction bundles (a run's folder that can run itself again); provenance inside output files | No |
| `dependencies.py`, `constants.py`, `logging_setup.py`, `temp_folders.py`, `_offline.py` | The qualified Basilisk version and its check; the physical constants the tool's own calculations use; logging to the terminal and `~/.spacemissionstudio/logs/`; the temporary folders and their clean-up; keeping Basilisk's import-time request off the network | No |
| `legal.py` | Where the licence texts of an installation are, for **Help › Third-Party Licences...** and the **About SpaceMissionStudio** box | No |
| `fsw_export/` | Exports a spacecraft's attitude flight software as a standalone C project | Only to record a run |
| `sil/` | Software in the loop: the transport contract, the session, the runner, the comparison report. In a step, `sil/native.py` has the C++ module of `cpp/sil` at work; `sil/bridge.py` does the same in an installation without it (decision CFS-45) | Only to run |
| `model3d/` | 3D spacecraft models: shapes and `.obj` files, mass properties (and reading them from a file: `mass_import.py`), surface facets, mounted equipment, the stowed configuration, ray casting (`raycast.py`), moving the body frame's origin (`origin.py`), and applying them to a spacecraft | No (numpy only) |
| `analyses/` | Analyses built on the 3D model: the design checks (fields of view, thrusters and plumes, mass budget, launcher envelope), a run's model analyses (disturbance budget, blinding, obstruction, shading, exposure, brightness), the preliminary re-entry estimate, and their records and tables | Only for the device defaults (thrusters, wheels) and the atmosphere table, imported inside functions |
| `thermal/` | The spacecraft thermal analysis: a lumped-parameter (nodal) model built on the 3D model and solved after a run on its recorded states. Design: [Spacecraft thermal analysis](thermal-design.md) | No |
| `operations/` | Mission operations planning: from targets, passes and requests to a time-tagged plan for each spacecraft with no conflicts, flown in the simulation to check it, and the operations products. Design: [Mission operations planning](operations-planning-design.md) | Only to propagate and to fly the plan |
| `idm/` | Reading IDM-CIC models (`.idm` files; IDM-CIC is © CNES) with the tool's own code: the archive, its values, objects, frames and shapes, the power modes (`power.py`) and a team's properties (`properties.py`); it knows nothing of scenarios | No |
| `idm_import.py`, `idm_devices.py`, `idm_properties.py` | Mapping an IDM-CIC model into a spacecraft: the 3D model, mass properties, stowed poses, the power budget and the body frame's origin, re-imports that keep your edits (`idm_import.py`); the sensors and actuators found by name, with their axes, and the thrusters added to the 3D model from their plume cones (`idm_devices.py`); device and battery values from a team's properties (`idm_properties.py`). Design: [IDM-CIC import](idm-cic-integration.md) | No |
| `ccsds_files.py` | CCSDS orbit data message files for a scenario (validate, export, import, a run's OEM), shared by the CLI and the GUI; the messages themselves are `engine/ccsds_odm.py`'s | Only to export an OPM, imported inside a function |
| `plot_categories.py` | How each named result series is shown: title, axis label, unit, column names, display-only unit conversion | No |

Nothing is duplicated between the GUI and the CLI: both call `schema` and
`engine`.

## What a run does

1. The scenario JSON file is read and validated
   (`schema.load_scenario`, `Scenario.validate`). An invalid field raises
   `ScenarioValidationError`, naming it, before anything is built.
2. `SimulationService` builds one Basilisk simulation. It has one
   process and one task at the dynamics step of the scenario. The task
   holds SPICE, the environment models, the spacecraft, its flight
   software and the recorders.
3. The simulation runs in chunks (`run_live`). After each chunk, the GUI
   updates the live plot and looks for **Cancel Run**. Thus a cancel
   stops the run at the next chunk and keeps the results to that time.
4. The recorded messages become a `ResultSet` of `TimeSeries`
   (`engine/results.py`), plus events and warnings.
5. The CLI writes them as CSV files with `provenance.json`; the GUI shows
   them in the Results, Timeline and other areas.

Basilisk's 64-bit nanosecond clock limits one simulation to about 104
days. Thus a run of more than about 100 days is split into segments
(`engine/long_run.py`). Each segment is a new simulation that starts
from the final state of the segment before it.

## Threads and processes

- The GUI thread handles only the interface. Every long operation (a run,
  a Monte Carlo batch, a download) runs in its own worker thread and
  reports through Qt signals.
- In the app, a Monte Carlo batch runs in a child process
  (`gui/monte_carlo_process.py`), because Basilisk's controller must run
  on a process's main thread; with more than one thread it uses a process
  pool from there, each run in its own process. The start-up reading of
  the reference data also runs in a child process
  (`gui/reference_data_process.py`), so the window does not stall.
- Garbage is collected on the GUI thread only (`gui/background_threads.py`,
  SRelD K-44). The app turns Python's automatic collection off at start
  and checks every 20 ms on the GUI thread whether a collection is due. A
  collection in a worker thread destroyed widgets there, and the process
  crashed. A heavy first import off the GUI thread (the start-up
  warm-ups, a run's engine, pandas for a Monte Carlo batch or case) holds
  `background_threads.FIRST_IMPORTS`. plotly reads pandas without
  waiting for an import in progress, so the GUI thread's plots call
  `background_threads.wait_for_pandas()` first.
- Some signals come from a child while Qt deletes it: the model reset
  of an item widget, and `currentChanged` of a tab or stacked widget.
  `widgets.connect_while_alive` connects such a signal and holds the
  method of the owner weakly. The reason: Python's collector can delete
  the child after it cleared the wrapper of the owner (SRelD K-44).

## Where things live

| You want | Look in |
|---|---|
| A scenario field and its meaning | `schema/scenario.py` (each field's comment; after changing one, run `scripts/build_field_help.py` so the JSON page's help follows), and the generated field list [`compliance/docs/ICD_scenario_fields.md`](../../compliance/docs/ICD_scenario_fields.md) |
| How a feature maps to Basilisk modules | `engine/service.py` and `engine/fsw.py` |
| An engineering value an analysis uses (its unit, source and default) | `config/parameters.py`, and the generated `config/defaults.yaml` |
| Scripting the tool from Python | `api.py` and [`docs/api.md`](../api.md) |
| The CLI's commands and exit codes | `cli.py`, and [`compliance/docs/ICD_cli.md`](../../compliance/docs/ICD_cli.md) |
| Every external interface | [`compliance/docs/ICD.md`](../../compliance/docs/ICD.md) |
| Why something is the way it is | [`HISTORY.md`](../../HISTORY.md), the development log |
| What is required, and how it is verified | [`compliance/docs/SRS.md`](../../compliance/docs/SRS.md), [`compliance/docs/SVS.md`](../../compliance/docs/SVS.md) |

## Design rules

- **Basilisk is used, never changed.** Every capability maps to a
  Basilisk module or is the tool's own code, said to be so.
- **Validation before building.** Errors name the field and happen before
  anything runs.
- **Results are never invented.** A data file that does not cover the run
  is refused, not extrapolated.
- **Quaternions are shown as Markley and Crassidis write them** (the
  owner, 2026-12-29, decision VAL-7). Every quaternion that a person sees
  has the vector part first and the scalar part last: q1, q2, q3 and
  "q4 (scalar)". It is the turn from the reference to the body, so that
  `A(q) = (q4² − |v|²) I + 2 v vᵀ − 2 q4 [v×]`. New files, interfaces and
  calculations of this tool use the same order and the product
  `A(p ⊗ q) = A(p) A(q)`.
  - **Basilisk's data stay as they are.** Basilisk writes the scalar part
    first (`qInrtl2Case`, `RigidBodyKinematics`). Reorder at the point
    where a value is shown, with `engine.results.QUATERNION_LABELS` and
    `plot_categories.column_order`. The signs are the same.
  - **Formats that exist keep their order** until the owner approves a
    change. They are the star tracker series q0 to q3, the firmware
    interface, and those that others define (CCSDS, glTF, MuJoCo). Say the
    order beside each one.
- **No network without asking.** See the [FAQ](../faq.md#does-it-need-the-internet).
- **No Python in time-critical features.** SMS must not use Python for any
  time-critical feature (the owner, 2026-12-27, decision NP-1).
  - **What is time-critical.** A feature is time-critical when its result or
    its correct function depends on the time at which code runs. Examples:
    real-time pacing, an exchange with an external program in each step, and a
    step deadline. A heartbeat is time-critical, and so is a link to a program
    that runs on its own clock. A time stamp that goes into a timing result
    (round trip, jitter, late steps) is time-critical too.
  - **What is not.** Setup before a run, file generation, analysis after a
    run, reports and the GUI. The GUI has its own rule ("Never freeze" in
    [`CLAUDE.md`](../../CLAUDE.md)).
  - **What to use.** C++ or C. This can be a Basilisk module, a Basilisk
    extension or a library with a C interface. Generated C is possible too.
    Python can start, configure and read such a part. Python must not be in
    its timed path.
  - **New code.** No change may add Python to a time-critical path. This
    applies to all work, also to work in progress.
  - **Existing code.** It stays as it is until the owner approves its
    migration. This rule gives no order to migrate. Decision NP-2 lists the
    paths that are Python today.
  - **Results stay the same.** A move from Python to C++ or C must not change
    a computed result.

---

**Next:** [Developer guide](README.md) · [Releasing](releasing.md) ·
[Software Design Document](../../compliance/docs/SDD.md)
