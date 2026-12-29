# The Python API

`spacemissionstudio.api` is the stable interface for scripts. A script
can load and check a scenario, run it, and compute what the app computes
from it. The API uses the same engine as the app and the command line.
Thus a number from a script is the number that the app shows.

The tests (`tests/test_api.py`) run the examples on this page exactly as
they are written. Thus the examples work with this version.

## Stability

`API_VERSION` is 1.

- Every name in `api.__all__` keeps its name, its arguments and its
  meaning in one API version.
- A change that breaks a script increases the version. The changelog
  lists the change.
- The functions return the engine's own objects (`Scenario`,
  `ResultSet`, `EndOfLife`, `Budget`, ...). Their documented fields are
  part of the API. The fields whose names start with `_` are not.

Without Basilisk, these functions work: `template`, `load`, `validate`,
`assumptions`, `compare`, `design_checks`, `power_budget`,
`pointing_budget` and `budget_report`. The other functions need Basilisk.

## The functions

| Function | Returns | Does |
|---|---|---|
| `template(name)` | `Path` | A shipped template's file, by name |
| `load(path)` | `Scenario` | Reads and validates a scenario file, with its project configuration file |
| `validate(scenario)` | warnings | The pre-run checks (each a `Finding` with its `rule_id`); raises `ScenarioValidationError` when the scenario cannot run |
| `assumptions(scenario=None)` | `{name: value}` | Every named parameter with the value in effect |
| `run(scenario, out_dir=None, allow_scripts=False)` | `ResultSet` | Runs it (its Mission Sequence when it has one); with `out_dir`, writes the CSVs and `provenance.json`; `allow_scripts=True` runs its `script_block` commands (unrestricted Python: only for files you trust) |
| `summary(result)` | `[Figure]` | The headline figures (**Results › Overview**), each with its `trace` |
| `lifetime(scenario, spacecraft=None, result=None, **options)` | `EndOfLife` | The orbital lifetime (End of Life); from the end of `result` when given. Options: `deorbit_perigee_km`, `max_years`, `forecast_percentile`, `drag_coeff`, `propellant_kg` |
| `budget(scenario, spacecraft=None, result=None)` | `Budget` | The delta-V and propellant budget (ESA AD10) |
| `launch_delays(scenario, spacecraft=None, result=None)` | `LaunchDelaySweep` | The budget for launches up to five years late |
| `altitude_trade(scenario, spacecraft=None, altitudes_km=None, result=None)` | `AltitudeTrade` | The sweep at each altitude, against the tank |
| `monte_carlo(scenario, archive_dir, allow_scripts=False, overwrite=False)` | `MonteCarloBatch` | The scenario's Monte Carlo batch, archived with its provenance; raises `MonteCarloError` when it has none; `overwrite=True` replaces an earlier batch in `archive_dir` |
| `monte_carlo_case(scenario, archive_dir, case, out_dir=None, allow_scripts=False)` | `ResultSet` | Case `case` of the batch in `archive_dir` run again as a plain run, with the same draws and seeds, so the same outcomes; its provenance names the batch (`monte_carlo_case`); raises `MonteCarloCaseRefused` when the scenario changed since the batch (both SHA-256 hashes named) or the batch has no such case |
| `compare(a_scenario, a_result, b_scenario, b_result)` | `Comparison` | Two runs side by side (**Results › Compare**) |
| `design_checks(scenario, spacecraft=None, samples=None, base_dir=None)` | `DesignReport` | The 3D model's design checks: field-of-view obstruction, thruster authority and plumes, mass budget, launcher envelope, and their `findings()` |
| `power_budget(scenario, spacecraft=None)` | `PowerBudget` | The static power budget of the spacecraft's `budgets` section per system mode: each mode's items, subsystems, buses and totals (load, with margins, at the source; `None` for unknown), the numbers used with their sources, the findings and `duty_cycle_average()` |
| `pointing_budget(scenario, spacecraft=None)` | `PointingBudget` | The pointing error budget of the spacecraft's `budgets.pointing` section: per requirement the value at its probability, the limit and the margin (radians in `results`, arcsec in `rows()`; `None` for "TBD"), its status, and the contributors that enter it with their share (`term_rows()`) |
| `budget_report(scenario, path, spacecraft=None)` | `Path` | Writes the mass, power, pointing and link budgets of every spacecraft (or of one) to `path`: `.csv`, `.md` or `.pdf` by its ending. A PDF needs PySide6 |
| `model_analyses(scenario, result, spacecraft=None, base_dir=None)` | `RunReport` | A run's model analyses: the disturbance-torque budget, blinding, antenna obstruction, array shading, exposure and brightness; `base_dir` resolves the model's relative mesh paths (default: the scenario file's folder) |
| `reentry(scenario, spacecraft=None, population_density_per_km2=None, base_dir=None)` | `ReentryEstimate` | The preliminary re-entry casualty estimate from the 3D model |
| `thermal(scenario, result, spacecraft=None, cases=None, base_dir=None, size_heaters=True)` | `ThermalAnalysis` | The thermal analysis after a run, for a spacecraft with a `thermal` section: per case the node temperatures, heat flows, the summary against the limits, heaters with their sized power, radiators, limit events and the energy balance |
| `thermal_model(scenario, spacecraft=None, base_dir=None, element_size_m="auto")` | `Generated` | A starting thermal model from the spacecraft's 3D model (one node per part, meshed into elements, and contact conductors; in a model of more than 40 parts, a group of inner parts is one node without a mesh) and the notes on how it was built |
| `thermal_sweep(scenario, result, path, values, spacecraft=None, case="nominal", base_dir=None)` | list of `SweepPoint` | A thermal case at each value of one parameter (`faces[radiator].absorptance`...), with every node's summary |
| `thermal_sensitivity(scenario, result, paths=None, relative=0.1, spacecraft=None, case="nominal", base_dir=None)` | `(rows, notes)` | One-at-a-time sensitivity: each parameter up and down by `relative`, the change of every node's extremes, ranked |
| `thermal_monte_carlo(scenario, result, spacecraft=None, folder=None, base_dir=None)` | `MonteCarloBatch` | The thermal Monte Carlo of `thermal.monte_carlo` (seeded), saved in `folder` for the Monte Carlo view |
| `plan_opportunities(scenario, result=None)` | `Planning` | The geometry and the opportunities of the scenario's `operations` section: target windows, station passes (AOS, LOS, predicted margin), eclipses; from `result` when given, else as `geometry.source` says |
| `plan_schedule(scenario, result=None)` | `Planning` | A plan (`planning.plan`): the activities, the requests not placed with their reasons, the resource profiles, the score and the provenance; the same inputs and seed give the same plan |
| `plan_fly(scenario, plan)` | `ResultSet` | Flies the plan in the simulation, with the plan executor switching pointing and devices; adds the `<spacecraft>.plan.*` series |
| `plan_verify(scenario, plan, result=None)` | `(Verification, ResultSet)` | The plan against the simulation (pointing at each activity's start, geometry, state of charge, memory) and its flags; flies the plan first unless `result` flew it |
| `plan_export(planning, folder, verification=None)` | list of `Path` | Every operations product: passes (CSV, iCalendar), activities (CSV, JSON), the command schedule, pointing predictions, OEM and AEM per spacecraft, the report |
| `plan_load(path)` | `Plan` | A plan file (`spacemissionstudio-plan` JSON) |
| `plan_replan(scenario, plan, from_utc, events=None, result=None)` | `Planning` | Plans again from `from_utc`: activities started before it are kept, the `what_if` events (or `events`) applied |
| `plan_robustness(scenario, plan, runs=20, seed=0, result=None, **settings)` | `(draws, MonteCarloBatch)` | A seeded robustness batch: lost passes, link margin offset, slew time factor, initial state of charge |
| `plan_compare(a, b)` | `dict` | Two plans side by side: the requests each holds, and per spacecraft the activities, contact time, lowest state of charge and data lost |
| `record(scenario, analysis, spacecraft=None, result=None)` | `dict` | A lifetime's, budget's, sweep's, trade's, design report's, model analyses' or re-entry estimate's JSON record, as `--out` writes it; `result` is the run the analysis took its inputs from |
| `ground_link_description(scenario, base_dir=None, programs=None)` | list of `Description` | The packets that a run sends over the [ground link](models/ground-link.md), for each spacecraft: `packets`, their `values`, units and limits, and `commands`. `programs` (`{spacecraft: program}`) adds the commands that a flight software program takes |
| `ground_link_files(scenario, folder, ground_link=None, base_dir=None, programs=None, tool=None)` | list of `Path` | Writes the files that a ground tool needs: for each spacecraft an XTCE 1.2 file and a page of text. `tool` (`"yamcs"`, `"ait"` or that of a plugin) adds the files of that tool |
| `cfs_status(cfs=None)` | `CfsStatus` | Whether the cFS on this computer answers, its version, its count of apps, and the time that an answer takes |
| `cfs_description(scenario, spacecraft=None, base_dir=None)` | `FlightSoftware` | What a run has for [cFS](models/cfs.md): `ports`, `parameters`, `modes`, `wheels` and `devices`, with their numbers |
| `cfs_files(scenario, folder, spacecraft=None, base_dir=None)` | `list[Path]` | Writes the [files for a cFS](models/cfs.md#files-for-the-cfs): message IDs and structures in C, an entry for its schedule, XTCE, the commands and the parameters |
| `cfs_send(command, *arguments, cfs=None)` | `None` | Sends one command to cFS, for example `cfs_send("SET_WHEEL_AVAILABLE", 1, 0)` |
| `cfs_start_plan(cfs=None)` | `None` | During a run, cFS loads and starts the [stored commands of its plan](models/cfs.md#a-plan-as-stored-commands) |
| `write(path, data)` | `Path` | Writes a record as JSON |

## Load, check and run

```python
from spacemissionstudio import api

scenario = api.load(api.template("22_starter_first_leo_satellite"))
for warning in api.validate(scenario):
    print(warning.rule_id, warning)

scenario.sim_settings.duration_days = 0.05  # [day] a short run for the example
result = api.run(scenario, out_dir="starter_results")
for figure in api.summary(result):
    print(f"{figure.label}: {figure.text()} {figure.unit}")
print(result.provenance.scenario_sha256)
```

`out_dir` holds one CSV file for each series and `provenance.json`. The
CSV files use SI units and elapsed TDB seconds from the epoch.
`spacemissionstudio run --out-dir` writes the same files.

`api.run(scenario, ground_link=LinkSettings(port=10015))` sends the
telemetry of the run to a ground tool on this computer
([The ground link](models/ground-link.md)). `LinkSettings` comes from
`spacemissionstudio.ground_link.session`. The run waits up to 60 s for the
ground tool (`wait_s`). When none connects, it raises `GroundLinkError`.
`result.ground_link` then has the count of the packets.

`LinkSettings(commands=True)` lets the ground tool send commands. The
`record` of each `LinkReport` in `result.ground_link` has those that acted,
and `LinkSettings(port=None, repeat=((spacecraft, record),))` gives the same
run again.

`api.run(scenario, cfs=CfsLink())` flies with a NASA cFS that you started on
this computer ([cFS on the Software Bus](models/cfs.md)). `CfsLink` comes from
`spacemissionstudio.cfs.session`. The run goes at real time. With `pace=False`
and `wait_for=0x0A12`, each step waits for this message of cFS instead.
`result.cfs` then has the report of the link.

`result.lineage` tells what made each series: `{series name:
SeriesLineage}` (`engine/lineage.py`). A lineage names its producer:
`basilisk_message`, `python_post` or `sms_module`. It also names the
module class and its ModelTag, the message and field, the task and
priority, and the recorder's interval. It gives the frame, the unit, the
scenario fields and parameters that configure it, and its model page.
`lineage.for_result(result, scenario)` gives the same for a result that
you read from disk.

`point_trace.at(result, name, column, index=k)` gives the trace of one
value of a series (`engine/point_trace.py`). Use `time_s=t` for a time
between two samples. An osculating or mean element is computed again
from the recorded state. Any other value is its sample, with its
lineage.

## Change an assumption

A project configuration file sets the parameters
([Change a parameter](user-manual/project-configuration.md)). A script can
read the values in effect:

```python
from spacemissionstudio import api

values = api.assumptions(api.load(api.template("22_starter_first_leo_satellite")))
print(values["lifetime.zero_debris_years"], values["propellant_budget.residual_fraction"])
```

## Analyses and their records

```python
from spacemissionstudio import api

scenario = api.load(api.template("22_starter_first_leo_satellite"))
scenario.space_weather.atmosphere_model = "exponential"  # fast for the example; the default is NRLMSISE-00
end = api.lifetime(scenario, max_years=5.0)
print(end.lifetime.reentered, end.lifetime.lifetime_years)
trace = end.traces["lifetime"]
print(trace.equation, [(q.name, q.value, q.unit, q.source) for q in trace.inputs])
api.write("lifetime.json", api.record(scenario, end))
```

The record is the same file that `spacemissionstudio lifetime --out`
writes. It holds these items:

- the inputs;
- the model and its rules;
- the results, each with how it was computed;
- the decay curve;
- the warnings;
- the provenance.

The other analyses:

| Call | Needs | Gives |
|---|---|---|
| `api.design_checks(scenario)` | No run, no Basilisk | A `DesignReport` for the 3D model of the first spacecraft. Its `fov`, `authority`, `plumes`, `mass` and `launcher` hold the results of each check. `findings()` gives what the **Problems** panel lists. `api.record(scenario, report)` gives the record that `spacemissionstudio check-design --out` writes |
| `api.power_budget(scenario)` | No run, no Basilisk | The static power budget of the `budgets` section of the first spacecraft (the equipment list and the system modes). For each mode: the load, the load with the margins and the power at the source, with `None` where a number is unknown. `findings` tells what is unknown and why. The numbers are the same as `spacemissionstudio budgets` prints |
| `api.model_analyses(scenario, result)` | The run that `api.run` returned | The model analyses of the run (set in the `model_analyses` of the spacecraft). `api.record` gives the record that `spacemissionstudio model-analyses --out` writes |
| `api.reentry(scenario, population_density_per_km2=...)` | No run | The preliminary re-entry estimate. `api.record` gives the record that `spacemissionstudio reentry --out` writes |

Give `base_dir` (the folder of the scenario file) to `api.design_checks`
when the 3D model reads mesh files by a relative path.

Each analysis page of the app gives its own numbers as a script that
uses these calls: **Copy as script** on the page
([Scenario scripts](user-manual/scripts.md#copy-an-analysis-as-a-script)).

## Compare two runs

```python
from spacemissionstudio import api

scenario = api.load(api.template("22_starter_first_leo_satellite"))
scenario.sim_settings.duration_days = 0.02  # [day]
first = api.run(scenario)
heavier = api.load(api.template("22_starter_first_leo_satellite"))
heavier.sim_settings.duration_days = 0.02  # [day]
heavier.spacecraft[0].dry_mass_kg += 10.0  # [kg]
second = api.run(heavier)
comparison = api.compare(scenario, first, heavier, second)
for path, a, b in comparison.scenario:
    print(path, a, "->", b)
api.write("comparison.json", comparison.to_dict())
```

The command line does the same for the runs in the run store:

1. `spacemissionstudio run scenario.json --save`
2. `spacemissionstudio runs`
3. `spacemissionstudio compare 1 2 --out comparison.json`

---

**See also:** [Use the command line](user-manual/command-line.md) ·
[Documentation index](README.md)
