# SpaceMissionStudio: Interface Control Document (ICD)

DRD: ECSS-E-ST-40C Annex E
Document: SMS-ICD, issue 1 (draft), 2026-10-08. Remediation R14.

**Status:** draft, derived from the implemented interfaces (version 2.18.0; `CHANGELOG.md` lists what changed in each release, for 2.1.0 the model analyses' and the IDM-CIC import's commands and scenario fields, ICD-12; 2.1.1 changes no interface; 2.2.0 reads and writes the same CCSDS messages as before, now from the GUI too; 2.3.0 reads more of an IDM-CIC model, writes devices and the power budget from it with import records of targets `devices` and `power`, adds `idm-import` options and `generate-constellation --phasing-keeping`, ICD-02 and ICD-12; 2.4.0 reads a device's axis and field of view from its equipment's shapes, writing the same fields, can put the body frame's origin at the centre of gravity, recorded in the model record's `origin` and `origin_offset_m`, and adds `idm-import --origin`, ICD-02 and ICD-12; 2.5.0 adds thrusters to a 3D model's equipment from an IDM-CIC model's plume cones, writing the existing equipment fields and a devices record's `model.equipment[NAME]` values, and the property target `thruster.MaxThrust`, ICD-12; its JSON editor writes the scenario file as before; 2.6.0 adds the `network` command (`--offline on|off`), reads an administrator's `policy.json` and `SPACEMISSIONSTUDIO_OFFLINE`, refuses network use outside a download's hosts and logs it in `~/.spacemissionstudio/logs/network.log`, no longer downloads Vizard, and puts a CycloneDX 1.6 bill of materials (`SPACEMISSIONSTUDIO_SBOM.cdx.json`) in each installer; the scenario file is as before; 2.7.0 retires ICD-08 and the external viewer's `run` options, and the scenario file loses five fields of the external viewer, which older files still have: they are dropped on load; 2.8.0 changes no interface; 2.9.0 adds the `thermal` command (`ICD_cli.md`) and the spacecraft's optional `thermal` section (`ICD_scenario_fields.md`), writes the thermal record (`kind: thermal_analysis`, with CSV, SVG and PNG beside it) and a Monte Carlo summary of kind `thermal`; a file without the section is as before, and 2.8.0 refuses one with it by name; 2.10.0 adds the `plan` command and its subcommands (`ICD_cli.md`), the scenario's optional `operations` section (`ICD_scenario_fields.md`), the plan file (`spacemissionstudio-plan` JSON) and the operations products (passes as CSV and iCalendar, activities as CSV and JSON, the command schedule, pointing predictions, OEM, AEM 2.0, the report), each with its provenance, the API's `plan_*` functions, and a Monte Carlo summary of kind `operations`; a file without the section is as before, and 2.9.0 refuses one with it by name; 2.11.0 moves the scenario file to `schema_version` 5 with a spacecraft's optional `budgets` section (`ICD_scenario_fields.md`), adds the `budgets` command and `idm-import --budgets` (`ICD_cli.md`), the import record target `budgets`, the API's `power_budget` and five `budget.*` findings; it opens every older file, and 2.10.0 and earlier refuse every file it saves by its version; 2.12.0 changes no interface: the scenario file (still version 5), the commands, the API and the files they write are as before, the thermal plot files byte for byte, and the `.deb` adds the AppStream metadata and the icon at more sizes, which the app does not read; 2.13.0 changes no interface either: the scenario file, the commands, the API and the files they write are as in 2.12.0, and Run › Log in the window no longer lists the run's progress lines, which the log file keeps; 2.13.1 changes no interface: the window names the reaction wheels in its plots, and the series, the CSV columns and the exported files keep `wheel_N`; 2.14.0 moves the scenario file to `schema_version` 6 with the optional `monte_carlo.requirements` (`ICD_scenario_fields.md`), adds `monte-carlo --case N` and `--out-dir` (`ICD_cli.md`), exit status 5 from `monte-carlo` when a requirement with an allowed probability is not shown met (ICD-02), the API's `monte_carlo_case`, the run record's optional `monte_carlo_case`, and the batch summary's optional `outcomes`, `outcome_units`, `failed_drawn`, `requirements`, `probability_bound` and `data_files` (still format 1); it opens every older file, 2.13.1 and earlier refuse every scenario file it saves by its version, and 2.13.1 opens its batch summaries without the new keys; 2.14.1 changes no interface: the scenario file (still version 6), the commands, the API and the files they write are as in 2.14.0; 2.14.2 changes no interface either, only how quickly the window shows an area; 2.15.0 moves the scenario file to `schema_version` 7 with the optional `monte_carlo.seed` and a thermal Monte Carlo's optional `confidence` (`ICD_scenario_fields.md`), adds `monte-carlo --summarize DIR`, `--csv`, `--report`, `--runs` and `--processes` (`ICD_cli.md`), the node limits table of `thermal --monte-carlo`, the Monte Carlo report (JSON or Markdown) and the Runs table CSV, `archive.provenance.json`'s `monte_carlo_seed` and `monte_carlo_settings`, the batch summary's optional `seed`, `node_limits`, `sensitivity_measure`, `percentile_method` and `percentiles` (still format 1), and the finding `monte_carlo.nominal_outside`; it opens every older file, 2.14.2 and earlier refuse every scenario file it saves by its version, and 2.14.2 opens its batch summaries and ignores the new keys; 2.16.0 moves the scenario file to `schema_version` 8 with the Monte Carlo dispersion quantity `density_scale` (`ICD_scenario_fields.md`), moves a spacecraft's `budgets` section to its own version 2 with the optional `pointing` budget, and adds `budgets --pointing` (with `--csv`; `ICD_cli.md`) and the API's `pointing_budget`; it opens every older file, and 2.15.0 and earlier refuse every scenario file it saves by its version; the batch summary is still format 1; 2.17.0 changes no interface: the scenario file (still version 8), the commands, their options, exit statuses and printed output, the API and the files they write are as in 2.16.0, and the window's new paths write the files the commands write, Results › Compare's Export JSON... the bytes of `compare --out`; 2.18.0 moves a spacecraft's `budgets` section to its own version 3 with the pointing budget's optional `attitude_fix_interval_s`, the time between attitude fixes (`ICD_scenario_fields.md`), with which Add Scenario Sensors gives a gyroscope its angle error; the scenario file stays at `schema_version` 8, and the commands, their options, exit statuses and printed output and the API are as in 2.17.0; the operations form writes the `operations` section's existing fields; it opens every older file, and 2.17.0 and earlier refuse a file with a `budgets` section that it saves by the section's version; the batch summary is still format 1).
It has not been reviewed (H01), and no IRD exists (waived, D-11).

