# Use the command line

How to check, run and analyse scenarios without the GUI, for scripts,
batch jobs and CI. Every command uses the same engine as the app.

`spacemissionstudio --help` lists the commands; `spacemissionstudio
<command> --help` shows one command's options; `spacemissionstudio
--version` shows the SpaceMissionStudio, Basilisk and Python versions. A command that fails exits
with a non-zero status and prints `ERROR:` or `INVALID:` with the reason.

## Contents

- [Check and run](#check-and-run)
- [Analyse](#analyse)
- [Build scenarios](#build-scenarios)
- [3D models](#3d-models)
- [Orbit files (CCSDS)](#orbit-files-ccsds)
- [Flight software](#flight-software)
- [Reference data](#reference-data)
- [Exit codes](#exit-codes)
- [From Python](#from-python)

## Check and run

| Command | What it does |
|---|---|
| `validate scenario.json` | Checks the file without running it. Does not need Basilisk. |
| `run scenario.json --out-dir out` | Runs it and writes one CSV per quantity, `events.csv`, `provenance.json` and `scenario_as_run.json` |
| `monte-carlo scenario.json --archive-dir mc` | Runs the scenario's Monte Carlo batch and writes its provenance, `archive.provenance.json`. `--archive-dir` must be empty or hold an earlier batch, which `--overwrite` replaces; `--allow-scripts` runs the Mission Sequence's `script_block` commands in every run |
| `monte-carlo scenario.json --archive-dir mc --case 7 --out-dir case7` | Runs case 7 of the batch in `mc` again, with the same draws and seeds, and writes what `run --out-dir` writes; `provenance.json` names the batch and the case (`monte_carlo_case`). Refused (status 1) when the scenario or a reference data file (space weather, Earth orientation, ...) changed since the batch: the message gives both SHA-256 hashes |
| `monte-carlo scenario.json --archive-dir mc --runs 200 --processes 8 --report mc.md --csv runs.csv` | Runs 200 cases on 8 processes for this batch only (the scenario file is not changed; `archive.provenance.json` records both values in `monte_carlo_settings`), then writes the batch report (Markdown for `.md`, JSON for `.json`) and the Runs table with `runs.csv.provenance.json` beside it |
| `monte-carlo --summarize mc --csv runs.csv --report mc.json` | Runs nothing: prints the batch in `mc` (summary, requirements, outcome statistics, the strongest correlations) and writes its Runs table (default `monte_carlo_runs.csv`) and, with `--report`, its report. Status 5 when a requirement with an allowed probability is not shown met, 1 for a folder without a batch |
| `run scenario.json --save` | Also keeps the run in the run store, as the app does (`--store DIR` for another folder) |
| `runs` | Lists the runs kept in the run store: the app's and `run --save`'s (`--store DIR` for another folder) |
| `compare 3 5 --out comparison.json` | Two kept runs side by side (Results > Compare): the scenario differences, the headline figures with the difference, the events; `--out` writes JSON with both runs' provenance (`--store DIR` for another folder); in the app, **Export JSON...** |
| `gui` | Starts the app |

```console
$ spacemissionstudio validate spacemissionstudio/scenarios/templates/22_starter_first_leo_satellite.json
OK: '22 - Starter: your first LEO satellite' -- 1 spacecraft, schema version 6, epoch 2030-01-01T08:30:00
```

Useful `run` options:

| Option | Does |
|---|---|
| `--oem` | Also writes each spacecraft's ephemeris as a CCSDS OEM file (`--oem-stride N` writes every Nth recorded state; `--oem-interpolation hermite` or `lagrange` sets the interpolation the file suggests, degree 7: GMAT reads only `lagrange`) |
| `--allow-scripts` | Runs the scenario's `script_block` commands. They are unrestricted Python: use it only for files you trust and have read. |
| `--bundle` | Also makes `--out-dir` a reproduction bundle that `reproduce` can run again (see below) |
| `--explain` | After the run, its headline figures (as Results > Overview shows them) and its data-handling totals, and how each was computed: the series and sample it was read from, the parameters and constants. Each of the run's warnings is followed by its rule ([Reading a run's results](../models/reading-results.md)) |

`scenario_as_run.json` is the scenario exactly as it was run, after an
older file was brought up to date: running it again runs the same
scenario. `provenance.json` names the file you gave and the SHA-256 of
its bytes, the SHA-256 of the scenario as run, every data file used with
its SHA-256, and the run's warnings (`run_warnings`). It also gives the
values used that your file does not give: the engine's defaults for the
keys a device's `params` leave out, with the value applied
(`effective_defaults`), and each wheel's and thruster's values from
Basilisk's catalogue (`device_parameters`).

`validate` also prints the pre-run checks' warnings (`WARNING:`). With
`--explain`, each is followed by the rule behind it: what the rule is,
what it found against its limit, why it matters, how to fix it and how
to override it, with the parameter that sets the limit
([Pre-run checks](../models/pre-run-checks.md)). A file past one of the
scenario file's limits is `INVALID` (exit status 1), and `--explain`
follows that line with the limit's rule
([The scenario file's limits](../models/scenario-limits.md)):

```console
$ spacemissionstudio validate late.json --explain
WARNING: the dynamics step is 120 s: above 60 s the orbit loses accuracy (...)
  rule step.long: A dynamics step above the limit is flagged.
  found 120 s; limit 60 s
  why: The orbit loses accuracy whatever the integrator tolerance (audit E3).
  fix: Use a shorter step, and 'Record every' to keep fewer samples.
  override: A warning does not stop the run: run it as it is if the setup is intended. The limit is the parameter checks.long_step_s (spacemissionstudio assumptions).
