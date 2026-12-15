# Flight software, firmware and SIL: review and plan (December 2026)

**Date:** 2026-12-15. **Base:** `develop` at `a7f5324` (2.26.0 published).
**Scope:** everything a flight-software engineer touches in
SpaceMissionStudio: the flight-software export, software in the loop
(SIL), and firmware in the loop (FIL, unfinished: slices FIL-01 and
FIL-02 are merged, FIL-03 to FIL-25 are not started).
**Status:** findings and a plan only. No code was changed.
**Why:** software engineers gave critical feedback: the features are
hard to use, not feature-rich and not flexible enough.

Screenshots are in `fsw-sil-2026-12/` next to this file (in the project files and in `docs/audit/2026-12/` on the review branch). The probe
scripts that made them are in `fsw-sil-2026-12/probes/`.

**How this was checked.** A fresh container with the app installed as
`CLAUDE.md` says (Python 3.14, Basilisk 2.12.0, GCC 13.3, CMake 3.28).
The CLI and the real GUI (offscreen, 1440x900 and 1280x720, light theme)
were driven end to end on template 06 (basic attitude pointing):
export, build with CMake, SIL with the exported `fsw_host`, SIL with
three home-made adapter programs (a working controller of my own, one
that crashes at t = 100 s, one that hangs at t = 50 s), the unedited
adapter template, and a program that was rebuilt after it was
confirmed. Each finding says whether it was reproduced or only read in
the code.

---

## Contents