## 1 Introduction (E.2.1<1>)

This ICD defines the external interfaces of SpaceMissionStudio: how users
and other software give it data and receive data from it. It details
interface requirements SRS-I-01 to SRS-I-08 of the SRS.

## 2 Applicable and reference documents (E.2.1<2>)

| Ref. | Document |
|---|---|
| AD1 | SRS (`SRS.md`) |
| AD2 | CCSDS 502.0-B-3, Orbit Data Messages |
| AD3 | ECSS-E-ST-10-09C (frames and time) |
| RD1 | `ICD_scenario_fields.md`, generated field dictionary of the scenario file |
| RD2 | `CSD.md`, coordinate systems and time scales |
| RD3 | `compliance/ics_ccsds_502.csv`, CCSDS Annex A conformance statement |
| RD4 | CelesTrak space-weather format, `https://celestrak.org/SpaceData/SpaceWx-format.php` |
| RD5 | `ICD_cli.md`, generated command and argument list of the CLI |

## 3 Terms, definitions and abbreviated terms (E.2.1<3>)

As in the SRS. KVN means keyword = value notation (CCSDS).

## 4 Software overview (E.2.1<4>)

See SRS section 4 for the software overview.

## 5 Requirements and design

### 5.1 General provisions (E.2.1<5.1>)

- **Identifiers:** each interface requirement has an identifier `ICD-nn`,
  traced to the SRS interface requirement it details.
- **Units:** SI unless the format prescribes otherwise. CCSDS messages use
  km and km/s, as AD2 requires.
- **Naming conventions:** RD2 and coding standard rule C-3. Units and
  frames appear as suffixes, e.g. `r_BN_N`, `semi_major_axis_km`,
  `inclination_deg`.

### 5.2 Interface requirements (E.2.1<5.2>)

