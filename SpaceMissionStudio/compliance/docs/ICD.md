# SpaceMissionStudio: Interface Control Document (ICD)

DRD: ECSS-E-ST-40C Annex E
Document: SMS-ICD, issue 1 (draft), 2026-10-08. Remediation R14.

**Status:** draft, derived from the implemented interfaces of version
2.41.0. It has not been reviewed (H01), and no IRD exists (waived, D-11).
The change record below lists the interface changes of each release.
`CHANGELOG.md` lists every change of each release.

## Change record

The interface changes of each release. RD1 is the scenario file's field
list, RD5 the command list (section 2).

| Version | Interface changes |
|---|---|
| 2.1.0 | Adds the commands and the scenario fields of the model analyses and of the IDM-CIC import (ICD-12). |
| 2.1.1 | No interface change. |
| 2.2.0 | Reads and writes the same CCSDS messages as before, now also from the GUI. |
| 2.3.0 | Reads more of an IDM-CIC model. Writes devices and the power budget from it, with import records of the targets `devices` and `power`. Adds `idm-import` options and `generate-constellation --phasing-keeping` (ICD-02, ICD-12). |
| 2.4.0 | Reads a device's axis and field of view from its equipment's shapes, and writes the same fields. Can put the body frame's origin at the centre of gravity, recorded in the model record's `origin` and `origin_offset_m`. Adds `idm-import --origin` (ICD-02, ICD-12). |
| 2.5.0 | Adds thrusters to a 3D model's equipment from an IDM-CIC model's plume cones. It writes the existing equipment fields, a devices record's `model.equipment[NAME]` values, and the property target `thruster.MaxThrust` (ICD-12). Its JSON editor writes the scenario file as before. |
| 2.6.0 | Adds the `network` command (`--offline on\|off`). Reads an administrator's `policy.json` and `SPACEMISSIONSTUDIO_OFFLINE`. Refuses network use outside a download's hosts and logs it in `~/.spacemissionstudio/logs/network.log`. No longer downloads the external viewer. Puts a CycloneDX 1.6 bill of materials (`SPACEMISSIONSTUDIO_SBOM.cdx.json`) in each installer. The scenario file is as before. |
| 2.7.0 | Retires ICD-08 and the external viewer's `run` options. The scenario file loses five fields of the external viewer. Older files still have them: they are dropped on load. |
| 2.8.0 | No interface change. |
| 2.9.0 | Adds the `thermal` command (RD5) and the spacecraft's optional `thermal` section (RD1). Writes the thermal record (`kind: thermal_analysis`, with CSV, SVG and PNG beside it) and a Monte Carlo summary of kind `thermal`. A file without the section is as before. 2.8.0 refuses a file with the section, by name. |
| 2.10.0 | Adds the `plan` command and its subcommands (RD5), the scenario's optional `operations` section (RD1), the plan file (`spacemissionstudio-plan` JSON) and the operations products, each with its provenance. The products are: passes as CSV and iCalendar, activities as CSV and JSON, the command schedule, pointing predictions, OEM, AEM 2.0 and the report. Adds the API's `plan_*` functions and a Monte Carlo summary of kind `operations`. A file without the section is as before. 2.9.0 refuses a file with the section, by name. |
| 2.11.0 | Moves the scenario file to `schema_version` 5, with a spacecraft's optional `budgets` section (RD1). Adds the `budgets` command and `idm-import --budgets` (RD5), the import record target `budgets`, the API's `power_budget` and five `budget.*` findings. Opens every older file. 2.10.0 and earlier refuse every file that it saves, by its version. |
| 2.12.0 | No interface change. The scenario file (still version 5), the commands, the API and the files that they write are as before, the thermal plot files byte for byte. The `.deb` adds the AppStream metadata and the icon at more sizes, which the app does not read. |
| 2.13.0 | No interface change. The scenario file, the commands, the API and the files that they write are as in 2.12.0. **Run › Log** in the window no longer lists the run's progress lines; the log file keeps them. |
| 2.13.1 | No interface change. The window names the reaction wheels in its plots. The series, the CSV columns and the exported files keep `wheel_N`. |
| 2.14.0 | Moves the scenario file to `schema_version` 6, with the optional `monte_carlo.requirements` (RD1). Adds `monte-carlo --case N` and `--out-dir` (RD5), and exit status 5 from `monte-carlo` when a requirement with an allowed probability is not shown met (ICD-02). Adds the API's `monte_carlo_case` and the run record's optional `monte_carlo_case`. Adds the batch summary's optional `outcomes`, `outcome_units`, `failed_drawn`, `requirements`, `probability_bound` and `data_files` (still format 1). Opens every older file. 2.13.1 and earlier refuse every scenario file that it saves, by its version. 2.13.1 opens its batch summaries without the new keys. |
| 2.14.1 | No interface change. The scenario file (still version 6), the commands, the API and the files that they write are as in 2.14.0. |
| 2.14.2 | No interface change, only how quickly the window shows an area. |
| 2.15.0 | Moves the scenario file to `schema_version` 7, with the optional `monte_carlo.seed` and a thermal Monte Carlo's optional `confidence` (RD1). Adds `monte-carlo --summarize DIR`, `--csv`, `--report`, `--runs` and `--processes` (RD5). Adds the node limits table of `thermal --monte-carlo`, the Monte Carlo report (JSON or Markdown) and the Runs table CSV. Adds `archive.provenance.json`'s `monte_carlo_seed` and `monte_carlo_settings`. Adds the batch summary's optional `seed`, `node_limits`, `sensitivity_measure`, `percentile_method` and `percentiles` (still format 1), and the finding `monte_carlo.nominal_outside`. Opens every older file. 2.14.2 and earlier refuse every scenario file that it saves, by its version. 2.14.2 opens its batch summaries and ignores the new keys. |
| 2.16.0 | Moves the scenario file to `schema_version` 8, with the Monte Carlo dispersion quantity `density_scale` (RD1). Moves a spacecraft's `budgets` section to its own version 2, with the optional `pointing` budget. Adds `budgets --pointing` (with `--csv`; RD5) and the API's `pointing_budget`. Opens every older file. 2.15.0 and earlier refuse every scenario file that it saves, by its version. The batch summary is still format 1. |
| 2.17.0 | No interface change. The scenario file (still version 8), the commands, their options, exit statuses and printed output, the API and the files that they write are as in 2.16.0. The window's new paths write the files that the commands write: **Results › Compare**'s **Export JSON...** writes the bytes of `compare --out`. |
| 2.18.0 | Moves a spacecraft's `budgets` section to its own version 3, with the pointing budget's optional `attitude_fix_interval_s`, the time between attitude fixes (RD1). With it, **Add Scenario Sensors** gives a gyroscope its angle error. The scenario file stays at `schema_version` 8. The commands, their options, exit statuses and printed output and the API are as in 2.17.0. The operations form writes the `operations` section's existing fields. Opens every older file. 2.17.0 and earlier refuse a file with a `budgets` section that it saves, by the section's version. The batch summary is still format 1. |
| 2.19.0 | The `--out` of `ccsds-import`, `idm-import`, `generate-constellation`, `generate-phasing-formation` and `generate-roe-formation` copies the files that the scenario names relative to its folder into the new folder, and prints `copied <from> -> <to>` for each. When a different file of the same name is in the way, the command stops with exit status 1 and saves nothing (5.3.1.3). The scenario file stays at `schema_version` 8, and the `budgets` section at its own version 3. The other commands, their options and the API are as in 2.18.0. Opens every older file, and 2.18.0 opens every file that it saves. The batch summary is still format 1. |
| 2.20.0 | The analysis records of `--out` write their traces at record version 2 (5.3.3.5). Each trace adds `trace_version`, `id`, `kind`, `equation_id`, `model`, `data_files` and `code`, and each input and intermediate adds a `ref`. Every key of version 1 stays, and `--explain` prints the same text. The API adds `result.lineage` and `point_trace.at`. The scenario file stays at `schema_version` 8, and the `budgets` section at its own version 3. The commands and their options are as in 2.19.0. Opens every older file, and 2.19.0 opens every file that it saves. The batch summary is still format 1. |
| 2.21.0 | Adds the project file `.smsproj` (5.3.1.4), a ZIP with `manifest.json` at its own `schema_version` 1, and the command `project` with `project export FOLDER` (`--out`, `--results`) and `project import FILE FOLDER` (RD5). A refused folder or file ends with exit status 1 and writes nothing. Adds `--run N` and `--store` to `budgets --pointing`: the absolute, mean and relative errors measured from a saved run, as text or with `--csv`. The Calculation panel's **Export...** writes the trace record that **Copy JSON** copies (version 2, 5.3.3.5). The notes that name the bundled MSFC prediction name `dec2026f10-prd.txt`. The scenario file stays at `schema_version` 8, and the `budgets` section at its own version 3. The other commands and their options are as in 2.20.0. Opens every older file, and 2.20.0 opens every file that it saves. The batch summary is still format 1. |
| 2.23.0 | No change to an exchanged file: the scenario file stays at `schema_version` 9, the `budgets` section at its own version 3, the batch summary at format 1, `trace.json` at its format, and the project file's manifest at version 1. The commands, their options and the API are as in 2.22.0. The new traces are shown in the app; the design checks' record and CSV tables do not change. |
| 2.22.0 | Moves the scenario file to `schema_version` 9 (5.3.1.2): the Monte Carlo dispersion quantities `burn_magnitude_error`, `burn_direction_error`, `thruster_force_error`, `thruster_misalignment`, `wheel_coulomb_friction`, `wheel_torque_bias`, `propellant_mass_kg` and `center_of_mass_b_m`, and the optional `monte_carlo.outcomes` and `monte_carlo.sampling`. Opens every older file. 2.21.0 and earlier refuse every file that it saves, by its version. `run --out-dir` writes `trace.json` (5.3.3.11), and with `--explain` also the calculation report. `monte-carlo` adds `--add-cases M` and prints how each requirement converges. The batch summary stays format 1: it adds the optional `added_cases` and `sampling`, and its drawn values and outcomes add the labels of the new errors and of the custom outcomes. The `budgets` section stays at its own version 3, and the project file's manifest at its version 1. The other commands, their options and the API are as in 2.21.0. |
| 2.24.0 | No interface change. The scenario file stays at `schema_version` 9, the `budgets` section at its own version 3, the batch summary at format 1, `trace.json` at its format, and the project file's manifest at version 1. The commands, their options and the API are as in 2.23.0. The new engine functions for developers (`engine/pipeline.py`, `engine/build_journal.py`) write no file, and the lineage of a series keeps its keys. |
| 2.25.0 | Adds the command `pipeline SCENARIO` with `--format text`, `json` or `dot` (RD5): it builds the scenario without a run and prints its pipeline. Exit status 1 for an invalid file, 2 without Basilisk, 3 when the build fails. `run --out-dir` and `monte-carlo --case N --out-dir` also write `pipeline.json` (5.3.3.12, format 1), the record that `pipeline --format json` prints; the file of a run has `journal` from the build journal, a Monte Carlo case's has `null`. `trace.json` keeps its format and keys; the `configured_by` list of a series now names the fields and parameters that the build set on its module (TR-99), so some lists are longer or shorter. `api.run` builds with the build journal and gives the same results. The package adds `schema/field_usage.json`, a file that the app reads, not an exchanged file. The scenario file stays at `schema_version` 9, the `budgets` section at its own version 3, the batch summary at format 1, and the project file's manifest at version 1. The other commands, their options and the API are as in 2.24.0. |
| 2.26.0 | Moves the scenario file to `schema_version` 10 (5.3.1.2): the app writes a `scenario_id` when it first saves a file, and older files migrate without one (HF-06). `run` exits with status 6 when the run completed but its results are affected, and `validate` with status 5 for an initial state that cannot be flown (HF-01). `gui [SCENARIO]` opens a file, and a file that cannot be read stops with status 1 (X-01). `kernels-status` prints a `WARN` line for a NAIF kernel whose SHA-256 differs from the published file (HF-O5). Exported series CSV files start with `#` comment lines that give the series, unit, frame and time scale (HF-15). A run records each impulsive burn of a Mission Sequence as `<sc>.impulsive_burn.position_at_burn_N`, `velocity_before_burn_N` and `delta_v_N`, and an OEM file starts a new segment at each burn (SIM-04). A run's provenance adds `record_interval_s` and `effective_record_interval_s` (SIM-10), and the comparison JSON adds `environment_differences` (HF-10). A reproduction bundle from the app holds `pipeline.json` and `command_summary.csv` as the run folder of `run --out-dir` does (CQ-05). Monte Carlo `add_cases` reads the earlier cases from the batch summary only and refuses a batch without one with status 1 (BLD-01). |
| 2.27.0 | The scenario file stays at `schema_version` 10, and no field is added: the templates, a new spacecraft and the spacecraft presets carry a 3D model in the existing model section, which sets the mass properties (decisions MDL-1 to MDL-3). `sil` adds `--debug` (no handshake or step time limit and no deadline; it refuses `--deadline-ms` with status 2) and `--wrapper COMMAND`, which implies `--debug` (RD5). `sil --report` and `--residuals-csv` are now written when the run fails too, for the steps run before it: the report has `"completed": false` and gives the reason as its first warning. Its keys and the exit statuses are unchanged (SW-03). |
| 2.28.0 | No interface change. The scenario file stays at `schema_version` 10, and no field is added. The templates use existing fields only; template 48 is new, and templates 23, 26, 35 and 36 fill the existing thermal section. The `budgets` section stays at its own version 3, the batch summary at format 1, `trace.json` and `pipeline.json` at their formats, and the project file's manifest at version 1. The commands, their options and the API are as in 2.27.0. `schema/field_usage.json`, a file that the app reads, lists template 48 and the albedo fields. |
| 2.29.0 | The scenario file stays at `schema_version` 10. A spacecraft's `thermal` section moves to its own version 5 (RD1, decisions TW-01 and TM-01): version 2 adds the optional `margins`, 3 a case's `epoch_utc`, `beta_extreme`, `beta_target_deg` and `attitude`, 4 the optional `radiation`, and 5 a node's optional `mesh`. A model is saved at the lowest version that holds what it uses, and every earlier version opens; 2.28.0 and older open only version 1, and the meshed templates 33, 34 and 48 are at version 5. The 3D model adds the optional `groups` and a part's `group`, written only when set, and imports STL, glTF 2.0 and (with the optional reader) STEP files (5.3.11.4, 5.3.11.5). Adds `model --export-gltf`, `thermal --element-size` (with `--generate`, which now meshes) and `sil --trace-dir DIR` (RD5). `thermal.json` adds `results.worst_case`, each case's `flight`, `model.beta_year_deg` and `studies`; the thermal exports add `thermal_worst_case.csv` and, for a meshed case, `thermal_<case>_elements.csv` and `thermal_<case>_element_temperature.csv`. New files: the build record `build.json` (`fil.build`, format 1, ICD-09) and the SIL run record (ICD-10). The `sil --report` JSON keeps its keys (`jitter_s` stays the standard deviation). The `budgets` section stays at its own version 3, the batch summary at format 1, `trace.json` and `pipeline.json` at their formats, and the project file's manifest at version 1. |
| 2.30.0 | Moves the scenario file to `schema_version` 14 (5.3.1.2, RD1): 11 adds a solar array's optional `drive`, `drive_max_rate_deg_s` and `drive_initial_angle_deg` (decisions SAD-1 to SAD-7); 12 the optional `links` between two terminals (XL-1); 13 a spacecraft's optional `attitude_timeline` for `fsw_mode` `attitudeTimeline` (AT-1 to AT-8); 14 an orbit's `type` `libration_point` with six `libration_*` fields (LP-1 to LP-14). Each migration only sets the version, so every older file opens; a file of version 11 or newer does not open in 2.29.0 or earlier. A spacecraft's `thermal` section moves to its own version 6, which adds `mesh.element_type`, `mesh.face_sizes_m` and `generation`, each written only when used, so a version 5 model saves byte for byte as before (MW-01). A run records `link.<name>.*` series for each link, `<sc>.attitude_timeline.entry`, `.primary_error_deg`, `.secondary_error_deg` and `.degenerate`, each array's drive angle and angle to the Sun, and `<name>.libration.position_R` with the distance from the point. A reaction wheel's actuator params take `U_s` [kg·m] and `U_d` [kg·m²], used with `RWModel` `JitterSimple`. Adds the commands `wheel-jitter` and `control-margins` (with `--gains-only`) and `model-analyses --wheel-margin`; `model_analyses.json` adds `disturbances.sizing` (RD5). Template 32's run adds the `<spacecraft>.blinding.*` series of its star tracker; templates 49 and 50 are new. The `budgets` section stays at its own version 3, the batch summary at format 1, `trace.json` and `pipeline.json` at their formats, and the project file's manifest at version 1. |
| 2.31.0 | Moves the scenario file to `schema_version` 16 (5.3.1.2, RD1): 15 adds a spacecraft's optional `control_design`, the bandwidth, damping ratio and inertia axis that its attitude gains were worked out from (decisions GD-1 to GD-6); 16 adds the `sim_settings.integrator` value `dp87`, for orbit-only runs (LRI-1 to LRI-6). Each migration only sets the version, so every older file opens; a file of version 15 or newer does not open in 2.30.0 or earlier. With `rkf78`, `rkf45` and `dp87` the eclipse, the air density and the wind come from the state at mid-step. Thus the values of such runs can differ from 2.30.0's, and their sunlight, density and power series are stamped half a step before their step (MSE-1 to MSE-4, `docs/changes.md`). `control_margins.json` adds `design` for a spacecraft with one. An orbit batch's result set adds the altitude and offset `_envelope` series (MC-54). Results › Plots › Export all adds a CSV that names its frame for a plot shown in another frame (TR-R4-17 to TR-R4-19). The configuration adds `dynamics.prince_dormand_relative_tolerance`, `dynamics.prince_dormand_absolute_tolerance` and `checks.long_step_prince_dormand_s`. The `thermal` section stays at its own version 6, the `budgets` section at 3, the batch summary at format 1, `trace.json` and `pipeline.json` at their formats, and the project file's manifest at version 1. |
| 2.32.0 | Moves the scenario file to `schema_version` 28 (5.3.1.2, RD1): 17 a 3D model's `joints`; 18 the sensors `gnss_receiver`, `fine_sun_sensor` and `accelerometer` and the blinded star tracker drift; 19 the `fsw_mode` values `spinStabilised` and `momentumBias` and the actuator `control_moment_gyro`; 20 `slosh`; 21 the atmosphere `jacchia_roberts`; 22 `facet_shadowing`; 23 the `firmware` section (its own version 1); 24 more libration-point orbits and `libration_station_keeping`; 25 body-fixed antennas and `forward_from` on links; 26 end stops, two axes and power of array drives; 27 the task rates, the gravity order and an atmosphere of your own; 28 an orbit's `element_frame`. Each migration only sets the version, so every older file opens; a file of version 17 or newer does not open in 2.31.0 or earlier. A spacecraft's `thermal` section moves to its own version 11, and a model is saved at the lowest version that holds what it uses. Adds the commands `export-script`, `import-script`, `fil`, `radiation-belts`, `radiation-maps` and `snapshot`, and options of `sil`, `thermal`, `budgets` and `spacecraft model` (RD5). New files: the script (5.3.3.13), the firmware test evidence `fil_report.json` (5.3.3.14, format 1), and JUnit XML and Markdown test summaries (5.3.3.15). The SIL contract adds version 2, for programs with variable-length ports; version 1 is unchanged. `rkf45` takes its own tolerances, so the values of rkf45 runs move (RKT-1, `docs/changes.md`). The configuration adds `dynamics.rkf45_relative_tolerance`, `dynamics.rkf45_absolute_tolerance`, `dynamics.conservation_tolerance_fixed_step`, `results.proximity_event_range_m` and three `libration_station_keeping.*` parameters, and the default of `dynamics.conservation_tolerance` is 1e-6. An OEM or CSV exported in the app from a run older than the editor starts with a STALE comment line (DEC-11546). The `budgets` section stays at its own version 3, the batch summary at format 1, and the project file's manifest at version 1. |
| 2.33.0 | Moves the scenario file to `schema_version` 33 (5.3.1.2, RD1): 29 the optional `sweep` section; 30 `sim_settings.ephemeris` (`DE430` or `DE440`); 31 the optional `solve` section; 32 the optional `overrides`; 33 the Monte Carlo dispersion quantity `attribute` with its `target`. Each migration only sets the version, so every older file opens; a file of version 29 or newer does not open in 2.32.0 or earlier. Adds the commands `sweep`, `solve` and `ephemeris` (RD5), and `sweep` and `solve` to the meanings of exit codes 3 and 5. New files: `sweep.json` and the sweep points table (5.3.3.16, format 1), and the solve record (5.3.3.17, format 1). `pipeline.json` adds `overrides` for a scenario with overrides, and the journal's `source` can be `override`; its format stays. A plugin can declare `add_module_override`. The values of existing runs do not change. The `thermal` section stays at its own version 11, the `budgets` section at 3, the `firmware` section at 1, the batch summary at format 1, and the project file's manifest at version 1. |
| 2.34.0 | Moves the scenario file to `schema_version` 36 (5.3.1.2, RD1): 34 a spacecraft's optional `earth_radiation_pressure`; 35 a gravity degree above 0 around the Moon, Venus, Mercury and Jupiter, and magnetic devices around Mercury and Jupiter; 36 a spacecraft's optional `flight_software`, and in the `firmware` section a `sil` entry's `commands` and a project's own `build`. Each migration only sets the version, so every older file opens; a file of version 34 or newer does not open in 2.33.0 or earlier. The `budgets` section moves to its own version 4 (`run`, `link_tables`). A spacecraft's `thermal` section moves to its own version 12 (`radiation.driven_arrays`), and a model is saved at the lowest version that holds what it uses. Adds the command `radiation-dose` and options of `sil` (`--also`, `--telemetry-port`, `--telemetry-interval`), `monte-carlo` (`--sil`), `fil` (`--run-build-commands`) and `budgets` (`--report`) (RD5). The SIL contract adds version 3, for programs with commands and events; versions 1 and 2 are unchanged. The export adds the starters in Python and C++, `icd.json` and `icd.xtce.xml` (5.3.9). The SIL report can have `commands`, `events`, `telemetry_link` and `others`, and a batch flown with programs `flight_software` and the `sil_*` outcomes. A run can send CCSDS space packets to a UDP port of the same computer (5.3.10). The values of existing runs do not change; ray-traced thermal **Arrays** with drawn fixed wings gives other temperatures (MA-05, `docs/changes.md`). The `firmware` section stays at its own version 1, the batch summary at format 1, and the project file's manifest at version 1. |
| 2.35.0 | Moves the scenario file to `schema_version` 38 (5.3.1.2, RD1): 37 a spacecraft's optional `detumble`; 38 more values of `event_kind` in a `propagate` step, and a `maneuver` step's optional `burn` `finite` with its fields. Each migration only sets the version, so every older file opens; a file of version 37 or newer does not open in 2.34.0 or earlier. A reaction wheel's actuator params take `radial_mode_hz`, `radial_damping`, `rocking_mode_hz`, `rocking_damping` and `rotor_inertia_ratio`, which only the pointing budget reads (WJ-11). Adds the commands `orbit-design`, `coverage`, `orbit-knowledge`, `sun-outages` and `make-tle`, and to `compare` the option `--trajectory` and a CCSDS OEM file in place of a run number (RD5). `sweep` and `solve` can change `maneuver.burn_time_s`. A run whose thrusters fire in pulses uses `rkf45` in place of `rkf78`, so its values change; its provenance names the integrator that ran (TPI-1 and TPI-2, `docs/changes.md`). `packaging/install.ps1` loses `-Python` and `-BasiliskWheel` and adds `-Stack` (WIN-3). The `budgets` section stays at its own version 4, the `thermal` section at 12, the `firmware` section at 1, the batch summary at format 1, and the project file's manifest at version 1. |
| 2.36.0 | Moves the scenario file to `schema_version` 44 (5.3.1.2, RD1): 39 a spacecraft's `hinged_segments` and `sliding_segments`; 40 the drive, the latch and the cells of a segment; 41 the optional `dockings`; 42 the optional `contact_studies`; 43 a docking's optional `approach`; 44 its optional `port_1_segment`. Each migration only sets the version, so every older file opens; a file of version 39 or newer does not open in 2.35.0 or earlier. Adds the command `contact` (RD5). Results have new series for joints, dockings and approaches. The app runs on Basilisk 2.13.0, so some values of existing runs move a little, and exported flight software needs a C11 compiler (B213-1 to B213-11, `docs/changes.md`). The `budgets` section stays at its own version 4, the `thermal` section at 12, the `firmware` section at 1, the batch summary at format 1, and the project file's manifest at version 1. |
| 2.37.0 | Moves the scenario file to `schema_version` 46 (5.3.1.2, RD1): 45 the optional `payloads`; 46 a spacecraft's optional `ground_link`. Each migration only sets the version, so every older file opens; a file of version 45 or newer does not open in 2.36.0 or earlier. Adds the ground link (ICD-13): CCSDS space packets over TCP or UDP on this computer, their description in XTCE 1.2, and the files for Yamcs and AIT-Core. Adds the commands `payloads` and `ground-link`, and `--ground-link`, `--ground-commands` and `--repeat-commands` (RD5). The window shows quaternions with the scalar part last; the results, the CSV files and the firmware interface keep it first. No value of an existing run changes. The `budgets` section stays at its own version 4, the `thermal` section at 12, the `firmware` section at 1, the batch summary at format 1, and the project file's manifest at version 1. |
| 2.38.0 | Moves the scenario file to `schema_version` 49 (5.3.1.2, RD1): 47 a spacecraft's optional `cfs`; 48 the optional flight software module `designedController` with its table `design`; 49 the interface `control_law` of a project in the `firmware` section. Each migration only sets the version, so every older file opens; a file of version 47 or newer does not open in 2.37.0 or earlier. Adds the link to NASA cFS (ICD-14): messages on its Software Bus over UDP on this computer, commands back, and the files for a cFS. Adds the commands `cfs` and `controller-test`, and `--cfs` with its options to `run` and `sil` (RD5). The exported flight software can hold a user's own controller, and its interface document names the parts that stay in the simulation without the word Python. Results change by rounding only, but for a formation with the continuous control law (`docs/changes.md`). The `budgets` section stays at its own version 4, the `thermal` section at 12, the `firmware` section at 1, the batch summary at format 1, and the project file's manifest at version 1. |
| 2.39.0 | The scenario file stays at `schema_version` 49, and no field is added, so 2.38.0 opens a file saved with 2.39.0. The results of a run with Target pointing have one new series, `<name>.target_pointing.pointing_error_deg` [deg] (decision VAL-11); saved runs from before still open. No other result, command or file changes. The `budgets` section stays at its own version 4, the `thermal` section at 12, the `firmware` section at 1, the batch summary at format 1, and the project file's manifest at version 1. |
| 2.40.0 | The scenario file stays at `schema_version` 49, and no field is added, so 2.38.0 and 2.39.0 open a file saved with 2.40.0. The modules `midStepOrientation_<body>` and `geodeticProxy_<spacecraft>` of a run are gone: an `overrides` entry that names one has to be taken out, and the seeds in a run's provenance no longer list them (decisions B213-12 and B213-13). An exported script belongs to the version that wrote it. The space-weather import also reads CelesTrak's `SW-All.txt` (E2E-D3). `thermal --sweep` and `--sensitivity` without `--case` take the case "nominal", or else the first case. The recovery file is one for each running copy of the app, `recovery.json`, `recovery-2.json` and so on (E2E-D5). The `budgets` section stays at its own version 4, the `thermal` section at 12, the `firmware` section at 1, the batch summary at format 1, and the project file's manifest at version 1. |
| 2.41.0 | The scenario file stays at `schema_version` 49, and no field is added, so 2.38.0, 2.39.0 and 2.40.0 open a file saved with 2.41.0. New file: the settings of the app (5.3.3.18, version 1), which is not part of a scenario. A program that is built in the app can name sensors of its spacecraft in its `HELLO`, and then gets them as further input ports (CFT-1). The SIL contract's versions and the exported projects stay as they are. The environment variable `SPACEMISSIONSTUDIO_CORES_FREE` gives the processor cores that a batch leaves free (PREF-5). Six corrections change values, not formats (`docs/changes.md`). An exported script belongs to the version that wrote it. The `budgets` section stays at its own version 4, the `thermal` section at 12, the `firmware` section at 1, the batch summary at format 1, and the project file's manifest at version 1. |

