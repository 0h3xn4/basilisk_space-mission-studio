# Audit, area 3: code quality, architecture and tests

Phase 1 of the December 2026 audit, 2026-12-11. This file only records
findings; no code was changed. Prefix `CQ-`.

- **Baseline:** `develop` at `c48228f48` (2026-12-11), Python 3.14,
  Basilisk 2.12.0 (`bsk` wheel), PySide6 6.11.2, Linux (4 cores).
- **Out of scope:** NEPTUNE (parked, PR #417) and firmware in the loop
  (PR #424): future work, not audited as finished work. Basilisk itself
  (outside `SpaceMissionStudio/`).
- **Test run:** the full suite passed here (7,418 passed, 34 skipped).
- **Earlier audit:** `SpaceMissionStudio/AUDIT.md` (2026-10-12) closed
  all its findings. Nothing below repeats one of them.

## Severity

The scale of `AUDIT.md`, read for code and tests:

| Severity | Meaning here |
|---|---|
| Critical | Lets wrong results or lost work reach users in normal use, undetected |
| High | Makes the release gate unreliable on a shipped platform, or hides a whole class of result regressions |
| Medium | Raises the cost or the risk of changing core code; a test signal that can mislead |
| Low | Hygiene: dead code, small duplication, stale records |

**No finding is critical.** The code base is, for its size, in good
health: 93 % statement coverage, almost no copy-paste, centralised
physical constants, error handling that is broad only where it says why
(see "Checked and found sound"). The findings are about size, structure
and the reliability of the test signal, not about sloppiness.

## How each finding was confirmed

- **reproduced**: run here, output kept in the finding;
- **CI evidence**: read from the GitHub Actions logs of this repository
  (job IDs given);
- **measured**: a tool run on the code (ruff, radon, vulture, symilar,
  grimp, coverage);
- **code reading**: found by reading, not run.

## Summary

| ID | Severity | Title | Confirmed by |
|---|---|---|---|
| CQ-01 | High | GUI test workers crash in native code on Windows (and Linux); the Windows crash dump never works | CI evidence |
| CQ-02 | Medium | `SimulationService.build` is one 1,486-line method (complexity 155) | measured |
| CQ-03 | Medium | Complexity rule C-7 is not enforced; `compliance/metrics.md` is two months stale | measured, CI evidence |
| CQ-04 | Medium | Import cycles break the documented layering (schema ↔ engine, engine ↔ analyses/operations/thermal) | measured |
| CQ-05 | Medium | The GUI and the CLI write a run folder with two functions that have already drifted | reproduced |
| CQ-06 | Medium | Golden-output tests hold Windows to 1 % and see only 11 samples of the first 6 hours | code reading |
| CQ-07 | Medium | Wall-clock and pixel-exact GUI tests fail on loaded CI runners | CI evidence |
| CQ-08 | Medium | Very large modules and classes: `MainWindow` (241 methods), `schema/scenario.py`, `cli.py`, the spacecraft editor | measured |
| CQ-09 | Medium | `cli.py` is the least-tested large module (74 %, 614 statements never run) | measured |
| CQ-10 | Low | GUI tests drive private slots and attributes, not the controls | measured |
| CQ-11 | Low | Dead and test-only code | measured |
| CQ-12 | Low | Small duplicated helpers, some already inconsistent (three duration formats) | measured, code reading |
| CQ-13 | Low | Coverage does not see spawned child processes or Windows-only branches | measured |
| CQ-14 | Low | No static type check, though the code is annotated | measured |
| CQ-15 | Low | Module-level caches that grow for the life of the process | code reading |
| CQ-16 | Low | 234 tests without a docstring, against rule C-9 | measured |
| CQ-17 | Low | A boundary value the coding standard asks for is not tested (eccentricity = 1) | reproduced |

## The test suite in this audit

Full suite, from `SpaceMissionStudio/`, with the support data fetched as
CI does (`kernels-status`, `earth-orientation --fetch`, `small-bodies
--fetch`, `gaseous-attenuation --fetch`):

```
QT_QPA_PLATFORM=offscreen /opt/sms-venv/bin/python -m pytest tests -q -n 4 -p no:cacheprovider \
  -o faulthandler_timeout=600 --cov=spacemissionstudio --cov-branch -rfEs --durations=60
7418 passed, 34 skipped, 1 warning in 3706.44s (1:01:46)
```

No failure, no crashed worker. The 34 skips: 31 PDF tests (`qpdf` not
installed here), one German-locale test, one `appstreamcli` test and one
vendored-sources test that needs a Basilisk source checkout; CI on `develop` (run 48743962255) had 7406
passed and 46 skipped over its two Linux shards, and 7,369 passed on
the three Windows shards. Local coverage agrees with CI's (`cli.py`
74 %, 614 statements missed).

## Findings

### CQ-01 (High): GUI test workers crash in native code; the Windows dump never works

- **Where:** `.github/workflows/spacemissionstudio.yml:454-489` (the
  Windows "crash evidence" step); `tests/crash_evidence.py`;
  `SpaceMissionStudio/BACKLOG.md:1400` (K-44 under "Needs human");
  `SpaceMissionStudio/CLAUDE.md:211` (one re-run for a crashed worker).
- **What:** In the 300 most recent runs of the "SpaceMissionStudio"
  workflow (2026-12-07 to 2026-12-11), 11 jobs failed only because a
  pytest-xdist worker died in native code, in 7 different GUI tests:

  | Test | Crashes | Platform |
  |---|---|---|
  | `gui/test_thermal_views.py::test_the_page_is_tabs_that_fit_1280_by_720[dark]` | 3 | Windows |
  | `gui/test_theme.py::test_every_command_button_has_an_icon` | 2 | Windows |
  | `gui/test_exports_page.py::test_the_calculation_report_is_written_from_the_exports_page` | 2 | **Linux** |
  | `gui/test_workspace.py::test_the_layout_is_kept_and_reset` | 1 | Windows |
  | `gui/test_wheel_in_dialogs.py::test_mouse_wheel_changes_nothing[main-window]` | 1 | Windows |
  | `gui/test_theme.py::test_the_style_sheet_parses_without_qt_warnings` | 1 | Windows |
  | `gui/test_labels.py::test_the_reference_data_window_has_no_sideways_scroll_at_1280_by_720` | 1 | Windows |

  Example jobs: 148774233369, 148358077206, 148148334279, 147444611898
  (Windows); the Linux crashes are in the `test` jobs of the
  `tr-r1b/budget-pages` and `tr-r1b/check-and-analysis-traces` runs of
  2026-12-08. Four of the ten re-attempted runs were re-run for such a
  crash.

  The Windows step that should keep a dump of a crashed `python.exe`
  (decision K44-2) fails its own self-check every time: all three Windows
  shards of the latest `develop` run (48743962255, jobs 149843427947,
  149843428011, 149843428033) log "no dump written; a crashed test worker
  would leave no native stack". The step is `continue-on-error`, so this
  is a warning nobody has to read.
- **Why it matters:** the crash moves from test to test, so it is not one
  bad test: something in the Qt object lifetime (K-44's earlier causes
  were exactly that) still crashes the process. Windows is a shipped
  platform and the app's users would lose unsaved work. The re-run
  policy turns each crash into a green build, and without a dump the
  cause cannot be found. The suite can therefore not show that the
  Windows app is free of this crash before the first release.
- **Confirmed by:** CI evidence (job logs above). Not reproduced here:
  the Linux run of this audit had no crash (see the test run below), and
  the uploaded `crash-evidence` artifacts could not be downloaded from
  this environment (the artifact host is blocked by the network policy).
- **Proposed fix:**
  1. Read the `spacemissionstudio-crash-evidence-windows-latest-*`
     artifacts of the crashed jobs: the faulthandler files of K44-1 may
     already name the Python frame.
  2. Make the Windows dump work, then make a failed self-check fail the
     job. If Windows Error Reporting stays off on hosted runners, run the
     workers under Sysinternals ProcDump (`procdump -ma -e -x`), which
     does not depend on WER.
  3. Until the cause is known, record every crashed-worker re-run in
     K-44 (date, test, job) so the rate is visible, and add the seven
     tests to a nightly loop (`-n 0`, each test 50 times) on Windows and
     Linux to reproduce it outside xdist.

### CQ-02 (Medium): `SimulationService.build` is one 1,486-line method

- **Where:** `spacemissionstudio/engine/service.py:1150-2636`
  (`build`), and `:3074` (`_extract_results`, 389 lines).
- **What:** every simulation goes through one method of 1,486 lines with
  a McCabe complexity of 155 (ruff C901; radon gives 267). It builds the
  SPICE setup, gravity, atmosphere, SRP, each spacecraft, effectors,
  sensors, flight software, power, links, recorders and the build
  journal, in one body with no nested functions. The next most complex
  function in the package is 64 (`_extract_results`). The 2026-10-08
  metrics (`compliance/metrics.md:33`) gave `build` a complexity of 79:
  it has doubled in two months; 15 commits touched `service.py` since
  then, among them eight "record ... in the journal" features on
  2026-12-09.
- **Why it matters:** this is where unit, frame and time mistakes in
  the Basilisk interface would sit. A reviewer cannot hold 1,486 lines
  in mind, no part of it can be unit-tested alone (every test of it is a
  whole build), and a change for one effector can silently move another
  (the golden tests catch only changes above their tolerance, CQ-06).
- **Confirmed by:** measured
  (`ruff check --select C901 --config lint.mccabe.max-complexity=15`,
  `radon cc`, an AST line count).
- **Proposed fix:** split `build` along its own section comments into
  private builders that take and return explicit state
  (`_build_environment`, `_build_spacecraft(sc_config)`,
  `_build_effectors`, `_build_sensors`, `_build_fsw`, `_build_power`,
  `_build_recorders`), one per pull request, each proven by the golden
  files staying byte-identical and the build-journal test passing. No
  change of results is intended, so no owner decision is needed beyond
  the order.

### CQ-03 (Medium): rule C-7 is not enforced and `compliance/metrics.md` is stale

- **Where:** `compliance/docs/coding_standard.md:49` (rule C-7),
  `compliance/tools/metrics.py:115-130`, `compliance/metrics.md:1-30`,
  `.github/workflows/spacemissionstudio.yml:348`.
- **What:** C-7 says new or rewritten functions stay at or under
  complexity 15, and existing ones are split when next changed
  materially. `metrics.py` measures complexity but CI fails it only on
  coverage (`--fail-under 90 --fail-under-branch 80`). The committed
  `compliance/metrics.md` is still the 2026-10-08 edition:

  | Metric | metrics.md (2026-10-08) | Now (CI job 149867190178 and this audit) |
  |---|---|---|
  | SLOC, package | 29,153 | 122,847 |
  | Functions above complexity 15 | 19 | 59 |
  | Largest complexity | 79 | 155 |
  | Statement coverage | 91.5 % | 93 % (94.4 % by metrics.py) |

  40 functions crossed the limit since the rule, unlisted and unsplit.
- **Why it matters:** the project's own records (and anything that cites
  them for ECSS-Q-ST-80C) claim a state that is four times smaller than
  the code. CLAUDE.md: "never claim compliance without evidence".