| ID | Requirement | SRS |
|---|---|---|
| ICD-01 | Scenario files are UTF-8 JSON with the fields of RD1. Files of an older `schema_version` are migrated on load. An unknown field is refused with an error naming it. | SRS-I-01 |
| ICD-02 | The command-line interface is `spacemissionstudio <command> [arguments]`. Commands and arguments are those of RD5. The exit code is 0 on success; 1 on an input or validation error; 2 when a required component is missing (Basilisk, or PySide6 and plotly for `gui`) or on a usage error (argparse); 3 when a run or analysis fails (a Monte Carlo batch with a failed run included); 4 on an internal error (a fault in SpaceMissionStudio itself, whose traceback is written to the log file); 5 when the command ran and its check did not pass (`fsw-status`: an export is not current; `sil --max-error`: a residual over the limit; `reproduce`: a series differs by more than `--rtol`; `monte-carlo`: a requirement with an allowed probability is not shown met, when no run failed; also with `--summarize`, which runs nothing). | SRS-I-02 |
| ICD-03 | Each result series is one CSV file. The first column is `time_s`. Columns are named `<column>_<unit>`. A run writes a `provenance.json` alongside its results, and `run` also writes the scenario as run (`scenario_as_run.json`). | SRS-I-03 |
| ICD-04 | CCSDS OPM, OMM and OEM are read and written in KVN per AD2. The items supported are those in RD3. | SRS-I-04 |
| ICD-05 | Space weather is read from CelesTrak SW-All files (CSV or legacy text, RD4) and from NASA MSFC prediction tables. Files are validated for coverage before use. | SRS-I-05 |
| ICD-06 | SPICE kernels come from Basilisk's data fetcher. IERS-based NAIF Earth PCKs come from the user directory or the installation directory. | SRS-I-06 |
| ICD-07 | Basilisk is used only through its public Python API (2.12.0). | SRS-I-07 |
| ICD-08 | Retired (2026-11-10), with SRS-I-08. | SRS-I-08 |
| ICD-09 | A flight-software export is a folder holding a standalone C project for one spacecraft, its interface control document, its traceability table, a `manifest.json` with the configuration digest and the SHA-256 of every file, and the recorded run (`capture.json`, `tests/data/*.trace`). | SRS-F-18 |
| ICD-10 | A software-in-the-loop run exchanges frames of the SIL transport contract, version 1 (`SIL_CONTRACT.md` in every export), between the tool and the flight-software program it started: HELLO with the program's ports and layout hashes, RESET, one STEP and OUTPUT per step, ERROR, BYE. | SRS-F-19 |
| ICD-11 | A spacecraft's 3D model reads Wavefront `.obj` meshes (and their `.mtl` colours) and mass-property files in JSON or CSV, as defined in 5.3.11, and writes `.obj`/`.mtl` on request. | SRS-F-20 |
| ICD-12 | A spacecraft's 3D model is built or updated from an IDM-CIC model file (`.idm`, IDM-CIC (c) CNES), read only, as defined in 5.3.12. | SRS-F-28 |

The interfaces are of three kinds:

- **Software to software:** ICD-04 to ICD-12.
- **Software to hardware:** none. The tool uses only the host computer.
- **Man-machine:** the GUI and the CLI (ICD-02). The GUI is described in
  the SUM.

### 5.3 Interface design (E.2.1<5.3>)

Each interface of 5.2 is defined below: its service, data items, format,
ranges, units and frequency. The scenario file's complete field list is
RD1, generated from the code so that it cannot drift from it.

#### 5.3.1 Scenario file (ICD-01)