## 1 Introduction (E.2.1<1>)

This ICD defines the external interfaces of SpaceMissionStudio: how users
and other software give data to it and receive data from it. It details
the interface requirements SRS-I-01 to SRS-I-08 of the SRS.

The ICD is for the developers of tools that exchange files with
SpaceMissionStudio, and for its own developers. Section 5.2 gives the
requirements. Section 5.3 gives the design of each interface: its
service, data items, format, ranges, units and frequency.

## 2 Applicable and reference documents (E.2.1<2>)

| Ref. | Document |
|---|---|
| AD1 | SRS (`SRS.md`) |
| AD2 | CCSDS 502.0-B-3, Orbit Data Messages |
| AD3 | ECSS-E-ST-10-09C (frames and time) |
| RD1 | `ICD_scenario_fields.md`, generated field dictionary of the scenario file. Annex A of the PDF edition. |
| RD2 | `CSD.md`, coordinate systems and time scales |
| RD3 | `compliance/ics_ccsds_502.csv`, CCSDS Annex A conformance statement |
| RD4 | CelesTrak space-weather format, `https://celestrak.org/SpaceData/SpaceWx-format.php` |
| RD5 | `ICD_cli.md`, generated command and argument list of the CLI. Annex B of the PDF edition. |

## 3 Terms, definitions and abbreviated terms (E.2.1<3>)

The terms are as in the SRS. This document also uses these abbreviated
terms:

| Term | Meaning |
|---|---|
| AEM | Attitude Ephemeris Message (CCSDS) |
| CRC | Cyclic redundancy check |
| CSV | Comma-separated values |
| FSW | Flight software |
| ICS | Implementation conformance statement |
| IRD | Interface requirements document |
| KVN | Keyword = value notation (CCSDS) |
| NPZ | The NumPy archive of arrays (`.npz`) |
| OEM, OMM, OPM | Orbit Ephemeris Message, Orbit Mean-Elements Message, Orbit Parameter Message (CCSDS, AD2) |
| PCK | Planetary constants kernel (SPICE) |
| SIL | Software in the loop |
| TDB | Barycentric Dynamical Time |
| TEME | True equator, mean equinox (the frame of a TLE) |
| TLE | Two-line element set |
| UTC | Coordinated Universal Time |

## 4 Software overview (E.2.1<4>)

See SRS section 4 for the software overview.

## 5 Requirements and design

### 5.1 General provisions (E.2.1<5.1>)

- **Identifiers:** each interface requirement has an identifier `ICD-nn`.
  It is traced to the SRS interface requirement that it details.
- **Units:** SI, unless the format prescribes other units. CCSDS messages
  use km and km/s, as AD2 requires.
- **Naming conventions:** RD2 and coding standard rule C-3. Units and
  frames appear as suffixes, for example `r_BN_N`, `semi_major_axis_km`
  and `inclination_deg`.

### 5.2 Interface requirements (E.2.1<5.2>)

| ID | Requirement | SRS |
|---|---|---|
| ICD-01 | Scenario files are UTF-8 JSON with the fields of RD1. Files of an older `schema_version` are migrated on load. An unknown field is refused with an error naming it. | SRS-I-01 |
| ICD-02 | The command-line interface is `spacemissionstudio <command> [arguments]`. Commands and arguments are those of RD5. The exit status is 0 on success, 1 on an input or validation error, 2 when a required component is missing or on a usage error, 3 when a run or analysis fails, 4 on an internal error, 5 when the command ran and its check did not pass, and 6 when a run ended but a finding makes its results invalid or partial. Section 5.3.2 defines each exit status. | SRS-I-02 |
| ICD-03 | Each result series is one CSV file. The first column is `time_s`. Columns are named `<column>_<unit>`. A run writes a `provenance.json` alongside its results, and `run` also writes the scenario as run (`scenario_as_run.json`), how its numbers were computed (`trace.json`) and its modules and their connections (`pipeline.json`). | SRS-I-03 |
| ICD-04 | CCSDS OPM, OMM and OEM are read and written in KVN per AD2. The items supported are those in RD3. | SRS-I-04 |
| ICD-05 | Space weather is read from CelesTrak SW-All files (CSV or legacy text, RD4) and from NASA MSFC prediction tables. Files are validated for coverage before use. | SRS-I-05 |
| ICD-06 | SPICE kernels come from Basilisk's data fetcher. IERS-based NAIF Earth PCKs come from the user directory or the installation directory. | SRS-I-06 |
| ICD-07 | Basilisk is used only through its public Python API (2.13.0). | SRS-I-07 |
| ICD-08 | Retired (2026-11-10), with SRS-I-08. | SRS-I-08 |
| ICD-09 | A flight-software export is a folder holding a standalone C project for one spacecraft, its interface control document, its traceability table, a `manifest.json` with the configuration digest and the SHA-256 of every file, and the recorded run (`capture.json`, `tests/data/*.trace`). | SRS-F-18 |
| ICD-10 | A software-in-the-loop run exchanges frames of the SIL transport contract, version 1 (`SIL_CONTRACT.md` in every export), between the tool and the flight-software program it started: HELLO with the program's ports and layout hashes, RESET, one STEP and OUTPUT per step, ERROR, BYE. | SRS-F-19 |
| ICD-11 | A spacecraft's 3D model reads Wavefront `.obj` meshes (and their `.mtl` colours) and mass-property files in JSON or CSV, as defined in 5.3.11, and writes `.obj`/`.mtl` on request. | SRS-F-20 |
| ICD-12 | A spacecraft's 3D model is built or updated from an IDM-CIC model file (`.idm`, IDM-CIC (c) CNES), read only, as defined in 5.3.12. | SRS-F-28 |
| ICD-13 | A run exchanges CCSDS space packets with a ground tool on the same computer, as defined in 5.3.13. An XTCE 1.2 file describes them. | SRS-F-33 |
| ICD-14 | A run exchanges cFS messages with the Software Bus of a NASA cFS on the same computer, as defined in 5.3.14. | SRS-F-34 |

The interfaces are of three kinds:

- **Software to software:** ICD-04 to ICD-14.
- **Software to hardware:** none. The tool uses only the host computer.
- **Man-machine:** the GUI and the CLI (ICD-02). The SUM describes the
  GUI.

### 5.3 Interface design (E.2.1<5.3>)

Each interface of 5.2 is defined below: its service, data items, format,
ranges, units and frequency. RD1 is the scenario file's complete field
list. It is generated from the code, so it cannot drift from the code.

**Interface summary.** "In" is data that SpaceMissionStudio reads; "out"
is data that it writes.