```

A file written by an older version is brought up to date as it loads.
`validate` lists each value that changed in a `MIGRATED:` line, and the
run records them (`scenario_file_migrations`):

```console
$ spacemissionstudio validate old.json
OK: 'old' -- 1 spacecraft, schema version 6, epoch 2030-01-01T00:00:00
MIGRATED: schema 1 -> 2: space_weather.source 'celestrak' -> 'synthetic'
MIGRATED: schema 2 -> 3: space_weather.source 'synthetic' -> 'bundled'
```

`archive.provenance.json` in a Monte Carlo folder names the file you gave
and the SHA-256 of its bytes and of the scenario. Under `nominal_run` it
gives what every run shares: the integrator and its tolerances, the time
step, the central body, the frames and every data file with its SHA-256.
It gives no seeds: each run draws its own, and they are in its
`run<N>.json`.

`run` checks that it can write to `--out-dir` before it starts, and stops
with exit code 3 if it cannot. Give each run its own empty folder: if the
folder already holds files this run did not write, `run` names them in a
`WARNING` at the end, because they are not this run's results.

A scenario file is refused (`INVALID:`, exit code 1) if it is larger than
20 MB, has more than 1000 spacecraft, a description longer than 100 000
characters, a name (of a spacecraft, part, sensor, actuator or ground
station) longer than 64 characters, or a dynamics time step below 0.001 s. `lifetime --max-years` takes more
than 0 and at most 100 years, and a CCSDS file larger than 500 MB is not
read. These limits sit far above any real scenario; they stop a mistyped
or damaged file from filling the memory or the disk.

### Reproduce a result

`run --bundle` makes the output folder a reproduction bundle. Beside the
results and `scenario_as_run.json` it holds:

- `inputs/`: copies of the files the scenario refers to (its project
  configuration file, a model's meshes, your own
  space-weather or MSFC file) and of the space-weather files the run read;
- `bundle.json`: each copy, with the path it stands for and its SHA-256.

Send the folder to a colleague. `reproduce` runs it again and compares:

```console
$ spacemissionstudio run scenario.json --out-dir out --bundle
$ spacemissionstudio reproduce out --out-dir again
REPRODUCED: 19 series within 1e-06 of their scale
  largest difference: leo-sat-1.eclipse.illumination_factor [time_s]: 0 of scale (0)
