# Python examples

Short scripts that use SpaceMissionStudio from Python, without the GUI.
Each script shows one part of the tool and prints what it found.
`tests/test_examples.py` runs each script, so the scripts stay correct.

## Run them

1. Install SpaceMissionStudio ([Getting started](../docs/getting-started.md)).
2. Activate its environment.
3. Go to the `SpaceMissionStudio` folder.
4. Type one of the commands below. Each script also takes `--help`.

```bash
python3 examples/build_a_scenario.py my_first_mission.json
python3 examples/build_a_scenario.py my_satellite.json --hardware
spacemissionstudio run my_first_mission.json --out-dir out    # or open it in the GUI
python3 examples/run_a_template.py 23
python3 examples/hohmann_transfer.py --from-km 550 --to-km 700
python3 examples/altitude_lifetime_sweep.py --altitudes 400,450,500,550
python3 examples/monte_carlo_spread.py --runs 20 --archive mc_out
```

| Script | Shows | Needs Basilisk | Time |
|---|---|---|---|
| [`build_a_scenario.py`](build_a_scenario.py) | A scenario made from the schema's dataclasses: an orbit, a spacecraft, a ground station. The script validates it, saves it as JSON and prints the summary of **Scenario › Overview**. With `--hardware`, the spacecraft is the 150 kg microsatellite preset with its sensors, wheels, torque rods and power, in full attitude. | No | 1 s |
| [`run_a_template.py`](run_a_template.py) | A run of a template (or of your own file), and its results: time series, events (passes, eclipses), CSV export | Yes | 5 to 10 s |
| [`hohmann_transfer.py`](hohmann_transfer.py) | A Mission Sequence in code: burn, coast to apoapsis, burn again. The script compares the result with the textbook Hohmann transfer. | Yes | 5 s |
| [`altitude_lifetime_sweep.py`](altitude_lifetime_sweep.py) | A parameter sweep: the orbital lifetime at several altitudes, with real solar activity, against the 5-year disposal rule (in the app: **Orbit › Lifetime and disposal**, **Lifetime against altitude**) | Yes | About a minute |
| [`monte_carlo_spread.py`](monte_carlo_spread.py) | The Monte Carlo batch of template 25, and its summary: the spread along, across and out of the orbit, day by day (as in **Results › Monte Carlo**) | Yes | 2 to 3 minutes |

The times are from a 4-core Linux computer. A slower computer needs more
time.

## What you see

Each script first prints a line `INFO ... Logging to ...`. This line is
normal. The scripts that run Basilisk also give two notes, because
the templates are in 2030. The space weather uses NASA MSFC's
prediction, and the Earth orientation is predicted. Your values can differ in
the last digit.

**`build_a_scenario.py my_first_mission.json`** prints the summary and
saves the file:

```text
My first mission
  Spacecraft: 1
  Duration: 1 d
  Gravity: Degree-80 Earth + Sun/Moon
  Orbit: SSO 97.59 deg, 550 km alt
  ...
  Ground stations: berlin-gs
    berlin-gs: 5 passes, first at 10 min 30 s for 7 min 30 s (peak 67 deg)
Saved my_first_mission.json
```

**`run_a_template.py 22`** prints the first and the last value of each
series, then the events:

```text
event: pass over berlin-gs (my-sat) 10.2-18.2 min
event: eclipse (umbra) (my-sat) 23.0-58.0 min
...
my-sat: distance from Earth's centre 6920.4-6928.5 km
```

With `23`, it also prints the two reports of the Mission Sequence:
`report 'Pass start' at 10.4 min` and `report 'Pass end' at 18.2 min`.

**`hohmann_transfer.py --from-km 550 --to-km 700`**:

```text
Textbook: burns of 40.51 and 40.29 m/s, 48.6 min apart
 At apoapsis: t =   48.7 min, altitude 700.0 km
         End: t =  147.3 min, altitude 700.0 km
Final orbit: altitude 699.69 to 700.31 km (target 700 km)
```

**`altitude_lifetime_sweep.py --altitudes 400,450,500,550`**:

```text
 altitude      lifetime  within 5 years?
   400 km       2.68 yr  yes
   450 km       4.38 yr  yes
   500 km       6.85 yr  no
   550 km      17.29 yr  no
```

**`monte_carlo_spread.py --runs 20 --archive mc_out`**. The values are
random but repeatable:

```text
20 runs; drag coefficients drawn between 2.21 and 2.99
day  1.00: 1-sigma   150.1 km along track,  1.03 km radial,  0.70 km cross-track
day  2.00: 1-sigma   298.2 km along track,  1.32 km radial,  1.37 km cross-track
day  3.00: 1-sigma   446.7 km along track,  0.78 km radial,  2.00 km cross-track
```

## Where things are

The five scripts use the same few entry points:

| To | Use |
|---|---|
| Describe a mission | `spacemissionstudio.schema.scenario`: `Scenario`, `SpacecraftConfig`, `OrbitIC`, `GroundStationConfig` and the other records |
| Read or write a scenario file | `spacemissionstudio.schema.load_scenario(path)`, `Scenario.save(path)`, `Scenario.validate()` |
| Plan an orbit | `spacemissionstudio.engine.orbit_design`: Sun-synchronous inclination, RAAN for a local time, GEO elements |
| Run it | `spacemissionstudio.engine.service.SimulationService(scenario).run()`. With a Mission Sequence: `engine.mission_engine.MissionEngine(scenario, service=...).run()` |
| Read the results | `ResultSet.series[name]`, a `TimeSeries` with `time_s`, `data`, `columns`, `units`; `ResultSet.export_csv(folder)` |
| List the events | `spacemissionstudio.engine.events.extract_events(result)` |
| Summarize a scenario | `spacemissionstudio.engine.scenario_explainer.explain(scenario)` (**Scenario › Overview**) |
| Estimate the lifetime | `spacemissionstudio.engine.lifetime.spacecraft_lifetime(scenario, name)` (**Orbit › Lifetime and disposal**) |
| Run a Monte Carlo batch | `spacemissionstudio.engine.monte_carlo.run_monte_carlo(scenario, scenario.monte_carlo, folder)`. Read the results with `spacemissionstudio.engine.monte_carlo_results.load(folder)`. |
| Use a stable interface for the whole tool | `spacemissionstudio.api`: for example `load`, `validate`, `run`, `lifetime`, `budget`, `power_budget`, `pointing_budget`, `monte_carlo`, `design_checks`, `thermal`, `plan_schedule`, `reentry` ([reference](../docs/api.md)). The scripts above use the engine modules directly. |

Series names are `<spacecraft>.<quantity>` (`my-sat.position_N`) or
`<station>.access_to_<spacecraft>.<quantity>`. The plot list of
**Results › Plots** shows the same names when you put the pointer on an
entry. **Search plots** finds them. Positions are in metres, in the
inertial frame (`_N`). Times are in seconds from the epoch of the
scenario.

---

**Next:** [Use the command line](../docs/user-manual/command-line.md) ·
[Template catalog](../spacemissionstudio/scenarios/templates/README.md) ·
[Documentation index](../docs/README.md)
