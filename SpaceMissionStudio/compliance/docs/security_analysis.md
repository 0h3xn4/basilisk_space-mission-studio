# SpaceMissionStudio: Software Security Analysis

Document: SMS-SSA, issue 1 (draft), 2026-10-08, updated 2027-01-02 (S-16, S-18 to S-21, section 4). Remediation R15.

**Status:** draft, by the supplier; not reviewed.

**Structure:** no DRD for a software security analysis report appears in
the supplied documents. The structure follows what
ECSS-E-ST-40C 5.11.3 and 5.11.4 and ECSS-Q-ST-80C 6.2.9 ask the analysis to
contain:
- assets and components with their sensitivity (5.11.3l);
- vulnerabilities and the risks mapped to them (5.11.3i);
- risk treatment measures (5.11.4a);
- the status of their implementation and verification (Q-ST-80C 6.2.9.5).

**Security assurance level:** low (decision D8).

**Human actions:**
- a security manager (E-ST-40C 5.11.2c): not named, the roles are open
  (H02). The security management plan (5.11.2a) is waived (decision 8,
  deviation D-10);
- the review of this analysis at SRR, PDR, CDR, QR and AR (5.11.5): H01.

## 1 Scope and method

- **Product:** the `spacemissionstudio` package and its installers, at
  this commit.
- **Basilisk and the third-party packages:** treated as reused software
  (SRF). They are covered for how the tool uses them, not audited
  internally.
- **Method:**
  1. Identify the inputs that cross a trust boundary.
  2. Find every place the code executes, deserialises, downloads,
     extracts or listens.
  3. Assess each place.
  4. Run a static security analysis: ruff's flake8-bandit rules (S) over
     the package.
  5. Treat what can be treated in the code, and test the treatment.
  6. Record what remains as a residual risk.
- **Higher-level analysis:** none exists (5.11.3c/d). The analysis rests
  on the security requirements of the SRS, SRS-S-01 to SRS-S-03.

## 2 Context and assets

The tool is a desktop program run by one user on their own computer. It has
no server, no accounts and no stored credentials. It is offline by design:
it accesses the network only when the user asks.

| Asset | Why it matters |
|---|---|
| The user's computer and files | A scenario that runs code acts with the user's rights |
| The correctness of results | Results feed mission design (budgets, lifetime); tampered data gives wrong numbers |
| Downloaded data (space weather, Earth PCKs) | Data of wrong provenance gives wrong results |
| The installed software | A tampered package or dependency runs with the user's rights |

**Inputs crossing a trust boundary:** scenario files from other people,
CCSDS and TLE files, space-weather files, downloads, and packages from
PyPI.

**Sensitivity of the components (5.11.3l):**

| Class | Components |
|---|---|
| High: they execute, or decide whether to execute, content from a file | `engine/mission_engine` (`script_block`, conditions), `schema/command` (condition evaluator), `cli` and `gui/main_window` (consent) |
| Medium: they parse files or downloads, or open network connections | `engine/spaceweather`, `engine/earth_orientation`, `engine/ccsds_odm`, `engine/tle`, `schema/scenario`, `schema/migrations` |
| Low | Everything else |

## 3 Vulnerabilities, risks and treatment