- **Confirmed by:** measured (ruff C901 at 15 gives 59) and CI evidence
  (the `quality` job log prints "59 above complexity 15").
- **Proposed fix:** commit a baseline (`compliance/complexity_baseline.json`:
  function → complexity) and make `metrics.py` fail when a function not
  in it exceeds 15 or a listed one grows; regenerate `metrics.md` in the
  compliance drift check like the other generated documents.

### CQ-04 (Medium): import cycles break the documented layering

- **Where:** `docs/developer/architecture.md:9-60` ("Each layer uses only
  the layers below it"); `spacemissionstudio/schema/scenario.py:72`
  (`from ..engine.findings import Finding`) and `:3958` (a local import
  of `engine.value_consequences`, "the engine imports this module");
  `engine/service.py:2191` (`from ..operations import execution`);
  `engine/scenario_checks.py:570` (`analyses.power_budget`) and the
  `thermal.checks` import; `engine/series_names.py`,
  `engine/ccsds_adm.py` (imports from `analyses`).
- **What:** the import graph (grimp) has seven cycles of modules. The two
  large ones:
  - 13 modules: `schema.scenario`, `schema.migrations`,
    `schema.operations`, `schema.budgets`, `schema.references`,
    `engine.value_consequences`, `idm_devices`, `idm_import`,
    `model3d.model/shapes/surfaces/equipment`: the data model depends on
    the engine and on the importers.
  - 10 modules: `engine.service`, `engine.long_run`, `engine.lifetime`,
    `engine.propellant_budget`, `engine.run_summary`,
    `engine.pipeline_export`, `engine.trace_export`,
    `engine.orbit_number`, `analyses.run_analyses`,
    `analyses.disturbances`.
  Smaller ones: `config.models/parameters/registry` ↔ `plugins`,
  `monte_carlo_results` ↔ `monte_carlo_statistics`,
  `template_wizard` ↔ `wizard_settings`, `operations.analysis` ↔
  `robustness`, `live_scene` ↔ `mission_view_widget`. The package has
  788 imports inside functions; most are for start-up time or the
  optional Basilisk, but some exist only to break a cycle.
- **Why it matters:** the "schema needs nothing" and "engine does not know
  the packages beside it" promises are what keep a change of the data
  model or of an analysis local. With cycles, import order decides
  whether a module loads, and moving one import can break start-up.
- **Confirmed by:** measured (grimp import graph, Tarjan's strongly
  connected components; script in "Method").
- **Proposed fix:** move `Finding` (and `value_consequences`' data) into
  `schema/` or a small `core/` package; let `service` take the plan
  executor as an argument instead of importing `operations.execution`;
  let `scenario_checks` receive its extra checks through a registry that
  `analyses` and `thermal` fill. Then add a layering test (an
  `import-linter` contract, or a grimp test like the existing "no
  network library" test) so the cycles cannot come back.

### CQ-05 (Medium): two writers of a run folder have already drifted

- **Where:** `spacemissionstudio/cli.py:181` (`_write_run_outputs`, used
  by `run --out-dir`) and `spacemissionstudio/reproduction.py:138`
  (`export_bundle`, used by Results › Export › Reproduction bundle,
  `gui/results_widget.py:2195`).
- **What:** both write "the" run folder (series CSVs, `provenance.json`,
  `events.csv`, `trace.json`, the scenario as run), each with its own
  code. The CLI also writes `pipeline.json` (added for TR-R2-12 on
  2026-12-09) and, for a Mission Sequence, `command_summary.csv`; the
  GUI's bundle writes neither. `export_bundle`'s docstring says it writes
  `trace.json` "as run --out-dir writes it", so the intent is parity.
- **Reproduced:** template `08_mission_sequence_orbit_raise.json`, once
  with `spacemissionstudio run s08.json --out-dir cli --bundle` and once
  as the GUI does it (`MissionEngine(s).run()`, then
  `reproduction.export_bundle("gui", s, result, base_dir)`). Files only
  in the CLI folder: `command_summary.csv`, `pipeline.json`. Files only
  in the GUI folder: none.
- **Why it matters:** a colleague who receives a bundle from the app gets
  less than one from the CLI, with no sign that something is missing,
  and every new output file has to be remembered twice.
  `architecture.md` says "Nothing is duplicated between the GUI and the
  CLI".
- **Proposed fix:** one `write_run_folder(out_dir, scenario, result,
  command_summary=None, oem=None, explain=False)` in `reproduction.py`
  (or `engine/`), called by both; a test that runs one template both ways
  and compares the file sets. Adding the two files to the GUI bundle
  changes an output (more files); it adds, removes nothing, but per the
  project rules it is the owner's call.

### CQ-06 (Medium): golden tests hold Windows to 1 % and see 11 samples of 6 hours

- **Where:** `tests/golden_capture.py:131` (`SPAN_DAYS = 0.25`), `:135`
  (`SAMPLES = 11`), `:145` (`CROSS_LIBRARY_RELATIVE_TOLERANCE = 1e-2`),
  `:476`; `tests/test_golden_outputs.py`.
- **What:** the golden files are the project's regression baseline for
  results (CLAUDE.md: "golden files byte-identical"). Each template is
  run for at most 6 hours of simulated time; each series is kept as its
  min, max, mean and 11 evenly spaced samples; on a platform with another
  C++ standard library (Windows) every number may differ by 1 % of its
  scale. The module docstring explains each choice honestly, including
  "A change smaller than these tolerances is not caught".
- **Why it matters:** Windows is one of the two shipped platforms, and on
  it a result regression below 1 % (a drag model change, a frame or
  time-scale slip of a few seconds) passes the golden tests. Effects that
  only build up over days (drag decay, station-keeping cycles, the
  > 104-day chaining of `long_run`) are outside the 6-hour window, and a
  short local error between two of the 11 samples is not seen.
- **Confirmed by:** code reading.
- **Proposed fix:** record a second baseline per standard library
  (`rng_library: msvc`), written on the Windows CI runner, so Windows is
  held to 1e-6 against its own numbers and 1 % only against Linux; add a
  few long golden cases (a 30-day drag decay, a 120-day run that crosses
  a `long_run` segment, one GEO station-keeping month) with sparse
  sampling and the `slow` mark.

### CQ-07 (Medium): wall-clock and pixel-exact GUI tests fail on loaded runners

- **Where:** `tests/gui/test_pipeline_view.py:505`
  (`test_1000_spacecraft_stay_responsive`, 50 ms per step),
  `tests/gui/test_budgets_pointing.py` (`..._under_50_ms`),
  `tests/gui/test_shell_chrome.py`
  (`test_a_reported_path_is_not_clipped_with_every_status_entry_shown`),
  `tests/gui/test_thermal_page_audit.py`
  (`test_the_sweep_table_fits_the_page_at_1280[inspector]`),
  `tests/gui/test_thermal_views.py`
  (`test_the_screen_plot_is_made_at_the_view_s_size_...`).
- **What:** besides CQ-01, in the same 300 runs these failed for timing
  or a one-pixel margin, then passed on a re-run or the next push:
  - `test_1000_spacecraft_stay_responsive`: Windows twice
    (`fill` 42.8 and 46.3 ms of 50, another step over);
  - `test_the_page_shows_a_large_budget_in_steps_under_50_ms`: Linux
    (job 148019768134, best of five 55.8 ms);
  - `test_a_reported_path_is_not_clipped...`: Windows, `assert 183 < 183`;
  - the two thermal tests: Windows, `waitUntil timed out in 30000 ms`,
    twice each.
  The suite already measures "best of N" (`tests/timing.py`, decision
  TEST-1), but with `-n auto` four workers share four cores, so even the
  best sample can lose the processor.
- **Why it matters:** a red build that goes green on a re-run teaches
  everyone to re-run, which is how CQ-01 stays hidden.
- **Confirmed by:** CI evidence.
- **Proposed fix:** mark the timing tests (`@pytest.mark.timing`) and run
  them in their own step with `-n 0` after the parallel suite, keeping
  the 50 ms limit; give pixel comparisons a stated tolerance (`<=` with
  the reason, or one pixel of slack); for `waitUntil` on Windows, wait on
  the worker's finished signal instead of a fixed 30 s.

### CQ-08 (Medium): very large modules and classes

- **Where and what:**

  | Unit | Size |
  |---|---|
  | `gui/main_window.py:232` `MainWindow` | 241 methods, 3,893 lines, imports 73 modules; `__init__` 451 lines, `_build_actions` 374 |
  | `schema/scenario.py` | 4,901 lines, 53 classes; `Scenario.validate` (`:4056`) 359 lines, `SpacecraftConfig.validate` (`:2428`) 430 lines; imported by 87 modules |
  | `cli.py` | 3,559 lines, 92 functions, imports 84 modules; `build_parser` (`:2901`) 617 lines |
  | `gui/spacecraft_editor.py:1085` `_build_power_section` | 846 lines |
  | `gui/theme/qss.py:57` `stylesheet` | 696 lines (one template; acceptable) |

  67 functions are over 100 lines, 17 over 200.
- **Why it matters:** every GUI feature lands in `MainWindow`, every
  field in `scenario.py`; parallel work collides (the project already
  runs several threads at once) and the 3,586-line
  `docs/ui/TEST_CHANGES.md` shows how much test rewiring each move costs.
- **Confirmed by:** measured (AST line counts, grimp fan-in/fan-out).
- **Proposed fix:** no big-bang rewrite. Split by seams that already
  exist: `MainWindow` run control (`_start_run`, `_on_run_finished`,
  `_on_run_cancelled`, workers) into a `RunController`; file handling
  (`_current_path`, `_dirty`, save/open) into a `DocumentController`;
  `scenario.py` per section (`schema/orbit.py`, `schema/spacecraft.py`,
  ..., re-exported from `scenario.py` so no import changes); `cli.py`
  one module per command group under `cli/`. Each step is a pure move
  with the suite green.

### CQ-09 (Medium): `cli.py` is the least-tested large module

- **Where:** `spacemissionstudio/cli.py` (74 % statements, 614 never
  run); also `api.py` (74 %), `plot_categories.py` (76 %, which turns
  series into axis labels and units), `engine/ccsds_adm.py` (78 %),
  `operations/verify.py` (79 %).
- **What:** the whole package is at 93 % (CI job 149867190178), so these
  stand out. `cli.py` alone holds 13 % of all missed statements.
- **Why it matters:** the CLI is the batch and scripting path, and the
  installers ship it; `plot_categories.py` decides the unit shown on a
  plot axis, which is exactly the kind of label a reader trusts.
  Per command, the statements never run in this audit's coverage:
  `cmd_plan` 135 of its 161 lines (operations planning from the CLI is
  essentially untested), `cmd_model_analyses` 50 of 63, `cmd_thermal`
  26, `cmd_reentry` 25 of 37, `cmd_earth_orientation` 21,
  `_monte_carlo_case` 18, `cmd_model` 15, `cmd_ccsds_import` 14,
  `cmd_generate_phasing_formation` 13, `cmd_budget` 13,
  `cmd_check_design` 12, `cmd_sil` 12.
- **Confirmed by:** measured (CI coverage report and this audit's
  coverage data, per function).
- **Proposed fix:** one smoke test per CLI subcommand (exit code and
  output files on a template) and tests for each error exit; for
  `plot_categories.py`, a table test that every series name the engine
  can record (`engine.series_names`) gets a category, a unit and an axis
  label.

### CQ-10 (Low): GUI tests drive private slots and attributes

- **Where:** `tests/gui/` (51 files).
- **What:** 180 direct calls of private handlers (`window._on_run_finished(...)`,
  `dialog._on_accept()`, ...) and 783 reads of private attributes
  (`editor._spacecraft_nodes` 58 times, `window._start_busy` 35,
  `window._dirty` 27). For comparison, 364 places click, key or trigger
  an action.
- **Why it matters:** calling `_on_run_finished` directly passes even if
  the worker's `finished_ok` signal is no longer connected to it
  (`main_window.py:3668`), so a broken control can stay green; every
  rename of a private attribute is a test change (TEST_CHANGES.md has
  752 logged rows).
- **Confirmed by:** measured (grep counts).
- **Proposed fix:** when a test is next touched, emit the signal or
  trigger the action instead of calling the slot; give `MainWindow` a
  few public read-only properties for state tests need (`is_dirty`,
  `current_path`).

### CQ-11 (Low): dead and test-only code

- **Where and what:**
  - Never called anywhere: `engine/deep_trace.py:251`
    `_module_objects`; `gui/results_widget.py:283` `_clicked_x`;
    `engine/ccsds_adm.py:245` `aem_from_result` (also untested, see
    "Outside my area").
  - Called only by tests (no production caller): `engine/roe.py:175`
    `secular_j2_rates`, `:398` `burn_effect`, `:455`
    `minimum_in_plane_dv`; `engine/opnav.py:162` `position_from_circle`;
    `engine/landmarks.py:234` `landmark_count_in_view`;
    `engine/monte_carlo_statistics.py:323` `statistics_traces`;
    `analyses/brightness.py:97` `lambert_sphere_magnitude`;
    `engine/pipeline.py:201` `has_output`; `engine/spaceweather.py:180`
    `validate_file`; `engine/trace_export.py:167` `traces_of`;
    `operations/whatif.py:84` `plan_with`; `output_provenance.py:55`
    `png_provenance`; `gui/feedback.py:299,616`;
    `gui/results_widget.py:465` `_empty_state_html`;
    `gui/workspace_panels.py:604` `model_problem_spacecraft`;
    `gui/orbit_ic_widget.py:624` `describe_orbit`;
    `gui/ground_map_widget.py:127` `from_pixels`;
    `gui/trace_affordance.py:120` `icon_of`. (`sil/contract.py`'s
    encoders and the `background_threads` hooks are test hooks on
    purpose and are not counted.)
- **Why it matters:** tested dead code inflates coverage and costs
  upkeep; a reader assumes a tested function is used.
- **Confirmed by:** measured (vulture at 60 %, then every name searched
  in the package, tests, scripts, examples and `docs/api.md`).
- **Proposed fix:** delete the three dead functions; for each test-only
  one, either wire it to the feature it was written for or delete it
  with its test. List in `compliance/docs/SDD_components.md` must follow.

### CQ-12 (Low): small duplicated helpers, some already inconsistent

- **Where and what:**
  - `mrp_to_dcm` three times: `engine/scene3d.py:179`,
    `analyses/run_geometry.py:36`, `engine/opnav.py:82` (identical maths
    today);
  - `_sha256(path)` five times (`dependencies.py:91`,
    `engine/earth_orientation.py:118`, `engine/small_bodies.py:125`,
    `engine/gaseous_attenuation.py:304`, `engine/reference_data.py:154`);
  - spin-box factories eleven times (`_spin` in eight GUI modules,
    `_double_spin` in three dialogs) with different default decimals (3,
    4, 6);
  - `_duration_text` three times with three formats for the same
    duration: 90 minutes reads "1.5 h" in the Mission Sequence editor
    (`mission_sequence_editor.py:655`), "90.0 min" in the event timeline
    (`event_timeline_widget.py:103`) and "1 h 30 min" in the top bar
    (`main_window.py:168`).
- **Why it matters:** the attitude conversion is the one a sign or
  transpose slip would hurt most; one copy is easier to test once. The
  duration formats break design rule 4 ("consistent significant figures
  per quantity").
- **Confirmed by:** measured (symilar finds only 26 duplicated lines at
  12+ lines: literal copy-paste is rare); the formats by code reading.
- **Proposed fix:** one `engine/attitude.py` (MRP ↔ DCM ↔ quaternion),
  one `files.sha256`, one `gui/fields.py` spin-box factory, one
  `gui/theme/format.duration_text`.

### CQ-13 (Low): coverage does not see child processes or Windows-only code

- **Where:** `pyproject.toml:125-128` (`concurrency = ["thread",
  "multiprocessing"]`); `gui/pipeline_process.py` (53 %),
  `gui/monte_carlo_process.py` (70 %), `gui/reference_data_process.py`
  (81 %); the Windows CI jobs collect no coverage.
- **What:** these modules run their work in `spawn`ed processes, whose
  coverage is not combined; the Windows job-object code of
  `monte_carlo_process.py` and the Windows branches of `temp_folders.py`,
  `network.py` and `sil/transport.py` are never measured.
- **Why it matters:** the 93 % hides that the code which keeps the GUI
  responsive during a run is the least measured.
- **Confirmed by:** measured (CI coverage report).
- **Proposed fix:** `coverage` `patch = ["subprocess"]` or a
  `sitecustomize` that starts coverage in spawned children (the comment
  in `pyproject.toml` explains why `patch` was left out; a `.pth`
  start-up hook avoids that problem); collect coverage on one Windows
  shard.

### CQ-14 (Low): no static type check

- **Where:** CI and pre-commit (`.pre-commit-config.yaml`) run ruff only.
- **What:** the code is annotated almost everywhere, but nothing checks
  the annotations. A trial `mypy` run on `schema/` and six engine modules
  gave 93 errors, mostly optional fields used after validation; some show
  real design smells, e.g. `schema/scenario.py:4892` sets
  `scenario._base_dir`, an attribute the `Scenario` dataclass does not
  declare.
- **Confirmed by:** measured (mypy 1.x, `--ignore-missing-imports`).
- **Proposed fix:** run `mypy` (or pyright) in CI on `schema/` and
  `engine/` first, with a baseline file, and widen it over time.

### CQ-15 (Low): module-level caches that grow for the life of the process

- **Where:** `engine/scenario_checks.py:604-617` (`_MODEL_CACHE`, a
  `model3d.MeshCache` shared by every check), `model3d/model.py:116-143`.
- **What:** the cache keys each `.obj` file by path, size and
  modification time and never evicts. Every save of a mesh while the app
  is open adds a new parsed copy.
- **Why it matters:** a long editing session with a large mesh grows the
  GUI process's memory without bound (relevant to "long sessions" in the
  human-factors area).
- **Confirmed by:** code reading.
- **Proposed fix:** keep only the newest entry per path, or an LRU of a
  few files.

### CQ-16 (Low): 234 tests without a docstring

- **Where:** across `tests/`; rule C-9 in
  `compliance/docs/coding_standard.md:51` says every test has one.
- **Confirmed by:** measured (AST: 234 of 4,455 test functions).
- **Proposed fix:** add them when the files are next touched, and a
  meta-test (the project has several) so new ones cannot be added.

### CQ-17 (Low): boundary value eccentricity = 1 is not tested

- **Where:** `spacemissionstudio/schema/scenario.py:537-538`;
  `tests/test_scenario_schema.py:223` tests only a value above 1.
- **What:** the rule "0 <= eccentricity < 1" is correct today, but
  changing `<` to `<=` passes every schema, conversion, robustness and
  CLI test (mutation probe below). Rule C-9 asks for n-1, n, n+1.
- **Reproduced:** with the real code, e = 0.999999 validates and e = 1.0
  is refused; with the mutant, the 87 tests above still pass.
- **Why it matters:** a parabolic orbit would reach the Basilisk
  conversion and fail later and less clearly (`orbit_conversion.py:92`
  refuses it, so no wrong result).
- **Proposed fix:** parametrise the eccentricity test over 0.999999,
  1.0 and 1.000001; do the same sweep for the other `_require` limits
  (a small table test over every limit in `scenario.py`).

## Checked and found sound

- **Duplication:** literal copy-paste is very rare (symilar: 26 lines
  duplicated at the 12-line threshold in 153,010 lines).
- **Broad exception handlers:** 115 `except Exception` in the package;
  every one in `engine/`, `schema/`, `analyses/`, `operations/` and
  `thermal/` either re-raises, logs, or reports the failure as a finding,
  and carries a `noqa` with its reason. None swallows silently.
- **Physical constants:** in `constants.py`; only 8 numeric literals of
  well-known constants elsewhere, each named and sourced.
- **B023 (late-binding closures), ignored in `pyproject.toml`:** the 9
  places are called inside the iteration that defines them, as the
  comment says.
- **Test isolation:** Earth-orientation, small-body and space-weather
  folders are redirected per test (`tests/conftest.py:133-138`,
  `golden_capture.py:346-358`), so freshly downloaded data cannot move a
  golden result. Sharding by node-ID hash (`tests/shards.py`) would show
  order dependence; none was seen.
- **Timing tests** already use the best of several runs
  (`tests/timing.py`, decision TEST-1); CQ-07 is about the runner load,
  not the method.
- **Layering of the GUI:** no module outside `gui/` imports `gui/`.
- **Assertions:** only 52 of 4,455 test functions have no `assert`; they
  are "this validates" or "this runs" tests whose pass condition is "no
  exception", which is correct for them.

## How strong are the tests? A small mutation probe

Coverage says code ran, not that a wrong result would be noticed. Each
change below was made in a separate copy of the tree, one at a time, and
the module's own tests (plus the golden tests for `lifetime.py`) were
run against it. "Caught" means at least one test failed.

| Change (a plausible slip) | Tests run | Result |
|---|---|---|
| `time_system.py:96` TT - TAI 32.184 s → 32.185 s | `test_time_system.py`, `validation/test_v01_time_scales.py` | caught |
| `propellant_budget.py:154` propellant from the mass after the burn instead of before | `test_propellant_budget.py` | caught |
| `link_budget.py:262` free-space loss with 2π instead of 4π | `test_link_budget.py` | caught |
| `link_budget.py:69` Boltzmann constant -228.6 → -228.0 dBW/K/Hz | `test_link_budget.py` | caught |
| `geodesy.py:54` WGS-84 inverse flattening 298.257… → 298.0 | `test_geodesy.py` | caught |
| `lifetime.py:306` drag on inertial instead of atmosphere-relative velocity | `test_lifetime.py`, `test_api.py`, golden (lifetime and two drag templates) | caught |
| `lifetime.py` J2 perigee rate factor 2.5 → 2.0 | same | caught (not by `test_lifetime.py` alone: by the golden lifetime) |
| `lifetime.py:204` GMST without its 280.46° offset | same | caught |
| `lifetime.py:204` sidereal rate rounded to 7 digits | same | not caught: a 6.5e-4° shift, below every tolerance (an unfair mutant, kept for honesty) |
| `schema/scenario.py:537` accept eccentricity = 1 (`<` → `<=`) | `test_scenario_schema.py`, `test_orbit_conversion.py`, `test_scenario_robustness.py`, `test_cli.py -k "eccentric or validate or orbit"` | **not caught** (CQ-17) |

8 of the 9 meaningful slips were caught (the rounded sidereal rate is
not counted). The numerical core is well guarded; the weak spot is boundary
values of validation rules. A broader run (`mutmut` on `schema/` and
`engine/` over a night) would give a real mutation score.

## Outside my area

- **Simulation correctness:** `engine/ccsds_adm.py:245`
  `aem_from_result` (dead, untested) writes `"center_name": "EARTH"` for
  every run, also around another central body, and states "EME2000 is
  SPICE J2000". If it is ever wired to an export, a Mars or heliocentric
  AEM would name the wrong centre.
- **Build and documentation:** the install steps in `CLAUDE.md`
  ("Install ... once per container") do not fetch the support data that
  CI fetches before the tests (`kernels-status`, `earth-orientation
  --fetch`, `small-bodies --fetch`, `gaseous-attenuation --fetch`,
  `.github/workflows/spacemissionstudio.yml:202-209`). A first suite run
  in this container without them showed 4 failures in its first 3 %
  before it was stopped (their names were not recorded, so the cause is
  not proven); with the data fetched, the full run passed. Add the four commands to the install section.
- **Documentation:** `compliance/metrics.md` (CQ-03) and
  `docs/developer/architecture.md`'s layering claim (CQ-04) describe a
  past state.
- **Human factors:** three formats for a duration (CQ-12) and a GUI
  reproduction bundle that has less than the CLI's (CQ-05) both reach
  users.

## Method

- Static: `ruff` (the project's rules, plus C901, PLR0912/0913/0915,
  PLW0603, BLE001, ERA001 for measurement only), `radon cc`, `vulture
  --min-confidence 60` with every hit searched in the whole tree,
  `symilar` (pylint) at 12 and 6 lines, `grimp` for the import graph
  with Tarjan's algorithm for cycles, AST scripts for function sizes,
  test docstrings and assertion-free tests, `mypy` on a subset.
- Tests: the full suite here (below); coverage from CI's `quality` job
  of `develop` run 48743962255 (commit `81c9c18e5`, two commits before
  the baseline, both documentation only).
- CI history: the 300 latest runs of the "SpaceMissionStudio" workflow;
  the failed jobs of every failed or re-attempted run read from their
  logs through the REST API.
- Not done: the CI artifacts (coverage data, crash evidence) could not
  be downloaded here; the GUI was not driven by hand (area 2).