```

A series agrees when every value is within `--rtol` (default 1e-6) of
the largest value in its column. `--allow-scripts` runs the scenario's
`script_block` commands, as for `run`: only for a bundle you trust and
have read. `reproduce` also says:

- which copies it used (`USED:`): your files, or the bundle's space weather
  when this computer's differs;
- what differs (`DIFFERS:`): the versions, the platform, and any
  reference-data file whose SHA-256 is not the one recorded.

The reference data itself (SPICE kernels, gravity fields, Earth
orientation) is not copied: `de430.bsp` alone is 114 MB. A noisy sensor's
output can differ between Windows and Linux, as Basilisk draws its noise
from the C++ standard library. The exit code is 0 when every series agrees,
5 when one does not, and 1 when a file in the bundle is not the one it was
made with. The GUI writes the same bundle from Results › Plots ›
**Export all...** › **Reproduction bundle...**. **Reports › Reproduce a
Bundle...** runs a bundle again in the app and shows the same report
([Reproduce a bundle](read-the-results.md#reproduce-a-bundle)).

## Analyse

| Command | What it does |
|---|---|
| `lifetime scenario.json` | Re-entry date, and the 5-year and 25-year checks (`--spacecraft`, `--max-years`, `--drag-coeff`, a value or `own` for the spacecraft's, `--forecast-percentile 5\|50\|95` for MSFC's solar-activity percentile, `--deorbit-perigee-km` to lower the perigee with the orbit thruster first) |
| `reentry scenario.json` | A preliminary re-entry casualty estimate from the 3D model: the fragments that reach the ground and the casualty area (`--spacecraft`, `--population-density` people per km² for the risk, `--out`); see [Preliminary re-entry casualty estimate](../models/reentry.md) |
| `budget scenario.json` | Delta-V and propellant budget, ESA AD10 style (`--spacecraft`; `--run` runs the scenario first, for orbit control and formation keeping) |
| `budget scenario.json --launch-delays` | The same, for launches 1 to 5 years late |
| `budget scenario.json --altitudes 400,450,500` | Which altitude fits the tank |
| `lifetime scenario.json --out life.json` | Also writes the lifetime as JSON |
| `budget scenario.json --out budget.json` | Also writes the budget as JSON |
| `lifetime scenario.json --explain` | After the result, how each figure was computed: the orbit, mass, ballistic coefficient, deorbit burn, lifetime and each rule's verdict, with their inputs and sources; each warning is followed by its rule |
| `link-budget scenario.json` | The downlink's Eb/N0 budget at the longest range of a pass (`--spacecraft`, `--station`, `--range-km`, `--elevation-deg` for the default range, `--pointing-deg`, `--explain`, `--out`); in the app, **Tools › Link Budget at a Geometry...** |
| `budget scenario.json --explain` | After the table, how each number was computed: the equation, each input with its unit and where it came from, and the AD10 section |
| `spaceweather-resolve scenario.json` | Which space-weather file a run would use; in the app, **Scenario › Environment** |
| `spaceweather-download [--dataset SW-All]` | Downloads CelesTrak's space-weather file (needs internet; running it is the consent), as Reference data > Download does |
| `budget scenario.json --launch-delays --out sweep.json` | Writes the launch-delay sweep, every launch date's budget, as JSON with its provenance (`--altitudes` writes the altitude trade the same way) |
| `assumptions [scenario.json]` | The named parameters: value, unit and source, and which ones the scenario's configuration file changes (`--changed`, `--area`, `--yaml` for the defaults file); see [Change a parameter](project-configuration.md) |
| `history scenario.json` | The scenario's change history, newest first: who changed what, when and why (`--spacecraft`, `--field`; reads only); see [The change history](change-history.md) |
| `plugins` | The plugins installed: each one's parameters, rules and models, and any that could not be loaded (exit status 5); see [Add your own models and rules](plugins.md) |

```console
$ spacemissionstudio lifetime spacemissionstudio/scenarios/templates/22_starter_first_leo_satellite.json
my-sat: re-entry 2047-04-07, 17.26 years from 2030-01-01
  5-year rule: not met
  25-year guideline: met
