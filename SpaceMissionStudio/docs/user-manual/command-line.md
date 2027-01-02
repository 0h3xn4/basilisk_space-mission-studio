# Use the command line

Check, run and analyse scenarios without the GUI: for scripts, batch
jobs and CI. Each command uses the same engine as the app.

| Command | Shows |
|---|---|
| `spacemissionstudio --help` | The list of commands |
| `spacemissionstudio <command> --help` | The options of one command |
| `spacemissionstudio --version` | The versions of SpaceMissionStudio, Basilisk and Python |

A command that fails exits with a status that is not zero
([Exit codes](#exit-codes)). It prints `ERROR:` or `INVALID:` with the
reason.

## Contents

- [Check and run](#check-and-run)
- [Analyse](#analyse)
- [Build scenarios](#build-scenarios)
- [3D models](#3d-models)
- [Ground link](#ground-link)
- [A run on the Software Bus of cFS](#a-run-on-the-software-bus-of-cfs)
- [Orbit files (CCSDS)](#orbit-files-ccsds)
- [Flight software](#flight-software)
- [Reference data](#reference-data)
- [Exit codes](#exit-codes)
- [From Python](#from-python)

## Check and run

| Command | What it does |
|---|---|
| `validate scenario.json` | Checks the file without a run. It does not need Basilisk. `--explain` gives the rule of each warning |
| `run scenario.json --out-dir out` | Runs the scenario. Writes one CSV for each quantity, `events.csv`, `provenance.json` and `scenario_as_run.json`. Each quantity's CSV starts with `#` lines: the quantity and its unit, `time_s` as TDB seconds since t0 with t0 in UTC, and the frame (`N = EME2000`) when it has one |
| `run scenario.json --save` | Also keeps the run in the run store, as the app does (`--store DIR` for another folder) |
| `pipeline scenario.json --format dot` | Builds the scenario without a run and prints its pipeline: the modules in the order that they run, with the spacecraft, task, rate and priority of each, and their connections. `--format text` (the default) gives a table, `json` the record of `pipeline.json` with the build journal, `dot` a Graphviz graph |
| `runs` | Lists the runs in the run store: those of the app and of `run --save` (`--store DIR` for another folder) |
| `compare 3 5 --out comparison.json` | Two kept runs side by side (**Results › Compare**): the differences of the scenarios, the headline figures with the difference, the events. `--out` writes JSON with the provenance of both runs (`--store DIR` for another folder). A CCSDS OEM file can stand in place of a run number. `--trajectory` adds how far apart each spacecraft is, and `--csv DIR` writes it over time. In the app: **Export JSON...** in **Results › Compare**, and its tab **Trajectory** |
| `monte-carlo scenario.json --archive-dir mc` | Runs the Monte Carlo batch of the scenario and writes its provenance, `archive.provenance.json`. `--archive-dir` must be empty or hold an earlier batch; `--overwrite` replaces it. `--allow-scripts` runs the `script_block` commands of the Mission Sequence in each run |
| `monte-carlo scenario.json --archive-dir mc --case 7 --out-dir case7` | Runs case 7 of the batch in `mc` again, with the same draws and seeds. Writes what `run --out-dir` writes. `provenance.json` names the batch and the case (`monte_carlo_case`). Refused (status 1) when the scenario or a reference data file changed after the batch; the message gives both SHA-256 hashes |
| `monte-carlo scenario.json --archive-dir mc --runs 200 --processes 8 --report mc.md --csv runs.csv` | Runs 200 cases on 8 processes for this batch only. The scenario file does not change; `archive.provenance.json` records both values (`monte_carlo_settings`). Then writes the batch report (Markdown for `.md`, JSON for `.json`) and the **Runs** table, with `runs.csv.provenance.json` beside it |
| `monte-carlo scenario.json --archive-dir mc --sil sat-1=prog` | Flies each case with this flight-software program in the loop; give `--sil` again for each other spacecraft. The largest residual, the dropped steps and the requirement criteria (`firmware.sil`) become outcomes. `--sil-step-timeout` is the longest wait for an answer. Exit status 5 when a criterion failed in a case. With `--case 7`, that case flies again with the program. A batch with `--sil` takes no `--add-cases` |
| `monte-carlo scenario.json --archive-dir mc --add-cases 50` | Adds 50 cases to the batch in `mc`: cases N to N + 49, each with the draws that a batch of N + 50 cases gives it. The batch must be of the same scenario, unchanged, with a summary that holds its cases (status 1 if not). Then prints the bigger batch, with the convergence of each requirement. The added cases' message files go beside the batch's (`<name>.added-<first case>.data`). `archive.provenance.json` lists each addition (`added_cases`) with those files |
| `monte-carlo --summarize mc --csv runs.csv --report mc.json` | Runs nothing. Prints the batch in `mc` (summary, requirements, outcome statistics, the strongest correlations). Writes its **Runs** table (default `monte_carlo_runs.csv`) and, with `--report`, its report |
| `sweep scenario.json --out sweep1 --csv sweep1.csv` | Flies the scenario once for each point of its `sweep` section ([Sweep a value over a range](sweep.md)). Keeps the sweep in `sweep1/sweep.json` and writes the points table. `--processes N` changes the processes for this sweep only. Status 3 when a point is invalid or failed, 5 when a point does not meet a requirement |
| `sweep --summarize sweep1 --point 4 --out-dir point4` | Flies point 4 of the kept sweep again as a plain run, and writes what `run --out-dir` writes. Without `--point`, prints the kept sweep |
| `solve scenario.json --apply solved.json` | Finds the values of the scenario's `solve` section that meet its goals ([Solve for burns and other values](solve.md)). Prints each run and the values found; `--apply` writes the scenario with them when every goal is met. `--json FILE` keeps every run. Status 5 when the goals are not met |
| `reproduce out --out-dir again` | Runs a reproduction bundle again and compares the results ([Reproduce a result](#reproduce-a-result)) |
| `gui [scenario.json]` | Starts the app. With a file, opens it. A missing file stops with exit code 1 |

```console
$ spacemissionstudio validate spacemissionstudio/scenarios/templates/22_starter_first_leo_satellite.json
OK: '22 - Starter: your first LEO satellite' -- 1 spacecraft, schema version 49, epoch 2030-01-01T08:30:00
```

The options of `run`:

| Option | What it does |
|---|---|
| `--out-dir DIR` | The output folder (default `results`) |
| `--oem` | Also writes the ephemeris of each spacecraft as a CCSDS OEM file. `--oem-stride N` writes every Nth recorded state. `--oem-interpolation hermite` (default) or `lagrange` sets the interpolation that the file suggests, degree 7. GMAT reads only `lagrange` |
| `--allow-scripts` | Runs the `script_block` commands of the scenario. They are Python without limits: use the option only for files that you trust and have read |
| `--bundle` | Also makes `--out-dir` a reproduction bundle that `reproduce` can run again (see below) |
| `--explain` | After the run, prints its headline figures (as **Results › Overview** shows them) and its data-handling totals, and how each was computed: the series and the sample, the parameters and the constants. Each warning of the run is followed by its rule ([Reading a run's results](../models/reading-results.md)) |
| `--save`, `--store DIR` | Keeps the run in the run store |

### What a run writes

`scenario_as_run.json` is the scenario as the run used it, after the app
brought an older file up to date. When you run it again, you run the
same scenario.

`provenance.json` holds:

- the name of the file that you gave and the SHA-256 of its bytes;
- the SHA-256 of the scenario as run;
- each data file used, with its SHA-256;
- the warnings of the run (`run_warnings`);
- the values used that your file does not give (`effective_defaults`).
  These are the defaults of the engine for the keys that the `params` of
  a device leave out;
- the values of each wheel and thruster from the Basilisk catalogue
  (`device_parameters`).

`pipeline.json` holds the modules of the run in the order that they run,
with their tasks and connections. `spacemissionstudio pipeline --format
json` prints the same record. The log of each run has a summary of the
build: the count of modules, tasks and connections.

`run` checks that it can write to `--out-dir` before it starts. If it
cannot, it stops with exit code 3. Give each run its own empty folder. The
folder can hold files that this run did not write. Then `run` names them
in a `WARNING` at the end: they are not results of this run.

### Warnings and their rules

`validate` also prints the warnings of the pre-run checks (`WARNING:`).
With `--explain`, each warning is followed by its rule. The rule tells
what it found against its limit, why it matters, how to fix it and how to
override it. The rule names the parameter that sets the limit
([Pre-run checks](../models/pre-run-checks.md)).

Some initial states cannot be flown: a perigee below the surface, a
position inside the Earth or a velocity that escapes. Such a state is an
`ERROR:` line. The first line then says `CHECK FAILED`, and the exit
status is 5. `run` still runs such a scenario.

Some findings make the results of a run invalid or partial: a re-entry,
or an impact on a small body. Then `run` writes its files as before. It
prints `RESULTS AFFECTED:` and the finding on standard error, and ends
with exit status 6. A script can then stop before it uses the results.

A file past one of the limits of the scenario file is `INVALID` (exit
status 1). `--explain` follows that line with the rule of the limit
([The scenario file's limits](../models/scenario-limits.md)).

```console
$ spacemissionstudio validate late.json --explain
WARNING: the dynamics step is 120 s: above 60 s the orbit loses accuracy (...)
  rule step.long: A dynamics step above the limit is flagged.
  found 120 s; limit 60 s
  why: The orbit loses accuracy whatever the integrator tolerance (audit E3).
  fix: Use a shorter step, and 'Record every' to keep fewer samples.
  override: A warning does not stop the run: run it as it is if the setup is intended. The limit is the parameter checks.long_step_s (spacemissionstudio assumptions).
```

### Files of older versions

The app brings a file of an older version up to date when it loads it.
`validate` lists each value that changed in a `MIGRATED:` line, and the
run records them (`scenario_file_migrations`):

```console
$ spacemissionstudio validate old.json
OK: 'old' -- 1 spacecraft, schema version 49, epoch 2030-01-01T00:00:00
MIGRATED: schema 1 -> 2: space_weather.source 'celestrak' -> 'synthetic'
MIGRATED: schema 2 -> 3: space_weather.source 'synthetic' -> 'bundled'
```

### The Monte Carlo provenance

`archive.provenance.json` in a Monte Carlo folder names the file that
you gave, the SHA-256 of its bytes and of the scenario. Under
`nominal_run`, it gives what all runs share. These are the integrator
and its tolerances, the time step, the central body, the frames, and each
data file with its SHA-256. It gives no seeds: each run draws its own, and
they are in its `run<N>.json`.

### Limits of the input

The app refuses a scenario file (`INVALID:`, exit code 1) in these
cases:

| Limit | Value |
|---|---|
| File size | Larger than 20 MB |
| Spacecraft | More than 1000 |
| Description | Longer than 100 000 characters |
| A name (of a spacecraft, part, sensor, actuator or ground station) | Longer than 64 characters |
| Dynamics time step | Less than 0.001 s |

Also, `lifetime --max-years` takes more than 0 and at most 100 years,
and the app does not read a CCSDS file larger than 500 MB. These limits
are far above a real scenario. They stop a mistyped or damaged file from
filling the memory or the disk.

### Reproduce a result

`run --bundle` makes the output folder a reproduction bundle. Beside the
results and `scenario_as_run.json`, it holds:

- `inputs/`: copies of the files that the scenario refers to, and of
  the space-weather files that the run read. Examples are the project
  configuration file, the meshes of a model, and your own space-weather
  or MSFC file;
- `bundle.json`: each copy, with the path that it stands for and its
  SHA-256.

Send the folder to a colleague. `reproduce` runs it again and compares:

```console
$ spacemissionstudio run scenario.json --out-dir out --bundle
$ spacemissionstudio reproduce out --out-dir again
REPRODUCED: 19 series within 1e-06 of their scale
  largest difference: leo-sat-1.eclipse.illumination_factor [time_s]: 0 of scale (0)
```

A series agrees when each value is within `--rtol` (default 1e-6) of
the largest value in its column. The right ascension of the node, the
argument of perigee and the true anomaly agree within `--rtol` radians
at least, and 0° equals 360°. `--allow-scripts` runs the
`script_block` commands of the scenario, as for `run`: use it only for a
bundle that you trust and have read. `reproduce` also tells:

- which copies it used (`USED:`): your files, or the space weather of
  the bundle when that of this computer is different;
- what is different (`DIFFERS:`): the versions, the platform, and each
  reference-data file whose SHA-256 is not the recorded one.

The bundle does not hold the reference data itself (SPICE kernels,
gravity fields, Earth orientation): `de430.bsp` alone is 114 MB. The
output of a noisy sensor can be different on Windows and Linux, because
Basilisk draws its noise from the C++ standard library.

| Exit code | Means |
|---|---|
| 0 | Each series agrees |
| 5 | A series does not agree |
| 1 | A file in the bundle is not the file that it was made with |

The app writes the same bundle from **File › Export reproduction
bundle...**, or **Results › Plots › Export... › Export all › Reproduction
bundle...**. **Exports › Reproduce a bundle...** runs a bundle again in
the app and shows the same report
([Reproduce a bundle](read-the-results.md#reproduce-a-bundle)).

**To keep processor cores free** during a batch or a sweep, set the
environment variable `SPACEMISSIONSTUDIO_CORES_FREE` to the number of
cores. The results stay the same.

## Analyse

| Command | What it does |
|---|---|
| `lifetime scenario.json` | The re-entry date, and the 5-year and 25-year checks. Options: `--spacecraft`, `--max-years`, `--drag-coeff` (a value, or `own` for the value of the spacecraft), `--forecast-percentile 5\|50\|95` (the MSFC solar-activity percentile), `--deorbit-perigee-km` (lower the perigee with the orbit thruster first), `--out FILE.json`, `--explain` |
| `reentry scenario.json` | A preliminary re-entry casualty estimate from the 3D model: the fragments that reach the ground and the casualty area. Options: `--spacecraft`, `--population-density` (people per km², for the risk), `--out`. See [Preliminary re-entry casualty estimate](../models/reentry.md) |
| `budget scenario.json` | The delta-V and propellant budget, ESA AD10 style. Options: `--spacecraft`; `--run` (run the scenario first, for orbit control and formation keeping); `--out FILE.json`; `--explain` |
| `budget scenario.json --launch-delays` | The same budget for launches 1 to 5 years late |
| `budget scenario.json --altitudes 400,450,500` | The altitude that the tank permits |
| `budget scenario.json --launch-delays --out sweep.json` | Writes each launch date's budget as JSON, with its provenance. `--altitudes` writes the altitude trade in the same way |
| `budgets scenario.json` | The static power budget of the `budgets` section of a spacecraft, for each system mode, without a run. Options: `--spacecraft`, `--csv`, `--explain`, `--pointing` (the pointing error budget), `--report FILE` (the mass, power, pointing and link budgets of every spacecraft as `.csv`, `.md` or `.pdf`), `--run N` and `--store` (with `--pointing`: the errors measured from saved run N). See [Equipment list and power budget](budgets.md) |
| `wheel-jitter scenario.json` | The pointing jitter that the imbalance of each reaction wheel gives, without a run: its speed, imbalance, torque and swing about each body axis. Options: `--spacecraft`, `--run` (also measure it in a short Basilisk run), `--speed WHEEL=RPM` and `--spectrum FILE.csv` (with `--run`). See [Wheel imbalance jitter](../models/wheel-jitter.md) |
| `radiation-belts scenario.json` | The flux and the fluence of the trapped protons and electrons along a run, for each energy (NASA AP8 and AE8). It runs the scenario first, or reads a saved run. Options: `--spacecraft`, `--run N` and `--store` (saved run N), `--solar worst\|minimum\|maximum`, `--field map\|date`, `--out FILE.json`. In the app: **Orbit › Radiation belts**. See [Trapped radiation belts](../models/trapped-radiation.md) |
| `radiation-dose scenario.json` | The dose of the trapped protons and electrons behind aluminium, for each thickness (NIST SHIELDOSE-2). It runs the scenario first, or reads a saved run. Options: those of `radiation-belts`, and `--material` (default `silicon`), `--shape sphere\|slab\|medium`, `--shield MM...` (thicknesses), `--years N` (default 1), `--out FILE.json`. In the app: **Orbit › Radiation belts › Dose**. See [Radiation dose behind a shield](../models/radiation-dose.md) |
| `link-budget scenario.json` | The Eb/N0 budget of the downlink at the longest range of a pass. Options: `--spacecraft`, `--station`, `--range-km`, `--elevation-deg` (for the default range), `--pointing-deg`, `--explain`, `--out`. In the app: **Tools › Link budget at a geometry...** |
| `check-design scenario.json` | The design checks of a 3D model, without a run: field-of-view obstruction, thruster authority and plumes, mass budget, launcher envelope. Options: `--spacecraft`, `--samples` (rays per cone), `--explain`, `--out` (the record), `--tables DIR` (the CSV tables). See [Analyses built on the 3D model](model-analyses.md) |
| `sun-outages scenario.json` | When the Sun stands behind a spacecraft, as each ground station sees it. It flies the orbits of the scenario (`--days N` for another length). With `--longitude-deg 19.2` it looks at a geostationary satellite instead, from `--from UTC` for `--days N` (365). Options: `--loss-db` (what counts, 1) or `--angle-deg`, `--frequency-ghz` for a spacecraft without a radio, `--csv FILE`. In the app: **Comms › Sun outages**. See [Sun outages](../models/sun-outages.md) |
| `coverage scenario.json` | How often the spacecraft see each place on the Earth, and how long it waits in between. It runs the scenario first, or reads a saved run with `--run N`. Options: `--spacecraft`, `--elevation-deg` (10), `--cone-deg`, `--payload` or `--item` (the field of view), `--at-least` (spacecraft at once), `--sun-elevation-deg` (daylight), `--latitude-deg SOUTH NORTH`, `--longitude-deg WEST EAST`, `--cell-deg` (2), `--store`, `--csv FILE`. In the app: **Orbit › Coverage**. See [Coverage and revisit](../models/coverage.md) |
| `orbit-knowledge scenario.json` | How well the orbit can be known with the ground stations of the scenario, and how fast it is lost. Options: `--run N` (read a saved run), `--store`, `--spacecraft`, `--stations`, `--range-m`, `--range-rate-m-s`, `--angle-deg` and `--gnss-m` (the noise, or `none`), `--range-bias-m`, `--interval-s`, `--until-day` (the last measurement), `--start-position-m`, `--start-velocity-m-s`, `--drag-pct`, `--acceleration-m-s2`, `--csv FILE.csv`. In the app: **Orbit › Orbit knowledge**. See [Orbit knowledge](../models/orbit-knowledge.md) |
| `payloads scenario.json` | What each payload of the scenario gives in its design case: ground resolution, strip, signal-to-noise ratio, data and power. Options: `--payload NAME` (only this one), `--along-run` (run the scenario, and show what the payload saw), `--run ID` (the same from a saved run; `--store DIR` tells where it is), `--spacecraft NAME` (which carrier), `--csv FILE.csv` (every value at every time), `--pass-on instrument heat detector` with `--out NEW.json` (write a scenario in which the spacecraft has the values of the payload; one of the three or more), `--node NAME` (the thermal node for the heat). In the app: **Scenario › Payloads**. See [Payload: camera for reflected sunlight](../models/payload-camera.md) |
| `contact scenario.json` | How two spacecraft touch at the ports of a docking, or how one touches flat ground: the force, the rebound and whether the ports join. It runs a contact study of the scenario, beside the run. Options: `--study NAME` (which one, when there are more), `--csv FILE.csv` (the course of every step). In the app: **Scenario › Contact**. See [Contact studies](../models/contact.md) |
| `model-analyses scenario.json` | Runs the scenario and reports its model analyses: disturbance torques with the wheel and magnetorquer sizing, blinding, antenna obstruction, array shading, exposure and brightness. Options: `--spacecraft`, `--out`, `--tables DIR`, `--wheel-margin PERCENT` (the margin on the cyclic momentum in the wheel sizing, default 0) |
| `thermal scenario.json` | Runs the scenario and solves the thermal model of each spacecraft: the temperatures of each case, the heaters (with their sized power), the radiators and the findings. Options: `--spacecraft`, `--case NAME` (repeatable), `--no-sizing`, `--out` (the record), `--tables DIR` (the tables and series as CSV, the plots as SVG). See [Thermal analysis](thermal.md) |
| `thermal scenario.json --sweep PATH=V1,V2,...` | Solves the first case at each value of a parameter (repeatable) |
| `thermal scenario.json --sensitivity [PATHS] --relative 0.1` | The one-at-a-time sensitivity of the first case: each parameter up and down by `--relative` (default 0.1) |
| `thermal scenario.json --monte-carlo DIR` | Runs the `monte_carlo` section of the thermal model and saves the batch in DIR |
| `thermal scenario.json --generate OUT.json` | Writes the scenario with a thermal model made from each 3D model (`--replace` replaces a model that is there) |
| `plan schedule scenario.json` | Plans the `operations` section of the scenario: the activities, the requests not placed and why, the resources. Options: `--geometry propagation\|run\|analytic`, `--from-run`, `--seed`, `--iterations`, `--plan-out plan.json`, `--out DIR` (the operations products). See [Operations planning](operations.md) |
| `plan opportunities`, `plan verify`, `plan export`, `plan replan`, `plan robustness`, `plan compare` | The windows and passes (`--csv`); fly and check a plan (`--strict`); the operations products; plan again from a time (`--from UTC`); the robustness batch (`--runs`, `--seed`, `--lost-pass-probability`, `--margin-sigma-db`, `--slew-spread`, `--soc-range`, `--replan`); compare two plans |
| `spaceweather-resolve scenario.json` | The space-weather file that a run uses. In the app: **Scenario › Environment** |
| `assumptions [scenario.json]` | The named parameters: value, unit and source, and which ones the configuration file of the scenario changes. Options: `--changed`, `--area`, `--yaml` (the file of defaults). See [Change a parameter](project-configuration.md) |
| `history scenario.json` | The change history of the scenario, newest first: who changed what, when and why. Options: `--spacecraft`, `--field`. It only reads. See [The change history](change-history.md) |
| `project export folder`, `project import file.smsproj folder` | All the scenarios of a folder, with the files they name, in one project file, and back. Options of `export`: `--out`, `--results` (the last run of each scenario). See [Send or receive a project](project-file.md) |
| `snapshot scenario.json --at 0 600 3600` | Runs the scenario and writes the 3D view at each time (seconds from the start) as a PNG file. Options: `--out-dir` (default `stills`), `--camera` (a name from the camera list of the 3D view, such as `Follow sat-1`), `--size WIDTHxHEIGHT` (default `1280x720`), `--allow-scripts`. It needs the app installed. See [Export frames](3d-view.md#export-frames) |
| `plugins` | The plugins installed: the parameters, rules and models of each one, and the plugins that could not load (exit status 5). See [Add your own models and rules](plugins.md) |

```console
$ spacemissionstudio lifetime spacemissionstudio/scenarios/templates/22_starter_first_leo_satellite.json
my-sat: re-entry 2047-04-09, 17.27 years from 2030-01-01
  5-year rule: not met
  25-year guideline: met
WARNING: space weather uses MSFC's prediction (dec2026f10-prd.txt), 50th percentile F10.7 and Ap
WARNING: past 2041-10 MSFC's last 132 months repeat (ESA AD10 Sec. 5.9)
```

The two `WARNING` lines are normal: they tell which space-weather data
the estimate used. This command took about 40 s.

### What `--out` writes

With `--out`, `lifetime` and `budget` also write what they computed, and
from what:

| Key | What it holds |
|---|---|
| `inputs` | The options that you gave |
| `model` | The values used that are not in the scenario file. For a lifetime: the drag area and coefficient, the mass, the ballistic coefficient and the 120 km re-entry perigee. For a budget: its rules and margins, such as `propellant_budget.cam_count_factor` (4) |
| `results` | The figures printed. A lifetime adds the perigee and apogee height over time (`decay`). Each row of a budget has its traces, `delta_v_trace` and `propellant_trace`, the same that `--explain` prints. `traces` holds the efficiency, exhaust speed, dry mass and propellant total |
| `warnings` or `notes` | As printed |
| `provenance` | The tool and Basilisk versions, the file that you gave and the SHA-256 of its bytes, the SHA-256 of the scenario, and each space-weather file read, with its SHA-256. After `budget --run`, also the record of the run |

`--out` and `--explain` are for the budget itself. You cannot use them
with `--launch-delays` or `--altitudes` (exit code 2).

```console
$ spacemissionstudio budget spacemissionstudio/scenarios/templates/18_leo_station_keeping.json --explain
...
How each number was computed:

Effective exhaust speed: Ve = 14709.975 [m/s]
  Ve = eta * Isp * g0   [ESA AD10 Sec. 5.11]
  inputs:
    eta = 1 [-]  Thruster efficiency  (trace: Thruster efficiency)
    Isp = 1500 [s]  specific impulse  (scenario: the orbit thruster's isp_s (station_keeping, geo_station_keeping or constant_thrust))
    g0 = 9.80665 [m/s^2]  standard gravity  (constant: STANDARD_GRAVITY_M_S2)
...
```

Each input tells where it came from:

| Prefix | Source |
|---|---|
| `scenario:` | A field of the file |
| `parameter:` | A named parameter, as in effect |
| `constant:` | A constant |
| `last run:` | A series of the run |
| `computed:` | A computed value |
| `trace:` | Another number above |
| `option:` | An option of the command, such as `lifetime --drag-coeff` |

## Build scenarios

| Command | What it does |
|---|---|
| `orbit-design repeat --cycle-days 1 5 --altitude-km 450 800` | The Earth orbits that do what you ask, one per row. The first word is `repeat`, `sun-synchronous`, `frozen`, `molniya`, `tundra` or `geostationary`. Options: `--cycle-days` and `--altitude-km` (one number, or the lowest and the highest), `--inclination-deg` (without it a repeating orbit is Sun-synchronous), `--frozen`, `--perigee-km` and `--south` (Molniya and Tundra). To give an orbit to a spacecraft: `--scenario in.json --out out.json`, with `--spacecraft`, `--pick NO` (the row), `--ltan HOURS` (Sun-synchronous) or `--longitude-deg`. In the app: **Orbit › Orbit design**. See [Orbit design](../models/orbit-design.md) |
| `generate-constellation in.json --out out.json --total-satellites 12 --planes 3 --phasing-factor 1 --altitude-km 780 --inclination-deg 86.4` | A Walker constellation from one spacecraft. Also: `--pattern delta\|star`, `--eccentricity`, `--arg-periapsis-deg`, `--raan-offset-deg`, `--name-prefix`, `--template-spacecraft`, and `--append` (add the satellites to the spacecraft of the file, not replace them). `--phasing-keeping` (with `--phasing-control-law drift_orbit\|mean_oe\|hill_pd`) makes the satellites of each plane hold their spacing from the first one; the template needs station keeping |
| `generate-phasing-formation in.json --out out.json --chief chief-1 --follower-name follower-1 --along-track-km 50` | A follower that holds a distance ahead of a chief. `--along-track-km` is the held separation; `--radial-km` and `--cross-track-km` only set the start geometry. `--template-spacecraft` copies a spacecraft other than the chief. More options set the windows and tolerances, the station-keeping altitude and deadband, the shared thruster, when a reboost can fire, and `--control-law drift_orbit\|mean_oe\|hill_pd`. `generate-phasing-formation --help` tells each one |
| `generate-roe-formation in.json --out out.json --chief chief-1 --follower-name follower-1 --safe 0,300,300` | A follower in a formation of relative orbital elements. `--safe along,radial,cross[,phase]` [m, deg] gives a passively safe helix, or `--roe` the six ROE in metres. `--control-law impulsive` (default) or `continuous`. It copies the chief (or `--template-spacecraft`), whose station keeping gives the thruster |
| `export-script scenario.json --out scenario.py` | Writes the scenario as a Python script. The script makes the scenario again, value by value, and can run it. See [Export a scenario as a script](scripts.md) |
| `import-script scenario.py scenario.json` | Reads the values that you changed in an exported script back into the scenario. `--dry-run` prints the differences and writes nothing. `--out NEW.json` keeps the old file |

## 3D models

The 3D model of a spacecraft is the `model` block of the spacecraft in
the scenario file. It gives the mass, center of mass and inertia, and
the facets that drag and solar pressure act on.

| Command | What it does |
|---|---|
| `model scenario.json` | Lists the parts of each model, the mass properties and facets that it gives, and whether the stored values of the spacecraft still agree |
| `model scenario.json --apply` | Writes those values into the scenario file |
| `model scenario.json --spacecraft sat-1 --export-obj sat.obj` | Writes the model as a Wavefront `.obj` (and `.mtl`): body frame, metres, +z up |
| `model scenario.json --spacecraft sat-1 --export-gltf sat.glb` | Writes the model as glTF 2.0 (`.glb`, or `.gltf` with its buffer inside): metres, the body's +z as glTF's +y |
| `model scenario.json --spacecraft sat-1 --export-stk-gltf sat.glb` | Writes the same glTF for Ansys STK: each joint as an articulation (`AGI_articulations`), each mounted item as an attach point, and solar array joints as solar panel groups (`AGI_stk_metadata`) |
| `idm-info model.idm` | Lists the elements, configurations and approximations of an IDM-CIC model, and the devices, system modes, solar array panels and properties that it finds. It writes nothing. Options: `--configuration`, `--body-element` |
| `idm-import model.idm scenario.json --spacecraft sat-1` | Makes or updates the 3D model of the spacecraft from an IDM-CIC model. See [Import a spacecraft from IDM-CIC](idm-cic.md) for its options |

The options of `idm-import`:

| Option | What it does |
|---|---|
| `--configuration`, `--stowed-configuration`, `--body-element` | The configurations and the body element to use |
| `--apply-facets` | Makes facets from the imported shapes |
| `--origin element\|cog` | The origin of the body frame: at the origin of the body element, or at the centre of gravity |
| `--devices` | Adds the sensors and actuators found by name (and the thrusters with a plume cone, to the equipment of the 3D model) |
| `--bus-load MODE`, `--solar-panels +\|-`, `--battery` | Set the bus load, the panel and the battery of the power budget |
| `--budgets` | Writes the equipment list and the system modes (the `budgets` section) |
| `--property-map 'NAME=KIND.PARAM[UNIT]'` | Takes values from the properties of your team (`none` for none) |
| `--out` | Writes the result to another file |

```console
$ spacemissionstudio model spacemissionstudio/scenarios/templates/28_octagonal_bus_3d_model.json
octa-sat: 3D model, 240 part(s): bus (prism, 50.086 kg), payload electronics (box, 40 kg), shelf +z (prism, 9.2 kg), ...
  mass properties (computed):
    mass 300 kg
    center of mass [0.04, 0, -0.0653333] m from B
    inertia about it [kg m^2]: Ixx 137.96, Iyy 95.8125, Izz 103.012, Ixy -0.1456, Ixz 1.44828, Iyz -0.783617
    principal moments [kg m^2]: 95.7282, 103.036, 138.021
      axis 1: [-0.0002, 0.9943, 0.1070] (6.1 deg from the nearest body axis)
      axis 2: [0.0416, 0.1069, -0.9934] (6.6 deg from the nearest body axis)
      axis 3: [-0.9991, 0.0042, -0.0414] (2.4 deg from the nearest body axis)
  facets: 35, 16.5 m^2 in all; seen from +x 1.96, -x 1.96, +y 1.71, -y 1.71, +z 5.22, -z 5.22 m^2
  stored values: match the model
```

`validate` also warns when the stored values are different from the
model. The ICD gives the file formats (`compliance/docs/ICD.md`, 5.3.11).

## Ground link

A run can send its telemetry to a ground tool on this computer, as CCSDS
space packets. [The ground link](../models/ground-link.md) describes the
packets.

| Command | What it does |
|---|---|
| `ground-link describe scenario.json` | Lists the packets and the commands of a run: each value with its unit and limits, each argument with its range. `--sil sat-1=prog` adds the commands of a flight software program: it starts the program, asks for them and ends it |
| `ground-link files scenario.json --out FOLDER` | Writes a folder for each spacecraft. `ground_link.xtce.xml` describes the packets in XTCE 1.2. `ground_link.txt` has the address and the packets as text. `--ground-link udp:PORT` or `tcp:PORT` gives the address of the run for this text. `--tool yamcs` or `--tool ait` also writes the files of that ground tool ([The ground link](../models/ground-link.md#files-for-a-ground-tool)). `--sil` as above |
| `run scenario.json --out-dir out --ground-link tcp:10015` | Runs the scenario and sends the packets. The run listens on port 10015 of this computer and waits for the ground tool. `--ground-link-wait SECONDS` says how long (60; 0 does not wait). `udp:10015` sends the packets to the port and does not wait. Each other spacecraft has the next port. `sil` has the same options |
| `run scenario.json --out-dir out --ground-link tcp:10015 --ground-commands` | The same, and the ground tool can send commands. The run writes them into `ground_commands_<spacecraft>.txt` in the folder. Over UDP, `--ground-link udp:10015:10025` gives the port for the commands. `sil` writes the record into its `--trace-dir` |
| `run scenario.json --out-dir out2 --repeat-commands out/ground_commands_sat-1.txt` | Repeats the commands of a record at their steps. The results are the same as those of the first run. With more spacecraft, write `--repeat-commands sat-1=FILE`, once for each |

At its end the run prints how many packets went out and how many commands it
accepted and refused. Without a command, the results are the same as those of
a run without the link.

The link needs its part in C++. The installers for Linux and Windows have
it. An installation from source needs a build
([cpp/README.md](../../cpp/README.md)).

## A run on the Software Bus of cFS

A run can have its flight software on the Software Bus of a
[NASA cFS](https://github.com/nasa/cFS) that you built and started on this
computer. [cFS on the Software Bus](../models/cfs.md) describes the messages,
the commands and what the cFS needs.

| Command | What it does |
|---|---|
| `cfs status` | Tells whether the cFS answers, its version, its count of apps, and how quick it is |
| `cfs describe scenario.json` | Lists what a run of the scenario has for cFS: the message IDs, the commands, and the numbers of the parameters, modes, wheels and devices. `--spacecraft NAME` picks one spacecraft. `--sil PROGRAM` also asks a flight software program for its commands |
| `cfs files scenario.json --out for_cfs` | Writes the files that the cFS and a ground tool need for this scenario, with the steps in `README.txt`. `--plan PLAN.json` adds the commands of a plan. `--spacecraft NAME` and `--sil PROGRAM` as above |
| `run scenario.json --out-dir out --cfs 127.0.0.1:1234:2234` | Runs the scenario at real time with the cFS. The numbers are the ports of CI_LAB and TO_LAB. **The run takes as long as its simulated time.** `--cfs-spacecraft NAME` picks the spacecraft. `--cfs-copy PORT` sends a copy of each message to a ground tool |
| `run scenario.json --out-dir out --cfs 127.0.0.1:1234:2234 --cfs-lockstep 0x0A12` | The same, but not at real time: each step waits until cFS has sent the message with this ID |
| `run scenario.json --out-dir out --cfs 127.0.0.1:1234:2234 --cfs-plan` | The app SC of cFS also loads the commands of the plan and starts them with the run |
| `cfs start-plan` | Does this during a run. SC leaves out the commands whose time is past |
| `run scenario.json --out-dir out2 --repeat-commands out/cfs_messages.txt` | Repeats a run with cFS from the file that it wrote, without cFS and faster than real time. The results are the same, bit for bit |
| `sil scenario.json --spacecraft sat-1 --binary prog --cfs 127.0.0.1:1234:2234` | The same with a flight software program of your own in the loop. Not together with `--pace` |
| `cfs send SET_WHEEL_AVAILABLE 1 0` | Sends a command through cFS to the run that is connected: here, wheel 1 is not available. `cfs describe` lists the commands. `cfs send 32 0.002` sends the first command of a flight software program. `cfs send 0x1808:0` sends function code 0 to an app of cFS. `--command-base ID` is for a scenario with another ID for its commands |

At its end the run prints how many messages went to cFS and came back. It also
prints how many commands it accepted and refused, and how late its steps
were. Without a command, the results are
the same as those of a run without cFS.

The link needs its part in C++, as the ground link does.

## Orbit files (CCSDS)

| Command | What it does |
|---|---|
| `ccsds-validate file.opm ...` | Checks OPM, OMM or OEM files against the standard |
| `ccsds-export scenario.json --out dir` | Writes the start state of each spacecraft as an OPM (an OMM for a TLE spacecraft) |
| `make-tle 12 --out sat.tle` | A TLE that stays close to saved run 12, or to a CCSDS OEM file given in its place, and how far it is from it. Options: `--spacecraft`, `--from-day` and `--to-day` (the part to fit), `--epoch start` or `end`, `--number`, `--designator`, `--store`. In the app: **Orbit › TLE from a run**. See [A TLE from a run](../models/tle-from-a-run.md) |
| `ccsds-import file.opm scenario.json --spacecraft sat-1` | Sets the orbit of a spacecraft from an OPM or OMM. `--set-epoch` moves the scenario epoch to the epoch of the OPM. `--out` writes the result to another file; without it, the command writes over the scenario |

See [Orbit files](orbit-files.md).

## Flight software

| Command | What it does |
|---|---|
| `export-fsw scenario.json --spacecraft sat-1 --out dir` | Writes the attitude flight software as a C project. `--steps N`: the flight-software steps to record for its tests (200 by default). `--overwrite` replaces an earlier export. `--record` records the export in the scenario file |
| `fsw-status scenario.json` | Tells whether the recorded exports are up to date |
| `control-margins scenario.json` | What the attitude gains give (natural frequency, damping, settling time) and the predicted delay margin, then the gain and delay margins found by running the scenario again with a gain and a delay in the loop. Options: `--spacecraft`, `--gains-only` (no runs), `--max-gain` (default 10), `--min-gain` (default 0.25), `--out FILE.json`. In the app: **Attitude › Control margins** |
| `controller-test scenario.json` | A turn that settles, flown with the spacecraft's own attitude controller and with others: settling time, overshoot, final error, peak torque, rate and wheel speed of each. Options: `--spacecraft`, `--turn` (deg, default 30), `--axis all\|x\|y\|z`, `--band` (deg, default 1), `--duration` (s, default: long enough for the slowest), `--controllers LIST` (`mrpFeedback`, `mrpPD`, `mrpSteering`, `prvSteering` or `none`; default all), `--programs LIST` (the ids of firmware projects that are the spacecraft's control law in C or its flight software: each is built and flown with your rights), `--run-build-commands` (also run a project's own build commands), `--out FILE.json`. In the app: **Attitude › Controller test** |
| `sil scenario.json --spacecraft sat-1 --binary prog` | Runs an external flight-software program in the loop. Options: `--transport auto\|unix\|tcp\|pipe` (`pipe`: two inherited pipes, no socket; exports with `generated/fsw_transport_pipe.c`); `--deadline-ms` (a later answer counts as a dropped step); `--step-timeout` (default 10 s) and `--handshake-timeout` (default 30 s); `--report` and `--residuals-csv` (also written when the run fails); `--max-error`; `--debug` (no time limits, the process ID and an attach command); `--wrapper "gdb --args"` (start the program through a debugger or checker); `--trace-dir DIR` (record the run's traces, report and output, to replay it offline); `--wheel-firmware PROJECT` (also fly that firmware project on the spacecraft's wheels: the app builds it for each wheel, and the run steps at its rate; `--run-build-commands` lets that project's own build commands run). The scenario's requirement criteria for the spacecraft (`firmware.sil`) are judged on every run, and its boundary faults act in every run. Its commands go to the program at their times; the summary prints each with the program's answer, and the events the program reported. `--tests FILE...` runs Python test files on the run (each `test_<name>(sil)` function gets the run); `--junit PATH` and `--summary-md PATH` write the checks for CI. `--pace FACTOR` holds each step to the host's clock (1 is real time). `--also sat-2=prog2` also flies the program of another spacecraft in the same run; give it again for each. The report then has their reports in `others`. `--telemetry-port 10015` sends the run's messages live as CCSDS packets to that UDP port of this computer, for ground software; `--telemetry-interval` is the simulated time between two sets (default 1 s) |
| `fil build scenario.json` | Builds a firmware project of the scenario with your C compiler. It prints the build key, the program and its SHA-256. For the attitude flight software, it builds `fsw_adapter_host`, for a control law `fsw_control_law_host`, and prints the `sil` command that flies it. Options: `--project ID`, `--device WHEEL`, `--compiler COMMAND`, `--expect-sources build.json` (refuse the build when the source files differ from that build record), `--run-build-commands` (run the project's own build commands, if it has any, with your rights; without it they run only when you agreed to them in the app) |
| `fil test scenario.json` | Builds the firmware or reuses its build, then runs its cases. A project without cases runs the standard bench cases of its interface. A closed-loop case flies the scenario with the firmware on each wheel of the project, so `fil test` builds it for each wheel first. Not yet for the attitude flight software: fly it with `sil --wheel-firmware`. Options: those of `fil build`, `--case ID` (repeat for more), `--seed N`, `--out DIR` (write the report, its HTML page, a CSV file per case and the build record), `--junit PATH` and `--summary-md PATH` (each case as JUnit XML and as a Markdown table, for CI), `--also-32-bit` (also build a 32-bit program and run the same cases with it; the report shows both verdicts, and a 32-bit case that fails also gives exit status 5) |
| `fil size scenario.json` | Compiles the project's own C files for a microcontroller with zig, not linked, and prints their code and data sizes. `--target` picks `cortex-m0plus`, `cortex-m3`, `cortex-m4` (the default), `cortex-m7` or `riscv32`; `--zig PATH` gives the zig; `--max-flash BYTES` exits with status 5 above it. `--fixed-point` also lists the implicit conversions (`-Wconversion -Wdouble-promotion`) and each floating-point function the code calls, and exits with status 5 when there is any; its default target is `cortex-m0plus`, which has no floating-point unit |
| `fil report fil_report.json` | Prints a firmware test report. `--html FILE` writes its HTML page |

The `sil --report` file also has a `provenance` section. It holds the
tool and Basilisk versions, the SHA-256 of the scenario, the time, and
the record of the run under `run`.

See [Flight software and SIL](flight-software-and-sil.md).

## Reference data

| Command | What it does |
|---|---|
| `network [--offline on\|off]` | Tells whether downloads are permitted (online or offline, and who set it), the hosts that each download can contact, the policy file of your administrator and the network log. `--offline` sets your own choice. It is refused (status 2) when your administrator or `SPACEMISSIONSTUDIO_OFFLINE` sets it ([Network use and offline mode](../reference/network.md)) |
| `kernels-status` | Downloads each missing support file (SPICE kernels, gravity fields, magnetic model, albedo maps; needs internet). Then lists each file, with where it is, or why the download failed |
| `earth-orientation` | Shows the Earth orientation files. `--fetch` downloads new files, `--import` installs them from disk, `--rollback` cancels the last change |
| `ephemeris` | Shows the file of the planetary ephemeris DE440, the newer one. `--fetch` downloads `de440.bsp` (about 120 MB). `--import FILE` installs it from disk. A scenario selects it on **Scenario › Environment** |
| `small-bodies` | Shows the files of the asteroid Eros (ephemeris and shape). `--fetch` downloads them. `--import FILE` installs the ephemeris kernel `eros_1900_2100.bsp` from disk. See [Small bodies](small-body-navigation.md) |
| `gaseous-attenuation` | Shows the ITU-R P.676-13 data file (Part 1) that `link.atmospheric_loss` reads. `--fetch` downloads it. `--import FILE` installs the ITU file `R11010000020001TXTM.txt` from disk |
| `radiation-maps` | Shows the trapped radiation maps: the proton maps of the app, and the electron maps that `radiation-belts` can also use. `--fetch` shows the source and the licence of the electron maps, asks, and downloads them. `--accept-licence` accepts the licence without the question, for a script. `--import FILE FILE` installs `ae8min.asc` and `ae8max.asc` from disk |
| `spaceweather-download [--dataset SW-All]` | Downloads the CelesTrak space-weather file (needs internet; to run the command is the consent), as **Download...** in the **Reference data** window does. `--dataset SW-Last5Years` gets the smaller file |

See [Reference data](reference-data.md).

## Exit codes

A script can tell from the exit code what happened:

| Code | Means |
|---|---|
| 0 | Done |
| 1 | The input was refused (`INVALID:`), or the scenario file is missing or cannot be read (also for `gui scenario.json`). The message names what to correct |
| 2 | A component is missing (Basilisk, a SPICE kernel for `kernels-status`, PySide6 for `gui`), or the command line is wrong |
| 3 | The run or the analysis failed. This includes a Monte Carlo batch in which a run failed |
| 4 | An internal error of SpaceMissionStudio. Report it with the log file that it names |
| 5 | The command ran, but its check did not pass: `fsw-status` found an export that is not up to date, `sil --max-error` found a residual over the limit, `sil` found a requirement criterion of the scenario that failed or had no value, `fil test` found a case that failed or ended in an error, `fil build` or `fil test` found sources that differ from `--expect-sources`, `reproduce` found a series that is different, a Monte Carlo requirement is not shown met, `monte-carlo --sil` found a criterion that failed in a case, `plugins` found a plugin that did not load, or `validate` found an initial state that cannot be flown (`CHECK FAILED`) |
| 6 | `run` ran, but a finding makes its results invalid or partial: a re-entry or an impact on a small body (`RESULTS AFFECTED:`). Its files are written |

## From Python

The [examples](../../examples/README.md) use the same engine from
Python. They build a scenario, run a template, sweep a parameter and read
a Monte Carlo batch. See also [the Python API](../api.md).

**More detail:** `spacemissionstudio <command> --help` lists each
option.

---

**Next:** [Orbit files](orbit-files.md) ·
[How-to guides](README.md)