| ID | Interface | Direction | Format | Standard | Owner module |
|---|---|---|---|---|---|
| ICD-01 | Scenario file | In and out | JSON (UTF-8); project configuration in YAML; project file `.smsproj` (ZIP, 5.3.1.4) | The app's own, `schema_version` 49 | `spacemissionstudio.schema` |
| ICD-02 | Command-line interface | In and out | Command and arguments; text output; exit status | The app's own (RD5) | `spacemissionstudio.cli` |
| ICD-03 | Results | Out; `reproduce`, `monte-carlo --case` and `--summarize` read some of them | CSV, JSON, NPZ, Markdown | The app's own | `spacemissionstudio.engine` |
| ICD-04 | CCSDS orbit data messages | In and out | KVN text | CCSDS 502.0-B-3 (AD2) | `spacemissionstudio.engine.ccsds_odm` |
| ICD-05 | Space-weather files | In | CelesTrak SW-All (CSV or text); NASA MSFC tables | CelesTrak format (RD4) | `spacemissionstudio.engine.spaceweather` |
| ICD-06 | SPICE and Earth orientation kernels | In | SPICE kernels | NAIF SPICE | `spacemissionstudio.engine.kernels`, `spacemissionstudio.engine.earth_orientation` |
| ICD-07 | Basilisk | Calls in the same process | Python API | Basilisk 2.13.0 | `spacemissionstudio.engine` |
| ICD-08 | Retired | - | - | - | - |
| ICD-09 | Flight-software export | Out; `fsw-status` reads it | A folder: C project, JSON, binary traces | The app's own | `spacemissionstudio.fsw_export` |
| ICD-10 | Software-in-the-loop link | In and out | Binary frames over a byte stream | SIL transport contract, version 1 | `spacemissionstudio.sil` |
| ICD-11 | 3D-model files | In; `.obj` and `.mtl` also out | Wavefront OBJ and MTL; JSON or CSV | Wavefront OBJ; the app's own | `spacemissionstudio.model3d` |
| ICD-12 | IDM-CIC model files | In | ZIP archive with `model.xml` | IDM-CIC 3.4 and 3.5 (© CNES) | `spacemissionstudio.idm`, `spacemissionstudio.idm_import` |
| ICD-13 | Ground link | Telemetry out; commands in, on request | Space packets over TCP or UDP; XTCE file | CCSDS 133.0-B, 301.0-B (CUC); XTCE 1.2 | `spacemissionstudio.ground_link`, `cpp/ground_link`, `cpp/link` |
| ICD-14 | cFS | Telemetry of the flight software out; commands in | cFS messages over UDP | CCSDS 133.0-B as in cFS (© NASA) | `spacemissionstudio.cfs`, `cpp/cfs`, `cpp/link` |

#### 5.3.1 Scenario file (ICD-01)

| Item | Definition |
|---|---|
| Service | Complete description of one simulation. Read by the GUI, the CLI and the engine; written by the GUI and by `ccsds-import`. |
| Format | JSON object; root `Scenario`. Every field, its type, default and unit are in RD1, generated from `spacemissionstudio/schema/scenario.py` and `command.py`. |
| Range and initial values | As in RD1 and each class's `validate()`. An invalid value is refused with a message naming the field. |
| Frequency | On load and save. |

##### 5.3.1.1 Key items

| Field | Type | Unit | Range and rule |
|---|---|---|---|
| `epoch_utc` | string | ISO 8601, UTC | Required. |
| `spacecraft` | list | - | One or more items. |
| `gravity.central_body` | string | - | The central body. |
| `gravity.central_body_degree` | integer | - | 0 to 180. |
| `sim_settings.duration_days` | number | day | Greater than 0. Runs over 100 days are segmented. |
| `sim_settings.dynamics_task_rate_s` | number | s | Greater than 0 s; default 10. |
| `space_weather.source` | string | - | `bundled` or `local_file`. |

A minimal scenario file. Every other field takes its default (RD1):

```json
{
  "name": "LEO example",
  "schema_version": 49,
  "epoch_utc": "2030-01-01T00:00:00",
  "spacecraft": [
    {
      "name": "sat-1",
      "orbit": {
        "type": "classical_elements",
        "semi_major_axis_km": 6928.0,
        "eccentricity": 0.001,
        "inclination_deg": 97.6,
        "raan_deg": 0.0,
        "arg_periapsis_deg": 0.0,
        "true_anomaly_deg": 0.0
      }
    }
  ],
  "sim_settings": {"duration_days": 1.0, "dynamics_task_rate_s": 10.0}
}
```

##### 5.3.1.2 Versioning

The scenario file's `schema_version` is currently 49.
`schema/migrations.py` upgrades older files on load.