| # | Vulnerability | Risk (likelihood, effect) | Treatment | Status | Evidence |
|---|---|---|---|---|---|
| S-01 | **`script_block` runs the scenario file's Python with the user's rights** (`exec` with real builtins). A shared or downloaded scenario could run code without the user noticing, because pressing Run was enough. | Medium likelihood (scenarios are shared), high effect | A run refuses to start a sequence containing a `script_block` without the user's explicit consent (SRS-S-03). In the engine, `MissionEngine(allow_scripts=False)` is the default and raises `ScriptsNotAllowedError` before building anything. In the CLI, `run` and `monte-carlo` need `--allow-scripts`; without it the exit code is 1 and the message names each block. `validate` notes the blocks. In the GUI, Run, in every run mode, shows all of every block's code (a scrollable view, with each block's length and SHA-256; until the audit of 2026-10-27 only its first 600 characters, with no sign of the cut) and asks; the default is No. Since 1.0.0 every Monte Carlo run flies the Mission Sequence, so `run_monte_carlo(allow_scripts=False)` refuses a batch with blocks before any run starts. Consent is never stored in the scenario file, so a file cannot consent for itself. | Implemented, tested | `tests/test_mission_engine.py::test_script_block_does_not_run_without_consent`; `tests/test_cli.py::test_run_refuses_script_blocks_without_allow_scripts`, `test_run_with_allow_scripts_runs_them`, `test_validate_notes_script_blocks`; `tests/test_monte_carlo.py::test_script_blocks_in_a_batch_need_consent`; `tests/gui/test_main_window.py::test_script_blocks_run_only_after_the_user_confirms`, `test_script_block_confirmation_shows_the_code_and_defaults_to_no`, `test_script_block_confirmation_shows_all_of_a_long_block`, `test_run_monte_carlo_asks_consent_for_script_blocks` |
| S-02 | **`if`/`while` conditions ran through `eval()`** with empty builtins. This is not a sandbox: attribute access (`().__class__.__base__.__subclasses__()`) reaches any loaded class, and from there file and process access. Before this change, a condition ran with no consent at all. | Medium, high | Conditions are now evaluated by a small interpreter over a whitelist of expression nodes (`schema.command.evaluate_condition`). It allows names from the context, numbers, strings, subscripts, arithmetic, comparisons, `and`/`or`/`not` and conditional expressions. It refuses attribute access, calls, lambdas and comprehensions. Exponents are capped. Validation reports a disallowed condition at the field, before the run. | Implemented, tested | `tests/test_command.py::test_conditions_evaluate_like_python`, `test_conditions_cannot_reach_beyond_their_values`, `test_condition_errors_name_the_problem`, `test_validation_reports_a_condition_outside_the_allowed_set`; `tests/test_mission_engine.py::test_condition_cannot_reach_python_objects` |
| S-03 | **Scenario JSON parsing.** Scenarios are plain JSON (`json.loads`), never pickled; unknown fields are refused. | Low | None needed. | – | `tests/test_scenario_schema.py::test_load_scenario_rejects_an_unknown_field_naming_it` |
| S-04 | **Monte Carlo archives** are written by Basilisk's `Controller` as gzipped pickles. Loading a pickle runs code. A batch folder is often handed over with its scenario, so the scenario hash it records matches. Found by the audit of 2026-12 (BLD-01): `monte-carlo --add-cases` (decision MC-49) unpickled the received batch's `run<N>.data` and message files, so a shared batch could run code under the colleague's account. | Medium likelihood (batches are handed over and the manual recommends `--add-cases`), high effect | The tool unpickles only the run files that the same call has just had the Controller write: `engine.monte_carlo.collect_batch` on `run_monte_carlo`'s folder, and on `add_cases`'s `.adding-cases/` folder before its files move into the batch. `add_cases` takes the batch's cases from the pickle-free summary only, refuses a batch without one or with one that does not hold the cases its provenance records, and keeps the added cases' message files beside the batch's (`<name>.added-<first case>.data`) instead of joining them to files it would have to unpickle (decision MC-53). Before it unpickles a run file, `collect_batch` checks that it is a regular file, not a link, and, on POSIX systems, owned by the running account and not writable by every account (`unpickle_allowed`, decision AR-7): a file another account swapped into a shared batch folder while the batch ran counts as a case that did not finish. Everything that shows a batch (**Results > Monte Carlo**, **Open Monte Carlo Results...**, the CLI, `--case`, `--summarize`, the examples) reads the pickle-free summary (`batch_results.npz` with `numpy.load(allow_pickle=False)` and `batch_results.json`) and the per-run `run<N>.json`. A user who loads someone else's archive with Basilisk's own tools or pandas is outside the tool; the SUM and the manual say which files of a batch are safe to receive. | Implemented, tested; residual: on Windows only the link check applies; a received summary is not signed, so changed numbers in it are not detected (a per-account keyed hash cannot show that, decision AR-7) | `tests/test_monte_carlo.py::test_adding_cases_never_loads_a_pickle_of_the_received_batch`, `::test_cases_are_added_only_to_a_batch_whose_summary_holds_its_cases`; `::test_a_run_file_another_account_could_have_written_is_never_unpickled`; `tests/test_monte_carlo_results.py::test_save_and_load_round_trip_without_pickles`; `grep -n pickle spacemissionstudio/` shows only `collect_batch` |
| S-05 | Retired (2026-11-10): the tool no longer downloads, starts or feeds an external 3-D viewer. | – | – | Retired | – |
| S-06 | Retired (2026-11-10): no live stream to an external 3-D viewer exists any more. | – | – | Retired | – |
| S-07 | **Integrity of the tool's own releases.** No checksums were published. | Low, high | The build scripts now write `SHA256SUMS` (wheel, sdist) and `<deb>.sha256`. Signing is waived by the user (decision 11, deviation D-13). | Implemented for checksums | `packaging/build_wheel.sh` run in this audit (SHA256SUMS produced) |
| S-08 | **Dependency supply chain.** Installers ran `pip install "bsk[all]==2.12.0"` and the tool's dependencies, from PyPI over HTTPS, without hash checking. Lower-bound pins (`pyproject.toml`) let other versions in. | Low, high | The Basilisk version is pinned and checked at start-up. The versions used are recorded in every run's provenance. Every version the installers ship is pinned (`packaging/constraints.txt`), and since 2026-11-09 each pin carries the SHA-256 of every file PyPI publishes for it that Python 3.14 can install (`packaging/constraints-hashes.txt`, written by `packaging/hash_constraints.py`, which also refuses a pin set that leaves a requirement unpinned on Linux or Windows). The private Python of the `.deb` and the setup program is built with `pip install --require-hashes --only-binary=:all:`: a file that differs from the recorded one, a package that is not pinned, or a source build stops the build, and the build then checks every installed package against the pins. Each installer carries a software bill of materials (CycloneDX 1.6: every package, the file installed and its SHA-256, every data file), attached to the release beside it. `install.sh` and `install.ps1` install SpaceMissionStudio and its packages the same way; a Basilisk wheel the user supplies is their own build and is not hash-checked. CI's development install keeps the plain pins (an editable install cannot be hash-checked). | Treated; residual: the digests are PyPI's, so a file replaced on PyPI before the pins were hashed would be recorded as it was; pip-audit (CI) checks the pinned versions against the advisory databases | `dependencies.py`, `tests/test_dependencies.py`, `tests/test_hashed_installs.py`; the release workflow's bill-of-materials checks |
| S-09 | **Data downloads:** CelesTrak space weather and NAIF Earth PCKs. | Low, medium (wrong results) | Only on the user's request. Constant https URLs. Bounded size. Format and coverage checks (DAF/PCK header; the space-weather parser and coverage check). SHA-256 recorded in the manifest and in each run's provenance. | Implemented | `tests/test_spaceweather.py`, `tests/test_earth_orientation.py` |
| S-10 | **File parsers** (CCSDS KVN, TLE, space-weather CSV and text) read local files the user chooses. | Low (no code execution; Python's memory safety), low (a refused file) | Line-based parsing with explicit errors; no `eval`; no deserialisation of objects. | – | `tests/test_ccsds_odm.py`, `tests/test_tle.py` |
| S-11 | Retired (2026-11-10): the tool starts no external viewer. The only program it starts is the user's SIL program (S-15). | – | – | Retired | – |
| S-12 | **Denial of service by a crafted scenario:** a `while` that never ends, a huge expression or a huge duration. | Low, low (the user's own session) | `while` stops after a fixed iteration cap; exponents are capped; a condition is at most 2000 characters and 50 levels deep (deeper ones raised MemoryError or RecursionError while the scenario loaded, found by the audit of 2026-10-10); a text or list repeated more than 10^6 times is refused; `%` formatting of a text is refused (a field width built any length, audit of 2026-10-27); a Monte Carlo batch has at most 100 000 runs and 256 processes, and runs at most one process per CPU; durations are bounded by validation; every run is cancellable. Large number products within those limits are still possible in a condition. | Mostly treated | `tests/test_mission_engine.py::test_while_loop_exceeding_iteration_cap_raises_clear_error`, `tests/test_command.py::test_a_condition_cannot_exhaust_memory_or_the_stack`, `test_text_formatting_cannot_build_a_huge_value`, `tests/test_scenario_schema.py::test_monte_carlo_counts_have_an_upper_limit`, `test_a_batch_runs_at_most_one_process_per_cpu`, `tests/test_scenario_robustness.py::test_a_condition_that_would_exhaust_memory_is_refused_on_load` |
| S-13 | **Network use the user did not start** (found 2026-10-09, review_log F-16, F-17). Basilisk 2.12.0 contacted github.com whenever it was imported, so in every run; and a run downloaded any support-data file missing from Basilisk's cache. | Medium (every run), low (privacy: reveals the tool's use and Basilisk version; supply chain: a download nobody asked for) | Basilisk 2.13.0 no longer makes the request (the tool's import hook against it was removed on 2027-01-01, decision B213-14); runs read support data only from the cache, with checksums where Basilisk's registry has them (`engine/kernels.py`). Verified by `tests/test_offline.py`, also run in CI with no network interface. | Treated; residual: a new Basilisk release may add other network use, so requalification repeats the offline tests (SMP 8) | `tests/test_offline.py`; CI step "Offline tests with no network at all" |
| S-14 | **Flight-software export** (SRS-F-18). It writes a C project the user then builds and runs, from a scenario that may come from someone else, and it replaces earlier exports. Found while writing this entry: the scenario and spacecraft names went into the generated C comments, a C string literal and a CMake comment as typed, so a name containing `*/`, a quote or a newline could have put code into the project. | Medium (scenarios are shared), high (the code is compiled and run) | User text reaches generated C and CMake only through `fsw_export.generate._comment` (one line, printable ASCII, comment delimiters broken) and `_c_string` (octal escapes for everything but plain printable ASCII); identifiers are ASCII-only. The exported Basilisk sources are checked against their git blob hashes on every read. A non-empty folder that holds no earlier export is refused; replacing an export deletes only the files its own manifest lists, inside the folder, and only after the new export has been generated; a write that fails removes what it wrote, and the manifest is written last. | Implemented, tested | `tests/test_fsw_export.py::test_names_from_a_shared_scenario_cannot_put_code_into_the_export`, `test_the_export_holds_basilisks_bytes_documents_and_a_complete_manifest`, `test_a_failed_export_write_leaves_the_folder_reusable`; `tests/test_fsw_vendored_sources.py::test_a_changed_file_is_refused` |
| S-15 | **Software-in-the-loop runs** (SRS-F-19). The tool starts a program the user names, gives it the simulation's inputs every step, and lets its outputs drive the simulated actuators; for the run it listens on a socket. A shared scenario must not be able to choose the program, and another local process must not be able to pose as it. | Medium (the program runs with the user's rights), medium (a local process could connect first) | The program is never read from the scenario: the user picks it on **Run > Run** in the SIL run mode (or names it on the command line), sees its full path and SHA-256, and confirms (a program the app built from the user's own sources, in the app's data folder with the SHA-256 of its build record, needs no confirmation: decision FA8-5); the hash is checked again when the run starts and once more right before the program is started, after the simulation is built, so a program swapped in between is refused. It is started with an argument list and no shell, with two fixed arguments. The socket is a Unix-domain socket in a new folder of mode 0700 (socket 0600), removed afterwards; on Windows, or on request, TCP bound to 127.0.0.1 only. A 128-bit session token, passed in the program's environment, must come back in HELLO (compared in constant time). Every frame is checked (magic, version, type, length at most 16 MiB, CRC-32, sizes, order); anything else stops the run with the reason and the program is stopped. | Implemented, tested; residual: on TCP a local process can connect before the program and make the run fail (it cannot pose as the program without the token); a program replaced in the moment between the last hash and its start, by a process with the user's rights, is not detected | `tests/test_sil_contract.py` (wrong token, versions, sizes, CRC, the socket's permissions), `tests/test_sil.py`, `tests/gui/test_sil_widgets.py::test_the_dialog_shows_the_programs_hash_and_needs_consent_for_each_program`, `tests/gui/test_sil_widgets.py::test_a_program_the_app_built_runs_without_the_tick_and_another_still_needs_it`, `tests/test_sil_contract.py::test_a_program_changed_after_consent_is_refused`, `tests/test_sil_contract.py::test_a_program_swapped_while_the_simulation_is_built_is_refused` |
| S-16 | **3D-model files** (SRS-F-20). A model reads `.obj` meshes, their `.mtl` colours and mass-property files (JSON, CSV) that may come from someone else, and a shared scenario names its mesh files by path. It writes `.obj`/`.mtl` on export. | Low: the files are only parsed as numbers, never run; the effect of a hostile file is a refused import, a slow one, or a wrong-looking model | The tool's own parsers (`model3d.obj_io`, `model3d.mass_import`): no `eval`, no pickle, numbers through `float()`, non-finite values refused. Limits checked before building anything: 50 MB and 1,000,000 triangles per `.obj`, 1 MB per mass-property file. A `mtllib` naming another folder (`../x.mtl`, an absolute path) is ignored with a warning, so a mesh cannot make the reader open other files. A mesh path in a scenario is only read as an `.obj`; a file that is not one is refused (no faces) and shown as an error on its part. Each mesh's SHA-256 is recorded at import and a changed file is flagged. Written files are named after the spacecraft, whose name cannot hold path separators (`name_error`), in a folder the user chose (the export path). In the installers the 3D view is the app's own C++ renderer, with no web view. In an installation from source the editor's 3D view draws with WebGL; the app starts Chromium with `--ignore-gpu-blocklist` so a machine without a usable GPU renders in software (`gui/webengine_setup.py`). That widens nothing reachable from outside: the app's web views load only pages it writes itself. A user's own `QTWEBENGINE_CHROMIUM_FLAGS` are kept as set. | Implemented | `tests/test_model3d.py::test_obj_reader_limits_and_material_paths`, `::test_obj_reader_names_the_bad_line`; `tests/test_model3d_model.py::test_mass_import_refuses_bad_files`, `::test_mesh_parts_come_from_the_obj_file` (the SHA-256 check) |
| S-17 | **Saved runs** (docs/ux-audit.md U-33, decision 5). Every finished run is written to `~/.spacemissionstudio/runs` and read back to compare it in later sessions; a run folder could be edited, truncated, or copied in from someone else, and Delete removes folders. | Low: the files hold numbers and the inputs as JSON, never code; the effect of a hostile folder is a run that is not listed or not read back | `engine.run_store`: `run.json` through `json.loads`, at most 50 MB, with its format version and fields checked; the arrays through `numpy.load(allow_pickle=False)`, so no code runs from a file; each series rebuilt through `TimeSeries`, which refuses mismatched lengths. A folder that does not read back is skipped and named in the log, never loaded in part. Only folder names the store itself writes (`run-NNNN-YYYYMMDDTHHMMSS`) are opened or deleted, so a name cannot reach outside the store. A run is written to a temporary folder and renamed into place. The store keeps at most 20 runs and 2 GiB, the oldest going first. A store that cannot be written keeps the run in memory for the session, with a warning. | Implemented, tested | `tests/test_run_store.py::test_a_saved_run_reads_back_unchanged`, `::test_unreadable_runs_are_skipped_and_names_outside_the_store_refused`, `::test_prune_keeps_the_newest_runs_within_the_limits`, `::test_a_store_that_cannot_be_written_keeps_the_run_in_memory` |
| S-18 | **Network use enforced, not only tested** (2026-11-09, asked by colleagues of the user: data security, offline operation, no telemetry). Until now the tool's downloads were each in their own module, offline operation was shown by tests that block the network (which prove the tool works without it, not that nothing tries), and the web views' Chromium processes were not checked at all. | Medium (an unnoticed network use would reveal the tool's use, and a scenario's names, to another computer), low | One gateway for the tool's downloads (`network.open_url`: a fixed list of purposes, each with its only hosts, https only); a Python audit hook (PEP 578), on in the command line, the GUI and the processes they start, refusing every name lookup, connection or listening socket of any Python code to another computer unless a download's permit for that host is open on that thread; offline mode for the user, or locked for every user by an administrator's policy file or `SPACEMISSIONSTUDIO_OFFLINE`; a request interceptor and flags keeping the web views to the app's own files; a log of every network use allowed or refused (`docs/reference/network.md`). | Treated; residual: code that is not Python (the C++ parts, whose only sockets are those of S-15, S-20 and S-21; Chromium beyond the interceptor and flags, in an installation from source only), and a user's own programs (the policy is not a sandbox). Observed: `scripts/network_audit.py` records every network call of every process of a full GUI and CLI session in CI (Linux; the guard's log on Windows): none to another computer | `tests/test_network.py`, `tests/test_offline.py::test_a_guarded_run_tries_to_reach_nothing`, `tests/gui/test_network_gui.py`, `tests/test_network_audit.py`; CI steps "Network audit of a full CLI and GUI session" |
| S-19 | **A firmware project's own build commands** (slice SW-20). A scenario can hold the commands that build a firmware project (`firmware.projects[].source.build`), so a shared or downloaded scenario could run any program with the user's rights. | Medium, high | The commands never run on Validate, on load or on Run. **Build** and **Run Tests** show the exact commands and the folder first, with Cancel as the default (`gui/build_commands_dialog.py`). The agreement is a SHA-256 over the folder, each command and the program (`fil/recipe.py`). It is kept in the user's data folder on that computer, so a scenario cannot bring its own. A change of any of them asks again. On the command line, `--run-build-commands` is needed. The check is in `fil.build.build`, before a file is copied, so no caller can pass it by. Each command is an argument list without a shell and runs in a copy of the sources with a time limit. A program that a link leads out of the copy is refused. | Implemented, tested; residual: the commands have the user's rights (the copy is not a sandbox), and a changed file that they read (a Makefile, a script) does not ask again | `tests/test_fil_own_build.py`, `tests/gui/test_firmware_page.py` |
| S-20 | **The ground link** (SRS-F-33). For a run, the tool listens on a port of this computer and sends telemetry there. On request it takes commands that act on the simulation. Another local process could connect in place of the ground tool, and a shared scenario must not be able to open a port. | Low (only while a run with the link goes on), low (the effect is on a simulation; no command reads or writes a file or starts a program) | The link is off at each start of the app, and commands are a second switch. The port and both switches belong to the run and are never read from a scenario. The transport (`cpp/link/transport.cpp`) binds to 127.0.0.1 only, and has no argument for another address. Each packet is checked (version, type, APID, length, the number and the range of its values), and only commands of the description act. Other bytes end the connection. A tool that stops reading cannot hold the run longer than `ground_link.send_limit_s`. The record names each command that acted. The packages have no code of a ground tool (`packaging/check_no_ground_tool.py`). | Implemented, tested; residual: another local process can connect before the ground tool, read the telemetry and, with commands on, command the simulation, because space packets have no password | `cpp/tests/test_ground_link_run.py` (`test_the_port_answers_on_this_computer_only`, `test_bytes_that_are_no_packet_end_the_connection`, `test_a_ground_tool_that_does_not_read_cannot_stop_the_run`), `cpp/tests/test_ground_commands.py` (`test_each_refusal_has_its_reason_and_changes_nothing`, `test_a_run_without_permission_refuses_commands`), `tests/test_no_ground_tool.py` |
| S-21 | **The link to cFS** (SRS-F-34). For a run, the tool sends UDP datagrams to a cFS on this computer and has a port for its answers. Each app of that cFS can command the simulation. The cFS itself listens on each network of the computer and has no password, so another computer can command it, and through it the simulation. | Low (only while a run with cFS goes on), low (the effect is on a simulation; no command reads or writes a file or starts a program) | The link is off unless the user starts the run with it. The address and the ports belong to the run and are never read from a scenario. `cpp/link/transport.cpp` binds and sends to 127.0.0.1 only. Each message is checked (header, length, checksum, code, the range of its numbers). A parameter changes only when `cfs describe` lists it. The manual says that the cFS is open to the network and to block its port. | Implemented, tested; residual: the user's cFS is open to the network until the user closes its port | `cpp/tests/test_cfs_run.py`, `cpp/tests/test_cfs_real.py` |
| S-22 | **The settings file of the app** (decision PREF-8). A user can load a settings file that someone else made. | Low (the effect is on the look and the habits of the app), low | `gui.preferences.read_file`: `json.loads` on a file of at most 1 MiB, with its format and version checked. Each entry is checked against the list of settings and their values. An unknown name or a wrong value is left out and named. The file cannot set a folder, the compiler, the offline choice or the author's name. | Implemented, tested | `tests/gui/test_preferences.py` |
| S-23 | **The user's own satellites of the gallery** (decisions OWN-1 to OWN-7). Each is a folder in `~/.spacemissionstudio/satellites`, which could be edited, or copied in from someone else. Delete removes a folder. | Low (the files hold numbers and 3D shapes, never code; the effect is a satellite that is not listed or cannot be used), low | `engine.own_satellites`: `satellite.json` through `json.loads`, at most 64 KiB, with its format, version and fields checked. The satellite is read and checked as any scenario file, its 3D files as in S-16. One that does not read back is named with the reason, and the others stay. Delete takes only a folder directly in the gallery's own folder. The name of a folder is made by the app from letters, digits and hyphens. | Implemented, tested | `tests/test_own_satellites.py::test_a_damaged_satellite_is_named_and_the_others_stay`, `::test_only_a_satellite_of_the_gallery_is_deleted` |

## 4 Static security analysis

**Rule set:** ruff's flake8-bandit rules (S) over `spacemissionstudio/`.

**Before treatment (the first analysis, 2026-10-08), 13 findings:**

| Rule | Where | Disposition |
|---|---|---|
| S102 `exec` | `engine/mission_engine.py` (`script_block`) | By design, behind consent (S-01); noqa with reason |
| S307 `eval` | `engine/mission_engine.py` (conditions) | **Removed:** replaced by the whitelist evaluator (S-02) |
| S310 URL open (×6) | `earth_orientation`, `spaceweather`, `vizard_launcher` | Constant https URLs; noqa with reason |
| S603 subprocess | `gui/vizard_launcher.py`, `sil/runner.py` | Argument list, no shell (S-11, S-15); noqa |
| S110, S112 try-except-pass/continue (×3) | `engine/scenario_checks.py`, `engine/vizard.py` | Deliberate: Explain (Scenario › Overview) must survive a half-edited scenario; noqa with reason |
| S101 assert | `gui/mission_dashboard_widget.py` | Type narrowing only; noqa |

**After treatment:** no findings. Code written since then has the same
kinds of finding, each with its reason beside the `noqa`:
- S310 (the one gateway for downloads) and S104 in `network.py`;
- S603 and S404 in the code that starts a compiler, a firmware, a SIL
  program or a command of the desktop, always without a shell;
- S101, S301, S311, S314 and S403 in the Monte Carlo batches, the reader
  of IDM-CIC models and a few views.

The S rules are part of the lint
configuration (`pyproject.toml`), so CI fails on any new finding. Tests,
scripts and the compliance tools are excluded (asserts and trusted local
input).

## 5 Architecture: residual vulnerabilities (E-ST-40C 5.4.3.2b)

The architecture (SDD 4.1) has no network service. Code from a file
executes in two places, each behind consent: `script_block` (S-01) and a
firmware project's own build commands (S-19). The tool opens
a listening socket in three cases, and only while a run goes on:
- in a software-in-the-loop run, for the program the user confirmed: a
  private Unix-domain socket, or TCP on 127.0.0.1 (S-15);
- in a run with the ground link, for a ground tool: TCP or UDP on
  127.0.0.1 (S-20);
- in a run with cFS, for the answers of the cFS: UDP on 127.0.0.1 (S-21).

When the user gives a UDP port, a software-in-the-loop run also sends
telemetry packets to 127.0.0.1 (SW-21). It receives nothing there.

**Residual vulnerabilities after treatment:**
- S-08: dependencies are not pinned by hash.
- S-12: residual resource use in conditions (large number products within the length and depth limits).
- S-15: on TCP, another local process can connect first and make a SIL
  run fail.
- S-20: another local process can connect in place of the ground tool.
- The consent for S-01 relies on the user reading the code, and the
  consent for S-15 on the user trusting the program.

## 6 Delivery and installation (E-ST-40C 5.7.2.1b, 5.7.2.3b)

- **Delivery:** release checksums (S-07). Signing is H05.
- **Installation:** the `.deb` and the setup program copy a private
  Python built, hash-checked, when the installer was built (S-08), with
  the data files; installing downloads nothing. Each carries its bill of
  materials (`SPACEMISSIONSTUDIO_SBOM.cdx.json`, also attached to the
  release). `install.sh` and `install.ps1` create a private virtual
  environment and install from PyPI over HTTPS, hash-checked (S-08). No
  step runs with more rights than the installer needs. The Debian
  package runs as root via apt, as every system package does.

## 7 Updating this analysis

Review it:
- at each release;
- when a new input, download, parser or execution path is added;
- after a reported security problem (5.11.3k, 5.11.5.6).

The S lint rules in CI catch new instances of the patterns in section 4.