WARNING: space weather uses MSFC's prediction (nov2026f10-prd.txt), 50th percentile F10.7 and Ap
WARNING: past 2041-10 MSFC's last 132 months repeat (ESA AD10 Sec. 5.9)
```

The two `WARNING` lines are normal: they say which space-weather data was
used. This took about 40 s.

With `--out`, `lifetime` and `budget` also write what they computed and
what from:

- `inputs`: the options you gave.
- `model`: the values used that are not in the scenario file. For a
  lifetime, the drag area and coefficient, the mass, the ballistic
  coefficient and the 120 km re-entry perigee. For a budget, its rules
  and margins, such as `propellant_budget.cam_count_factor` (4).
- `results`: the figures printed. A lifetime adds the perigee and apogee
  height over time (`decay`). A budget's rows each carry their traces,
  `delta_v_trace` and `propellant_trace`, the same `--explain` prints.
  `traces` holds the efficiency, exhaust speed, dry mass and propellant
  total.
- `warnings` or `notes`: as printed.
- `provenance`: the tool and Basilisk versions, the file you gave and the
  SHA-256 of its bytes, the scenario's SHA-256, and each space-weather file
  read with its SHA-256. After `budget --run`, also the run's own record.

`--out` and `--explain` concern the budget itself. They do not go with
`--launch-delays` or `--altitudes` (exit code 2).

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

Each input says where it came from: `scenario:` (a field of the file),
`parameter:` (a named parameter, as in effect), `constant:`, `last run:`
(a series of the run), `computed:`, `trace:` (another number above) or
`option:` (an option of the command, such as `lifetime --drag-coeff`).

## Build scenarios

| Command | What it does |
|---|---|
| `generate-constellation in.json --out out.json --total-satellites 12 --planes 3 --phasing-factor 1 --altitude-km 780 --inclination-deg 86.4` | A Walker constellation from one spacecraft. Also: `--pattern delta\|star`, `--eccentricity`, `--arg-periapsis-deg`, `--raan-offset-deg`, `--name-prefix`, `--template-spacecraft`, `--append` to add the satellites to the file's spacecraft instead of replacing them, and `--phasing-keeping` (with `--phasing-control-law drift_orbit\|mean_oe\|hill_pd`) to have each plane's satellites hold their spacing from its first one; the template needs station keeping |
| `generate-phasing-formation in.json --out out.json --chief chief-1 --follower-name follower-1 --along-track-km 50` | A follower that holds a distance ahead of a chief. `--along-track-km` is the held separation; `--radial-km` and `--cross-track-km` only set the starting geometry. `--template-spacecraft` clones another spacecraft than the chief. Further options set the reconfiguration and correction windows and tolerances (`--reconfiguration-interval-days`, `--tolerance-fraction`, `--restore-tolerance-fraction`, `--correction-window-days`, `--max-drift-days`, `--max-delta-semi-major-axis-km`), the station-keeping altitude and deadband (`--station-keeping-target-altitude-km`, `--station-keeping-deadband-km`), the shared thruster (`--thrust-n`, `--isp-s`, `--min-on-time-s`, `--propellant-kg`), when a reboost may fire (`--eclipse-sunlit-threshold`, `--eccentricity-neutral-burns`), and `--control-law drift_orbit\|mean_oe\|hill_pd` (`generate-phasing-formation --help` explains each) |
| `generate-roe-formation in.json --out out.json --chief chief-1 --follower-name follower-1 --safe 0,300,300` | A follower in a formation of relative orbital elements: `--safe along,radial,cross[,phase]` [m, deg] for a passively safe helix, or `--roe` with the six ROE in metres; `--control-law impulsive` (default) or `continuous`. Clones the chief (or `--template-spacecraft`), whose station keeping provides the thruster |

## 3D models

A spacecraft's 3D model (the `model` block of a spacecraft in the
scenario file) gives its mass, center of mass, inertia and the facets
drag and solar pressure act on.

| Command | What it does |
|---|---|
| `model scenario.json` | Lists each model's parts, the mass properties and facets it gives, and whether the spacecraft's stored values still match |
| `model scenario.json --apply` | Writes those values into the scenario file |
| `model scenario.json --spacecraft sat-1 --export-obj sat.obj` | Writes the model as a Wavefront `.obj` (and `.mtl`), body frame, metres, +z up |
| `check-design scenario.json` | The design checks of a model, with no run: field-of-view obstruction, thruster authority and plumes, mass budget, launcher envelope (`--spacecraft`, `--samples` rays per cone, `--explain`, `--out` for the record, `--tables DIR` for the CSV tables); see [Analyses built on the 3D model](model-analyses.md) |
| `model-analyses scenario.json` | Runs the scenario and reports its model analyses: disturbance torques with the wheel and magnetorquer sizing, blinding, antenna obstruction, array shading, exposure and brightness (`--spacecraft`, `--out`, `--tables DIR`) |
| `plan schedule scenario.json` | Plans the scenario's `operations` section: the activities, the requests not placed and why, the resources (`--geometry propagation|run|analytic`, `--from-run`, `--seed`, `--iterations`, `--plan-out plan.json`, `--out DIR` for the operations products); also `plan opportunities` (windows and passes), `plan verify scenario.json plan.json` (fly and check, `--strict`), `plan export`, `plan replan --from UTC`, `plan robustness` (`--runs`, `--seed`, `--lost-pass-probability`, `--margin-sigma-db`, `--slew-spread`, `--soc-range`, `--replan`) and `plan compare`; see [Operations planning](operations.md) |
| `thermal scenario.json` | Runs the scenario and solves each spacecraft's thermal model: every case's temperatures, heaters (with their sized power) and radiators, and the findings (`--spacecraft`, `--case NAME` (repeatable), `--no-sizing`, `--out` for the record, `--tables DIR` for the tables and series as CSV and the plots as SVG); `--generate OUT.json` writes the scenario with a thermal model generated from each 3D model instead (`--replace` an existing one); see [Thermal analysis](thermal.md) |
| `idm-info model.idm` | Lists an IDM-CIC model's elements, configurations and what an import would approximate, and the devices, system modes, solar array panels and properties it finds; writes nothing (`--configuration`, `--body-element`) |
| `budgets scenario.json` | The static power budget of a spacecraft's `budgets` section per system mode, with no run: load, with margins, at the source, per bus, the duty-cycle average and the findings (`--spacecraft`, `--csv` for the totals as CSV, `--explain`); see [Equipment list and power budget](budgets.md) |
| `idm-import model.idm scenario.json --spacecraft sat-1` | Builds or updates the spacecraft's 3D model from an IDM-CIC model (`--configuration`, `--stowed-configuration`, `--body-element`, `--apply-facets`, `--out`), with `--origin element\|cog` the origin of the body frame at the body element's or at the centre of gravity, with `--devices` the sensors and actuators found by name (and the thrusters with a plume cone, onto the 3D model's equipment), with `--bus-load MODE`, `--solar-panels +`/`-` and `--battery` the power budget's bus load, panel and battery, with `--budgets` the spacecraft's equipment list and system modes (its `budgets` section), and with `--property-map 'NAME=KIND.PARAM[UNIT]'` (`none` for none) values from the team's properties; see [Import a spacecraft from IDM-CIC](idm-cic.md) |

```console
$ spacemissionstudio model octagon.json
sat-1: 3D model, 2 part(s): bus (prism, 120 kg), dish (cone, 4 kg)
  mass properties (computed):
    mass 124 kg
    center of mass [0, 0, 0.0173029] m from B
    inertia about it [kg m^2]: Ixx 19.1419, Iyy 19.1419, Izz 16.0379, Ixy 0, Ixz 0, Iyz 0
    principal moments [kg m^2]: 16.0379, 19.1419, 19.1419
      axis 1: [0.0000, 0.0000, 1.0000] (0.0 deg from the nearest body axis)
      axis 2: [0.0000, 1.0000, 0.0000] (0.0 deg from the nearest body axis)
      axis 3: [1.0000, 0.0000, 0.0000] (0.0 deg from the nearest body axis)
  facets: 27, 5.59 m^2 in all; seen from +x 1.06, -x 1.06, +y 1.06, -y 1.06, +z 1.11, -z 1.11 m^2
  stored values: match the model