| `schema_version` | Adds | Does not open in |
|---|---|---|
| 5 | The optional `budgets` section of a spacecraft | SpaceMissionStudio 2.10.0 or earlier |
| 6 | The optional `monte_carlo.requirements` | 2.13.1 or earlier |
| 7 | The optional `monte_carlo.seed` and a thermal Monte Carlo's optional `confidence` | 2.14.2 or earlier |
| 8 | The Monte Carlo dispersion quantity `density_scale`: a scale with no unit on the atmospheric density that drag reads, whose `spacecraft` is empty | 2.15.0 or earlier |
| 9 | The Monte Carlo dispersion quantities `burn_magnitude_error` [%] and `burn_direction_error` [deg]: the execution errors of a spacecraft's burns in the Mission Sequence, drawn again for each burn; `thruster_force_error` [%] and `thruster_misalignment` [deg]: the errors of each thruster of a spacecraft; `wheel_coulomb_friction` and `wheel_torque_bias` [N*m]: the errors of each reaction wheel of a spacecraft; `propellant_mass_kg` [kg] and `center_of_mass_b_m` [m]: a spacecraft's propellant load and centre of mass. The optional `monte_carlo.outcomes` (custom outcomes: `name`, `spacecraft`, `series`, `reduction`, `column`); a requirement's `outcome` may name one of its spacecraft. The optional `monte_carlo.sampling` (`random`, the default, or `latin_hypercube`) | 2.21.0 or earlier |
| 10 | The optional `scenario_id`, which study the file is; the app writes one when it first saves a file | 2.25.0 or earlier |
| 11 | A solar array's optional `drive` (`fixed`, the default, or `sun_tracking`), `drive_max_rate_deg_s` [deg/s] and `drive_initial_angle_deg` [deg]: a solar array drive that turns the array about its deploy direction toward the Sun, or holds it turned; each written only when it differs from its default | 2.29.0 or earlier |
| 12 | The optional `links`: radio links between two terminals, each a spacecraft or a ground station (`name`, `transmitter`, `receiver`, `frequency_hz` [Hz], `tx_power_w` [W], `tx_antenna_gain_dbi` and `rx_antenna_gain_dbi` [dBi], `system_noise_temp_k` [K], `data_rate_bps` [bit/s], `implementation_loss_db` and `required_ebno_db` [dB], `light_time`, `grazing_altitude_km` [km], `occulting_bodies`). A run with links records `link.<name>.range` [m], `range_rate` [m/s], `light_time` [s], `doppler` [Hz], `doppler_rate` [Hz/s], `in_view` [-], `margin` [dB], `link_closed` [-] and `data_volume` [bit] (decision XL-1) | 2.29.0 or earlier |
| 13 | A spacecraft's optional `attitude_timeline` for `fsw_mode` `attitudeTimeline`: a list of pointing entries, each with `name`, `start` (`time`, `eclipse_entry`, `eclipse_exit`, `pass_start`, `pass_end`, `periapsis` or `apoapsis`), `time_s` [s] (start `time`), `ground_station` (pass starts), `primary_axis_b`, `primary_target`, `secondary_axis_b` and `secondary_target`; a target has `kind` (`sun`, `nadir`, `velocity`, `orbit_normal`, `ground_station`, `body`, `spacecraft` or `inertial`); written only when set | 2.29.0 or earlier |
| 14 | An orbit's `type` `libration_point` with `libration_system` (`sun_earth` or `earth_moon`), `libration_point` (`L1` or `L2`), `libration_family` (`halo` or `lyapunov`), `libration_branch` (`north` or `south`), `libration_amplitude_km` [km] and `libration_phase_deg` [deg]: a halo or planar Lyapunov orbit near a collinear libration point; written only for that type | 2.29.0 or earlier |
| 15 | A spacecraft's optional `control_design`: the bandwidth `natural_frequency_hz` [Hz], the `damping_ratio` [-] and the `inertia_axis` (`largest`, `mean` or `smallest` moment of inertia) that its attitude gains `control_params` `K` and `P` were worked out from (K = 4 I w_n^2, P = 2 zeta I w_n). The run applies `K` and `P`, which a file with a design must hold; written only when set (decision GD-1) | 2.30.0 or earlier |
| 16 | The `sim_settings.integrator` value `dp87`: the Prince-Dormand 8(7) embedded Runge-Kutta integrator (Basilisk's `svIntegratorAdaptiveRungeKutta` with 13 stages), for `simulation_mode` `orbit_only` only; with it the eclipse model and the atmosphere read the spacecraft state at mid-step (decisions LRI-1 to LRI-6) | 2.30.0 or earlier |
| 17 | A spacecraft's 3D model's optional `joints`: hinges, each with `name`, the `parts` and `groups` it turns, a hinge line (`origin_b_m` [m], `axis_b` [-]), `angle_deg` [deg] (the deployed model's), `stowed_angle_deg` [deg] (the stowed one's, when set), the limits `min_deg` and `max_deg` [deg] and the `solar_array` it is; written only when set (decisions ART-1 to ART-9) | 2.31.0 or earlier |
| 18 | The sensor kinds `gnss_receiver` (a fix of the position [m] and velocity [m/s] with noise, held for `update_interval_s`, none above `max_altitude_km` or with the antenna `nHat_B` too far from the zenith), `fine_sun_sensor` (two Sun angles [deg] in its field of view) and `accelerometer` (the acceleration that is not gravity [m/s^2]), and a navigation error's optional `blinded_drift_deg_h` [deg/h], the attitude drift while every star tracker is blinded; written only when set (decisions SEN-1 to SEN-8) | 2.31.0 or earlier |
| 19 | The `fsw_mode` values `spinStabilised` (spins about `fsw_params['spin_axis_b']` at `spin_rate_rpm` and turns that axis toward an inertial direction or the Sun, with thrusters or an ideal torque) and `momentumBias` (one reaction wheel with a bias speed `Omega` holds pitch on a nadir-pointing spacecraft; magnetic torque rods, if any, steady roll and yaw), and the actuator kind `control_moment_gyro` (Basilisk's VSCMG with velocity steering; at least two, with no other control actuators) (decisions ATM-1 to ATM-8) | 2.31.0 or earlier |
| 20 | The spacecraft list `slosh` of propellant slosh modes: `spring_mass` (Basilisk's linear spring-mass-damper, from a frequency and damping ratio) or `pendulum` (Basilisk's spherical pendulum); their mass is part of `dry_mass_kg` (decisions SL-1 to SL-6) | 2.31.0 or earlier |
| 21 | The `space_weather.atmosphere_model` value `jacchia_roberts`: GMAT's Jacchia-Roberts atmosphere, ported, driven by the same space weather as `nrlmsise00` (decisions JR-1 to JR-7) | 2.31.0 or earlier |
| 22 | A spacecraft's `facet_shadowing`: drag and solar radiation pressure on facets that the spacecraft's own 3D model shades (decisions FS-1 to FS-9) | 2.31.0 or earlier |
| 23 | The optional `firmware` section (its own `version` 1): the firmware projects of the firmware-in-the-loop bench. Each project has `id`, `name`, `interface` (`kind` and `version`: a device interface such as `reaction_wheel` 1, or `attitude_fsw` 1), `spacecraft`, `devices` (the wheels' actuator names; empty for each wheel), `rate_hz` [Hz], `source` (`folder`, `include`, `exclude`, `entry` with `init`, `reset`, `step` and `parse`, `include_dirs`, `defines`, `c_standard`, `warnings`, `warnings_as_errors`, `extra_flags`), `plant` (the motor drive values that differ from their defaults), `cases` (`id`, `kind` `bench` or `closed_loop`, `duration_s` [s], `initial_speed`, `profile`, `dispersions`, `runs`, `seed`, `between_runs`, `criteria`, and `faults` of the bench: `kind` `encoder_off`, `encoder_stuck`, `current_bias`, `friction`, `seized` or `bit_flip`, `start_s` and `end_s` [s], `value`, `signal`, `bit`; slice FIL-42) and `last_build`. The interfaces `magnetorquer` 1, `thruster_valve` 1, `sun_sensor` 1, `magnetometer` 1, `imu` 1, `star_tracker` 1, `power` 1, `heater` 1 and `data_handling` 1 drive all of a spacecraft's torque rods, thrusters, Sun sensor cells, or its magnetometer, IMU, star tracker, power section, thermal model's heaters or data store and name no `devices`; their faults add `unit` (the rod, thruster, cell, axis, quaternion element, battery cell, heater's thermistor or partition) and the kinds `magnetometer_off`, `magnetometer_stuck`, `coil_open`, `valve_stuck_closed`, `valve_stuck_open`, `sensor_off` and `sensor_stuck` (slices FIL-30 to FIL-35). An optional `bus` (`kind` `can`, `uart` or `space_packet`, `can_id`, `extended`, `apid`) makes the inputs arrive as frames of that bus, over SIL contract version 2 (slice FIL-43). The optional `sil` list holds requirement criteria and boundary faults for SIL runs: per entry `spacecraft`, `requirement`, `criteria` (as a case's, on the signals `pointing_error_deg`, `rate_error_deg_s`, `wheel_speed_rad_s`, `wheel_speed_fraction`, `wheel_momentum_Nms` and `control_torque_Nm`, without `scale`; slice SW-11) and `faults` (`kind` `frozen`, `dropped`, `bias`, `noise`, `delay`, `dropped_step` or `stuck_command`, `signal`, `start_s` and `end_s` [s], `value`, `steps`, `seed`; slice SW-14). Written only when the scenario has a project or SIL criteria (decisions FWS-1 to FWS-9, SC-1) | 2.31.0 or earlier |
| 24 | An orbit's `libration_point` `L3`, `L4` or `L5`, the `libration_family` values `lissajous` and `short_period`, and a Lissajous orbit's `libration_y_amplitude_km` [km] and `libration_z_phase_deg` [deg] (follow-up FU-LP, decisions LP-15 to LP-17); a spacecraft's optional `libration_station_keeping` (LP-19 to LP-22), written only when set | 2.31.0 or earlier |
| 25 | A link's optional body-fixed antenna at a spacecraft end, `tx_antenna_boresight_b` [-] (body frame) with `tx_antenna_beamwidth_deg` [deg] and the `rx_` pair, and its optional `forward_from`, the link whose data it stores and forwards; each written only when set (decisions XL-7, XL-8) | 2.31.0 or earlier |
| 26 | A Sun-tracking solar array's optional end stops `drive_min_angle_deg` and `drive_max_angle_deg` [deg], the drive `sun_tracking_two_axis` with `drive_elevation_limit_deg` [deg] and `drive_initial_elevation_deg` [deg], and `drive_power_w` [W]; each written only when set (decisions SAD-8 to SAD-10) | 2.31.0 or earlier |
| 27 | The optional `sim_settings.environment_task_rate_s` and `sim_settings.fsw_task_rate_s` [s]: the rates of the environment (eclipse, atmosphere, space weather, wind, magnetic field, albedo) and of the attitude flight software, each a whole number of dynamics steps; empty = every dynamics step, in the dynamics task; and the optional `gravity.central_body_order`, the field's order from 0 to its degree, empty = the degree; the `space_weather.atmosphere_table` value `user` with `space_weather.atmosphere_table_file`, a CSV of altitude [km], density [kg/m^3] and optionally temperature [K]; and the `space_weather.atmosphere_model` value `constant` with `space_weather.constant_density_kg_m3` [kg/m^3]. Written only when set (decisions TRATE-1 to TRATE-7, GO-1, AT-1, AT-2) | 2.31.0 or earlier |
| 28 | A `classical_elements` orbit's optional `element_frame`: `eme2000` (the default) or `body_equator`, elements measured from the central body's equator at the scenario epoch (its IAU pole from SPICE `pck00010`), around the Sun, Mercury, Venus, the Moon, Mars, Jupiter or Eros; written only when `body_equator` (decisions EF-1 to EF-5) | 2.31.0 or earlier |
| 29 | The optional `sweep` section: `variables` (each a `value` of `schema.sweep.SWEEPABLE_VALUES`, its `target` spacecraft, ground station or command label, and either `values` or `start`, `stop` and `count`), `design` (`grid` or `paired`), `thread_count` and `point_limit` (400). `spacemissionstudio sweep` flies one run per point; written only when set (decisions PS-1 to PS-8) | 2.32.0 or earlier |
| 30 | The optional `sim_settings.ephemeris`, the planetary ephemeris the run reads: `DE430` (the default, Basilisk's support data) or `DE440` (NAIF's `de440.bsp`, a consented download checked against its size and SHA-256). Written only when not `DE430` (decisions EPH-1 to EPH-5) | 2.32.0 or earlier |
| 31 | The optional `solve` section: `variables` (each a `value` of `schema.solve.SOLVABLE_VALUES`, its `target`, and optional `perturbation`, `minimum`, `maximum` and `max_step` in the value's unit), `goals` (each a `command` label, a `spacecraft`, a `quantity` of `schema.solve.GOAL_QUANTITY_NAMES`, a `target` and a `tolerance` in the quantity's unit), `max_iterations` (25) and `thread_count`. `spacemissionstudio solve` finds the values; written only when set (decisions TG-1 to TG-8) | 2.32.0 or earlier |
| 32 | The optional `overrides`, a list of values, messages and modules of the built simulation replaced on purpose: each with `kind` (`value`, `message` or `module`), `target` (its pipeline path), `reason`, and `value`, `file` (a CSV time series) or `plugin`, by kind. Written only when there is one (decisions OV-1 to OV-9) | 2.32.0 or earlier |
| 33 | The Monte Carlo dispersion quantity `attribute` and a dispersion's optional `target`: one attribute of a module of the built simulation, `<module tag>.<attribute>` as Run › Pipeline names it, drawn `uniform` or `normal` in Basilisk's unit and written after the build. Its `spacecraft` is empty, and `target` is written only when set (decisions MCA-1 to MCA-4) | 2.32.0 or earlier |
| 34 | A spacecraft's `earth_radiation_pressure`: the push of the sunlight the Earth reflects and of the infrared it emits, from Basilisk's `earthRadiationModel`, on the solar radiation pressure's area and coefficient or facets. Needs `enable_srp` and the Earth as `gravity.central_body`; written only when set (decisions ERP-1 to ERP-8) | 2.33.0 or earlier |
| 35 | `gravity.central_body_degree` and `central_body_order` around the Moon (up to 180), Mercury (100), Venus (70) and Jupiter (10); and around Mercury and Jupiter a magnetometer, `magnetic_momentum_management`, `residual_dipole_a_m2` and momentum-bias torque rods. No new field; the versions before refuse these values (the step only sets the version, decisions GF-1 to GF-6) | 2.33.0 or earlier |
| 36 | A spacecraft's optional `flight_software`: `chain` (modules of Basilisk's flight software library in the order they run, each a `module` of `schema.flight_software.CHAIN_MODULE_KINDS` and its `params`), `modes` (further pointing modes: `name`, `fsw_mode`, `fsw_params`) and `transitions` (`from_mode`, `to_mode`, `signal` of `MODE_SIGNAL_NAMES`, `test` `above` or `below`, `value` in the signal's unit, `hold_s` [s]) (decisions FCM-1 to FCM-8). In the `firmware` section, a `sil` entry's optional `commands` to the program (`time_s` [s], `name`, `arguments`; decisions CMD-1 to CMD-7), and a project `source`'s optional `build` with `commands` and `program`, the project's own build system (decisions OBC-1 to OBC-9). Each written only when set | 2.33.0 or earlier |
| 37 | A spacecraft's optional `detumble`: `until_rate_deg_s` [deg/s], `hold_s` [s] (default 60) and `gain_n_m_s` [N·m·s] (null: the published gain). From the start of the run its torque rods take out the body rate with the B-dot law while its wheels rest; then its pointing mode takes over (decisions BD-1 to BD-8). Written only when set | 2.34.0 or earlier |
| 38 | In a `mission_sequence` step of kind `propagate`: more values of `event_kind` (`ascending_node`, `descending_node`, `true_anomaly`, `altitude_rising`, `altitude_falling`, `distance_rising`, `distance_falling`, `latitude_northbound`, `latitude_southbound`, `eclipse_start`, `eclipse_end`), with their value in `true_anomaly_deg` [deg], `altitude_km` [km], `distance_km` [km] or `latitude_deg` [deg] (decisions SE-1 to SE-6). In a step of kind `maneuver`: the optional `burn` (`impulsive`, the default, or `finite`), and for a finite burn `thrust_n` [N], `isp_s` [s], the optional `burn_time_s` [s], `timing` (`start` or `centered`) and `steering` (`inertial` or `frame`) (decisions FB-1 to FB-8). Each written only when set | 2.34.0 or earlier |
| 39 | The spacecraft lists `hinged_segments` and `sliding_segments`, the moving segments of arms and booms: `name`, `attached_to` (a segment of the same list, or empty for the body), `mass_kg` [kg] (a part of `dry_mass_kg`), `joint_axis_b`, `center_of_mass_b_m` [m], `inertia_kg_m2` [kg·m²], `drive_frequency_hz` [Hz], `drive_damping_ratio` and `moves` (`[[time_s, target], ...]`); a hinged one also `joint_position_b_m` [m], `initial_angle_deg` [deg], `max_rate_deg_s` [deg/s] and `max_acceleration_deg_s2` [deg/s²], a sliding one `initial_extension_m` [m], `max_speed_m_s` [m/s] and `max_acceleration_m_s2` [m/s²] (decisions MB-1 to MB-8). Written only when set | 2.35.0 or earlier |
| 40 | Each moving segment also has `drive` (`"motor"` or `"spring"`), `latch_frequency_hz` [Hz] (0: no latch), `latch_damping_ratio`, `cell_area_m2` [m²], `cell_normal_b` and `cells_covered_until_move` (decisions MB-9 to MB-12). Their defaults do what version 39 did | 2.35.0 or earlier |
| 41 | The optional `dockings`, each two spacecraft joined at their ports: `name`, `spacecraft_1`, `spacecraft_2`, `port_1_b_m` and `port_2_b_m` [m], `axis_1_b`, `up_1_b`, `axis_2_b` and `up_2_b` (each in the body frame of its spacecraft), `starts_docked`, `capture_distance_m` [m], `capture_angle_deg` [deg], `release_at_s` [s] from the start of the run or `null`, `separation_speed_m_s` [m/s], `frequency_hz` [Hz] and `damping_ratio`. Written only when there is one (decisions MB-13 to MB-18) | 2.35.0 or earlier |
| 42 | The optional `contact_studies`, each a contact beside the run: `name`, `docking` (the name of one) or `spacecraft` (over flat ground, with `down_b`, `gravity_m_s2` [m/s^2] and `slope_deg` [deg]), the start `distance_m` [m], `offset_m` [m], `closing_speed_m_s` [m/s], `lateral_speed_m_s` [m/s], `tilt_deg` [deg] and `rate_deg_s` [deg/s], `parts_1` and `parts_2` (names of parts of the 3D models), `stiffness_n_m` [N/m], `restitution`, `friction`, `latch` and `duration_s` [s]. Written only when there is one (decisions MB-19 to MB-24) | 2.35.0 or earlier |
| 43 | A docking can have an `approach`, the guided flight of spacecraft 2 to the port: `start_s` [s], `standoff_m` [m], `transfer_speed_m_s` [m/s], `hold_s` [s], `closing_speed_m_s` [m/s], `frequency_hz` [Hz], `max_force_n` [N] and `isp_s` [s]. Written only when set (decisions MB-25 to MB-29) | 2.35.0 or earlier |
| 44 | A docking can have `port_1_segment`, the name of a segment of an arm or a boom of spacecraft 1 that carries its port. `port_1_b_m`, `axis_1_b` and `up_1_b` are then in the body frame with every joint at zero. `separation_speed_m_s` must then be 0. Written only when set (decisions MB-30 to MB-33) | 2.35.0 or earlier |
| 45 | The optional `payloads`, the instruments that the mission is flown for: `version` (of the section: the lowest one that its kinds need, 1 for `optical`, 2 for `radar`, 3 for `infrared`, 4 for `receiver`, 5 for `occultation`, 6 for `altimeter`, 7 for `surveillance`, 8 for `broadband`) and `items`, each with `name`, `kind`, `spacecraft` (names; empty: all), `equipment` or `boresight_b`, `along_b`, `altitude_km` [km], `off_nadir_deg` [deg], `power_w` and `standby_power_w` [W], `duty_cycle`, and one record under the name of its kind (`optical`, a camera with its `bands`; `radar`, an imaging radar; `infrared`, a thermal infrared camera with its `bands`; `receiver`, a receiver for the signals of ships, aircraft or devices, with its `regions`; `occultation`, a receiver of weather profiles from navigation satellites; `altimeter`, a radar or laser altimeter; `surveillance`, a camera for other satellites and debris, with its `targets`; `broadband`, an antenna with several beams for users on the ground, with its `places`). A new kind steps the section's version. Written only when there is one (decisions PAY-1 to PAY-6 and PAY-10) | 2.36.0 or earlier |
| 46 | A spacecraft can have a `ground_link`: `interval_s`, the time between two telemetry packets of a kind; `packets` with a `packet`, its own `interval_s` and `sent`; `commands` with a `command` of the flight software program and its `arguments` (`name`, `unit`, `minimum`, `maximum`). Written only when set. It changes no result (decision GL-18) | 2.36.0 or earlier |
| 47 | A spacecraft can have the block `cfs`, how it is on the Software Bus of a NASA cFS: `interval_s` [s], the time between two messages of a port; `telemetry_base` and `command_base`, the first message IDs as text (`0x0A00`, `0x1A00`); `mission` with the `epoch`, `time_scale` (`TAI` or `UTC`) and `leap_seconds` [s] of this cFS; `messages` with a `message`, its own `id` and `interval_s`, and `sent`; `limits` with who decides the mode changes (`decided_by`, `app` or `cfs`), how often the app LC of cFS looks at them (`sample_s` [s]) and its relative `sequences`. Written only when set. It changes no result, except with `decided_by` `cfs`: then a run needs a cFS, whose commands make the mode changes (decisions CFS-19 and CFS-55) | 2.37.0 or earlier |
| 48 | The module `designedController` in a spacecraft's `flight_software.chain`, a controller of the user's own, with its table `design`: `law` (`axes`, `matrix` or `states`), the gains `kp` [N*m/rad], `kd` [N*m*s/rad] and `ki` [N*m/(rad*s)] about each axis with `integral_limit_deg_s` [deg*s], the gain `matrix`, the `states` (`a`, `b`, `c`, `d`, `sample_time_s` [s]), the `filters` (`kind`, `frequency_hz` [Hz], `axes`, `damping`, `depth`, `pole_hz` [Hz]), `deadband_deg` [deg], `deadband_rate_deg_s` [deg/s], `max_torque_n_m` and `known_torque_n_m` [N*m], `gyroscopic` and `reference_acceleration`. Written only when set (decision CTL-7) | 2.37.0 or earlier |
| 49 | A project of the `firmware` section can have the interface `control_law` 1: the `source` folder has the control law of the project's `spacecraft` in C (`control_law_init` and `control_law_step` of `control_law.h`), and the app makes the flight software around it. As `attitude_fsw`, it has no `devices`, no `plant` and no `bus`, and its `entry` is empty. The program follows the SIL contract (decision CTL-9) | 2.37.0 or earlier |

A spacecraft's `budgets` section has its own `version`, currently 4.
`schema/budgets.py` (`migrate_section`) upgrades a version 1, 2 or 3
section.

| `budgets` `version` | Adds | Does not open in |
|---|---|---|
| 2 | The optional `pointing` error budget | 2.15.0 or earlier |
| 3 | The pointing budget's optional `attitude_fix_interval_s`, the time between attitude fixes | 2.17.0 or earlier |
| 4 | The optional `run` (the system modes as the bus load of the run) and `link_tables` (an Eb/N0 value and an attenuation table for the downlink) | 2.33.0 or earlier |

##### 5.3.1.3 Project configuration

`config_file` (optional) names a YAML file, absolute or relative to the
scenario file's folder. The app reads it when it loads the scenario
(`spacemissionstudio.config.files`).

A save into another folder copies this file and the model meshes, when
their paths are relative, to the same relative path there
(`spacemissionstudio.scenario_files`). This applies
to the GUI's Save As and to `--out` of `ccsds-import`, `idm-import`
and the `generate-...` commands. A command prints `copied <from> ->
<to>` for each file. A different file at a target path stops it with
exit status 1, and it saves nothing.

| Key | Type | Meaning |
|---|---|---|
| `format` | integer | 1 |
| `parameters` | mapping | Parameter names (`<area>.<parameter>`, as `spacemissionstudio assumptions` lists them) to values. Each value is checked against the parameter's kind and limits. |

- An unknown name, key or value makes the scenario invalid.
- The shipped `spacemissionstudio/config/defaults.yaml` lists every
  parameter with its unit, source and limits, commented out.
- The file read is never written into the scenario. The run's provenance
  records it (ICD-03, `configuration`).

An example that changes one parameter:

```yaml
format: 1
parameters:
  propellant_budget.cam_count_factor: 5.0  # [-]
```

##### 5.3.1.4 Project file (.smsproj)

| Item | Definition |
|---|---|
| Service | The scenarios of one folder, with every file they need, in one file to pass on. `project export` writes it, `project import` reads it into a folder (ICD-02). Module `spacemissionstudio.project_file`. |
| File | A ZIP archive (deflate), extension `.smsproj`. `manifest.json` is its first entry. |
| Entries | Each scenario of the folder (each `*.json` file there that opens as a scenario), byte for byte, at its name; its change history `<name>.history.jsonl`; each file that a scenario names relative to its folder, at the same relative path (a built-in template's own file under the folder, and the scenario written again with that path); every other file that a scenario names under `external/<n>/<name>`; on request, the last saved run of each scenario under `results/<scenario>/` (`run.json`, `series.npz`, and `trace.json` for a run saved by a version that writes it). |
| Not in it | The installed reference data (its SHA-256 is in the manifest) and the app's own **Settings** (theme, author, window). |
| Limits on import | 4 GiB file; 20 000 entries; 2 GiB per entry and 8 GiB in all, uncompressed; an entry over 1 MiB expands at most 1000 times; a 50 MiB manifest. An entry name is a plain relative path: no absolute path, drive, `\`, `.` or `..` part, no link, no two names that differ only in case. |
| Checks on import | Every entry is listed in the manifest and every listed file is in the archive, with its size and SHA-256; a newer `schema_version` is refused; a different file of the project already in the target folder is refused; each scenario opens. Any refusal writes nothing. A `script_block` does not run. |
| Frequency | On the user's request. |

The manifest, `schema_version` 1:

| Key | Type | Meaning |
|---|---|---|
| `format` | string | `spacemissionstudio-project` |
| `schema_version` | integer | 1 |
| `app_version` | string | The app that wrote it. |
| `scenario_schema_version` | integer | The scenario file version of that app (9). |
| `created_utc` | string | ISO 8601, UTC, with `Z`. |
| `folder` | string | The exported folder's name. |
| `scenarios` | list | Per scenario: `file`, `name`, `schema_version` of the file, optional `history` (its entry) and `results` (`run`, `number`, `finished`, `files`, `format_version`). |
| `files` | list | Per entry but the manifest: `path`, `role` (`scenario`, `history`, `result`, or the reference's role, such as `config_file`), `scenario`, optional `reference` (the path the scenario names), `rewritten` (the scenario was written again) and `also` (other references to the same file), `size_bytes`, `sha256`. |
| `missing` | list of strings | `<scenario>: <reference> (<role>)` for each file not found at the export. |
| `results_included` | boolean | Whether the last runs were asked for. |
| `plugins` | list | The plugins loaded at the export: `name`, `distribution`, `version`. |
| `reference_data` | object | `sha256`: the SHA-256 of the sorted lines `kind<TAB>name<TAB>sha256` of the Reference data inventory's files with a SHA-256; `files`: their number. |

On import, a scenario with a file under `external/` is written again
with the new path. The path is relative to the folder for a mesh or a
configuration. It is absolute for a space-weather or MSFC file. The
command prints each such change. It also prints a note for each of
these:

- a plugin that is missing or has another version;
- other reference data;
- a file that was missing at the export;
- a scenario of an older schema version (Open migrates it);
- a scenario with a `script_block`.

#### 5.3.2 Command-line interface (ICD-02)

RD5 lists every command, argument and help text. It is generated from the
CLI's parser. The commands are:

| Group | Commands |
|---|---|
| Scenario and runs | `validate`, `run`, `pipeline`, `runs`, `compare`, `assumptions`, `reproduce`, `monte-carlo`, `sweep`, `solve`, `history`, `project`, `export-script`, `import-script` |
| Analyses | `lifetime`, `budget`, `link-budget`, `budgets`, `wheel-jitter`, `contact`, `payloads`, `model-analyses`, `thermal`, `reentry`, `radiation-belts`, `radiation-dose`, `sun-outages`, `make-tle`, `orbit-knowledge`, `coverage`, `plan`, `spaceweather-resolve` |
| 3D model | `model`, `check-design` |
| Design | `orbit-design`, `generate-constellation`, `generate-phasing-formation`, `generate-roe-formation` |
| Reference data | `kernels-status`, `earth-orientation` (status, `--fetch`, `--import`, `--rollback`), `small-bodies`, `ephemeris`, `gaseous-attenuation`, `radiation-maps` (status, `--fetch`, `--import`), `spaceweather-download` |
| Exchange | `ccsds-validate`, `ccsds-export`, `ccsds-import`, `idm-info`, `idm-import` |
| Flight software | `export-fsw`, `fsw-status`, `sil`, `fil`, `control-margins`, `controller-test`, `ground-link`, `cfs` |
| Network and plugins | `network`, `plugins` |
| GUI | `gui`, `snapshot` |

Results and errors go to standard output and standard error. The exit
status is one of these:

| Exit status | Meaning |
|---|---|
| 0 | Success. |
| 1 | An input or validation error. |
| 2 | A required component is missing (Basilisk, or PySide6 and plotly for `gui`), or a usage error (argparse). |
| 3 | A run or analysis fails. A Monte Carlo batch with a failed run is included, and a sweep with a point that is invalid, fails or does not fly. |
| 4 | An internal error: a fault in SpaceMissionStudio itself. Its traceback is written to the log file. |
| 5 | The command ran and its check did not pass. `fsw-status`: an export is not current. `sil --max-error`: a residual over the limit. `sil`: a requirement criterion of the scenario (`firmware.sil`) failed or had no value. `fil test`: a case failed or ended in an error. `fil build` and `fil test`: the sources differ from `--expect-sources`. `reproduce`: a series differs by more than `--rtol`. `monte-carlo`: a requirement with an allowed probability is not shown met, when no run failed; also with `--summarize`, which runs nothing; or, with `--sil`, a requirement criterion of `firmware.sil` failed in a case. `sweep`: a point does not meet a requirement, when every point flew; also with `--summarize`. `solve`: the solve stopped without meeting every goal. `validate`: an initial state cannot be flown (`orbit.inside_body`, `orbit.escape`, `orbit.perigee_below_surface`). |
| 6 | `run` ended and wrote its files, but a finding makes its results invalid or partial (`run.reentry_stopped`, `run.reentry_after`, `run.surface_impact`, `run.small_body_impact`). It prints `RESULTS AFFECTED:` on standard error. |

#### 5.3.3 Results (ICD-03)

A run, an analysis, a Monte Carlo batch and a sweep write the files below.

| File | Written by | Section |
|---|---|---|
| `<series name>.csv` | A run (`run --out-dir`) | 5.3.3.1 |
| `provenance.json` | A run, with its series | 5.3.3.2 |
| `scenario_as_run.json` | `run` | 5.3.3.3 |
| Reproduction bundle (`bundle.json`, `inputs/`) | `run --bundle`; the GUI's **Export all...** › **Reproduction bundle...** | 5.3.3.4 |
| Analysis record (JSON) | `lifetime --out`, `budget --out`, `link-budget --out` | 5.3.3.5 |
| `archive.provenance.json` | A Monte Carlo batch | 5.3.3.6 |
| `batch_results.json`, `batch_results.npz` | A Monte Carlo batch | 5.3.3.7 |
| Monte Carlo report (JSON or Markdown) | `monte-carlo --report FILE`; **Export report...** | 5.3.3.8 |
| Monte Carlo Runs table CSV | `monte-carlo --csv FILE`; **Export table CSV...** | 5.3.3.9 |
| SIL report (JSON) | `sil --report` | 5.3.3.10 |
| `trace.json` | `run --out-dir`; a reproduction bundle; the app's saved runs | 5.3.3.11 |
| Calculation report (`calculation_report.md`, `calculation_report.html`) | `run --out-dir DIR --explain`; **Exports › All exports › Calculation report...** | 5.3.3.11 |
| `pipeline.json` | `run --out-dir`, `monte-carlo --case N --out-dir`; `pipeline --format json` prints the same record | 5.3.3.12 |
| Script (`.py`) | `export-script SCENARIO --out FILE`; read back by `import-script SCRIPT SCENARIO` | 5.3.3.13 |
| Firmware test evidence (`fil_report.json`, `fil_report.html`, `cases/<id>.csv`) | `fil test --out DIR` | 5.3.3.14 |
| JUnit XML and Markdown test summary | `sil --junit`, `sil --summary-md`, `fil test --junit`, `fil test --summary-md` | 5.3.3.15 |
| `sweep.json`; the sweep points table CSV | `sweep --out DIR`; `sweep --csv FILE` | 5.3.3.16 |
| The solve record (JSON) | `solve --json FILE` | 5.3.3.17 |
| The settings of the app (JSON) | **Settings › Back up and reset** | 5.3.3.18 |
| A user's own satellites of the gallery | **Scenario › Spacecraft › Save to gallery...** | 5.3.3.19 |

##### 5.3.3.1 Series CSV files

| Item | Definition |
|---|---|
| File name | `<series name>.csv`, for example `sat-1.position_N.csv`. |
| Header | `time_s`, then `<column>_<unit>`. |
| Rows | One row per recorded sample. |
| Values | 9 significant digits. |
| `time_s` | TDB seconds since the scenario epoch. Convert to UTC with `engine.time_system.elapsed_to_utc` (RD2). |
| Frames | `series_frames` in `provenance.json` gives each series' frame mnemonic (N, B, L, ...) per RD2. |
| Frequency | Once per run. A series' sample interval is the dynamics step, or `sim_settings.record_interval_s` if set. |

The first lines of `sat-1.position_N.csv` (position in frame N, metres):

```csv
time_s,x_m,y_m,z_m
0,6778000,0,0
10,6777566.19,76698.3637,-1.69200333e-14
```

##### 5.3.3.2 provenance.json

One JSON object per run. Its keys:

| Key | Type | Unit | Meaning |
|---|---|---|---|
| `spacemissionstudio_version` | string | - | The app's version. |
| `basilisk_version` | string | - | The Basilisk version of the run. |
| `qualified_basilisk_version` | string | - | The Basilisk version that the app is qualified with. |
| `basilisk_qualified` | boolean | - | Whether the run used the qualified version. |
| `run_started_utc` | string | ISO 8601, UTC | When the run started. |
| `integrator` | string | - | The integrator that ran: `rkf45` in place of `rkf78` when the run has thrusters that fire in pulses. |
| `dynamics_task_rate_s` | number | s | The dynamics step. |
| `dependency_versions` | object | - | The version of each runtime dependency. |
| `data_files` | object | - | Each reference data file that the run used (table below). |
| `time_system` | object | - | The time scales (RD2). |
| `frames` | object | - | The frames (RD2). |
| `transformations` | object | - | The frame transformations (RD2). |
| `series_frames` | object | - | Each series' frame mnemonic. |
| `central_body` | string | - | The central body. |
| `central_body_mu_m3_s2` | number | m³/s² | The central body's gravitational parameter. |
| `scenario_sha256` | string | - | The SHA-256 of the scenario as run. |
| `scenario_file` | string | - | The file that the scenario was loaded from. Empty for a scenario edited since it was saved. |
| `scenario_file_sha256` | string | - | The SHA-256 of that file's bytes. Empty for a scenario edited since it was saved. |
| `run_warnings` | list | - | The run's warnings. |
| `effective_defaults` | object | - | For each open `params` dictionary, by its place in the scenario (for example `spacecraft[sat-1].sensors[css-1].params`): each key that the engine read and the file does not give, with the value used. `null` where the engine set nothing and the Basilisk module keeps its own value. |
| `device_parameters` | object | SI | For each reaction wheel and thruster, the values that Basilisk's factory gave it. |
| `effective_config_note` | string | - | A note on the effective configuration. |
| `scenario_file_migrations` | list | - | Each value that loading an older file changed (table below). |
| `configuration` | object | - | The project configuration (table below). |
| `monte_carlo_case` | object | - | Only for a Monte Carlo case run again (table below). Absent for every other run. |
| `firmware` | object | - | Only for a run with device firmware in the loop (slices FIL-19 and FIL-23): `spacecraft`, `interface` (`kind`, `version`), `dynamics_step_s` (s, the run copy's), `scenario_step_s` (s), `flight_software_period_steps`, `duration_s` (s), `programs` (per wheel: `path`, `sha256`) and `isolation` (the measures in force, as texts). Absent for every other run. |

`effective_defaults`, `device_parameters`, `effective_config_note` and
`scenario_file_migrations` are the effective configuration
(`engine.effective_config`).

An entry of `data_files`, keyed by the file's kind:

| Key | Type | Meaning |
|---|---|---|
| `path` | string | The file's path. |
| `size_bytes` | integer | Its size in bytes. |
| `sha256` | string | Its SHA-256. |
| `sha256_cached` | boolean | For a file over 32 MB: true when the hash was kept from an earlier run. |
| `installed_sha256` | string | For an installed kernel: the SHA-256 that it was installed with. |
| `matches_install` | boolean | For an installed kernel: whether its SHA-256 is still the installed one. |

For example:

```json
"data_files": {
  "spice:naif0012.tls": {
    "path": ".../EphemerisData/naif0012.tls",
    "size_bytes": 5257,
    "sha256": "678e32bdb5a744117a467cd9601cd6b373f0e9bc9bbde1371d5eee39600a039b"
  }
}
```

An entry of `scenario_file_migrations`: `step`, `path`, `before`,
`after`.

`configuration`:

| Key | Type | Meaning |
|---|---|---|
| `file` | object or null | The project configuration file: `path` and `sha256`. Null without a file. |
| `overrides` | object | Each parameter that the file changes, with its `value`, `default`, `unit` and `source`. |

`monte_carlo_case`, for a case run again with `monte-carlo --case` or the
GUI's **Run This Case**:

| Key | Type | Meaning |
|---|---|---|
| `archive_dir` | string | The batch folder, absolute. |
| `case` | integer | The case number. |
| `scenario_sha256` | string | The batch's scenario SHA-256, equal to the run's. |
| `rng_seeds` | object | The case's seeds, from its `run<N>.json`. |
| `batch_seed` | integer | Only when the batch had a batch seed. `rng_seed_note` says so. |

##### 5.3.3.3 scenario_as_run.json

The scenario as run, after migration, as the app saves it. Its canonical
JSON hashes to `scenario_sha256`. `run` writes it.

##### 5.3.3.4 Reproduction bundle

A run folder with two more items: the folder `inputs/` and the file
`bundle.json`. `run --bundle` and the GUI's **Export all...** ›
**Reproduction bundle...** write it. `reproduce` reads it
(`spacemissionstudio.reproduction`).

`inputs/` holds copies of the files that the scenario refers to:
`config_file`, model meshes, `space_weather.local_file_path`,
`space_weather.msfc_file_path`, and the space-weather files that the run
read.

`bundle.json`:

| Key | Type | Meaning |
|---|---|---|
| `format` | integer | 1 |
| `scenario` | string | `scenario_as_run.json` |
| `scenario_sha256` | string | The SHA-256 of the scenario as run. |
| `inputs` | list | One entry per input file (table below). |
| `spacemissionstudio_version` | string | The app's version. |
| `created_utc` | string | When the bundle was made. |

An entry of `inputs`:

| Key | Type | Meaning |
|---|---|---|
| `role` | string | The scenario field, or `data_files.<key>`. |
| `reference` | string | The path given. |
| `file` | string | The copy's path in the bundle. |
| `sha256` | string | The copy's SHA-256. |
| `missing` | boolean | Present when the file was not found. |

For example (a bundle without input files):

```json
{
  "format": 1,
  "scenario": "scenario_as_run.json",
  "scenario_sha256": "2f111d5070e9685ba0c0ac33be92c4c7d8bb8ee3d262b84ef023176295c92fdc",
  "inputs": [],
  "spacemissionstudio_version": "1.3.1",
  "created_utc": "2026-11-03T06:55:49+00:00"
}
```

##### 5.3.3.5 Analysis records

`lifetime --out`, `budget --out` and `link-budget --out` each write one
JSON object (`engine.analysis_records`):

| Key | Type | Meaning |
|---|---|---|
| `kind` | string | `lifetime`, `propellant_budget` or `link_budget`. |
| `ground_station` | string | A link budget only: its ground station. |
| `spacecraft` | string | The spacecraft. |
| `inputs` | object | The options given. |
| `model` | object | The values used that are not in the scenario file, named as in the code (list below). |
| `results` | object | The figures printed, units in the names (list below). |
| `traces` | object | How each figure was computed (list below; trace object in the next table). |
| `warnings` or `notes` | list | The analysis's warnings or notes. |
| `provenance` | object | Where the record comes from (list below). |
| `run` | object | After `budget --run` only: that run's `provenance.json` record. |

The content of `model`, `results` and `traces` for each kind:

- **Lifetime.** `model`: the area, drag coefficient, mass, ballistic
  coefficient and re-entry perigee. `results` adds `decay`: `time_s`,
  `perigee_altitude_km`, `apogee_altitude_km`. `traces`: `orbit`,
  `mass`, `ballistic_coefficient`, `lifetime`, `deorbit` after a burn,
  and one per disposal rule under its key.
- **Propellant budget.** `model`: its rules and margins under their
  parameter names, with the values in effect, and Earth's constants under
  `constants`. Each row of `results` carries `delta_v_trace` and
  `propellant_trace`. `traces` holds the budget-wide traces:
  `efficiency`, `exhaust_speed`, `dry_mass` and `total_propellant`.
- **Link budget.** Its `results` are each figure, keyed as its trace,
  with `traces`.

A trace (record version 2; a version 1 trace has only the keys without
"(v2)"):

| Key | Meaning |
|---|---|
| `trace_version` (v2) | 2. |
| `id` (v2) | Where the trace sits, for example `budget/total_propellant`; empty when no container names it. |
| `kind` (v2) | `analysis` (a figure of an analysis), `input`, `series` or `sample` (one sample of a series). |
| `quantity` | What the figure is. |
| `symbol` | Its symbol. |
| `value` | Its value. |
| `unit` | Its unit. |
| `equation_id` (v2) | The entry of the equation catalogue (`engine/equations.py`): its general form, reference and model page. |
| `equation` | The equation, as applied to this case. |
| `reference` | The standard and clause (for example the AD10 section). |
| `model` (v2) | The selectable model in effect: `name` (the parameter that selects it), `choice` (the model) and `plugin` (null for a built-in one); null when none applies. |
| `inputs`, `intermediates` | Each with `name`, `symbol`, `value`, `unit`, `source` and (v2) `ref`. |
| `data_files` (v2) | Keys of the run's `provenance.data_files` that the figure used. |
| `code` (v2) | `module`, `function` and `version` of the code that made it; null when not known. |
| `notes` | Notes on the figure. |

The `source` of an input or intermediate is a prefix and what it names.
The prefixes are `scenario:`, `parameter:`, `constant:`, `last run:`,
`computed:`, `trace:` and `option:` (the analysis's own option).

A `ref` (v2) is what a source names, so that a reader can open it. It
has these keys:

- `kind`: `field`, `parameter`, `constant`, `series`, `trace`,
  `data_file` or `run_input`;
- `name`: the field path, the parameter, the constant, the series, the
  trace's quantity, the data-file key or the run;
- `column` and `index`: for a series, when known.

It is null for `computed:` and `option:`, and for a source that names
nothing that can be opened.

`provenance` holds the versions, `scenario_name`, `scenario_sha256`,
`scenario_file`, `scenario_file_sha256` and `created_utc`. It also holds
`data_files` (the space-weather files read, as in `provenance.json`) and
`configuration` (as in `provenance.json`).

##### 5.3.3.6 archive.provenance.json

A Monte Carlo folder holds `archive.provenance.json`:

| Key | Meaning |
|---|---|
| The versions | The software versions. |
| `scenario_name` | The scenario's name. |
| `scenario_sha256` | The scenario's SHA-256, dispersions included. |
| `scenario_file`, `scenario_file_sha256` | The file and the SHA-256 of its bytes. Empty for a scenario edited since it was saved. |
| `created_utc` | When the batch was made. |
| `nominal_run` | The keys of `provenance.json` that every run shares: integrator and tolerances, time step, central body, time system, frames, transformations, series frames, `data_files`. |
| `rng_seeds` | A note that each run's seeds are in its `run<N>.json`. With a batch seed, the note also says that the batch reseeded each run first. |
| `monte_carlo_seed` | The batch seed (`monte_carlo.seed`). Null for Basilisk's own seeding. |
| `monte_carlo_settings` | What the batch ran with (table below). Absent in a batch made by 2.14.1 or earlier. |
| `added_cases` | Optional. One entry per `monte-carlo --add-cases`: `first_case`, `count` and `added_utc`. `monte_carlo_settings` then gives the batch as it is now; `created_utc` stays the time of the first batch. Absent in a batch without an addition. |

`monte_carlo_settings`:

| Key | Meaning |
|---|---|
| `num_runs`, `thread_count` | As used. |
| `processes_used` | One per CPU at most. |
| `seed` | The batch seed. |
| `dispersions` | As the scenario file writes them. |
| `overrides` | Each value that `monte-carlo --runs` or `--processes` changed, as `{"scenario": ..., "batch": ...}`. Empty without one. |
| `flight_software` | Optional. For a batch flown with programs in the loop (`monte-carlo --sil`, slice SW-24): one entry per spacecraft, with `spacecraft`, `binary` (its path) and `binary_sha256`. |
| `sampling` | `random` (Basilisk's draws) or `latin_hypercube` (decisions MC-51 and MC-52), from `monte_carlo.sampling`. Absent in a batch made before it. |

`monte-carlo --case N` reads `scenario_sha256` and `run<N>.json` (JSON
only, never the pickled run files). It refuses the case when the
scenario's hash differs.

A case of a batch with `flight_software` needs `--sil`, and such a batch
takes no added cases. A case whose program failed leaves
`run<N>.flight-software.txt` (UTF-8 text) in the folder: the reason, then
the last output of each program.

##### 5.3.3.7 batch_results.json and batch_results.npz

A Monte Carlo folder holds the batch's summary
(`engine.monte_carlo_results`, `format` 1). The app reads it without
unpickling.

The keys of `batch_results.json`:

| Key | Presence | Meaning |
|---|---|---|
| `scenario_name`, `central_body`, `epoch_utc`, `spacecraft`, `runs`, `failed` | Always | The batch. |
| `drawn` | Always | Per run, the values drawn by readable label, with the unit in the label. A density scale is `atmospheric density scale [-]`, with no spacecraft. A burn error is `<spacecraft> burn <n> magnitude error [%]` or `<spacecraft> burn <n> direction error [deg]`, for each burn the run executed (n from 1). A thruster error is `<spacecraft> thruster <thruster> force error [%]` or `<spacecraft> thruster <thruster> misalignment [deg]`. A wheel error is `<spacecraft> wheel <wheel> Coulomb friction [N*m]` or `<spacecraft> wheel <wheel> torque bias [N*m]`. A propellant load is `<spacecraft> propellant mass [kg]`; a centre of mass is `<spacecraft> centre of mass x [m]` (and y, z). |
| `spread_statistic` | Always | The spread statistic. |
| `outcomes`, `outcome_units` | Optional | Per successful run, its Overview figures by `<spacecraft>.<outcome>` or `run_length`, and their units; also the custom outcomes of `monte_carlo.outcomes` by `<spacecraft>.<name>`, with the unit of their series. A batch with flight software in the loop adds `<spacecraft>.sil_largest_residual`, `.sil_dropped_steps`, `.sil_<metric>_<signal>` per requirement criterion and `.sil_failed_criteria`. |
| `failed_drawn` | Optional | Per crashed run, its drawn values. |
| `requirements`, `probability_bound` | Optional | `requirements`: the scenario's `monte_carlo.requirements`. `probability_bound`: its model. |
| `data_files` | Optional | Per successful run, its reference data files by kind, with path and SHA-256. |
| `seed` | Optional | The batch seed. |
| `sensitivity_measure`, `percentile_method`, `percentiles` | Optional | The choices that the batch's outcome statistics and sensitivity are read with (`engine.monte_carlo_statistics`). A summary without them reads with the defaults. |

Each optional key is present only when there is one.

A thermal batch (`kind` `thermal`, `nodes`, `case`) also keeps these
keys, when it has them:

- `failed_drawn`: per failed run, its drawn values.
- `node_limits`: per node and range, `node`, `range` (`operating` or
  `survival`), `low_c`, `high_c`, `evaluated`, `outside`, `failed`,
  `outside_runs`, `estimate`, `confidence` and `upper_bound`; with
  `probability_bound`.

A summary without the optional keys is read as before. An older version
ignores them.

`batch_results.npz` holds the time axis and each spacecraft's positions
and velocities per run. For a thermal batch, it holds each node's
temperatures.

##### 5.3.3.8 Monte Carlo report

`monte-carlo --report FILE` writes it, after a batch or with
`--summarize`. The GUI's **Results › Monte Carlo** › **Export report...**
writes the same report (`engine.monte_carlo_report`). The suffix of the
file name chooses the format: `.json` or `.md`.

The keys of the JSON report:

| Key | Content |
|---|---|
| `kind` | `monte_carlo_report` |
| `format` | 1 |
| `spacemissionstudio_version` | The app's version. |
| `created_utc` | ISO 8601 with `Z`. |
| `batch` | `scenario_name`, `kind`, `folder`, `epoch_utc`, `duration_days`, `items`, `case`. |
| `settings` | `runs_requested`, `runs_succeeded`, `runs_failed`, `processes`, `processes_used`, `seed`, `overrides`, `note`. From `monte_carlo_settings`; null where a batch did not record them. |
| `dispersions`, `dispersions_note` | The dispersions and a note on them. |
| `spread` | The statistic's model record. Per spacecraft, the 1-sigma offsets and the altitude range at the end [m]; or, per node or profile, its extremes. |
| `requirements` | `probability_bound`, the model record, and `results`. Each result has the requirement's fields, `evaluated`, `not_met`, `crashed`, `not_evaluated`, `estimate`, `upper_bound`, `verdict` (`met`, `not shown` or null) and `not_met_runs`. |
| `node_limits` | A thermal batch's node limits, else null. |
| `outcome_statistics` | `percentile_method`, `percentiles` [%], and per outcome `label`, `name`, `unit`, `n`, `minimum`, `percentiles` as `{percentile, value}`, `maximum`. |
| `sensitivity` | `measure`, `minimum_runs`, and every pair's `drawn_value`, `outcome`, `correlation`, `n`. |
| `crashed_runs` | `run`, and `drawn` or null. |
| `provenance` | From `archive.provenance.json`: the scenario's SHA-256, file and file SHA-256, `versions`, `batch_made_utc`, `rng_seeds`, `models`, and `data_files` (each kind, SHA-256, path and the runs that read it). |

A value that is not a number is null. The Markdown report has the same
sections as tables, with the view's cell text.

##### 5.3.3.9 Monte Carlo Runs table CSV

`monte-carlo --csv FILE` writes it, after a batch or with `--summarize`.
The default file name is `monte_carlo_runs.csv`. The GUI's **Export table
CSV...** writes the same table (`engine.monte_carlo_report.write_runs_csv`).

| Item | Definition |
|---|---|
| Content | The Runs table of one spacecraft, node or profile. The command line writes the first one. |
| Columns | `Run`; each drawn value; where the run ended, or its temperatures; its outcomes; `Status`; and `Meets all requirements` when the batch has requirements. |
| Values | 9 significant digits; `nan` for no value. |
| Provenance | `<file>.provenance.json` beside it, with the batch's own `archive.provenance.json`. |

##### 5.3.3.10 SIL report

The `sil --report` JSON (`sil.report.SilReport`) carries `provenance`:

- the versions, `scenario_name`, `scenario_sha256` and `created_utc`;
- once the run ended, `run`: that run's `provenance.json` record. This
  record is of the SIL copy of the scenario, without its Mission Sequence
  or Monte Carlo.

`provenance` is empty in a report written by 1.3.1 or earlier.

With requirement criteria for the spacecraft in the scenario
(`firmware.sil`, slice SW-11), the report adds `criteria`. It has
`requirement`, `verdict` (`passed`, `failed` or `error`), `error` (why
nothing could be judged, else empty) and `rows`. Each row has `metric`,
`signal`, `comparator`, `limit`, `unit`, `window`, `value`, `margin`,
`at_s` (s), `verdict` (`passed`, `failed` or `no value`) and `note`.
Every other report has no `criteria` key. A run with boundary faults
(slice SW-14) adds `faults`: per fault `kind`, `signal`, `start_s`,
`end_s`, `value`, `steps`, `seed` and `steps_applied`.

A run that sent commands (slice SW-19) adds `commands`: per command
`time_s` (s, of the step), `name`, `arguments`, `accepted` and `text`. A
program that reported events adds `events`: per event `time_s` (s),
`severity` (`debug`, `info`, `warning` or `error`), `name` and `text`. At
most 10,000 events are kept; `events_left_out` counts the rest. Every
other report has none of the three keys.

A run that sent telemetry packets (`sil --telemetry-port`, slice SW-21)
adds `telemetry_link`. Its keys are `address`, `interval_s` (s),
`packets` (sent) and `not_sent`. Section 5.3.10 describes the packets.

A run with the programs of several spacecraft (`sil --also`, slice SW-25)
adds `others`. It holds the report of each other spacecraft, with the
same keys and without its own `provenance`. The report itself is that of
`--spacecraft`. A run with one program has no `others` key.

A program that calls `fsw_debug(name, value)` (slice SW-12) writes the
line `SMSDBG <timeNs> <name> <value>` to its standard output for each
call. The name has 1 to 63 of the characters `A-Z a-z 0-9 _ .`. The
value is printed with 17 significant digits. The SIL contract and its
frames do not change.

The report then adds `debug`: `series` (per name,
`time_s` in s and `values`), `left_out` and `unreadable`. A run keeps at
most 64 names and 200,000 values per name, and counts the rest in
`left_out`. Every other report has no `debug` key. A paced run
(`--pace`, idea I42-23) adds `pacing`: `factor`, `steps`, `late_steps`
and `max_lag_s` (s).

##### 5.3.3.11 trace.json

How a run's numbers were computed, beside its `provenance.json`
(`engine.trace_export`, decision TR-37). One JSON object, format 1; its
JSON schema (draft 2020-12) is `engine.trace_export.SCHEMA`. Its keys:

| Key | Type | Unit | Meaning |
|---|---|---|---|
| `trace_format` | integer | - | 1. |
| `figures` | array | - | The run's headline figures (`engine.run_summary.summarize`), one object each (table below). |
| `lineage` | object | - | What made each series, by the series' name: `producer` (`basilisk_message`, `python_post`, `sms_module` or `external_program`), `module_class`, `model_tag`, `message`, `field`, `task`, `priority`, `task_period_s` (s), `recorder_interval_s` (s), `frame`, `units`, `configured_by`, `derived_from`, `function`, `docs`, `note`, and for an external program its `program_sha256`. |
| `equations` | object | - | The equation catalogue's entries (`engine.equations`) that the traces name, by their id. |

A figure's keys:

| Key | Type | Unit | Meaning |
|---|---|---|---|
| `key` | string | - | The figure's key, for example `sat-1.delta_v`. |
| `label` | string | - | Its label, for example `sat-1: Delta-V`. |
| `unit` | string | - | Its unit. |
| `value` | number | `unit` | Its value. |
| `trace` | object or null | - | How it was computed: a trace record of version 2 (`engine.trace.Trace.to_dict`). |
| `related` | array | - | The trace records that its trace opens. |

The calculation report (`engine.trace_report`, decision TR-39) is made
from the same record, for people. `calculation_report.md` is Markdown.
`calculation_report.html` is one HTML page with its style sheet: no
script, nothing fetched. It lists the run's versions and each figure with
its equation, catalogue entry, inputs, sources, intermediates and
notes. A table of the series' lineage ends it.

A number that JSON cannot hold (NaN, infinite) is `null`. Traces of
single samples are not stored: the app makes them when asked. A run
folder without `trace.json` (one of 2.21.0 or earlier) opens; its series'
lineage is made again from their names where a rule knows them, else it
is "not recorded".

##### 5.3.3.12 pipeline.json

The modules of a run and their connections, beside its `trace.json`
(`engine.pipeline_export`, slice TR-R2-12). The command `pipeline`
builds a scenario without a run and prints the same record
(`--format json`), with the build journal. One JSON object, format 1;
its JSON schema (draft 2020-12) is `engine.pipeline_export.SCHEMA`. Its
keys:

| Key | Type | Unit | Meaning |
|---|---|---|---|
| `pipeline_format` | integer | - | 1. |
| `scenario` | string | - | The scenario's name. |
| `spacecraft` | array | - | The names of its spacecraft, in the scenario's order. |
| `summary` | object | - | The counts: `modules`, `tasks`, `spacecraft`, `flight_software`, `connections`, `unresolved`. |
| `tasks` | array | - | Each task that runs a module, in execution order: `name`, `process`, `process_priority`, `priority`, `period_s` (s), `rate_hz` (Hz), `modules` (their count). |
| `modules` | array | - | Each module in execution order, one object each (table below). |
| `connections` | array | - | Each link from an output to an input: `source` and `target` (`[key, message]`), `payload` (the payload type). |
| `unresolved` | array | - | The `[key, message]` of each linked input whose source is not a module, for example a configuration message that Python writes once. |
| `journal` | array or null | - | The build journal (`engine.build_journal`): each attribute that the build set, with `module`, `module_class`, `attribute`, `value`, `source` (`field`, `parameter`, `engine_default`, `basilisk_default` or `override`), `detail` and `unit`. `null` in the file of a run, which keeps no journal; the command `pipeline` gives it. |
| `overrides` | array | - | Only when the scenario has overrides (decision OV-25): each one's `kind` (`value`, `message` or `module`), `target`, `by` (the value as text, the file or the plugin) and `reason`. |

A module's keys:

| Key | Type | Unit | Meaning |
|---|---|---|---|
| `key` | string | - | Its name in the record: the ModelTag, or `<tag>#2` for a second module with the same tag. |
| `tag` | string | - | Its ModelTag. |
| `class`, `class_module` | string | - | The Python class of the module object and its module, `""` when not found. |
| `process`, `process_priority` | string, integer | - | Its process and the process's priority. |
| `task`, `task_priority` | string, integer | - | Its task and the task's priority. |
| `task_period_s` | number | s | The task's period. |
| `rate_hz` | number | Hz | 1 / `task_period_s`; 0 for a period of 0. |
| `priority` | integer | - | Its priority in the task (higher runs first). |
| `index` | integer | - | Its execution index, from 0. |
| `inputs`, `outputs` | array | - | The names of its input and output messages. |
| `payloads` | object | - | The payload type of each message, by the message's name. |
| `spacecraft` | string | - | The spacecraft that owns it, `""` for a shared module. |
| `device` | string | - | Its device (`hub` for the spacecraft itself); the tag for a shared module. |
| `shared` | boolean | - | True for a module of no spacecraft: the environment, the ephemerides, the ground stations. |
| `flight_software` | boolean | - | True for a module of Basilisk's `fswAlgorithms` and for SpaceMissionStudio's own guidance and control modules. |
| `external_programs` | array, optional | - | Only on a module that runs programs outside the app: the wheel firmware of a closed-loop firmware run (FT23-5). Per program: `wheel`, `program_sha256`, `build_key` (`""` for a program the app did not build) and `interface` (`reaction_wheel v1`). |

The owner of a module comes from its tag (decision TR-87). Recorders are
not in the record. A number that JSON cannot hold (NaN, infinite) is
`null`. A run without a connection graph writes no `pipeline.json`. An
older run folder has none; nothing reads the file back yet.

##### 5.3.3.13 Script

A scenario as one Python file, UTF-8, `\n` line ends
(`engine.script_export`, slices TR-R3-01 to TR-R3-04, decisions TR-108
to TR-111). `export-script` writes it; `import-script` reads its values
back into a scenario file and never runs it. The parts, in this order:

| Part | Definition |
|---|---|
| Header | `#!/usr/bin/env python3`, then `# SpaceMissionStudio script, format 1` (one of the first five lines), the version that made it and how to run it. |
| Values | The lines between `# >>> SCENARIO VALUES >>>` and `# <<< SCENARIO VALUES <<<`: `SCENARIO = {...}`, the scenario file's content (5.3.1) as a Python literal, and `PARAMETERS = {...}`, the values that the project configuration changes (`{name: value}`). Text in double quotes, numbers exact, an infinity `1e999`, `True`, `False`, `None`. In `SCENARIO` the `code` of each `script_block` command is `"<SCRIPT BLOCK name>"`. |
| Script blocks | For each `script_block` command, also a disabled one: the lines between `# >>> SCRIPT BLOCK name >>>` and `# <<< SCRIPT BLOCK name <<<`, where `name` is the command's item path (`mission_sequence[2].children[0]`). One line `SCRIPT_BLOCKS["name"] = r'''...'''`: the code with one line break added before and after it, or a plain string literal for code that a raw string cannot hold. |
| Basilisk calls | The function `build_basilisk()`: the Basilisk calls of the app's build (`engine.script_calls`, TR-R3-06 on, decisions TR-115 to TR-118). A value is read from `SCENARIO` or `PARAMETERS` where the build journal names its source; else it is a literal with a comment. When the build failed as the file was written, the function raises `CallsUnavailable` with the reason. |
| Run part | Python that runs the values and writes the results as `run --out-dir` does: `python FILE OUT_DIR`. It first compares what `build_basilisk()` builds with the app's build. On a difference it prints each one and ends with exit status 4; `--skip-check` runs without the comparison. |
| Footer | The last line, `# SHA-256 of the generated text outside the marked blocks: ` and 64 lower-case hex digits: the SHA-256 of the UTF-8 text without the lines inside the marked blocks (the marker lines kept), without the footer, with `\r\n` read as `\n`. |

`import-script` reads each marked block with Python's `ast` module and
`ast.literal_eval`, and never runs the file. It refuses these files with
exit status 1 and writes nothing:

- a file without the format line, or with another format;
- a file without exactly one footer, or with markers that do not pair;
- a block that holds anything other than the assignments above;
- a file whose text outside the marked blocks gives another SHA-256
  ("move custom code into a plugin or a script block").

The values are migrated and validated as a scenario file. A
`<SCRIPT BLOCK name>` takes the code of its block; other text in `code`
is kept as code. The scenario keeps the `scenario_id` of the file that
the values go into. A changed `PARAMETERS` value goes into the
scenario's project configuration file. A scenario without that file is
refused. `--dry-run` prints the differences and writes nothing.

##### 5.3.3.14 Firmware test report and evidence

The report of a firmware test (`fil.report`, slice FIL-18, design
section 9.4) and the evidence folder that holds it (design section 9.5).
`fil_report.json` is one JSON object, format `fil_report` version 1.
Its keys:

| Key | Type | Unit | Meaning |
|---|---|---|---|
| `format`, `version` | string, integer | - | `fil_report` and 1. A reader refuses another format and a newer version. |
| `summary` | object | - | `project_id`, `project_name`, `scenario`, `interface` (`kind`, `version`, `title`), `spacecraft`, `device`, `rate_hz` (Hz), `build_key`, `program_sha256`, `compiler` (`name`, `kind`, `version`, `target`), `created_utc`, `counts` (`passed`, `failed`, `error`), `host` (`system`, `machine`, `processor`), `not_constant` (texts). |
| `verdicts` | array | - | One object per criterion: `case`, `requirement`, `metric`, `signal`, `comparator`, `value`, `limit`, `margin` (positive is good), `unit`, `verdict` (`passed`, `failed`, `no value`), `note`, `time_s` (s), `trace` (a trace record of version 2 with the equation `fil.<metric>`). |
| `cases` | array | - | One object per case: `id`, `title`, `kind`, `requirement`, `duration_s` (s), `verdict` (`passed`, `failed`, `error`), `error`, `criteria` (their count), `series_file`, `steps`, `dropped_steps`, `unwritten_steps`, `limits_applied` (steps per limit), `isolation` (texts), `program_output` (the last 4000 characters), `wheel` (`inertia_kg_m2`, `speed_max_rad_s`, `torque_max_Nm`). A magnetorquer case (slice FIL-30) has `rods` in place of `wheel`: `axes` (each rod's unit axis) and `dipole_max_Am2` (A*m^2); its `limits_applied` counts per rod (`rod 0 saturation`), and each of its `faults` also has `unit`, the rod (null: every rod). A thruster valve case (slice FIL-31) has `thrusters` in place of `wheel`: `names`, `places_m` (m), `directions` (unit vectors) and `thrust_max_N` (N); its `limits_applied` counts per thruster (`thruster 0 open all step`, `thruster 0 valve cycles`), and each of its `faults` has `unit`, the thruster. A Sun sensor case (slice FIL-32) has `sensors` in place of `wheel`: `kind` (the scenario's sensor kind, `coarse_sun_sensor`) and `names`; its `limits_applied` is empty, and each of its `faults` has `unit`, the cell. A magnetometer, IMU or star tracker case has `sensors` too, with the kind `magnetometer`, `imu` or `star_tracker`; its faults' `unit` is the axis, or for a star tracker the quaternion element. A power control case (slice FIL-33) has `sensors` with the kind `power` and the name `power`; its faults' `unit` is the battery cell. A heater control case (slice FIL-34) has `sensors` with the kind `heater` and the names of the thermal model's enabled heaters; its faults' `unit` is the heater's thermistor. A data handling case (slice FIL-35) has `sensors` with the kind `data_handling` and the names of the data store's instruments; its faults' `unit` is the partition. A dispersed case adds `monte_carlo`: `runs`, `seed`, `between_runs`, `passed_runs`, `findings` (texts), `draws` (per run, the value of each spread parameter) and `criteria` (per criterion: `metric`, `signal`, `pass_rate`, `worst_run`, `worst_value`, `percentiles` with `p5`, `p50` and `p95`). Its series, verdicts and values are those of the worst run. A case with series adds `series_lineage`: for each series, the lineage record of `trace.json` (5.3.3.11); the firmware's outputs and telemetry have the producer `external_program` and the program's `program_sha256`. A case with bench faults (slice FIL-42) adds `faults`: per fault `kind`, `start_s`, `end_s` (s), `value`, `signal`, `bit` and `steps_applied` (the steps it acted). |
| `findings` | array | - | `kind` (`build`, `plant limit`, `configuration`), `case` (`""` for none) and `text`. |
| `word_size` | object, optional | - | Only with `fil test --also-32-bit` (slice FIL-40): the same cases run with a build of another word size. `bits` (32), `build_key`, `program_sha256`, `compiler` (as in `summary`), `error` (why that build or run could not be made, else `""`), `cases` (per case `id`, `verdict`, `error`) and `verdicts` (per criterion `case`, `metric`, `signal`, `value`, `verdict`). A reader of version 1 without it skips it. |

The folder also holds these files:

| File | Content |
|---|---|
| `fil_report.html` | The same report as one HTML page with its style sheet and inline SVG plots: no script, nothing fetched. |
| `cases/<id>.csv` | The series of each case that ran, one row per device step. The header row names the series; a value that is not finite is empty. |
| `build.json` | The build record of ICD-09, when the program was built by the app. |
| `interface/` | The generated header and the interface ICD of the device interface. |
| `provenance.json` | `cases`: by case id, a `firmware` block with `interface`, `interface_version`, `build_key`, `program_sha256`, `compiler`, `device`, `device_period_s` (s) and `isolation`. |
| `scenario_as_run.json` | The scenario as run, when the caller gives it. |

A number that JSON cannot hold (NaN, infinite) is `null`. The command
`fil test --out DIR` writes the folder, and `fil report` reads the
report back. The Report tab of **Software › Firmware** writes the same
folder with **Export Evidence...**.

##### 5.3.3.15 JUnit XML and Markdown test summary

The checks of `sil` and `fil test` as test results for CI (`junit`,
slice SW-13). The XML has a `testsuites` root with one `testsuite`. It
has the counts `tests`, `failures`, `errors` and `skipped`, and `time`
(s). Each check is a `testcase` with `name`, `classname` and `time`. A
check that did not pass has a `failure` or an `error`, with the first
line as `message` and the whole text as its content. The program's
output is in `system-out`.

The `sil` suite has `properties`:
`spacecraft`, `binary`, `binary_sha256`, `scenario_sha256` and `steps`.

`sil` groups its checks by `classname`. `sil.<spacecraft>` holds
`--max-error` and a run that failed, and `criteria.<requirement>` the
scenario's criteria. Each test file's functions have the file's name.
The `fil test` cases have `fil.<project>.<device>`. The Markdown summary
is a heading with the verdict, the counts and one table row per check.

##### 5.3.3.16 sweep.json and the sweep points table

`sweep --out DIR` keeps a sweep in `DIR/sweep.json` (`engine.sweep`,
decision PS-5). The file is written again after each point, so a sweep
that stops keeps its finished points. It holds no pickle and no series:
`sweep --summarize DIR --point N` flies a point again as a plain run.
One JSON object, its keys:

| Key | Type | Unit | Meaning |
|---|---|---|---|
| `format`, `format_version` | string, integer | - | `spacemissionstudio-sweep`, 1. |
| `scenario` | object | - | The scenario as flown, with its `sweep` section (ICD-01). |
| `sweep` | object | - | The `sweep` section, every field written. |
| `variables` | array | - | Each variable: `key` (`<value>@<target>`, or the value alone), `value`, `target`, `title`, `unit`. |
| `requirements` | array | - | The scenario's `monte_carlo.requirements`. |
| `outcome_units` | object | - | The unit of each outcome, by its key (as a Monte Carlo batch's). |
| `provenance` | object | - | As `archive.provenance.json` (5.3.3.6) without the nominal run, with `sweep_started_utc`, `sweep_finished_utc`, `processes`, `thread_count_override`, `finished` and `cancelled`. |
| `points` | array | - | One object per point, in order (table below). |

A point's keys:

| Key | Type | Unit | Meaning |
|---|---|---|---|
| `index` | integer | - | Its place in the sweep, from 0. A grid changes the last variable fastest. |
| `values` | object | the values' | Its value of each variable, by the variable's `key`. |
| `status` | string | - | `ok`, `invalid` (the scenario cannot take the values, or an orbit then starts inside the body, below its surface or escaping), `failed` (the run failed), `cancelled` or `pending`. |
| `reason` | string | - | Why it is `invalid`, `failed` or `cancelled`; `""` otherwise. |
| `outcomes` | object | `outcome_units` | Its outcomes, by key; an outcome that is not a number is left out. |
| `requirements` | object | - | `met`, `not met` or `not evaluated`, by requirement name. A point is one run, so a requirement's `confidence` and `max_probability` do not apply. |
| `verdict` | string | - | `yes`, `no` or `not evaluated` against every requirement; `""` without requirements or for a point that did not fly. |
| `warnings` | array | - | The run's warnings, as text. |
| `seconds` | number | s | How long its run took. |

`sweep --csv FILE` writes the points table: `point`, each variable and
outcome with its unit, each requirement, `status`, `meets every
requirement` and `reason`. Numbers have 10 significant digits. Its
provenance is `<file>.provenance.json` beside it.

##### 5.3.3.17 The solve record

`solve --json FILE` writes what a solve did (`engine.solve`, decisions
TG-1 to TG-8). Nothing else is written unless `--apply FILE` asks for the
scenario with the solved values, a scenario file (ICD-01). One JSON
object, its keys:

| Key | Type | Unit | Meaning |
|---|---|---|---|
| `format`, `format_version` | string, integer | - | `spacemissionstudio-solve`, 1. |
| `spacemissionstudio_version` | string | - | The version that solved. |
| `scenario_file`, `scenario_file_sha256`, `scenario_file_migrations` | string, string, array | - | The scenario file, as in `provenance.json` (5.3.3.2). |
| `status` | string | - | `met`, `not met` or `cancelled`. |
| `reason` | string | - | Why it ended, in a sentence. |
| `iterations` | integer | - | Newton steps taken. |
| `seconds` | number | s | How long the solve took. |
| `start`, `values` | object | the values' | Each variable's value in the scenario, and in the best run, by key (`<value>@<target>`, or the value alone). |
| `achieved` | object | the quantities' | Each goal's value in the best run, by key (`<quantity>@<spacecraft>@<command>`). |
| `largest_miss_tolerances` | number or null | - | The best run's largest miss, in tolerances: 1 or less when every goal is met. |
| `runs` | array | - | Every run in the order flown: `number`, `kind` (`start`, `measure`, `step` or `halved step`), `values`, `achieved`, `largest_miss_tolerances` and `error` (`""` unless the run failed). |

##### 5.3.3.18 The settings file of the app

**Settings › Back up and reset** writes the settings of the app to a JSON
file and reads such a file back (`gui.preferences`, decision PREF-8). It
is not part of a scenario, and it changes no result.

| Field | Type | Definition |
|---|---|---|
| `format` | text | `spacemissionstudio-settings` |
| `version` | integer | 1. Another version is refused. |
| `written_by` | text | The version of the app that wrote the file. |
| `preferences` | object | The settings that the user chose, by name. The ones that belong to one computer are not in it. |
| `shortcuts` | object | The user's own shortcuts: the command and its keys. |

The app refuses a file above 1 MiB, or one that is not such a file. It
checks each entry, leaves out an unknown name or a wrong value, and names
what it left out.

##### 5.3.3.19 A user's own satellites of the gallery

**Save to gallery...** writes one folder for each satellite in
`~/.spacemissionstudio/satellites/` (`engine.own_satellites`, decisions
OWN-1 to OWN-7). A scenario does not name these files: it has its own copy
of the satellite.

| File | Content |
|---|---|
| `scenario.json` | The satellite: a scenario file (ICD-01) with one spacecraft. A file of an older schema version is migrated as any scenario is. |
| `meshes/<sha>/<file>` | Its imported 3D files, in folders named after the first 12 characters of the SHA-256 of the mesh. |
| `picture.png` | Its picture, if the computer could draw one. |
| `satellite.json` | Its facts, as below. It is written last: a folder without it is not a satellite. |

| Field of `satellite.json` | Type | Unit | Definition |
|---|---|---|---|
| `format`, `version` | text, integer | - | `spacemissionstudio-satellite`, 1. A later version is refused. |
| `name`, `kind`, `description` | text | - | What the user typed: at most 60 characters for the name and 300 for the description. |
| `saved`, `app_version` | text | - | The day (`YYYY-MM-DD`) and the version of the app that saved it. |
| `view`, `up` | 3 numbers each | - | The direction that the picture is seen from, and the body axis that is up in it. |
| `step_s` | number or null | s | The dynamics step of the scenario it was saved from. Null when that scenario simulated the orbit only. |
| `facts` | object | - | `mass_kg` [kg], `size_m` and `bus_m` (3 numbers [m], or null), `parts` and `model_sha256`, which the gallery shows without reading the model. |

#### 5.3.4 CCSDS orbit data messages (ICD-04)

| Item | Definition |
|---|---|
| Read and validate | OPM, OMM and OEM in KVN. Every item of the Annex A ICS is read (RD3). Errors (shall/must) and warnings (should) cite the clause. A message declaring a version other than 3.0 is checked against 3.0 rules, with a warning. |
| Write: OPM | Initial state in EME2000, UTC. For an Earth orbit only, also the osculating Keplerian elements and GM = 398600.436 km³/s² (the simulation's). |
| Write: OMM | From a TLE: TEME, UTC, `MEAN_ELEMENT_THEORY` `SGP4` only. |
| Write: OEM | From a run: EME2000; UTC epochs converted from TDB; position in km to 1 mm; velocity in km/s to 1 µm/s; Hermite (default) or Lagrange interpolation of degree 7. |
| Conversion | TLE ↔ OMM; an OPM or a TLE-based OMM (`SGP4`, `SGP` or `SGP/SGP4`) becomes a scenario orbit. An OMM of another theory, for example `SGP4-XP`, is checked but not imported. |
| Interoperability | GMAT R2026a reads only version 1.0 OEMs with Lagrange interpolation. See finding F-08 in `compliance/phase3_log.md` and the SUM. |
| File naming (default, AD2 3.1.6, 4.1.6, 5.1.4) | One message per spacecraft, named `<spacecraft name>.opm`, `.omm` or `.oem`, in the output directory that the user chooses. `ccsds-export` and `run --oem` write these files. The message's `CREATION_DATE` and `ORIGINATOR` identify its version and source. To be adjusted with each exchange partner (decision 9). |
| Exchange method (default, AD2 3.1.7, 4.1.7, 5.1.5) | Plain KVN text files, exchanged by the file transfer that the partners use. The tool has no network interface for them. To be agreed with each exchange partner. |

#### 5.3.5 Space-weather files (ICD-05)

| Item | Definition |
|---|---|
| Bundled | CelesTrak SW-All (observed daily Kp/Ap and F10.7, then CelesTrak's forecast), shipped in `spacemissionstudio/data/spaceweather/`, together with NASA MSFC's prediction (13-month smoothed F10.7 and Ap at the 5th, 50th and 95th percentiles). |
| Local file | The user's CelesTrak `.txt` or `.csv` (RD4). |
| Use | `engine.spaceweather.resolve()` assembles the records for the run's span. It refuses a span outside the data, naming the range. It never accesses the network. |
| Download | `engine.spaceweather.fetch()`, only on explicit user action: in the GUI, the reference-data card on **Home** at start-up, or the **Reference data** window. |

#### 5.3.6 SPICE and Earth orientation kernels (ICD-06)

| Item | Definition |
|---|---|
| SPICE | `naif0012.tls`, `de430.bsp`, `de-403-masses.tpc`, `pck00010.tpc`, through Basilisk's data fetcher. |
| Earth PCKs | `earth_1962_*_combined.bpc` and `earth_latest_high_prec.bpc` from NAIF. |
| Location | `~/.cache/SpaceMissionStudio/earth_orientation/` (user) or `<prefix>/share/spacemissionstudio/earth_orientation/` (installation). |
| Manifest | Records the source, the SHA-256 and the last datum. |

#### 5.3.7 Basilisk (ICD-07)

The engine creates Basilisk objects through their public Python classes
and messages: `SimulationBaseClass`, `spacecraft`, `gravityEffector`,
`spiceInterface`, `msisAtmosphere`, FSW modules and others.

- Its own SysModels (controllers and the mid-step spacecraft state, for
  example) subscribe to Basilisk messages by Basilisk's messaging API.
- Basilisk is not modified.
- Version 2.13.0 is checked at start-up.

#### 5.3.8 Retired (ICD-08)

Retired on 2026-11-10 with SRS-I-08.

#### 5.3.9 Flight-software export (ICD-09)

| Item | Definition |
|---|---|
| Service | `export-fsw` (CLI) or the Flight Software page (**Software › Projects**) writes one spacecraft's attitude flight software as a C project. `fsw-status` and the page check a recorded export against the scenario. |
| Record in the scenario | `Scenario.fsw_exports[]`: spacecraft, folder, `config_digest`, per-group hashes (`parts`), export time, Basilisk revision (RD1). |
| Frequency | On the user's request. |

The folder:

```text
CMakeLists.txt
basilisk/          the Basilisk 2.13.0 C sources that the modules need,
                   unchanged, with Basilisk's licence
generated/         C message interface, fsw_config.[ch], scheduler,
                   port tables, layout checks
host/fsw_host.c
adapter/           starter for flight software of the user's own in C
python/            the same in Python: fsw_starter.py, fsw_ports.py
                   (the ports), sms_sil.py (the SIL link)
cpp/               the same in C++: fsw_starter.cpp, fsw_starter.hpp
tests/             one C unit test per module, replay traces
ICD.md
icd.json           the interfaces as data
icd.xtce.xml       the ports as CCSDS packets, XTCE 1.2
TRACEABILITY.md
README.md
capture.json
manifest.json
```

`manifest.json`:

| Key | Type | Meaning |
|---|---|---|
| `format` | integer | 1 |
| `config_digest` | string | 64 hexadecimal digits. |
| `basilisk_revision` | string | The Basilisk revision. |
| `rate_ns` | integer | The flight software's rate [ns]. |
| `ports` | list | Each port: name, message type, size in bytes, 16-hex-digit layout hash. |
| `files` | object | Each file's path to its SHA-256. |

Trace files: magic `SMSFTRC1`, little-endian. They hold one record per
step: the time in ns, the written flags and the raw payloads
(`generated/fsw_trace.h`).

`icd.json` (`fsw_export.machine_icd`) is one JSON object:

| Key | Type | Meaning |
|---|---|---|
| `format` | string | `sms-fsw-icd/1` |
| `spacecraft`, `scenario`, `config_digest`, `basilisk_version`, `basilisk_revision`, `rate_ns` | string, integer | As in `manifest.json`. |
| `byte_order` | string | `little`: the byte order of the C payloads. |
| `ports` | object | `inputs`, `outputs` and `telemetry`: for each port its `name`, `message_type`, `producer`, `consumers` and `ccsds_apid`. |
| `message_types` | object | For each type its `size_bytes`, `layout_hash` and `fields`: `name`, `type` (such as `float64`), `offset_bytes`, `count`, `shape`, `unit`, `description`. |
| `configuration_messages` | list | Each fixed message: `name`, `message_type`, `consumers`, `scenario_path`, `value`. |
| `modules` | list | Each module and its `parameters` with their values. |
| `not_exported` | list | The flight software that runs in Python in the tool. |

`icd.xtce.xml` describes one CCSDS space packet (133.0-B) per port, in
XTCE 1.2 (`fsw_export.packets`). A packet has these parts:

| Part | Size [byte] | Content |
|---|---|---|
| Primary header | 6 | Telemetry, unsegmented. The application process identifier is 256 plus the index of the port over the inputs, outputs and telemetry. |
| Secondary header | 8 | The simulation time [ns], unsigned |
| Written flag | 1 | 1 after the first write of the port |
| Data | varies | Each scalar of the payload in the order of its fields, big-endian, without padding |

**Build record** (`build.json`, slices FIL-04, FIL-05 and SW-06). **Build**
on the export's card builds `fsw_host` and `fsw_adapter_host`. It builds
them in the app's data folder, never in the export. The folder
`~/.spacemissionstudio/fil/exports/<16 hexadecimal digits>/builds/<first 16 digits of the build key>/`
holds `src/` (the snapshot), `obj/`, `bin/` and `build.json`.

`latest.json` beside `builds/` names the newest successful build
(`build_key`, `export`). The newest 5 builds are kept. `build.json`
(`fil.build`) is one JSON object:

| Key | Type | Meaning |
|---|---|---|
| `format` | integer | 1 |
| `build_key` | string | 64 hexadecimal digits: a SHA-256 over the sources' hashes, the targets, the options, the interface and the compiler's identity. |
| `succeeded`, `error` | boolean, string | Whether the build gave its programs; the reason when not. A failed build is recorded and never reused. |
| `compiler` | object | `command`, `name`, `kind`, `version`, `target`, `version_text`, `stamp` (size in bytes and modification time in ns of the executable). |
| `options`, `targets` | object, list | The C standard, the warning profile, the defines, include folders, extra flags and libraries; each program's sources, defines, include folders and probe arguments. |
| `commands` | list | Each compiler and linker call, as an argument list, as run. |
| `findings`, `finding_counts` | list, object | Each diagnostic: `severity` (`error`, `warning`, `note`), `text`, `file`, `line`, `column`, `flag`, `generated` (in a file the app wrote). The count per severity. |
| `sources` | object | Each snapshot file's path to its SHA-256. |
| `source_folder` | string | The folder the snapshot came from. |
| `programs` | object | Each program's name to its `path` (relative to the build's folder) and `sha256`. Empty for a failed build. |
| `interface` | object | `name` (`SIL contract`) and `version` (1). |
| `own_build` | object, optional | Only for a firmware project with its own build commands (slice SW-20): `commands` and `program` of the scenario, and `output`, the end of what the commands printed. `commands` above then holds these commands as run. Such a build is never reused. |
| `built_utc`, `seconds`, `app_version` | string, number, string | ISO 8601 UTC time, the build's duration [s], the app's version. |

#### 5.3.10 Software-in-the-loop link (ICD-10)

| Item | Definition |
|---|---|
| Service | `sil` (CLI) or Run in SIL mode (the run mode beside **Run**) runs the scenario with one spacecraft's flight software in an external program, one step at a time. |
| Parties | The tool listens. The program, started as `<program> sil <address>` with the session token in `SMS_SIL_TOKEN`, connects. |
| Transport | A Unix-domain stream socket in a folder that only the user can open (Linux), or TCP on 127.0.0.1 (Windows, or on request). The protocol needs only a reliable ordered byte stream (`generated/fsw_transport.h`, `spacemissionstudio.sil.transport.Transport`). |
| Normative definition | `spacemissionstudio/fsw_export/templates/SIL_CONTRACT.md` (`SIL_CONTRACT.md` in every export). |
| Frequency | Every flight-software step of the run. |

Each frame is a 28-byte little-endian header and a payload. The header
(from the contract):

| Offset [byte] | Size [byte] | Field |
|---|---|---|
| 0 | 4 | Magic, the ASCII bytes `SMSL` |
| 4 | 2 | Contract version: 1, 2 (a port of variable length) or 3 (commands and events) |
| 6 | 2 | Frame type |
| 8 | 4 | Sequence number |
| 12 | 4 | Payload length in bytes |
| 16 | 8 | Simulation time [ns] |
| 24 | 4 | CRC-32 of the payload |

The frames and their payloads:

| Frame | From | Payload |
|---|---|---|
| `HELLO` | Flight software | The token, name, configuration digest, step and every port (name, message type, size, 16-hex-digit layout hash). In version 3 also the commands it takes (name, how many numbers, description). |
| `HELLO_ACK` | Simulation | Empty. |
| `RESET` | Simulation | A written flag and the raw payload per input port. |
| `RESET_ACK` | Flight software | Empty. |
| `STEP` | Simulation | A written flag and the raw payload per input port. |
| `OUTPUT` | Flight software | The program's execution time, and a written flag and the raw payload per output and telemetry port. |
| `ERROR` | Either | The reason. |
| `BYE` | Simulation, then flight software | Empty. |
| `COMMAND` (version 3) | Simulation | A command's name and up to 16 numbers, sent before the step it is due at. |
| `COMMAND_ACK` (version 3) | Flight software | 0 (taken) or 1 (refused), and a text. |
| `EVENT` (version 3) | Flight software | The severity (0 debug, 1 info, 2 warning, 3 error), a name and a text. It has no answer. |

The program chooses the version in its `HELLO`. A version 1 or 2 session
has no `COMMAND`, `COMMAND_ACK` or `EVENT` frame.

After the input ports of the spacecraft's own modules, a program can list
sensors of the spacecraft in its `HELLO` (decision CFT-1). These are star
trackers, IMUs, coarse Sun sensors, magnetometers and the position of the
navigation. The simulation then sends them in `RESET` and `STEP` as further
input ports. The starter that the app writes for a program built in the app
has them. An exported project does not. The contract's version stays.

Errors: on any of these, `ERROR` carries the reason, and the run stops:

- a wrong magic, version, type, length, CRC, token, step or port list;
- a frame out of order;
- no answer within the step timeout (10 s by default);
- a closed link;
- an exited program.

**Telemetry packets** (slice SW-21, module
`spacemissionstudio.sil.telemetry_link`). With `--telemetry-port PORT`,
the run sends CCSDS space packets (133.0-B) over UDP to
127.0.0.1:PORT, one datagram per packet. A set has one packet per input,
output and telemetry port, and goes out at most once per
`--telemetry-interval` of simulation time. The export's `icd.xtce.xml`
describes the packets. Each other spacecraft of the run has the next UDP
port. Nothing is received.

**Run record** (slice SW-08, module `spacemissionstudio.sil.trace`). Each
SIL run in the app is recorded, also when it fails. `sil --trace-dir DIR`
records a run from the command line. The app writes into
`~/.spacemissionstudio/sil-runs/<UTC time>_<spacecraft>/` and keeps the
newest 10 runs. Only the user can open the folder. A run with several
programs records each other spacecraft in a subfolder with its name.

| File | Content |
|---|---|
| `inputs.trace` | Trace kind 1: the `RESET` inputs, then the `STEP` inputs of each step sent. |
| `outputs.trace` | Trace kind 2: the program's `OUTPUT` of each step. A dropped step has no port written. |
| `reference.trace` | Trace kind 2: what the modules of the simulation computed for each step. |
| `report.json` | The run's report, as `sil --report` writes it. |
| `fsw.log` | The program's whole output. It is not written with a wrapper, which gets the terminal. |
| `commands.txt` | The commands sent, one line each: the step's time [ns], the name, how many numbers and the numbers. Only when there were some. `replay --commands` reads it. |

The trace files use the export's trace format (ICD-09). The header
holds the record count of the steps written, also of a run that stopped.
`<program> replay inputs.trace replayed.trace --expect outputs.trace`
runs the steps again without the simulation.

#### 5.3.11 3D-model files (ICD-11)

| Item | Definition |
|---|---|
| Service | The 3D model editor and `spacemissionstudio model` read mesh files (`.obj`, `.stl`, `.gltf`, `.glb`, and `.step`, `.stp` with the optional STEP reader, by extension) and mass-property files. `model --export-obj`, `model --export-gltf` and the editor's export write `.obj` or glTF. Module `spacemissionstudio.model3d`. |
| Record in the scenario | `SpacecraftConfig.model` (parts, meshes with path, SHA-256, unit and up axis; mass-property source and values; the import's file name and SHA-256) and the applied `dry_mass_kg`, `center_of_mass_b_m`, `inertia_kg_m2`, `facets` (RD1). |
| Frequency | On the user's request. |

##### 5.3.11.1 Reading `.obj`

- `v x y z`.
- `f` with three or more corners, written `i`, `i/t`, `i//n` or `i/t/n`.
  Indices start at 1 or are negative. Polygons are split into a fan.
- `o` and `g` names start a group, one part each. Faces before any name
  go to `default`.
- `usemtl`, and `mtllib` from the model's own folder only, give a group
  the `Kd` colour of its first material.
- Everything else is ignored.
- No unit and no up direction are in the file. The import states the
  unit (m, mm, cm, in) and whether the file is Z-up or Y-up.
- Limits: 50 MB and 1,000,000 triangles.

##### 5.3.11.2 Writing `.obj`

One `o` group and one material per part, triangles, metres. Export: body
frame, +z up.

##### 5.3.11.3 Mass-property files

SI units, body axes, from point B. At most 1 MB. The inertia must be
symmetric, with positive principal moments that satisfy the triangle
inequality.

JSON keys:

| Key | Type | Unit | Meaning |
|---|---|---|---|
| `mass_kg` | number | kg | The mass. |
| `center_of_mass_m` | list of 3 numbers | m | The centre of mass [x, y, z]. |
| `inertia_kg_m2` | 3x3 list, or nine numbers | kg·m² | The inertia. |
| `inertia_about` | string, optional | - | `center_of_mass` (default) or `origin`. |
| `products_of_inertia` | string, optional | - | `tensor` (default; Ixy = -integral(xy dm)) or `integral`. |

```json
{"mass_kg": 152.4,
 "center_of_mass_m": [0.012, -0.004, 0.31],
 "inertia_kg_m2": [[18.2, -0.3, 0.1], [-0.3, 21.5, 0.2], [0.1, 0.2, 14.9]],
 "inertia_about": "center_of_mass",
 "products_of_inertia": "tensor"}
```

CSV: `quantity,value` rows `mass_kg`, `com_x_m`, `com_y_m`, `com_z_m`,
`Ixx`, `Iyy`, `Izz`, `Ixy`, `Ixz`, `Iyz`, and the same two options.

```csv
mass_kg,152.4
com_x_m,0.012
com_y_m,-0.004
com_z_m,0.31
Ixx,18.2
Iyy,21.5
Izz,14.9
Ixy,-0.3
Ixz,0.1
Iyz,0.2
inertia_about,center_of_mass
products_of_inertia,tensor
```

##### 5.3.11.4 Reading STL

- Binary when the size is 84 + 50 x the triangle count at byte 80,
  whatever the header says. Otherwise ASCII, starting with `solid`.
- Each ASCII `solid` is a group; a binary file is one group, named after
  the file. A loop of more than three corners is split into a fan.
- Corners at the same point become one vertex.
- No unit, no up direction and no colour are in the file. The import
  states the unit and whether the file is Z-up or Y-up, as for `.obj`.
- Limits: 50 MB and 1,000,000 triangles.

##### 5.3.11.5 Reading glTF 2.0

- `.gltf` (JSON) or `.glb` (binary container, version 2).
- Buffers: the `.glb` binary chunk, base64 `data:` URIs, or files in the
  `.gltf`'s own folder. Files elsewhere are refused.
- The default scene's node tree. Each node with a mesh is a group, named
  after the node, else its mesh. Node transforms (`matrix`, or
  `translation`, `rotation`, `scale`) apply from the root down. A
  mirroring transform reverses the winding.
- Triangle primitives (mode 4) only; others are left out with a warning.
  Colour: the first primitive's `baseColorFactor`.
- Refused: `extensionsRequired` naming mesh compression (Draco, meshopt)
  or any other extension that changes geometry, and sparse accessors.
- Metres and +Y up, as the specification fixes them. The model records
  `units: m` and `up_axis: y`.
- Limits: 50 MB and 1,000,000 triangles.

##### 5.3.11.6 Writing glTF 2.0

One node, mesh and material per part: float32 `POSITION` with `min` and
`max`, uint32 indices, `baseColorFactor`. Metres, the body's +z as
glTF's +Y. `.glb`: one JSON and one binary chunk. `.gltf`: the buffer as
a base64 `data:` URI, so the file stands alone.

##### 5.3.11.7 Reading STEP

- `.step` or `.stp` (ISO 10303-21), only with the optional package
  `cascadio` (`pip install "spacemissionstudio[step]"`). Without it the
  import stops with that command.
- cascadio (Open CASCADE) meshes the solids into a `.glb` in memory,
  which the glTF reader (5.3.11.5) reads. Facets on a curve are at most
  0.15 rad apart, and at most 0.2 % of an edge's length from the face.
- Each product of the assembly is a group, named after the product,
  placed by the assembly and coloured by its colour.
- Metres, whatever unit the file states; the STEP file's own axes. The
  model records `units: m`; the import states the up axis.
- Limits: 50 MB and 1,000,000 triangles.

#### 5.3.12 IDM-CIC model files (ICD-12)

| Item | Definition |
|---|---|
| Service | `idm-info`, `idm-import` and the 3D model editor's **Import IDM-CIC model...** read an IDM-CIC model; nothing writes one. Modules `spacemissionstudio.idm` (reader) and `spacemissionstudio.idm_import` (mapping). IDM-CIC is © CNES. The reader is SpaceMissionStudio's own and uses no CNES software. |
| File | A ZIP archive with `model.xml` at its root (any case, `/` or `\` separators), UTF-8 with or without a byte-order mark. Other entries are listed, never read. |
| Limits | 512 MiB file, 1 GiB `model.xml`. A document type or entity declaration is refused. |
| Versions | 3.4 and 3.5; others with a note. |
| Value formats | Decimal commas, `True`/`False`, `RGB(r,g,b)`, `dd/MM/yyyy HH:mm:ss`. |
| Conventions | Design note section 14 (`docs/developer/idm-cic-integration.md`). |
| Frequency | On the user's request. |

##### 5.3.12.1 Data read

- The model version.
- Configurations: enabled elements, articulation values, optional units,
  tank fillings.
- Elements and their coordinate systems.
- Equipment: name, subsystem, colour, mass origin, manual mass and centre
  of gravity, margin, maturity, power modes, own properties and
  additional property values.
- Shapes: position, mass definition, the object's parameters.
- Unit instances and occurrences, with their element-to-equipment and
  system-to-equipment power mode mappings.
- Element modes, and system modes (duty cycle).
- Additional property definitions.
- The layers' default visibility.

##### 5.3.12.2 Data written

Always, into the scenario:

- model parts, point masses (`equipment` of kind `unit`) and stowed
  poses, each with `source_id` (the source object's `fullId`);
- the applied mass properties (RD1);
- an `ImportRecord` (table below).

The meshes go to `models/<spacecraft>_idm.obj` beside the scenario.

The `ImportRecord` of the model:

| Key | Value |
|---|---|
| target | `model` |
| format | `idm_cic` |
| path, SHA-256 | Of the IDM-CIC file. |
| `details` | The property mapping as `property_map`. The body frame's origin as `origin` (`element` or `cog`) and `origin_offset_m` (its place in the body element's frame, m). Values keyed by `source_id`. |

When the user chooses them:

- sensors and actuators found by name (`mount`, the axis parameter, a
  product's or mapped properties' values), with an `ImportRecord` of
  target `devices`;
- the power budget's bus load, panel area, and normal and battery
  capacity (`PowerConfig`, made when needed), with an `ImportRecord` of
  target `power`.

#### 5.3.13 Ground link (ICD-13)

| Item | Definition |
|---|---|
| Service | `run --ground-link`, `sil --ground-link` or **Run › Run › Ground link** starts it for one run. `ground-link files` writes the files that a ground tool needs. |
| Parties | The run is the TCP server, or it sends UDP datagrams. The ground tool is a separate program that the user starts. The app never starts one. |
| Address | 127.0.0.1 only. The first spacecraft has the port that the user gives, each other one the next port. With UDP, commands come to a port of their own. |
| Telemetry | One space packet for each kind of data and spacecraft, at the intervals of the scenario's `ground_link`. `EVENT` and `COMMAND_ANSWER` packets go out when they occur. |
| Commands | Space packets to the APID that the XTCE file names. They act only with `--ground-commands`. The answer has the step and the reason of a refusal. |
| Record | `ground_commands_<spacecraft>.txt`: the step's time [ns], the command and its numbers, one line for each command that acted. `--repeat-commands` reads it. |
| Normative definition | [The ground link](../../docs/models/ground-link.md): the bytes of a packet, the time code, the events, the commands and the refusals. For each scenario, its `ground_link.xtce.xml`. |
| Time | TAI in CUC, with a step of 60 ns, and the simulation time in nanoseconds. |
| Errors | Bytes that are not a space packet end the connection. The run waits a limited time for a tool that does not read (`ground_link.send_limit_s`). Then it goes on without the link and says so. |

#### 5.3.14 cFS (ICD-14)

| Item | Definition |
|---|---|
| Service | `run --cfs` starts it for one run. `cfs status`, `cfs describe`, `cfs files`, `cfs send` and `cfs start-plan` are its other commands. |
| Parties | A NASA cFS with the apps CI_LAB and TO_LAB, a separate program that the user builds and starts. The app never starts one. |
| Address | UDP on 127.0.0.1 only: to the port of CI_LAB (1234), and from TO_LAB to a port of the run (2234). |
| Messages | cFS messages with version 1 of the message IDs, from `0x0A00`: the counters, events and parameters of the link, what the mode changes look at, and one message for each port of the flight software. |
| Commands | The message ID `0x1A00`, with function codes. Each has an answer as an event, with the reason of a refusal. |
| Record | `cfs_messages.txt`: each message, with the step's time [ns], its way, the clock of the computer [ns] and its octets. `--repeat-commands` reads it. `cfs_commands.txt`: the step's time [ns], each command and its result. |
| Normative definition | [cFS on the Software Bus](../../docs/models/cfs.md). `cfs describe` lists the numbers for a scenario. |
| Time | The seconds of the cFS mission, TAI from 1980-01-01 in its sample mission, in steps of 1/65536 s. |
| Errors | A wrong message is counted and not used. Without a cFS, or when it stops, the run goes on and says so. A run that needs the cFS for its mode changes or its plan does not start without one. |

## 6 Validation requirements (E.2.1<6>)

| ID | Method | Evidence |
|---|---|---|
| ICD-01 | T | `tests/test_scenario_schema.py` (incl. `test_load_scenario_rejects_an_unknown_field_naming_it`), `tests/test_migrations.py`, `tests/test_scenario_templates.py`, `tests/test_project_file.py` (the project file: export, import, every refusal) |
| ICD-02 | T | `tests/test_cli.py` |
| ICD-03 | T | `tests/test_results.py`, `tests/test_frames.py`, `tests/test_cli.py` (`pipeline.json`), `tests/test_fil_report.py` (`fil_report.json`) |
| ICD-04 | T | `tests/test_ccsds_odm.py` (Annex G examples, every rule, every ICS keyword), `tests/validation/test_v06_ccsds_oem.py` (exchange with GMAT) |
| ICD-05 | T | `tests/test_spaceweather.py` |
| ICD-06 | T | `tests/test_earth_orientation.py`, `tests/test_dependencies.py` |
| ICD-07 | T, I | the test suite against Basilisk 2.13.0 (CI); `tests/test_dependencies.py` |
| ICD-08 | - | retired |
| ICD-09 | T | `tests/test_fsw_export.py`, `tests/test_fsw_export_units.py`, `tests/test_fsw_vendored_sources.py` |
| ICD-10 | T | `tests/test_sil_contract.py` (both sides of the frames, every refusal), `tests/test_sil.py` (the C harness against the Python side) |
| ICD-11 | T | `tests/test_model3d.py` (reading, writing, limits, malformed files), `tests/test_model3d_model.py` (mass-property files) |
| ICD-12 | T | `tests/test_idm_reader.py` (archive refusals, values, graph), `tests/test_idm_import.py` (what is written, the record, re-import) |
| ICD-13 | T | `cpp/tests/test_native_ground_link.py`, `cpp/tests/test_second_reader.py` (the bytes against the XTCE file), `cpp/tests/test_ground_link_run.py`, `cpp/tests/test_ground_commands.py`, `cpp/tests/test_ground_tools.py` |
| ICD-14 | T | `cpp/tests/test_cfs_run.py` (with a stand-in for cFS), `cpp/tests/test_cfs_real.py` (with a NASA cFS) |

T: test. I: inspection.

## 7 Traceability (E.2.1<7>)

- **Backward (ICD → SRS):** column "SRS" of 5.2.
- **Forward (SRS-I-01 to SRS-I-08 → ICD):** one-to-one. ICD-nn details
  SRS-I-nn (SRS-I-08 and ICD-08 retired).
- **Functional requirements:**

  | ICD | Details | SRS |
  |---|---|---|
  | ICD-09 | The export format | SRS-F-18 |
  | ICD-10 | The SIL link | SRS-F-19 |
  | ICD-11 | The 3D-model files | SRS-F-20 |
  | ICD-12 | The IDM-CIC model files | SRS-F-28 |
  | ICD-13 | The ground link | SRS-F-33 |
  | ICD-14 | cFS on the Software Bus | SRS-F-34 |
- **Further:** the CCSDS items are traced in
  `compliance/traceability_matrix.csv`.