1. [Summary](#1-summary)
2. [Inventory: what exists today](#2-inventory-what-exists-today)
3. [UX findings](#3-ux-findings)
4. [Gap analysis](#4-gap-analysis)
5. [Roadmap](#5-roadmap)
6. [Changes to the FIL plan](#6-changes-to-the-fil-plan)
7. [Decisions for the owner](#7-decisions-for-the-owner)
8. [Sources](#8-sources)

---

## 1. Summary

**What is good.** The core is solid and rare in tools of this size: a
versioned, documented SIL contract with layout hashes; bit-exact
agreement between the exported C code and the simulation (zero
residuals over 43 201 steps, reproduced); SHA-256 of every program;
crash and hang of the program never stop the app (reproduced); CI use
through `sil --max-error` (exit status 5).

**Why engineers are unhappy.** Five reasons, each backed by findings
below:

1. **The edit-build-run loop breaks.** After a rebuild, every SIL run is
   refused with "start the run again", and starting again gives the same
   refusal forever (FSW-UX-01, reproduced). The app cannot build the
   export, although Settings › Firmware already finds and probes GCC and
   Clang (FSW-UX-02). The Run page does not see a program built after it
   opened (FSW-UX-03).
2. **It is hidden and scattered.** Five places: Scenario › Attitude
   control (the configuration), Exports › Flight Software (export and
   the SIL results), the run-mode menu beside Run, Run › Run (the SIL
   options) and Settings › Firmware (the compiler). The SIL results sit
   under *Exports*, not Results (FSW-UX-06).
3. **It only answers "is it the same as Basilisk's modules?"** A user's
   own controller is judged by its difference from the built-in modules,
   never by requirements such as pointing error or settling time
   (FSW-UX-07, reproduced).
4. **No debugging, tracing or test automation.** No breakpoints (the
   10 s step timeout kills a process stopped in a debugger), no full
   input/output trace in the GUI, the last 4000 characters of output
   only, no test scripts, no JUnit output, no report written on failure
   (FSW-UX-08, -16, gap table rows 4 to 10).
5. **It is not flexible.** One rate group (the dynamics step), the
   flight software is a fixed chain chosen by the pointing mode (15 of
   Basilisk's 104 FSW algorithm modules can be exported), C only, one
   spacecraft per run, no commands or events, no machine-readable ICD
   for ground tools (gap table rows 2, 3, 7, 12).

**Recommendation.** Fix the loop first: a short wave of GUI fixes on the
SIL that exists today (about 24 h, no file-format change, no change of
results), plus one place in the app for all flight-software work
(about 8 h, a workflow change that needs the owner's yes). Then pull the
FIL build pipeline (FIL-04, FIL-05) forward so that the export builds
in the app. Section 5 has the slices. Section 6 says how the FIL plan
changes.

---

## 2. Inventory: what exists today

### 2.1 GUI

| Where | What | Screenshot |
|---|---|---|
| Scenario › Spacecraft › *name* › **Attitude control** | FSW mode (inertial, Hill, velocity, Sun-safe, location pointing), comms pointing, pointing parameters, MRP feedback gains K, P, Ki, integral limit. This *is* the flight-software configuration; the export captures it | `19_attitude_control_tab.png` |
| **Exports › Flight Software** (second tab of the Exports area; also Tools › Flight Software, Ctrl+K "flight") | One card per spacecraft: badge (Not exported, Up to date, Stale with what changed, Changed on disk, Folder missing, Not exportable with the reason), folder, **Open folder**, **Export...** (runs in a worker) | `01_fsw_page_before_export.png`, `02_fsw_after_export_unsaved.png` |
| Same page, under the cards | **SIL comparison** of the last SIL run: six stat tiles (steps, dropped steps, max \|residual\|, round trip p99, jitter, flight-software step), tabs **Signals** (table per signal), **Residuals** (plots), **Program output** (last 4000 characters), **Save report...** (JSON and sampled CSV) | `07_sil_comparison_exported_fsw.png` |
| Top bar, mode menu beside **Run** | Single run, Monte Carlo, **SIL (flight software in the loop)** | `03_run_sil_refused_not_built.png` |
| **Run › Run** in SIL mode | Spacecraft, program path (finds `build/fsw_host` of the export), SHA-256, link (auto, Unix socket, TCP), step deadline, step timeout, the trust tick | `05_run_sil_program_found_after_form_rebuild.png` |
| **Settings › Firmware** (FIL-02) | C compiler choice, **Find Compilers**, table with probe results. Nothing in the app uses the compiler yet | `13_settings_firmware_compilers.png` |
| Run › Pipeline | Marks each module as flight software or not | not shot |

### 2.2 CLI

| Command | What |
|---|---|
| `export-fsw SCENARIO --spacecraft --out [--steps] [--overwrite] [--record]` | Writes the C project (3 s for template 06). Prints the CMake line to build it |
| `fsw-status SCENARIO` | Up to date or stale per recorded export; exit 5 when one is not current |
| `sil SCENARIO --spacecraft --binary [--transport] [--deadline-ms] [--step-timeout] [--handshake-timeout] [--report] [--residuals-csv] [--max-error]` | SIL run; exit 5 over `--max-error` or when an output was never written |
| `fsw_host info`, `fsw_host replay IN OUT --expect --rtol --atol`, `fsw_host sil ADDRESS` | In the exported project; `ctest` runs one test per module and the replay (5 tests, 0.01 s) |

There is no `fil` command yet (planned: FIL-21). `spacemissionstudio.api`
has no SIL function.

### 2.3 The exported C project

`generated/fsw_config.c`, `fsw_scheduler.c`, the Basilisk 2.12.0 module
sources, `host/fsw_host.c`, the `adapter/` template with
`ADAPTER_GUIDE.md`, `SIL_CONTRACT.md` (version 1), `ICD.md`,
`TRACEABILITY.md`, `manifest.json`, recorded input and expected traces
(`SMSFTRC1` binary format), unit tests. It built and passed `ctest` in
2.3 s here.

Exportable modules: 15 (the five pointing guidance modules,
`attTrackingError`, `mrpFeedback`, `rwMotorTorque`, `cssWlsEst`,
`tamComm`, `mtbMomentumManagement`, `thrForceMapping`,
`thrFiringSchmitt`, `thrMomentumManagement`, `thrMomentumDumping`).
Basilisk 2.12.0 ships 104 FSW algorithm modules. Comms pointing, station
keeping, phasing, formation control and the data-handling gate run in
Python and are not exported.

### 2.4 Measured on this container

| What | Value |
|---|---|
| Export, template 06 | 3.0 s |
| CMake configure and build, then `ctest` | 2.3 s, 5 of 5 passed |
| SIL, 43 201 steps, CLI | 33 s; round trip p50 0.094 ms, p99 0.233 ms, max 2.8 ms; zero residuals |
| SIL, same, GUI | 69 s; round trip p99 0.43 ms, "jitter (std)" 5.3 to 5.9 ms |
| Crash at t = 100.1 s | reported as "the program exited with status -11" |
| Hang at t = 50.1 s, step timeout 5 s | reported after 5 s, the app lives on |

### 2.5 FIL, planned

`docs/developer/firmware-in-the-loop-design.md` (accepted 2026-12-11):
bring your own C code for the attitude flight software and for a
reaction wheel's firmware, built by the app (user compiler or bundled
`zig cc`), run in its own guarded process over the SIL contract, judged
by test cases with user limits, with an evidence export. 25 slices,
about 184 h; later devices and realism options about 500 h. Done:
FIL-01 (records), FIL-02 (compiler finder).

---

## 3. UX findings

Format of the project rules. Severity: critical, high, medium, low.
"Reproduced" means seen in the running app or CLI, with the screenshot
or command named; "code reading" means not run.

### FSW-UX-01 (high): a rebuilt program is refused for ever

- **Where:** `spacemissionstudio/gui/sil_dialog.py:128` (`_on_path_changed`
  hashes the program only when the path text changes);
  `spacemissionstudio/sil/runner.py:273` (the check before launch).
- **Confirmed:** reproduced (`probes/probe_rebuild.py`,
  `17_rebuilt_program_refused_again.png`). Confirm a program, replace the
  file (a rebuild), press Run: "...changed after you confirmed it
  (SHA-256 2d7b..., confirmed 458d...); start the run again". Press Run
  again: the same refusal. The trust tick stays on both times.
- **User task:** the inner loop: change the code, rebuild, run again.
- **Likely human error:** the user does what the message says (start the
  run again) and gets the same refusal; then thinks the build or the app
  is broken.
- **Consequence:** a dead end on every rebuild. The way out (clear the
  path and pick the file again, then tick) is nowhere stated. This is
  the loop the engineers use most.
- **Proposed fix:** hash again when Run is pressed. If the file changed,
  show in the form "Rebuilt at 12:34 (was 12:20). Run this build?" with
  the new SHA-256 and the tick cleared in place, and keep the user on
  Run › Run. Never tell the user to start again when that cannot help.
  For programs that the app builds (FIL-08) no tick is needed.

### FSW-UX-02 (high): the app cannot build the export

- **Where:** `spacemissionstudio/gui/fsw_workbench_widget.py` (no build
  action); User Manual section 16 step 4 (a terminal command);
  `spacemissionstudio/gui/settings_page.py:458` (the compiler finder
  that no feature uses).
- **Confirmed:** reproduced (`02_fsw_after_export_unsaved.png`,
  `13_settings_firmware_compilers.png`). After **Export...** the only way
  on is CMake in a terminal. Settings › Firmware shows GCC 13.3 and
  Clang 18.1 found and probed, but no button builds with them.
- **User task:** go from an exported or adapted flight software to a SIL
  run.
- **Likely human error:** builds in another folder or configuration
  (`build/Release`, `cmake-build-debug`), so the Run page does not find
  the program; on Windows, runs CMake outside a Visual Studio prompt and
  gets no compiler.
- **Consequence:** the workflow leaves the app at its most technical
  step; users without CMake stop here.
- **Proposed fix:** a **Build** button on the card and Ctrl+B, with the
  FIL build pipeline (FIL-04, FIL-05) brought forward, findings in a
  NoteList, the program found by the build record and not by a path
  guess.

### FSW-UX-03 (medium): the Run page does not see a new build

- **Where:** `spacemissionstudio/gui/run_page.py:259` (the form is kept
  when the spacecraft list is unchanged, so `default_program` never runs
  again).
- **Confirmed:** reproduced (`04_run_sil_program_not_found_after_build.png`
  then `05_...after_form_rebuild.png`). Build after the Run page was
  shown: the Program field stays empty until the form is rebuilt.
- **User task:** start the first SIL run after building.
- **Likely human error:** concludes the build failed, or browses for the
  file by hand and picks the wrong one (`fsw_adapter_host` instead of
  `fsw_host`).
- **Consequence:** confusion on the first run; a wrong program flies the
  spacecraft (the adapter template sets no command).
- **Proposed fix:** look for the program each time the page is shown and
  when its folder changes (a `QFileSystemWatcher` on `build/`), and show
  "Not built yet" with **Build** when there is none.

### FSW-UX-04 (medium): the refusal points where the user already is

- **Where:** `spacemissionstudio/gui/run_page.py:295`.
- **Confirmed:** reproduced (`03_run_sil_refused_not_built.png`). On
  Run › Run, Run says "Choose the flight software program and confirm it
  on Run › Run before a SIL run".
- **User task:** start a SIL run.
- **Likely human error:** looks for another page called Run › Run.
- **Consequence:** lost time; the real cause (not built, or not ticked)
  is not named.
- **Proposed fix:** one specific reason per case: "Not built: press
  Build on Flight Software", "Tick that you trust the program",
  "The file is not a program". Focus the field that needs action.

### FSW-UX-05 (medium): "save to keep the record" disappears

- **Where:** `spacemissionstudio/gui/fsw_workbench_widget.py:322` writes
  the hint; the 300 ms refresh started at line 175 overwrites it.
- **Confirmed:** reproduced (the probe reads the card 1 s after the
  export: "matches the scenario (exported ...)";
  `02_fsw_after_export_unsaved.png`).
- **User task:** export, then come back later to check whether the
  export is stale.
- **Likely human error:** closes without saving because the card says
  "Up to date".
- **Consequence:** the next session shows "Not exported"; stale tracking
  is lost without notice.
- **Proposed fix:** keep a line on the card "Not saved: Save the scenario
  to keep this export's record" until the next save.

### FSW-UX-06 (high): five places, and the results are under Exports

- **Where:** `spacemissionstudio/gui/main_window.py:223-232` (the page is
  the second tab of Exports); `run_page.py:194` (options);
  `settings_page.py:458` (compiler); spacecraft editor (configuration).
- **Confirmed:** reproduced (`01`, `03`, `13`, `14_palette_firmware.png`:
  Ctrl+K "firmware" finds only Settings › Firmware; "SIL" finds the run
  mode and the report export, not the comparison).
- **User task:** find and use the flight-software features; find the
  results of the last SIL run.
- **Likely human error:** looks for SIL results under Results (where
  every other run's results are) and does not find them; does not know
  the feature exists because the rail has no entry for it.
- **Consequence:** the feature reads as hidden and unfinished, which is
  what the engineers reported. The FIL plan makes it worse: its design
  (section 5.3, decision FIL-6, slice FIL-09) puts the Firmware tab under
  "Reports", an area renamed **Exports** by audit UX-12, so firmware
  tests would also land under Exports.
- **Proposed fix:** one **Software** area on the navigation rail (or
  "Flight Software"), with tabs: **Projects** (today's cards; later the
  FIL project list), **Build**, **SIL runs** (the comparison and a
  history of runs), **Tests** and **Report** (FIL). The SIL options stay
  on Run › Run (one Run, ux-audit U-18) and link to it. A link from
  Settings › Firmware to the area. This is a workflow change: decision
  for the owner (section 7).

### FSW-UX-07 (high): own flight software is judged against Basilisk's, not against requirements

- **Where:** `spacemissionstudio/sil/report.py` (residual = external -
  reference is the only measure); `sil_comparison_widget.py:157` (the
  headline tile).
- **Confirmed:** reproduced (`08_sil_own_controller_residual_headline.png`,
  `09_sil_own_controller_residual_plot.png`). A working PD controller of
  my own pointed the spacecraft (its log shows sigma going to 0.0000),
  but the page headline is "0.239 Nm" max residual, with no verdict on
  pointing error, settling time or saturation.
- **User task:** check that one's own controller meets the mission's
  pointing requirements.
- **Likely human error:** reads the residual as an error and tunes the
  controller to copy the reference modules, or dismisses the tool as
  useless for anything but a re-implementation.
- **Consequence:** the tool answers a question most users do not have.
- **Proposed fix:** criteria with limits that the user sets (the FIL
  metric library, section 9.2 of the design, made device-agnostic):
  pointing error, rate error, settling time, overshoot, actuator
  saturation time, momentum; a verdict table first, residuals second
  ("compare with the built-in modules" as an option).

### FSW-UX-08 (medium): a crash says "status -11" and nothing else

- **Where:** `spacemissionstudio/sil/runner.py:237-242`;
  `spacemissionstudio/cli.py:1058` (no report written on failure).
- **Confirmed:** reproduced (`11_sil_crash_status_minus_11.png`; CLI:
  `sil ... --report crash.json` after a crash writes no file).
- **User task:** find why one's flight software crashed.
- **Likely human error:** does not know that -11 is a segmentation
  fault; looks for a report file that was not written.
- **Consequence:** no time of the crash on the page (only "1001 steps"),
  no last inputs, no core or stack; the engineer must reproduce outside
  the app.
- **Proposed fix:** name the signal ("segmentation fault (SIGSEGV) at
  t = 100.1 s, step 1001"), show the inputs of the last step, keep the
  full output in a file, write the partial report on failure in the CLI
  too, and offer to run under a debugger (FSW-UX-16).

### FSW-UX-09 (medium): a refusal before the start leaves "No SIL run yet"

- **Where:** `spacemissionstudio/gui/main_window_run.py:379` (toast);
  the comparison panel is not told.
- **Confirmed:** reproduced (`17_rebuilt_program_refused_again.png`: the
  page says "No SIL run yet", the toast ends in "st...").
- **User task:** understand why the run did not start.
- **Likely human error:** misses the toast; thinks nothing happened.
- **Consequence:** silent-looking failure.
- **Proposed fix:** show refusals as a failed state in the comparison
  panel with the full text and the action that fixes it.

### FSW-UX-10 (medium): "jitter" is a standard deviation driven by outliers

- **Where:** `spacemissionstudio/sil/report.py:61` (`jitter_s` is
  `std`); `sil_comparison_widget.py:160`.
- **Confirmed:** reproduced (GUI: p99 0.43 ms but jitter 5.3 to 5.9 ms;
  CLI: p99 0.23 ms, jitter 0.059 ms, max 2.8 ms). A few long stalls of
  the host (likely the GUI process) make the "jitter" ten times the
  p99.
- **User task:** judge whether the software meets its timing.
- **Likely human error:** reads 5.9 ms jitter as a property of the
  flight software.
- **Consequence:** wrong timing conclusions; the values are host times,
  which the page does not say.
- **Proposed fix:** show p50, p99 and max with a histogram, label them
  "host round trip" and "host execution", define jitter as p99 - p50,
  and say what a large max means. The JSON already has p50 and max.

### FSW-UX-11 (low): signal names are Basilisk message identifiers

- **Where:** `sil_comparison_widget.py:183`; the residual plot title
  `sat-1.sil_residual.mrpFeedback_cmdTorqueOutMsg`, category "Other".
- **Confirmed:** reproduced (`07`, `09`).
- **User task:** find the signal that matters (the commanded torque).
- **Likely human error:** reads the wrong row among 27 similar names.
- **Consequence:** slow reading; a wrong signal checked.
- **Proposed fix:** names from the ICD ("Commanded torque, body x
  [N·m]") with the raw name in a tooltip and in Copy; a plot category
  "Flight software".

### FSW-UX-12 (low): the headline tile grows to three lines

- **Where:** `sil_comparison_widget.py:157` (`_worst_text` puts the full
  signal name in the tile).
- **Confirmed:** reproduced (`08`).
- **User task:** read the summary at a glance.
- **Likely human error:** none serious; the row of tiles is uneven and
  pushes the table down at 1280x720 (`18_fsw_page_1280x720.png`: five
  table rows visible).
- **Consequence:** less room for the table.
- **Proposed fix:** value and unit in the tile, the signal name on a
  second, elided line with a tooltip.

### FSW-UX-13 (medium): the CLI says "largest |residual| 0" when nothing was written

- **Where:** `spacemissionstudio/sil/report.py:124-126`.
- **Confirmed:** reproduced (CLI with the unedited adapter template:
  "largest |residual| 0 over 27 signals; 27 never written").
- **User task:** read a CI log.
- **Likely human error:** sees 0 and stops reading.
- **Consequence:** the exit status is right (5 with `--max-error`), but
  without `--max-error` the run looks perfect.
- **Proposed fix:** "no output written by the flight software" as the
  headline when every signal is unwritten; exit 5 without `--max-error`
  in that case is a behaviour change (ask).

### FSW-UX-14 (medium): the program and options are not remembered

- **Where:** `spacemissionstudio/gui/sil_dialog.py` (`default_program`
  finds only `<export>/build/fsw_host`); nothing is stored in the
  scenario or the settings.
- **Confirmed:** code reading.
- **User task:** run SIL again the next day with one's own
  `fsw_adapter_host` or a custom build folder.
- **Likely human error:** runs the exported `fsw_host` (found by
  default) instead of one's own program and reads zero residuals as
  success.
- **Consequence:** the wrong program verified.
- **Proposed fix:** remember the last program, deadline and timeout per
  scenario and spacecraft (app settings, not the scenario file), and
  show which kind of program it is ("exported", "your adapter").

### FSW-UX-15 (medium): no live view of the flight software during a SIL run

- **Where:** `main_window_run.py` (`_launch_run(sil=...)` shows the
  usual results views).
- **Confirmed:** reproduced (`06_sil_running_shows_orbit_plots.png`: the
  run shows the inertial position; the comparison appears only at the
  end, 69 s later).
- **User task:** watch commands and residuals while the run goes; stop
  early when something is wrong.
- **Likely human error:** waits for a long run that went wrong in its
  first seconds.
- **Consequence:** lost time on long runs.
- **Proposed fix:** live plots of the commands and residuals on the SIL
  runs tab, and an option "stop at the first residual over X" or at the
  first criterion failure.

### FSW-UX-16 (medium): a debugger cannot be used

- **Where:** `spacemissionstudio/sil/runner.py:233` (the program is
  started directly); `SIL_CONTRACT.md` section 8 (10 s step timeout,
  30 s handshake).
- **Confirmed:** code reading (the hang probe shows the timeout path:
  "did not answer for 5 s").
- **User task:** set a breakpoint in one's own `fsw_step` and look at
  the state.
- **Likely human error:** attaches gdb to the running program, stops at
  a breakpoint, and loses the session after 10 s.
- **Consequence:** no interactive debugging in the loop.
- **Proposed fix:** a **Debug** option: no step timeout, the program's
  PID and an attach command shown, or the program started through a
  wrapper the user chooses (`gdb --args`, `lldb --`, `valgrind`); later,
  pause and single-step the simulation from the GUI.

### FSW-UX-17 (low): the export badge sits above an unrelated run

- **Where:** `fsw_workbench_widget.py` (card and comparison on one page).
- **Confirmed:** reproduced (`11`: "Up to date" above the crash of a
  program that was not built from that export).
- **User task:** judge the last SIL run.
- **Likely human error:** reads "Up to date" as a property of the run.
- **Consequence:** small; adds to the confusion of FSW-UX-06.
- **Proposed fix:** the SIL run panel names its program's origin
  ("exported 12:21, up to date" or "not from an export").

---

## 4. Gap analysis

What flight-software engineers use, from the public documents (section
8). "SMS" is SpaceMissionStudio today; "FIL plan" says whether an
accepted slice covers it.

| # | Capability | What the reference tools do | SMS today | FIL plan | Gap and proposal |
|---|---|---|---|---|---|
| 1 | **Bring your own FSW build** | cFS and F´ build with their own CMake; VEOS imports V-ECUs and FMUs; Renode and QEMU run the target ELF | CMake adapter by hand; any program that speaks the contract | FIL-08: the app compiles a folder of C files with its own flags | Projects with their own build system (Make, CMake, F´, cFS) need an **external build recipe**: a command and the program it makes, run on a snapshot (SW-20). Security decision for the owner |
| 2 | **Interface and ICD definition** | cFS: CCSDS Electronic Data Sheets, one source for code and ground dictionary; F´: FPP models of ports, commands, telemetry, events, parameters; Yamcs and COSMOS: XTCE | `ICD.md` generated from Basilisk payloads (human-readable only); layout hashes | FIL-12: interfaces as Python data, generated header, glue, ICD | No **machine-readable ICD** (JSON, XTCE) for other tools; users cannot add their own ports (SW-18) |
| 3 | **Command and telemetry dictionaries** | F´ dictionary and GDS; COSMOS command and telemetry definitions with limits; Yamcs mission database | None: the program gets inputs and returns commands; telemetry is only "the ports the built-in modules write" | none | No **commands** (mode change, gain upload at time T), no **events**, no **user debug telemetry** (SW-12, SW-19) |
| 4 | **Breakpoints and stepping** | Native builds under gdb; Renode and QEMU gdb stubs with the virtual time stopped; VEOS: V-ECU debugging with the simulation paused | Impossible (step timeout) | none | **Debug mode** (SW-07), then **pause and step** from the GUI (SW-15) |
| 5 | **Logging and tracing** | F´ event and telemetry history; cFS event services; Renode execution tracing | Last 4000 characters of output; `fsw_host replay` exists in the export but SIL runs keep no trace | FIL-18: report and series | **Record every SIL run's inputs and outputs** as `SMSFTRC1` traces and replay one offline from the GUI (SW-08); full output log |
| 6 | **Timing and jitter** | VEOS controls simulation time; QEMU `icount` and Renode virtual time give deterministic timing | Host round trip and execution, a misleading std (FSW-UX-10) | FIL-41: step-time budget with a scale factor | Honest timing panel now (SW-04); target budget later (FIL-41) |
| 7 | **Rate groups and scheduling** | cFS scheduler app; F´ rate groups | One rate group, the dynamics step | Contract version 2 reserved for several rates | **FSW period as N dynamics steps** (SW-16; changes results of SIL runs only if the FSW period differs; a scenario field, so a format change) |
| 8 | **Fault injection** | Commands from COSMOS or Yamcs; emulator-level faults; XIL-driven faults in VEOS setups | Sensor fault modes in the scenario reach the flight software (decision SF-1) | FIL-42: plant and input faults (after FIL-25) | **Faults at the SIL boundary** (frozen, dropped, biased or delayed inputs, dropped steps) without any plant model; earlier than FIL-42 (SW-14) |
| 9 | **Scripting and test automation** | F´ GDS integration test API (pytest; `send_and_assert_command`, `await_telemetry`, `assert_event`); cFS Test Framework (JSON scripts, plugins); Renode Robot Framework keywords; COSMOS Script Runner; VEOS XIL API | `sil --max-error` only; no SIL in `spacemissionstudio.api` | FIL-21: `fil test` with cases | **Python test API** with await and assert on signals, and **test files** that the CLI and the GUI both run (SW-13) |
| 10 | **CI integration** | Renode GitHub Action and JUnit-style reports; CTF in CI; F´ pytest | Exit status 5; no JUnit; no report on failure | FIL-21 exit status | **JUnit XML** and a Markdown summary; report always written (SW-03, SW-13) |
| 11 | **Ground and telemetry displays** | Open MCT, COSMOS screens, Yamcs Studio; NOS3 wires cFS to COSMOS, Yamcs and Open MCT | Residual plots after the run | none | **Live panel** during SIL (SW-15); later a **bridge out** (CCSDS space packets over UDP, XTCE) so COSMOS, Yamcs or Open MCT can watch a SIL run (SW-21) |
| 12 | **FSW composition and mode logic** | cFS apps and F´ components assembled by the user; Basilisk offers 104 FSW modules (steering laws, rate servos, EKF/UKF estimators, fault detection) | Fixed chain per pointing mode; 15 modules exportable; mode switching (comms pointing) is Python and not exportable | none | **FSW chain composer** from the Basilisk catalogue, then a simple mode manager (SW-22); changes normal runs only for the new options |
| 13 | **Target emulation** | Renode and QEMU run Cortex-M or RISC-V firmware; QEMU record/replay | Non-goal (design section 3.2) | FIL 15.3: 32-bit and fixed-point checks | A **spike**: firmware in Renode speaking the contract over a virtual UART (SW-23); keeps the non-goal for the app itself |
| 14 | **Monte Carlo and sequences with SIL** | VEOS and XIL batch runs | SIL runs one segment, no sequence, no Monte Carlo | FIL-20: Monte Carlo of bench cases | SIL in Monte Carlo batches (SW-24) |
| 15 | **Languages** | F´ is C++; cFS is C; VEOS takes C code and FMUs | C; other languages through glue | C in phase 1 | **C++ and Python starters** for the contract (SW-17); a Python one lets users prototype an algorithm without a compiler |
| 16 | **Several programs and spacecraft** | Constellations of cFS instances in NOS3 | One spacecraft per SIL run | Q4: wheel firmware with the attitude program (FIL-19) | Several spacecraft in one SIL run (SW-25) |
| 17 | **Evidence and reproducibility** | Varies | SHA-256 of the program, configuration digest, provenance in the report | FIL-18, FIL-23 | Good already; keep |

---

## 5. Roadmap

Slice IDs are **SW-nn** so they do not collide with FIL slice or
decision IDs. Each slice is about 8 h or less and ships alone. "Format"
means a scenario, project or generated output file changes (a schema
step or an output change, which needs the owner's yes). "Results" means
a simulation result changes.

### Wave 1 (recommended first): make today's SIL usable

No format change. No change of results. GUI and report code only,
except where marked.

| ID | Slice | Fixes | Effort | After | Files | Format | Results |
|---|---|---|---|---|---|---|---|
| **SW-01** | Rebuild and refusal loop: hash again at Run and ask in place; find the program on each show and on a change in `build/`; one specific reason per refusal; refusals shown in the comparison panel | FSW-UX-01, -03, -04, -09 | 6 h | none | `gui/sil_dialog.py`, `gui/run_page.py`, `gui/main_window_run.py`, `gui/sil_comparison_widget.py`, `tests/gui/test_sil_widgets.py` | no | no |
| **SW-02** | Card keeps "Not saved: Save to keep this export's record"; the SIL panel names its program's origin | FSW-UX-05, -17 | 3 h | none | `gui/fsw_workbench_widget.py`, `gui/sil_comparison_widget.py`, `tests/gui/test_fsw_workbench_widget.py` | no | no |
| **SW-03** | Clear failure reports: signal names, time and step of the failure, last inputs; full output kept in the run folder; CLI writes the partial report and CSV on failure; "no output written" headline | FSW-UX-08, -13 | 6 h | none | `sil/runner.py`, `sil/report.py`, `cli.py`, `tests/test_sil.py` | CLI behaviour (report on failure, text): records needed | no |
| **SW-04** | Honest timing: p50, p99, max, histogram, "host" labels; jitter = p99 - p50 in the GUI | FSW-UX-10 | 4 h | none | `gui/sil_comparison_widget.py` | no (the JSON keeps `jitter_s` as it is) | no |
| **SW-05** | Readable comparison: ICD names with raw names in tooltips and Copy; plot category "Flight software"; tile layout | FSW-UX-11, -12 | 4 h | none | `gui/sil_comparison_widget.py`, `sil/report.py` (names), `fsw_export/documents.py` (name table) | no | no |
| **SW-07** | Debug mode: no step timeout, PID and attach command shown, optional launch wrapper (`gdb --args`, `valgrind`) | FSW-UX-16 | 6 h | none | `sil/runner.py`, `sil/session.py`, `gui/sil_dialog.py`, `cli.py` (`--debug`, `--wrapper`) | new CLI flags: records needed | no |

Wave 1 total: about 29 h (SW-04 is optional within it: 25 h without).

**SW-10 (with wave 1, owner's decision):** one **Software** area on the
navigation rail: Projects (today's cards), SIL runs (the comparison and
a run list), later Build, Tests and Report (FIL). Moves Exports › Flight
Software there; Exports keeps a link. About 8 h. Files:
`gui/main_window.py`, `gui/shell.py`, `gui/app_shell.py`, `gui/fsw_workbench_widget.py`,
`gui/actions.py`, `tests/gui/test_shell_reachability.py`,
`docs/ui/TEST_CHANGES.md`, User Manual section 16. No format or results
change. A workflow change (where users find the page).

### Wave 2: build in the app, remember, and record

| ID | Slice | Effort | After | Files | Format | Results |
|---|---|---|---|---|---|---|
| FIL-04 | Build pipeline core (as planned) | 8 h | FIL-02 | `fil/build.py`, `fil/flags.py` | no | no |
| FIL-05 | Findings and the build record (as planned) | 6 h | FIL-04 | `fil/diagnostics.py` | `build.json` (new file) | no |
| **SW-06** | **Build** on the export card and Ctrl+B: builds the export's `fsw_host` and `fsw_adapter_host` with the FIL pipeline; findings in a NoteList; the SIL form takes the build record | 8 h | FIL-05, SW-01 | `gui/fsw_workbench_widget.py`, `fil/export_build.py` | no | no |
| **SW-08** | Record each SIL run's inputs and outputs as `SMSFTRC1` traces in the run folder; **Replay offline** runs `fsw_host replay` on them | 8 h | SW-03 | `sil/runner.py`, `sil/trace.py`, `gui/sil_comparison_widget.py` | new files in the run folder (ask) | no |
| **SW-09** | Remember the program, deadline and timeout per scenario and spacecraft (app settings) | 3 h | SW-01 | `gui/sil_dialog.py`, `gui/run_page.py` | no (settings only) | no |
| **SW-15** | Live SIL panel: commands and residuals while the run goes; stop at the first residual over X | 8 h | SW-10 | `gui/sil_live.py`, `sil/runner.py` | no | no |

### Wave 3: judge, script, inject

| ID | Slice | Effort | After | Format | Results |
|---|---|---|---|---|---|
| FIL-11 | The scenario section `firmware` (as planned; holds criteria and fault schedules) | 8 h | FIL-01 | yes (schema step; ask) | no |
| FIL-16 | Cases, profiles and metrics, made **device-agnostic** (see section 6) | 8 h | FIL-15 or, for SIL use, FIL-11 | no | no |
| **SW-11** | Requirement criteria for SIL runs: pointing error, rate error, settling time, overshoot, saturation, momentum; a verdict table above the residuals | 8 h | FIL-16, FIL-11 | criteria in the scenario (FIL-11's section) | no |
| **SW-13** | Python test API (pytest fixture; `await_signal`, `assert_signal`, `run_until`) and test files run by `sil --tests` and the GUI; JUnit XML and Markdown summary | 8 h + 4 h | SW-11 | new CLI flags and output files (ask) | no |
| **SW-14** | Faults at the SIL boundary on a schedule: frozen, dropped, biased, noisy or delayed inputs; dropped steps; a stuck command | 8 h | FIL-11 | fault schedule in the scenario (FIL-11's section) | results of SIL runs with faults only |
| **SW-12** | Debug telemetry from the program: `fsw_debug(name, value)` in the adapter, sent as tagged output lines (`SMSDBG`), plotted with the run; no contract change | 8 h | SW-08 | adapter template text (export golden files change: ask) | no |

### Later (coarse; split into 8 h slices when started)

| ID | What | Size | Notes |
|---|---|---|---|
| SW-16 | FSW period as N dynamics steps | M (16 h) | Scenario field (format), normal runs unchanged at the default |
| SW-17 | C++ and Python starters for the contract | S (8 h) | Python one implements the flight-software side of `SIL_CONTRACT.md` |
| SW-18 | Machine-readable ICD (JSON) in the export; XTCE export | M (16 h) | New export file (ask) |
| SW-19 | Timed commands to the program (mode change, parameter upload) and events back | L (40 h) | Contract version 2 (FIL-3 reserves it) |
| SW-20 | External build recipe (bring your own build system) | M (16 h) | Security decision (section 7); extends FIL-04 |
| SW-21 | Bridge out: CCSDS space packets over UDP for COSMOS, Yamcs, Open MCT | L (40 h) | Optional, off by default; network rules apply |
| SW-22 | FSW chain composer from the Basilisk catalogue; simple mode manager | L (80 h) | New options change normal runs only where used; golden files stay |
| SW-23 | Spike: firmware in Renode over a virtual UART | S (8 h) | Research only |
| SW-24 | SIL in Monte Carlo batches | M (24 h) | |
| SW-25 | Several spacecraft in one SIL run | M (24 h) | |

---

## 6. Changes to the FIL plan

The FIL plan stays. These changes fold the proposals into it rather than
next to it.

1. **Where it lives (decision FIL-6, design 5.3, slice FIL-09).**
   "Reports › Firmware" no longer exists: audit UX-12 renamed the area
   Exports. Put the Firmware projects in the **Software** area of SW-10
   (Projects, Build, Tests, Report). FIL-09 then comes after SW-10.
2. **FIL-04 and FIL-05 move up** to wave 2 and also serve the export
   (SW-06). Their scope is unchanged.
3. **FIL-16 becomes device-agnostic:** the metric library works on any
   named series, so the SIL criteria (SW-11) and the wheel cases use one
   library. Same effort.
4. **FIL-21 (CLI) shares SW-13's JUnit writer** and always writes the
   report, also on failure (as SW-03 does for `sil`).
5. **FIL-42 (fault injection) splits:** boundary faults (SW-14) move to
   wave 3, after FIL-11; plant faults stay in FIL-42.
6. **FIL-07 (process guard) also guards picked SIL programs,** not only
   app-built ones: the same limits and Job Object for every program the
   app starts. No extra slice; a line in FIL-07's goal.
7. **FIL-08** removes the trust tick for app-built programs; SW-01 fixes
   the loop for picked programs now, so nothing waits for FIL-08.

None of these changes the accepted decisions FIL-1 to FIL-19 except
FIL-6 (where in the app), which needs the owner's yes.

---

## 7. Decisions for the owner

| No. | Question | Recommendation |
|---|---|---|
| D1 | Start wave 1 (SW-01, -02, -03, -05, -07; SW-04 optional)? | Yes. No format or results change; SW-03 and SW-07 change CLI behaviour, with records |
| D2 | One **Software** area on the rail (SW-10), which also replaces "Reports › Firmware" in the FIL design (decision FIL-6)? | Yes: the main complaint is that the features are hidden. The thermal review (R2, a Thermal workspace) proposes the same kind of change: do both with one shell pattern, in one decision |
| D3 | Pull FIL-04 and FIL-05 forward to build the export in the app (SW-06)? FIL PRs merge only with your say | Yes, after wave 1 |
| D4 | External build recipe (SW-20): may the app run the user's own build command (Make, CMake) on a snapshot? It runs the user's scripts at build time | Later; decide when FIL-08 is done |

---

## 8. Sources

Public documentation read on 2026-12-15:

- NASA cFS: [cFS on GitHub](https://github.com/nasa/cFS);
  [Benefits of cFS with EDS support](https://ntrs.nasa.gov/citations/20210026704);
  [cFS Test Framework (CTF)](https://github.com/nasa/ctf).
- F´: [GDS integration test API guide](https://fprime.jpl.nasa.gov/devel/docs/user-manual/gds/gds-test-api-guide/);
  [Sequencing](https://fprime.jpl.nasa.gov/devel/docs/reference/system-functional/sequencing/).
- Basilisk: [architecture documentation](https://hanspeterschaub.info/bskOlderDocs/bsk_2_6_0/Documentation/architecture/index.html);
  the FSW module list of the installed Basilisk 2.12.0 (104 modules in
  `Basilisk/fswAlgorithms`).
- dSPACE: [VEOS](https://dspace.com/en/pub/home/products/sw/simulation_software/veos.cfm);
  [SIL testing](https://dspace.com/en/inc/home/products/systems/sil_testing.cfm).
- Renode: [Testing with Renode](https://renode.readthedocs.io/en/latest/introduction/testing.html);
  [Renode GitHub Action](https://antmicro.com/blog/2024/10/renode-github-action-for-automated-testing-in-simulation).
- QEMU: [Record/replay](https://qemu.readthedocs.io/en/master/system/replay.html).
- OpenC3 COSMOS: [COSMOS on GitHub](https://github.com/OpenC3/cosmos).
- Yamcs: [Mission database](https://docs.yamcs.org/yamcs-server-manual/mdb/);
  [XTCE loader](https://docs.yamcs.org/yamcs-server-manual/mdb/loaders/xtce).
- Open MCT: [Open MCT on GitHub](https://github.com/nasa/openmct).
- NOS3: [Ground systems](https://nos3.readthedocs.io/en/v1_07_02/Ground_Software.html).