| Item | Definition |
|---|---|
| Service | Complete description of one simulation. Read by the GUI, the CLI and the engine; written by the GUI and by `ccsds-import`. |
| Format | JSON object; root `Scenario`. Every field, its type, default and unit are in RD1, generated from `spacemissionstudio/schema/scenario.py` and `command.py`. |
| Key items | `epoch_utc` (ISO 8601 UTC, required); `spacecraft` (one or more items); `gravity.central_body`; `gravity.central_body_degree` (0–180); `sim_settings.duration_days` (> 0; runs over 100 days are segmented); `sim_settings.dynamics_task_rate_s` (> 0 s, default 10); `space_weather.source` (`bundled` or `local_file`). |
| Range and initial values | As in RD1 and each class's `validate()`. An invalid value is refused with a message naming the field. |
| Versioning | `schema_version` is currently 8 (5 added the optional `budgets` section of a spacecraft; 6 the optional `monte_carlo.requirements`; 7 the optional `monte_carlo.seed` and a thermal Monte Carlo's optional `confidence`; 8 the Monte Carlo dispersion quantity `density_scale`, a scale with no unit on the atmospheric density that drag reads, whose `spacecraft` is empty). `schema/migrations.py` upgrades older files. A file at version 5 does not open in SpaceMissionStudio 2.10.0 or earlier, one at version 6 not in 2.13.1 or earlier, one at version 7 not in 2.14.2 or earlier, and one at version 8 not in 2.15.0 or earlier. A spacecraft's `budgets` section has its own `version`, currently 3 (2 added the optional `pointing` error budget; 3 its optional `attitude_fix_interval_s`, the time between attitude fixes); `schema/budgets.py` (`migrate_section`) upgrades a version 1 or 2 section, a version 2 section does not open in 2.15.0 or earlier, and a version 3 section not in 2.17.0 or earlier. |
| Project configuration | `config_file` (optional) names a YAML file, absolute or relative to the scenario file's folder, read when the scenario is loaded (`spacemissionstudio.config.files`): `format` (1) and `parameters`, a mapping of parameter names (`<area>.<parameter>`, as `spacemissionstudio assumptions` lists them) to values, each checked against the parameter's kind and limits. An unknown name, key or value makes the scenario invalid. The shipped `spacemissionstudio/config/defaults.yaml` lists every parameter with its unit, source and limits, commented out. The file read is never written into the scenario; the run's provenance records it (ICD-03). |
| Frequency | On load and save. |

#### 5.3.2 Command-line interface (ICD-02)

Every command, argument and help text is in RD5, generated from the CLI's
parser. The commands are:

- **Scenario:** `validate`, `run`, `monte-carlo`.
- **Analyses:** `lifetime`, `budget`, `link-budget`, `spaceweather-resolve`.
- **Design:** `generate-constellation`, `generate-phasing-formation`,
  `generate-roe-formation`.
- **Data:** `kernels-status`, `earth-orientation` (status, `--fetch`,
  `--import`, `--rollback`).
- **Exchange:** `ccsds-validate`, `ccsds-export`, `ccsds-import`,
  `idm-info`, `idm-import`.
- **GUI:** `gui`.

Results and errors go to standard output and standard error; the exit
codes are those of ICD-02.

#### 5.3.3 Results (ICD-03)

| Item | Definition |
|---|---|
| Series CSV | `<series name>.csv` (for example `sat-1.position_N.csv`). Header: `time_s`, then `<column>_<unit>`. One row per recorded sample. Values have 9 significant digits. |
| `time_s` | TDB seconds since the scenario epoch. Convert to UTC with `engine.time_system.elapsed_to_utc` (RD2). |
| `provenance.json` | `spacemissionstudio_version`; `basilisk_version`; `qualified_basilisk_version`; `basilisk_qualified`; `run_started_utc`; `integrator`; `dynamics_task_rate_s`; `dependency_versions`; `data_files` (path, size, SHA-256 per file used, `sha256_cached` for a file over 32 MB whose hash was kept from an earlier run, and for an installed kernel the SHA-256 it was installed with and `matches_install`); `time_system`; `frames`; `transformations`; `series_frames`; `central_body` and `central_body_mu_m3_s2`; the SHA-256 of the scenario as run (`scenario_sha256`); the file it was loaded from and the SHA-256 of its bytes (`scenario_file`, `scenario_file_sha256`, empty for a scenario edited since it was saved); the run's warnings (`run_warnings`); the effective configuration (`engine.effective_config`): `effective_defaults` (for each open `params` dictionary, by its place in the scenario such as `spacecraft[sat-1].sensors[css-1].params`, each key the engine read that the file does not give, with the value used; `null` where the engine set nothing and the Basilisk module keeps its own value), `device_parameters` (for each reaction wheel and thruster, the values Basilisk's factory gave it, in SI units), `effective_config_note`, and `scenario_file_migrations` (each value loading an older file changed: `step`, `path`, `before`, `after`); the project configuration (`configuration`: `file`, with `path` and `sha256`, or null; `overrides`, each parameter the file changes with its `value`, `default`, `unit` and `source`); for a Monte Carlo case run again (`monte-carlo --case`, the GUI's Run This Case), `monte_carlo_case`: `archive_dir` (the batch folder, absolute), `case`, `scenario_sha256` (the batch's, equal to the run's), `rng_seeds` (the case's, from its `run<N>.json`) and, when the batch had one, `batch_seed`, with `rng_seed_note` saying so; absent for every other run. |
| `scenario_as_run.json` | The scenario as run, after migration, as the app saves it; its canonical JSON hashes to `scenario_sha256`. Written by `run`. |
| Reproduction bundle | A run folder (written by `run --bundle`, or the GUI's **Export all...** › **Reproduction bundle...**) with, in addition, `inputs/` (copies of the files the scenario refers to: `config_file`, model meshes, `space_weather.local_file_path`, `space_weather.msfc_file_path`, and the space-weather files the run read) and `bundle.json`: `format` (1), `scenario` (`scenario_as_run.json`), `scenario_sha256`, `inputs` (`role`, the scenario field or `data_files.<key>`; `reference`, the path given; `file`, the copy's path in the bundle; `sha256`; `missing` when the file was not found), `spacemissionstudio_version`, `created_utc`. Read by `reproduce` (`spacemissionstudio.reproduction`). |
| `lifetime --out`, `budget --out`, `link-budget --out` | One JSON object (`engine.analysis_records`): `kind` (`lifetime`, `propellant_budget` or `link_budget`; a link budget also names its `ground_station`, and its `results` are each figure, keyed as its trace, with `traces`), `spacecraft`, `inputs` (the options given), `model` (the values used that are not in the scenario file, named as in the code: for a lifetime the area, drag coefficient, mass, ballistic coefficient and re-entry perigee; for a budget its rules and margins under their parameter names, with the values in effect, and Earth's constants under `constants`), `results` (the figures printed, units in the names; a lifetime adds `decay`: `time_s`, `perigee_altitude_km`, `apogee_altitude_km`, and `traces`: `orbit`, `mass`, `ballistic_coefficient`, `lifetime`, `deorbit` after a burn, and one per disposal rule under its key; a budget's rows each carry `delta_v_trace` and `propellant_trace`, and `traces` holds the budget-wide ones, `efficiency`, `exhaust_speed`, `dry_mass` and `total_propellant`: each trace is `quantity`, `symbol`, `value`, `unit`, `equation`, `reference` (the AD10 section), `inputs` and `intermediates` (each `name`, `symbol`, `value`, `unit`, `source`: `scenario:`, `parameter:`, `constant:`, `last run:`, `computed:`, `trace:` or `option:` (the analysis's own option) and what it names) and `notes`), `warnings` or `notes`, and `provenance`: the versions, `scenario_name`, `scenario_sha256`, `scenario_file`, `scenario_file_sha256`, `created_utc`, `data_files` (the space-weather files read, as in `provenance.json`) and `configuration` (as in `provenance.json`); after `budget --run` also `run`, that run's `provenance.json` record. |
| `archive.provenance.json` | In a Monte Carlo folder: the versions, `scenario_name`, `scenario_sha256` (dispersions included), `scenario_file`, `scenario_file_sha256` (empty for a scenario edited since it was saved), `created_utc`; `nominal_run`, the keys of `provenance.json` every run shares (integrator and tolerances, time step, central body, time system, frames, transformations, series frames, `data_files`); `rng_seeds`, a note that each run's seeds are in its `run<N>.json` (and, with a batch seed, that it reseeded each run first); `monte_carlo_seed`, the batch seed (`monte_carlo.seed`; null for Basilisk's own seeding); `monte_carlo_settings`, what the batch ran with: `num_runs` and `thread_count` as used, `processes_used` (one per CPU at most), `seed`, `dispersions` (as the scenario file writes them) and `overrides` (each value `monte-carlo --runs` or `--processes` changed, as `{"scenario": ..., "batch": ...}`; empty without one), absent in a batch made by 2.14.1 or earlier. `monte-carlo --case N` reads `scenario_sha256` and `run<N>.json` (JSON only, never the pickled run files) and refuses the case when the scenario's hash differs. |
| `batch_results.json`, `batch_results.npz` | In a Monte Carlo folder: the batch's summary (`engine.monte_carlo_results`, `format` 1), read without unpickling. The JSON: `scenario_name`, `central_body`, `epoch_utc`, `spacecraft`, `runs`, `failed`, `drawn` (per run, the values drawn by readable label, with the unit in the label; a density scale is `atmospheric density scale [-]`, with no spacecraft), `spread_statistic`; optional, each only when there is one: `outcomes` (per successful run, its Overview figures by `<spacecraft>.<outcome>` or `run_length`) and `outcome_units`, `failed_drawn` (per crashed run, its drawn values), `requirements` (the scenario's `monte_carlo.requirements`) and `probability_bound` (its model), `data_files` (per successful run, its reference data files by kind, with path and SHA-256), `seed` (the batch seed). Also `sensitivity_measure`, `percentile_method` and `percentiles`: the choices the batch's outcome statistics and sensitivity are read with (`engine.monte_carlo_statistics`); a summary without them reads with the defaults. A thermal batch (`kind` `thermal`, `nodes`, `case`) also keeps, when it has them, `failed_drawn` (per failed run, its drawn values) and `node_limits` (per node and range: `node`, `range` (`operating` or `survival`), `low_c`, `high_c`, `evaluated`, `outside`, `failed`, `outside_runs`, `estimate`, `confidence`, `upper_bound`) with `probability_bound`. A summary without the optional keys is read as before; an older version ignores them. The NPZ: the time axis and each spacecraft's positions and velocities per run (a thermal batch: each node's temperatures). |
| Monte Carlo report | Written by `monte-carlo --report FILE` (after a batch or with `--summarize`) and the GUI's Results › Monte Carlo › **Export report...** (`engine.monte_carlo_report`). The suffix chooses the format: `.json` or `.md`. The JSON: `kind` (`monte_carlo_report`), `format` (1), `spacemissionstudio_version`, `created_utc` (ISO 8601 with `Z`); `batch` (`scenario_name`, `kind`, `folder`, `epoch_utc`, `duration_days`, `items`, `case`); `settings` (`runs_requested`, `runs_succeeded`, `runs_failed`, `processes`, `processes_used`, `seed`, `overrides`, `note`; from `monte_carlo_settings`, null where a batch did not record them); `dispersions` and `dispersions_note`; `spread` (the statistic's model record and, per spacecraft, the 1-sigma offsets and the altitude range at the end [m], or per node or profile its extremes); `requirements` (`probability_bound`, the model record, and `results`, each requirement's fields, `evaluated`, `not_met`, `crashed`, `not_evaluated`, `estimate`, `upper_bound`, `verdict` (`met`, `not shown` or null), `not_met_runs`); `node_limits` (a thermal batch's, else null); `outcome_statistics` (`percentile_method`, `percentiles` [%], and per outcome `label`, `name`, `unit`, `n`, `minimum`, `percentiles` as `{percentile, value}`, `maximum`); `sensitivity` (`measure`, `minimum_runs`, and every pair's `drawn_value`, `outcome`, `correlation`, `n`); `crashed_runs` (`run`, `drawn` or null); `provenance` (from `archive.provenance.json`: the scenario's SHA-256, file and file SHA-256, `versions`, `batch_made_utc`, `rng_seeds`, `models`, and `data_files`, each kind, SHA-256, path and runs that read it). A value that is not a number is null. The Markdown has the same sections as tables, with the view's cell text. |
| Monte Carlo Runs table CSV | Written by `monte-carlo --csv FILE` (after a batch, or with `--summarize`, by default `monte_carlo_runs.csv`) and the GUI's **Export table CSV...** (`engine.monte_carlo_report.write_runs_csv`): the Runs table of one spacecraft, node or profile (the command line's: the first): `Run`, each drawn value, where the run ended or its temperatures, its outcomes, `Status` and `Meets all requirements` when the batch has them; 9 significant digits, `nan` for no value; `<file>.provenance.json` beside it with the batch's own `archive.provenance.json`. |
| SIL report | The `sil --report` JSON (`sil.report.SilReport`) carries `provenance`: the versions, `scenario_name`, `scenario_sha256`, `created_utc`, and once the run ended `run`, that run's `provenance.json` record (the SIL copy of the scenario, without its Mission Sequence or Monte Carlo). Empty in a report written by 1.3.1 or earlier. |
| Frames | `series_frames` gives each series' frame mnemonic (N, B, L, ...) per RD2. |
| Frequency | Once per run. A series' sample interval is the dynamics step, or `sim_settings.record_interval_s` if set. |