```

`validate` also warns when the stored values differ from the model. The
file formats are in the ICD (`compliance/docs/ICD.md`, 5.3.11).

## Orbit files (CCSDS)

| Command | What it does |
|---|---|
| `ccsds-validate file.opm ...` | Checks OPM, OMM or OEM files against the standard |
| `ccsds-export scenario.json --out dir` | Writes each spacecraft's starting state as an OPM (an OMM for a TLE spacecraft) |
| `ccsds-import file.opm scenario.json --spacecraft sat-1` | Sets a spacecraft's orbit from an OPM or OMM (`--set-epoch` moves the scenario epoch to the OPM's; `--out` writes the result to another file instead of overwriting) |

See [Orbit files](orbit-files.md).

## Flight software

| Command | What it does |
|---|---|
| `export-fsw scenario.json --spacecraft sat-1 --out dir` | Writes the attitude flight software as a C project (`--steps N` flight-software steps to record for its tests, 200 by default; `--overwrite` replaces an earlier export; `--record` records the export in the scenario file) |
| `fsw-status scenario.json` | Says whether recorded exports are up to date |
| `sil scenario.json --spacecraft sat-1 --binary prog` | Runs an external flight-software program in the loop (`--transport auto\|unix\|tcp`, `--deadline-ms` after which a late answer counts as a dropped step, `--step-timeout` and `--handshake-timeout` in seconds, `--report`, `--residuals-csv`, `--max-error`) |

The `sil --report` file also has a `provenance` section: the tool and
Basilisk versions, the scenario's SHA-256, the time, and the run's own
record under `run`.

See [Flight software and SIL](flight-software-and-sil.md).

## Reference data

| Command | What it does |
|---|---|
| `network [--offline on\|off]` | Shows whether downloads are allowed (online or offline, and who set it), the hosts each download may contact, the administrator's policy file and the network log; `--offline` sets your own choice, refused (status 2) when your administrator or `SPACEMISSIONSTUDIO_OFFLINE` sets it ([Network use and offline mode](../reference/network.md)) |
| `kernels-status` | Downloads any missing support file (SPICE kernels, gravity fields, magnetic model, albedo maps; internet), then lists each with where it is, or why it could not be fetched |
| `earth-orientation` | Shows the Earth orientation files; `--fetch` downloads new ones, `--import` installs them from disk, `--rollback` undoes the last change |
| `small-bodies` | Shows the asteroid Eros files (ephemeris and shape); `--fetch` downloads them, `--import FILE` installs the ephemeris kernel `eros_1900_2100.bsp` from disk; see [Small bodies](small-body-navigation.md) |
| `gaseous-attenuation` | Shows the ITU-R P.676-13 data file (Part 1) that `link.atmospheric_loss` reads; `--fetch` downloads it, `--import FILE` installs the ITU's `R11010000020001TXTM.txt` from disk |

See [Reference data](reference-data.md).

## Exit codes

A script can tell from the exit code what happened:

| Code | Means |
|---|---|
| 0 | Done |
| 1 | The input was refused (`INVALID:`); the message names what to correct |
| 2 | A component is missing (Basilisk, a SPICE kernel for `kernels-status`, PySide6 for `gui`), or the command line is wrong |
| 3 | The run or analysis failed, including a Monte Carlo batch in which a run failed |
| 4 | An internal error of SpaceMissionStudio; report it with the log file it names |
| 5 | The command ran, but its check did not pass: `fsw-status` found an export that is not up to date, `sil --max-error` found a residual over the limit, `reproduce` found a series that differs, or `plugins` found a plugin that could not be loaded |

## From Python

The [examples](../../examples/README.md) call the same engine from
Python: build a scenario, run a template, sweep a parameter, read a Monte
Carlo batch.

**More detail:** `spacemissionstudio <command> --help` lists every option.

---

**Next:** [Orbit files](orbit-files.md) ·
[How-to guides](README.md)