#### 5.3.4 CCSDS orbit data messages (ICD-04)

| Item | Definition |
|---|---|
| Read and validate | OPM, OMM and OEM in KVN. Every item of the Annex A ICS is read (RD3). Errors (shall/must) and warnings (should) cite the clause. A message declaring a version other than 3.0 is checked against 3.0 rules, with a warning. |
| Write: OPM | Initial state and osculating elements (GM = 398600.436 km^3/s^2, the simulation's) in EME2000, UTC. |
| Write: OMM | From a TLE: TEME, UTC, SGP4/SGP4-XP. |
| Write: OEM | From a run: EME2000; UTC epochs converted from TDB; position in km to 1 mm; velocity in km/s to 1 um/s; Hermite (default) or Lagrange interpolation of degree 7. |
| Conversion | TLE ↔ OMM; an OPM or a TLE-based OMM becomes a scenario orbit. |
| Interoperability | GMAT R2026a reads only version 1.0 OEMs with Lagrange interpolation. See finding F-08 in `compliance/phase3_log.md` and the SUM. |
| File naming (default, AD2 3.1.6, 4.1.6, 5.1.4) | One message per spacecraft, named `<spacecraft name>.opm`, `.omm` or `.oem`, in the output directory the user chooses; this is what `ccsds-export` and `run --oem` write. The message's `CREATION_DATE` and `ORIGINATOR` identify its version and source. To be adjusted with each exchange partner (decision 9). |
| Exchange method (default, AD2 3.1.7, 4.1.7, 5.1.5) | Plain KVN text files, exchanged by whatever file transfer the partners use; the tool has no network interface for them. To be agreed with each exchange partner. |

#### 5.3.5 Space-weather files (ICD-05)

| Item | Definition |
|---|---|
| Bundled | CelesTrak SW-All (observed daily Kp/Ap and F10.7, then CelesTrak's forecast), shipped in `spacemissionstudio/data/spaceweather/`, together with NASA MSFC's prediction (13-month smoothed F10.7 and Ap at the 5th, 50th and 95th percentiles). |
| Local file | The user's CelesTrak `.txt` or `.csv` (RD4). |
| Use | `engine.spaceweather.resolve()` assembles the records for the run's span. It refuses a span outside the data, naming the range. It never accesses the network. |
| Download | `engine.spaceweather.fetch()`, only on explicit user action (GUI: the reference-data card on Home at start-up, or the Reference data dialog). |

#### 5.3.6 SPICE and Earth orientation kernels (ICD-06)

| Item | Definition |
|---|---|
| SPICE | `naif0012.tls`, `de430.bsp`, `de-403-masses.tpc`, `pck00010.tpc`, through Basilisk's data fetcher. |
| Earth PCKs | `earth_1962_*_combined.bpc` and `earth_latest_high_prec.bpc` from NAIF. Location: `~/.cache/SpaceMissionStudio/earth_orientation/` (user) or `<prefix>/share/spacemissionstudio/earth_orientation/` (installation). A manifest records the source, the SHA-256 and the last datum. |

#### 5.3.7 Basilisk (ICD-07)

The engine creates Basilisk objects through their public Python classes and
messages (`SimulationBaseClass`, `spacecraft`, `gravityEffector`,
`spiceInterface`, `msisAtmosphere`, FSW modules, ...).

- Its own SysModels (controllers, the mid-step orientation and the
  geodetic proxy) subscribe to Basilisk messages by Basilisk's messaging
  API.
- Basilisk is not modified.
- Version 2.12.0 is checked at start-up.

#### 5.3.8 Retired (ICD-08)

Retired on 2026-11-10 with SRS-I-08.

#### 5.3.9 Flight-software export (ICD-09)

| Item | Definition |
|---|---|
| Service | `export-fsw` (CLI) or the Flight Software page (Reports > Flight Software) writes one spacecraft's attitude flight software as a C project; `fsw-status` and the page check a recorded export against the scenario. |
| Format | A folder: `CMakeLists.txt`; `basilisk/` (the Basilisk 2.12.0 C sources the modules need, unchanged, with Basilisk's licence); `generated/` (C message interface, `fsw_config.[ch]`, scheduler, port tables, layout checks); `host/fsw_host.c`; `tests/` (one C unit test per module, replay traces); `ICD.md`; `TRACEABILITY.md`; `README.md`; `capture.json`; `manifest.json`. |
| Key items | `manifest.json`: `format` (1), `config_digest` (64 hex digits), `basilisk_revision`, `rate_ns`, `ports` (name, message type, size in bytes, 16-hex-digit layout hash), `files` (path to SHA-256). Trace files: magic `SMSFTRC1`, little-endian, one record per step of time in ns, written flags and raw payloads (`generated/fsw_trace.h`). |
| Record in the scenario | `Scenario.fsw_exports[]`: spacecraft, folder, `config_digest`, per-group hashes (`parts`), export time, Basilisk revision (RD1). |
| Frequency | On the user's request. |

#### 5.3.10 Software-in-the-loop link (ICD-10)

| Item | Definition |
|---|---|
| Service | `sil` (CLI) or Run in SIL mode (the run mode beside Run) runs the scenario with one spacecraft's flight software in an external program, one step at a time. |
| Parties | The tool listens; the program, started as `<program> sil <address>` with the session token in `SMS_SIL_TOKEN`, connects. |
| Transport | A Unix-domain stream socket in a folder only the user can open (Linux), or TCP on 127.0.0.1 (Windows, or on request). The protocol needs only a reliable ordered byte stream (`generated/fsw_transport.h`, `spacemissionstudio.sil.transport.Transport`). |
| Format | Frames of a 28-byte little-endian header (magic `SMSL`, contract version 1, type, sequence number, payload length, simulation time in ns, CRC-32) and a payload. HELLO carries the token, name, configuration digest, step and every port (name, message type, size, 16-hex-digit layout hash); RESET and STEP carry a written flag and the raw payload per input port; OUTPUT the program's execution time and the same per output and telemetry port. Normative: `spacemissionstudio/fsw_export/templates/SIL_CONTRACT.md`. |
| Errors | A wrong magic, version, type, length, CRC, token, step or port list; a frame out of order; no answer within the step timeout (10 s by default); a closed link; an exited program: ERROR with the reason, and the run stops. |
| Frequency | Every flight-software step of the run. |

#### 5.3.11 3D-model files (ICD-11)

| Item | Definition |
|---|---|
| Service | The 3D model editor and `spacemissionstudio model` read mesh and mass-property files; `model --export-obj` and the editor's export write `.obj`. Module `spacemissionstudio.model3d`. |
| `.obj` read | `v x y z`; `f` with three or more corners written `i`, `i/t`, `i//n` or `i/t/n`, indices from 1 or negative, polygons split into a fan; `o`/`g` names start a group (one part each; faces before any name go to `default`); `usemtl`, and `mtllib` from the model's own folder only, give a group the `Kd` colour of its first material. Everything else is ignored. No unit and no up direction are in the file: the import states the unit (m, mm, cm, in) and whether the file is Z-up or Y-up. Limits: 50 MB and 1,000,000 triangles. |
| `.obj` written | One `o` group and one material per part, triangles, metres. Export: body frame, +z up. |
| Mass-property file | JSON: `mass_kg`, `center_of_mass_m` [x, y, z], `inertia_kg_m2` (3x3 or nine numbers), optional `inertia_about` (`center_of_mass` or `origin`) and `products_of_inertia` (`tensor`, Ixy = -integral(xy dm), or `integral`). CSV: `quantity,value` rows `mass_kg`, `com_x_m`, `com_y_m`, `com_z_m`, `Ixx`, `Iyy`, `Izz`, `Ixy`, `Ixz`, `Iyz`, and the same two options. SI units, body axes, from point B. At most 1 MB. The inertia must be symmetric with positive principal moments that satisfy the triangle inequality. |
| Record in the scenario | `SpacecraftConfig.model` (parts, meshes with path, SHA-256, unit and up axis; mass-property source and values; the import's file name and SHA-256) and the applied `dry_mass_kg`, `center_of_mass_b_m`, `inertia_kg_m2`, `facets` (RD1). |
| Frequency | On the user's request. |

#### 5.3.12 IDM-CIC model files (ICD-12)

| Item | Definition |
|---|---|
| Service | `idm-info` and `idm-import` and the 3D model editor's **Import IDM-CIC model...** read an IDM-CIC model; nothing writes one. Modules `spacemissionstudio.idm` (reader) and `spacemissionstudio.idm_import` (mapping). IDM-CIC is © CNES; the reader is SpaceMissionStudio's own and uses no CNES software. |
| File | A ZIP archive with `model.xml` at its root (any case, `/` or `\` separators), UTF-8 with or without a byte-order mark. Other entries are listed, never read. Limits: 512 MiB file, 1 GiB `model.xml`; a document type or entity declaration is refused. |
| Data read | Model version, configurations (enabled elements, articulation values, optional units, tank fillings), elements and their coordinate systems, equipment (name, subsystem, colour, mass origin, manual mass and centre of gravity, margin, maturity, power modes, own properties and additional property values) and shapes (position, mass definition, the object's parameters), unit instances and occurrences (with their element-to-equipment and system-to-equipment power mode mappings), element modes, system modes (duty cycle), additional property definitions, layers' default visibility. Decimal commas, `True`/`False`, `RGB(r,g,b)`, `dd/MM/yyyy HH:mm:ss`. Versions 3.4 and 3.5; others with a note. Conventions: design note section 14 (`docs/developer/idm-cic-integration.md`). |
| Written | Into the scenario: model parts, point masses (`equipment` of kind `unit`) and stowed poses with `source_id` (the source object's `fullId`); the meshes to `models/<spacecraft>_idm.obj` beside the scenario; an `ImportRecord` (target `model`, format `idm_cic`, path, SHA-256, `details` with the property mapping as `property_map` and the body frame's origin as `origin` (`element` or `cog`) and `origin_offset_m` (its place in the body element's frame, m), values keyed by `source_id`); the applied mass properties (RD1). When chosen: sensors and actuators found by name (`mount`, the axis parameter, a product's or mapped properties' values) with an `ImportRecord` of target `devices`; the power budget's bus load, panel area and normal and battery capacity (`PowerConfig`, made when needed) with an `ImportRecord` of target `power`. |
| Frequency | On the user's request. |

## 6 Validation requirements (E.2.1<6>)

| ID | Method | Evidence |
|---|---|---|
| ICD-01 | T | `tests/test_scenario_schema.py` (incl. `test_load_scenario_rejects_an_unknown_field_naming_it`), `tests/test_migrations.py`, `tests/test_scenario_templates.py` |
| ICD-02 | T | `tests/test_cli.py` |
| ICD-03 | T | `tests/test_results.py`, `tests/test_frames.py` |
| ICD-04 | T | `tests/test_ccsds_odm.py` (Annex G examples, every rule, every ICS keyword), `tests/validation/test_v06_ccsds_oem.py` (exchange with GMAT) |
| ICD-05 | T | `tests/test_spaceweather.py` |
| ICD-06 | T | `tests/test_earth_orientation.py`, `tests/test_dependencies.py` |
| ICD-07 | T, I | the test suite against Basilisk 2.12.0 (CI); `tests/test_dependencies.py` |
| ICD-08 | - | retired |
| ICD-09 | T | `tests/test_fsw_export.py`, `tests/test_fsw_export_units.py`, `tests/test_fsw_vendored_sources.py` |
| ICD-10 | T | `tests/test_sil_contract.py` (both sides of the frames, every refusal), `tests/test_sil.py` (the C harness against the Python side) |
| ICD-11 | T | `tests/test_model3d.py` (reading, writing, limits, malformed files), `tests/test_model3d_model.py` (mass-property files) |
| ICD-12 | T | `tests/test_idm_reader.py` (archive refusals, values, graph), `tests/test_idm_import.py` (what is written, the record, re-import) |

## 7 Traceability (E.2.1<7>)

- **Backward (ICD → SRS):** column "SRS" of 5.2.
- **Forward (SRS-I-01 to SRS-I-08 → ICD):** one-to-one. ICD-nn details
  SRS-I-nn (SRS-I-08 and ICD-08 retired). ICD-09 details the export format of SRS-F-18, ICD-10 the
  SIL link of SRS-F-19, ICD-11 the 3D-model files of SRS-F-20, ICD-12
  the IDM-CIC model files of SRS-F-28.
- **Further:** the CCSDS items are traced in
  `compliance/traceability_matrix.csv`.
