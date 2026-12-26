# Audit, December 2026: combined findings (Phase 1)

The combined, deduplicated result of the five read-only Phase 1 audits of
SpaceMissionStudio, ranked by severity, with a status for each finding so
that Phase 2 (fixes) can track it. No code was changed in Phase 1.

This file does not replace the October 2026 audit. BLD-14 was decided as
recommended (2026-12-13, owner's standing permission): PR #440 moves that
file from `SpaceMissionStudio/AUDIT.md` to
`SpaceMissionStudio/docs/audit/2026-10/AUDIT.md`, marked as superseded,
with an index in `docs/audit/README.md`.

| | |
|---|---|
| Baseline | `develop` at `c48228f` (2026-12-11), SpaceMissionStudio 2.24.0, Basilisk 2.12.0, Python 3.14, PySide6 6.11.2 |
| Since the baseline | `develop` moved to `bb2b0d6` (#413, the user manual restructured into 18 chapters). Code changed only in comments and strings, so the line numbers below still hold, except `gui/help_dialog.py` (BLD-03, now line 896). Section numbers of the manual quoted by the source reports are the old ones. |
| Not audited as finished work | NEPTUNE (parked, PR #417) and firmware in the loop (draft PR #424) |
| Not covered by any thread | Windows by hand (the setup program and `install.ps1` were read and checked through CI logs only), a real GPU and window manager, a screen reader, real users (see the usability test plan in the human factors report) |

## Sources

Each finding keeps the ID of the report it came from. The full text of each
finding (reproduction steps, measurements, screenshots) is in its report.

| Prefix | Area | Findings | Branch and path | Copy in project files |
|---|---|---|---|---|
| SIM | 1. Simulation correctness | 13 | `claude/project-thread-1k9lvx`, `SpaceMissionStudio/docs/audit/sim-correctness.md` | `audit/sim-correctness.md`, scripts in `audit/sim-correctness-scripts/` |
| UX | 2. GUI and UX | 18 | `claude/project-thread-k0q8dd`, `SpaceMissionStudio/docs/audit/gui-ux-2026-12.md` | `audit/gui-ux-2026-12.md`, screenshots in `audit/gui-ux-2026-12/` |
| CQ | 3. Code quality, architecture, tests | 17 | `audit/code-quality`, `SpaceMissionStudio/docs/audit-2026-12/code-quality.md` | `audit/code-quality.md` |
| BLD | 4. Build, installers, dependencies, security, performance, docs | 14 | `audit/build-security-docs`, `SpaceMissionStudio/audit/2026-12/BLD-build-security-docs.md` | `audit/build-security-docs.md` |
| HF | 5. Human factors | 18 (+6 notes HF-O1 to HF-O6) | `claude/project-thread-0yhbv6`, `SpaceMissionStudio/docs/audit/2026-12-human-factors.md` | `audit/human-factors.md`, probes in `audit/human-factors-probes/` |
| X | Notes that the threads made outside their area without an ID | 4 | this file | |

Code paths below are relative to `SpaceMissionStudio/spacemissionstudio/`;
other paths are relative to `SpaceMissionStudio/` (`tests/`, `packaging/`,
`docs/`, `compliance/`), and `.github/` is at the repository root.

## Totals

80 numbered findings went in, with the notes each thread made outside its area.
After merging duplicates there are **81 findings** and 2 owner questions.

| Severity | Findings | Need Burki's decision (fully or in part) |
|---|---|---|
| Critical | 3 | 1 |
| High | 8 | 5 |
| Medium | 26 | 15 |
| Low | 44 | 10 |
| **Total** | **81** | **31** |

Merged: HF-01 with UX-02 and HF-O2; HF-05 with UX-04; HF-08 with UX-09 and
HF-O3; HF-09 with UX-08 and SIM-09; HF-04 with HF-O4; X-04 with HF-O6. Smaller
notes were folded into HF-12, HF-17, UX-01, CQ-11 and BLD-14 (named there).

## Severity

The threads used slightly different scales; all rank by the consequence for
a study, not by looks. This file uses one scale. A merged finding takes the
highest severity of its parts; no other rating was changed.

| Severity | Meaning |
|---|---|
| Critical | A likely error, no strong signal from the app, and a wrong result can reach a design decision or report unnoticed; or the app stops responding in a normal workflow. |
| High | A wrong input, a wrong result or a misread is likely and only a careful user notices it; or code runs from a file someone hands over; or the release gate is unreliable on a shipped platform. |
| Medium | A misreading, a biased figure, lost work or a wrong attribution is possible but can usually be noticed; or a structural problem that raises the risk of changing core code. |
| Low | Effort, discomfort, delay or hygiene; no wrong result follows. |

## Status values

| Status | Meaning |
|---|---|
| Open | Not approved for fixing yet. |
| Needs decision | Open, and the fix (or part of it, see the Decision column) changes a file format, public behaviour or simulation results, so Burki decides first. |
| Approved | Burki approved the fix; waiting for a fix thread. |
| In progress (#PR) | A fix thread is working on it; draft PR named. |
| Fixed (#PR) | The fix is merged. |
| Partly fixed (#PR) | Part of the fix is merged; the finding says which part is deferred and why. |
| Deferred | Not fixed now; the reason is in the finding. |
| Won't fix | Rejected; the reason is in the finding. |

In the tables, **Decision** says what needs Burki: "No" (a fix that makes the
app do what it already claims), "Yes" (the whole fix), or "Partly" (the
finding says which part). **Thread** is the proposed Phase 2 fix thread (see
"Proposed Phase 2 grouping").

## Summary, ranked

| # | ID (merged with) | Sev. | Finding | Confirmed | Decision | Status | Thread |
|---|---|---|---|---|---|---|---|
| 1 | HF-01 (UX-02, HF-O2) | Critical | A run that re-entered at t = 0 or went through the Earth is shown as a green "done"; the CLI exits 0 | reproduced | Partly | Fixed (#428) | F1 |
| 2 | HF-02 | Critical | End of Life (5/25-year verdict) and Design Checks stay on screen after the design changes | reproduced | No | Fixed (#429, #443; Thermal banner in #428) | F2 |
| 3 | UX-01 | Critical | Re-run on the stale banner during a run freezes the GUI, then a hidden second run overwrites the plots | reproduced | No | Fixed (#428) | F1 |
| 4 | HF-05 (UX-04) | High | No stale-results banner on Results › Overview (the default tab), 3D View, Model Analyses, Reports › Exports | reproduced | Partly | Fixed (#428, #438, #443) | F1, F5, F7 |
| 5 | HF-03 | High | A typed out-of-range value is silently stored as another number (inclination 197.59 → 19.0) | reproduced | No | Fixed (#429) | F2 |
| 6 | HF-04 (HF-O4) | High | A comma is always a decimal point: "6,928" km becomes 6.928 km | reproduced | Yes | Fixed (#429), decided: refuse | F2 |
| 7 | SIM-01 | High | RK2 and Euler give orbits kilometres wrong at the default 10 s step, with no warning | reproduced | Yes | Fixed (#434) | F6 |
| 8 | HF-06 | High | Runs are matched to a scenario by its name: another study's runs are listed and compared as this one's | reproduced | Yes | Fixed (#438); decided 2026-12-13 as built (ID in file, path fallback) | F7 |
| 9 | BLD-01 | High | `monte-carlo --add-cases` unpickles files from a handed-over batch folder: code runs | reproduced | Partly | Fixed (#431) | F4 |
| 10 | CQ-01 | High | GUI test workers crash in native code on Windows (and Linux); the Windows crash dump never works. Now failing CI on draft PR #424 | CI evidence | No | Fixed (#435) | F3 |
| 11 | UX-03 | High | Results › Plots › Save PNG does nothing; uncaught exceptions are never shown to the user | reproduced | No | Fixed (#433) | F5 |
| 12 | HF-08 (UX-09, HF-O3) | Medium | An epoch with a UTC offset is kept in the "Epoch (UTC)" field and plots show a wrong "t0 = ... UTC" | reproduced | Partly | Fixed (#433; decided: rewrite and show the conversion) | F5 |
| 13 | HF-09 (UX-08, SIM-09) | Medium | One angle in two ranges: RAAN 259.42° in, mean RAAN −100.6° out; mean argp to 920° | reproduced | Yes | Fixed (#436, #441) | F8 |
| 14 | SIM-05 | Medium | Pass and eclipse durations and "Contact time" are short by about one sample (−12 % to −26 %) | reproduced | Yes | Fixed (#437) | F9 |
| 15 | SIM-06 | Medium | Eclipse and solar-panel series are one dynamics step late against the position | reproduced | Yes | Fixed (#437, #448) | F9 |
| 16 | SIM-03 | Medium | "Compute RAAN for LTAN" is off by 0.4° (frame of date) plus up to 4° (true vs mean Sun) | measured | Yes | Fixed (#436) | F8 |
| 17 | SIM-07 | Medium | Classical elements around Mars, the Moon or a small body are referred to Earth's J2000 equator | code reading + computed | Partly | Fixed (#436) | F8 |
| 18 | SIM-04 | Medium | OEM export interpolates across impulsive burns (143 m error next to a 50 m/s burn) | reproduced | Yes | Fixed (#437) | F9 |
| 19 | HF-12 | Medium | Routine warnings on every run (4 per normal run) hide the important ones | reproduced | Yes | Fixed (#428) | F1 |
| 20 | HF-10 | Medium | Compare shows only scenario differences, not data-file, version or configuration differences | code reading | Partly | Fixed (#438); additive JSON key decided 2026-12-13 | F7 |
| 21 | HF-07 | Medium | The oldest runs are deleted silently (20-run limit, across all scenarios) | code reading | Partly | Fixed (#438); notice plus pinning, decided 2026-12-13; per-scenario limits and a limit setting Won't fix (coordinator, 2026-12-26) | F7 |
| 22 | SIM-02 | Medium | An epoch outside DE430 passes validation, then SPICE ends the process (the GUI with it) | reproduced (CLI) | Yes | Fixed (#434) | F6 |
| 23 | HF-11 | Medium | Exported plot images carry provenance only invisibly (lost when pasted) | code reading | Yes | Fixed (#433; decided: on by default, with a setting) | F5 |
| 24 | HF-13 | Medium | "Lowest altitude" is above the equatorial radius; the card does not say so (up to 21 km) | code reading | Partly | Fixed (#436) | F8 |
| 25 | HF-14 | Medium | One quantity in different units on different pages (altitude km/m, rate deg/s and rad/s) | code reading | Yes | Fixed (#441) | F11 |
| 26 | UX-05 | Medium | Run status in the header, status bar and banner is wrong during a live run and after New | reproduced | No | Fixed (#428) | F1 |
| 27 | UX-07 | Medium | Reference-data fetch: a failure hides behind a success line, the status bar stays stale, no Cancel | reproduced | No | Fixed (#441) | F11 |
| 28 | UX-06 | Medium | Plots stay blank, with no message, when WebEngine cannot draw (software GL) | reproduced (this environment) | No | Fixed (#433) | F5 |
| 29 | BLD-03 | Medium | In-app Help: 83 links end at "read it in the SpaceMissionStudio folder", which installer users do not have | reproduced (link check) | No | Fixed (#432) | F10 |
| 30 | CQ-05 | Medium | The GUI and the CLI write a run folder with two functions; the GUI bundle lacks two files | reproduced | Yes | Fixed (#444) | F13 |
| 31 | CQ-06 | Medium | Golden tests hold Windows to 1 % and see 11 samples of the first 6 hours | code reading | No | Fixed (#442) | F12 |
| 32 | CQ-07 | Medium | Wall-clock and pixel-exact GUI tests fail on loaded CI runners | CI evidence | No | Fixed (#427) | F3 |
| 33 | CQ-02 | Medium | `SimulationService.build` is one 1,486-line method (complexity 155) | measured | No | Fixed (#444) | F13 |
| 34 | CQ-04 | Medium | Import cycles break the documented layering | measured | No | Fixed (#446, #544; #544 merged 2026-12-25, dfc06b6) | F13, P13 |
| 35 | CQ-09 | Medium | `cli.py` is the least-tested large module (74 %); `plot_categories.py` 76 % | measured | No | Fixed (#442) | F12 |
| 36 | CQ-03 | Medium | Complexity rule C-7 is not enforced; `compliance/metrics.md` is two months stale | measured, CI evidence | No | Fixed (#442) | F12 |
| 37 | CQ-08 | Medium | Very large modules and classes (`MainWindow` 241 methods, `schema/scenario.py` 4,901 lines) | measured | No | Fixed (#446); MainWindow 97 methods plus 5 mixins, scenario.py 3,538 lines, cli.py split into commands/ | F13 |
| 38 | HF-15 | Low | A CSV sent alone has no frame, epoch or time scale; "ECI" vs "EME2000" | reproduced | Yes | Fixed (#437, #443) | F9 |
| 39 | SIM-08 | Low | Station access uses geocentric elevation; the elevation series is geodetic | reproduced | Yes | Fixed (#437) | F9 |
| 40 | SIM-11 | Low | Inclination outside 0 to 180° is accepted in a file without a warning | reproduced | Partly | Fixed (#434) | F6 |
| 41 | SIM-12 | Low | Ground map and 3D ground track are up to 21 km off the run's Earth-fixed frame | measured | No | Fixed (#436) | F8 |
| 42 | SIM-10 | Low | "Record every" is silently rounded up to a multiple of the step | reproduced | Partly | Fixed (#434) | F6 |
| 43 | HF-16 | Low | Defaults that look like real inputs (epoch 2030-01-01 in every new scenario) | code reading | Partly | Fixed (#441) | F11 |
| 44 | HF-17 | Low | Run state, frames and Inspector are hidden or cut on small screens | reproduced | No | Fixed (#441) | F11 |
| 45 | HF-18 | Low | Text size capped at 125 % and applied only after a restart | code reading | No | Fixed (#441) | F11 |
| 46 | UX-10 | Low | Undo back to the saved state still says "Unsaved changes" | reproduced | No | Fixed (#428) | F1 |
| 47 | UX-11 | Low | Compare › Inputs and Undo messages use raw field paths and no unit column | reproduced | No | Fixed (#438) | F7 |
| 48 | UX-12 | Low | Run mode set in two places, three Run buttons, "Reports" is an export list | reproduced | Yes | Fixed (#441) | F11 |
| 49 | UX-13 | Low | Empty states offer actions that do not fill them (Dashboard "Run") | reproduced | No | Fixed (#441) | F11 |
| 50 | UX-14 | Low | Weak keyboard focus ring on link buttons | reproduced | No | Fixed (#441) | F11 |
| 51 | UX-15 | Low | Raw enum values and Python messages in the UI | reproduced | No | Fixed (#441) | F11 |
| 52 | UX-16 | Low | Duplicated and leftover info lines on Plots | reproduced | No | Fixed (#433) | F5 |
| 53 | UX-17 | Low | Recent scenarios show only a file name | reproduced | No | Fixed (#438) | F7 |
| 54 | UX-18 | Low | The "complete" starter template has an empty Budgets area | reproduced | Yes | Fixed (#441) | F11 |
| 55 | SIM-13 | Low | Stale accuracy claim in `planet_rotation.py` | measured | No | Fixed (#442) | F12 |
| 56 | CQ-10 | Low | GUI tests drive private slots and attributes, not the controls | measured | No | Fixed (#446, #544; #544 merged 2026-12-25, dfc06b6): no private handler calls left in GUI tests | F13, P13 |
| 57 | CQ-11 | Low | Dead and test-only code (incl. `aem_from_result` naming EARTH for every centre) | measured | No | Fixed (#444) | F13 |
| 58 | CQ-12 | Low | Small duplicated helpers, some already inconsistent (three duration formats) | measured | No | Fixed (#444, #447); one duration format "1 h 30 min", chosen by Burki 2026-12-14 | F13 |
| 59 | CQ-13 | Low | Coverage does not see spawned child processes or Windows-only branches | measured | No | Fixed (#442) | F12 |
| 60 | CQ-14 | Low | No static type check, though the code is annotated | measured | No | Fixed (#442) | F12 |
| 61 | CQ-15 | Low | Module-level mesh cache grows for the life of the process | code reading | No | Fixed (#444) | F13 |
| 62 | CQ-16 | Low | 234 tests without a docstring (rule C-9) | measured | No | Fixed (#442) | F12 |
| 63 | CQ-17 | Low | Boundary value eccentricity = 1 is not tested | reproduced | No | Fixed (#442) | F12 |
| 64 | BLD-02 | Low | The documented from-source install is unpinned and gets versions CI does not test | reproduced | No | Fixed (#440) | F10 |
| 65 | BLD-04 | Low | `install.sh` / `install.ps1` do not check the Python version and fail late | reproduced (Linux) | No | Fixed (#440) | F10 |
| 66 | BLD-05 | Low | Neither install script runs in CI; `install.ps1` has never run | code reading | No | Fixed (#440) | F10 |
| 67 | BLD-06 | Low | The build tools of the release wheel are not pinned | reproduced | No | Fixed (#440) | F10 |
| 68 | BLD-07 | Low | CLAUDE.md's build command fails in the environment CLAUDE.md sets up | reproduced | No | Fixed (#440) | F10 |
| 69 | BLD-08 | Low | `bundle_python.py` hides why a step failed and does not retry downloads | reproduced | No | Fixed (#440) | F10 |
| 70 | BLD-09 | Low | GitHub Actions pinned by tag, not commit; no Dependabot for Actions | code reading | No | Fixed (#440) | F10 |
| 71 | BLD-10 | Low | The performance record is two months old (Python 3.11) | code reading + measured | No | Fixed (#442) | F12 |
| 72 | BLD-11 | Low | Windows "Apps & features" links support to upstream Basilisk | code reading | No | Fixed (#440) | F10 |
| 73 | BLD-12 | Low | Installer size: 470 MB `.deb`, 1.66 GB installed; duplicate and unused files | reproduced | No | Fixed (#440) | F10 |
| 74 | BLD-13 | Low | `network.log` grows without bound | code reading | No | Fixed (#440) | F10 |
| 75 | BLD-14 | Low | `SpaceMissionStudio/AUDIT.md` is stale (a "3.0.0" release check that never shipped) | code reading | Yes | Fixed (#440) | F10 |
| 76 | X-01 | Low | A scenario cannot be opened from the file manager (`gui my.json` rejected, no `%f`, no file association) | reproduced | Yes | Fixed (#440) | F10 |
| 77 | X-02 | Low | Typing in the epoch field writes a DEBUG traceback per keystroke | reproduced | No | Fixed (#433) | F5 |
| 78 | X-03 | Low | Template 22 says "drag from real space weather" for a 2030 epoch (an MSFC prediction) | reproduced | Yes | Fixed (#441) | F11 |
| 79 | X-04 (HF-O6) | Low | A fresh dev environment gives ~300 false test failures without the support data; non-GUI tests need the Qt libraries; CLAUDE.md does not say so | reproduced | No | Fixed (#440) | F10 |
| 80 | HF-O1 | Low | `scripts/capture_ux_audit.py` crashes (`breakout.detached_at` gets a `QTreeWidgetItem`) | reproduced | No | Fixed (#442) | F12 |
| 81 | HF-O5 | Low | Basilisk's data fetcher downloads the NAIF kernels without a hash check (upstream) | code reading | No | Fixed (#440) | F10 |
| 82 | SIM-14 | Low | The faceted SRP (bsk 2.12.0 binary) pushes with 1368 W/m² at 1 AU; astroConstants, the app and the run record said 1361 | reproduced (force measured) | No | Record and docs fixed, run unchanged (option A, coordinator 2026-12-25; B not taken, coordinator 2026-12-26); fixed in #561 (merged 2026-12-26, c4dfc7f) | P13 |

## Findings

Each finding: where (file and line), how it was confirmed, what happens, the
proposed fix, and what needs a decision. Findings from the human factors
thread, and other findings whose main harm is a human error, also give the
affected task, the likely error and its consequence. Details and
reproduction steps are in the source reports.

### Critical

#### HF-01 (merges UX-02, HF-O2): a non-physical or cut-short run is reported as a normal "done" run

- **Where:** `gui/main_window.py:3775-3782` (always the "done" chip and "Run N complete" toast); `gui/run_history_view.py:49`; `gui/results_overview.py` (no state for run warnings); `engine/run_summary.py:173-181` (a figure without a value is dropped, so Run length disappears); `engine/scenario_checks.py:433-470` (perigee below the surface, a position inside Earth and an escape state are warnings, so Run stays enabled); `engine/service.py:3109-3115` (re-entry is a warning in the list); `cli.py` (`run` exits 0, `validate` prints "OK").
- **Confirmed:** reproduced by HF (template 22, semi-major axis 550 km) and UX (3000 km): green "Run N: done", Overview shows Passes 0, Contact 0.0 min, Eclipses 0 and no Run length card; the re-entry warning is the fifth or sixth Problems row, out of view. Template 01 with the same slip runs through the Earth and warns "later results are not physical". `spacemissionstudio run` exits 0 in both cases.
- **Task, error, consequence:** set up and read a run. A slip (altitude typed as semi-major axis, m for km) gives zeros or values up to the stop time that look like a valid "no contact" result; they go into a trade study, and a scripted batch continues on exit code 0.
- **Proposed fix:** give run warnings a consequence class. A warning that makes results invalid or partial (`run.reentry_stopped`, `run.reentry_after`, `orbit.perigee_below_surface` and similar) sets the run state to "Done with problems" (caution tone, icon, text), shows a persistent banner on every run view, and always shows the Run length card as "stopped at 0.00 of 1.0 days". Ask before a run starts when the initial perigee is below the surface. A GUI test for each.
- **Status (2026-12-12):** Fixed (#428, merged 2026-12-12, cc9a9ea). Approved as recommended; in PR #428: `run` exits 6 for results affected, `validate` exits 5 and the GUI asks "Run anyway?" for an initial state that cannot be flown.
- **Decision (partly):** the GUI state, banner and card are a bug fix. Two parts change public behaviour: (a) a distinct CLI exit code for "completed, results affected"; (b) making perigee below the surface, a position inside Earth or an escape state an error that blocks Run (or a "Run anyway?" question).

#### HF-02: End of Life results stay on screen after the design changes

- **Where:** `gui/lifetime_widget.py:376-388` (`set_scenario` keeps the result), `:427-448` (`_computed_for`, not checked later); same pattern by code reading in `gui/design_checks_widget.py:209-218`; check Propellant (`gui/budget_widget.py`), Thermal and Plan in the fix.
- **Confirmed:** reproduced for End of Life (template 22: "17.3 years", "5-year rule: not met", "25-year guideline: met" stay after the orbit is lowered by 350 km). Design Checks by code reading.
- **Task, error, consequence:** interpret and hand over the disposal and design checks. Budgets refresh by themselves, so the analyst expects End of Life to do the same and reads the old verdict as the new one; a wrong debris-mitigation verdict goes into a design review or a compliance statement.
- **Proposed fix:** store the scenario hash with each computed analysis; when the editor's hash differs, show the stale banner on that page with Recompute and set the verdict badges to a neutral "not current" state; or recompute automatically (debounced, in a worker) where cheap.
- **Decision:** no for the page. Marking an export made from a stale result adds to an output: include it only if approved with HF-05 (b).
- **Status (F2, #429):** Partly fixed (#429, merged 2026-12-12, 87c14d3). End of Life, its re-entry section, Design Checks and Propellant show a stale banner with their compute button, verdicts read "not current", and Export/Save/Copy is off while stale (no file format change). Deferred: Plan (the page edits the operations section itself, so which edits make a plan stale needs a design). Thermal (solved on a run) gets the run views' stale banner in F1's #428.
- **Status (2026-12-14):** Fixed (#429, #443; #443 merged 2026-12-14, a7e5701). Plan: a stale bar with Plan, Save plan and Export off while it shows; the page's own Lock/Unlock/drag/Delete do not make the plan stale; a plan opened from a file has no bar (DECISIONS DA-1).

#### UX-01: Re-run during a run freezes the GUI, then a hidden second run overwrites the plots

- **Where:** `gui/main_window.py:335` (banner Re-run → `on_run`), `:3515-3523` (`on_run`), `:3595-3648` (`_launch_run` has no "a run is going" guard and calls `_join_finished_worker` at 3648), `:216-229` (`_join_finished_worker` calls `QThread.wait()` on the GUI thread).
- **Confirmed:** reproduced (30-day run of template 22; `py-spy` shows the main thread blocked in `_join_finished_worker`; the window does not repaint and Cancel cannot be pressed for the rest of the run; then a second run starts with no progress chip, its live data are drawn under the label of the first; the log has "Run 4 started" twice).
- **Task, error, consequence:** run a long case and press Re-run on the banner (UX-05 shows it during a live run). The analyst thinks the app crashed and kills it (unsaved edits lost), or exports a truncated plot that belongs to another run than its label and provenance say.
- **Proposed fix:** guard `_launch_run` and every `on_run` caller (banner, empty states) while a run is in flight (do nothing, or offer "Cancel and re-run"); disable the banner's Re-run while busy; never `wait()` on the GUI thread for a worker that has not emitted its terminal signal; take the run number only once the run starts. GUI test: click the banner's Re-run during a live run, assert the event loop stays responsive and one worker exists.
- **Decision:** no.

### High

#### HF-05 (merges UX-04): no stale-results banner on Results › Overview, 3D View, Model Analyses and Reports › Exports

- **Where:** `gui/main_window.py:2865-2873` (`_apply_stale_banner`: `run_views` leaves out `results_overview`, `mission_view_widget`, `exports_page` and the Model Analyses tab).
- **Confirmed:** reproduced by both threads; Overview is the tab Results opens on.
- **Task, error, consequence:** edit, then copy the Overview headline figures (run length, altitudes, passes, eclipses, delta-V) or make a calculation report; the only hint is "Unsaved changes" in the top bar. Headline numbers of an earlier design go into a report.
- **Proposed fix:** show the banner on every view that shows a run, including their own windows (better: for the whole Results, Timeline and Reports areas); mark the header's "Run N ... done" as older than the editor.
- **Status (2026-12-11):** the banner part is in PR #428 (F1). Part (b) is approved but deferred to F5, which owns `output_provenance.py` and the export code in `gui/results_widget.py`. **2026-12-12:** F5 (#433) left (b) out: it needs the run-matches-editor state in `gui/main_window.py`, which another thread was changing; deferred to F7. F5's footer (HF-11) is where a "STALE" mark would go.
- **Decision (partly):** (b) marking exports of a run whose scenario differs from the editor (a line in the export dialog and `"scenario_matches_editor": false` in the provenance) changes the provenance file format. The banner itself: no.
- **Status (2026-12-13, F7):** (b) Fixed (#438, merged 2026-12-13): STALE first footer line, `scenario_matches_editor` in GUI-exported provenance, a line on Reports › Exports.
- **Status (2026-12-13):** Partly fixed. The banner part merged in #428 (2026-12-12, cc9a9ea) and (b) in #438. Deferred: the views' own breakout windows do not carry the banners yet (stated in #428).
- **Status (2026-12-14):** Fixed (#443 merged 2026-12-14, a7e5701). Breakout windows: the 3D View, the Map and Run › Thermal carry both banners (stale results, run problems) at the top of their own window (DECISIONS DA-2).

#### HF-03: a typed out-of-range value is silently stored as a different number

- **Where:** `gui/widgets.py:304-318` (`PreciseDoubleSpinBox.validate` returns Intermediate when out of range), with Qt's default keyboard tracking and "correct to previous value".
- **Confirmed:** reproduced (inclination `197.59` → 19.0°, RAAN `400` → 40.0°, eccentricity `1.2` → 0.0 kept); no mark, no Problems row, no message.
- **Task, error, consequence:** set up a scenario with a value outside a field's range (an inclination past 180°, a typo). The run uses a number the user did not type and nothing says so: a wrong orbit plane, mass or rate goes into the study.
- **Proposed fix:** turn keyboard tracking off for number fields (commit on Enter or focus-out); when the typed text is out of range keep it, mark the field with the range ("197.59° is outside 0 to 180°"), list it in Problems and block Run, as already done for values from a file (`gui/scenario_editor.py:1455-1475`). Related: SIM-11 (the same values in a file).
- **Decision:** no (makes typed values follow the rule that values from a file already follow).

#### HF-04 (merges HF-O4): a comma is always read as a decimal point

- **Where:** `gui/widgets.py:289-296` (`_number_part` replaces "," with "."); `gui/plan_widget.py:311-319` and `gui/sil_dialog.py` use a plain `QDoubleSpinBox` that follows the system locale instead (HF-O4).
- **Confirmed:** reproduced (`6,928` in the semi-major axis gives 6.928 km); HF-O4 by code reading.
- **Task, error, consequence:** set up a scenario, paste from a spreadsheet. In a team that writes both English thousands and German decimals, "1,500 kg" becomes 1.5 kg and "42,164 km" 42.164 km: a factor of 1000, often not caught later (mass, power, data rate).
- **Proposed fix:** treat a comma followed by exactly three digits and no other separator as ambiguous and refuse it with both readings ("6,928: 6928 or 6.928?"); accept a single comma elsewhere; show the parsed value with its unit when leaving the field. Make the two locale-following fields use the same widget.
- **Decision:** yes: refusing an input the app accepts today changes public behaviour.

#### SIM-01: RK2 and Euler give orbits kilometres wrong at the default step, with no warning

- **Where:** `schema/scenario.py:3432` (`SUPPORTED_INTEGRATORS`), `gui/propagation_setup_dialog.py:432-442` (the list), `engine/scenario_checks.py:732-742` (`_step_warnings` checks the step only), `config/parameters.py:301` (1 % conservation tolerance), the manual ("Keep the dynamics step at 60 s or less", was `USER_MANUAL.md:916`).
- **Confirmed:** reproduced (template 01, one day, 10 s: rk2 1,947 km and euler 12,957 km from rkf78; no pre-run or run warning for rk2).
- **Task, error, consequence:** an analyst picks rk2 "because it is faster" and gets a plausible orbit a full arc wrong, with nothing in Problems.
- **Proposed fix:** remove euler and rk2 from the GUI list (keep them for the API and the file format), or add a per-integrator step warning measured as for rkf78; correct the manual sentence; consider a tighter conservation tolerance for two-body runs.
- **Decision:** yes: removing the choice, or a new warning that can appear on existing scenarios, is public behaviour.
- **Status (F6, 2026-12-12):** Fixed (#434, merged 2026-12-12). Decided as recommended (Burki, 2026-12-12): both kept in the list, warned per integrator. rk2 is flagged above the new `checks.long_step_rk2_s` (0.03 s; measured: 130 km off after a day at 10 s, 0.9 m at 0.03 s), euler at every step; in Problems, `validate` and under Integrator. Manual corrected. Tighter conservation tolerance not done (would add run warnings to existing runs).
- **Status (2026-12-26, P13):** the tighter conservation tolerance is done too, as DEC-11445: 1e-6 for the adaptive integrators and 1 % for euler and rk2 (#561, merged 2026-12-26, c4dfc7f). Checks only; no run result changes.

#### HF-06: runs are matched to a scenario by its name, not its file

- **Where:** `gui/main_window.py:1266-1274` (`_of_open_scenario`, `_listed_runs`), `gui/scenario_editor.py:1219-1224` (every new scenario is "new scenario"), `gui/main_window.py:3176-3190` (Save As keeps the name, also from a template). Documented in the manual.
- **Confirmed:** reproduced (`study_A.json` and `study_B.json` from template 22; opening A lists both runs as its own).
- **Task, error, consequence:** compare "my last two runs" (Compare ticks the new run and the one before it automatically) when one belongs to another study or a colleague's copy; a difference is attributed to the wrong change, or another study's result is reported.
- **Proposed fix:** match runs by the scenario file (path, or better a scenario ID written in the file); show each run's file in Compare, History and "Compare with"; ask for a name on Save As from a template or a new scenario.
- **Decision:** yes: a scenario ID is a file-format change, and the matching rule is documented behaviour.
- **Status (2026-12-13, F7):** Fixed (#438, merged 2026-12-13): schema 10 `scenario_id`, runs matched by ID, then file, then (runs of 2.25.0 and earlier) name; each run's file shown; Save As from a template names the scenario after its file. Burki chose "ID in file, path fallback" (as built), 2026-12-13.

#### BLD-01: `monte-carlo --add-cases` unpickles files from the batch folder, so a shared batch can run code

- **Where:** `engine/monte_carlo.py:1335` (`add_cases`), `:1315` (`_merge_message_file`: `pd.read_pickle` on the batch's message files), `:1629` (`collect_batch`: `pickle.load` of every `run<N>.data`); `compliance/docs/security_analysis.md:75` (S-04 says there is no such path).
- **Confirmed:** reproduced (a poisoned `run0.data` or message file ran `os.system` under `--add-cases`; `--case` and `--summarize` ran nothing).
- **Task, error, consequence:** handing a Monte Carlo batch to a colleague is normal and the manual recommends `--add-cases`; the colleague's account runs whatever the folder holds, with no warning. CLI only; the GUI has no "add cases".
- **Proposed fix:** never unpickle a file this call did not write: take old runs from the pickle-free summary (`batch_results.npz` with `allow_pickle=False`, `batch_results.json`); do not join old and new message files by unpickling the old one; test with a poisoned folder (fails today); correct S-04 and say in the manual which batch files are safe to receive. Second layer: an HMAC per pickle with a per-user key.
- **Decision (partly):** reading old runs from the summary is a fix. Keeping added cases' message files beside the batch's (`<name>.added-<first>.data`) changes the batch folder layout, and the HMAC stops extending another account's batch: both need Burki's decision.
- **Status (F4):** Fixed (#431, merged 2026-12-12); HMAC deferred. History: old cases now come from the pickle-free summary only; a batch without a summary that holds its cases is refused; only the added cases' own files (this call's output) are unpickled; S-04, the SUM and the manual are corrected; two new tests (a poisoned run file and a poisoned message file) failed before and pass now. Decision (Burki, 2026-12-12): the message-file layout as recommended (`<name>.added-<first>.data`, listed in the provenance; DECISIONS MC-53), built in #431. HMAC: deferred, as recommended. CI on #431 is green. #431 merged into develop 2026-12-12 (Burki approved the merge; 6d7456e): BLD-01 **Fixed (#431)**; HMAC stays deferred.
- **Status (2026-12-25, P13):** HMAC decided against (AR-7): Basilisk writes the run files, so a key cannot sign them, and a key of your own would not check a received batch. Built instead: run files that are links, owned by another account or world-writable are never unpickled. Fixed (#561, merged 2026-12-26, c4dfc7f).

#### CQ-01: GUI test workers crash in native code on Windows (and Linux); the Windows crash dump never works

- **Where:** `.github/workflows/spacemissionstudio.yml:454-489` (Windows "crash evidence" step), `tests/crash_evidence.py`, `BACKLOG.md:1400` (K-44), `CLAUDE.md:211` (one re-run for a crashed worker).
- **Confirmed:** CI evidence: in the 300 runs of 2026-12-07 to 12-11, 11 jobs failed only because an xdist worker died in native code, in 7 different GUI tests (2 on Linux); the dump self-check logs "no dump written" on every Windows shard. Since then: the latest CI run of draft PR #424 (run 48762440262, commit `e5707d0`) failed only in `platforms (windows-latest, 3/3)`: worker `gw3` crashed in `tests/gui/test_thermal_views.py::test_the_page_is_tabs_that_fit_1280_by_720[dark]`, the test with the most crashes in CQ-01's list, again with "no dump written" (2510 passed, 1 failed). Not reproduced on Linux in this audit.
- **Why it matters:** Windows is a shipped platform and a crash loses the user's unsaved work; the re-run policy turns each crash green, and without a dump the cause cannot be found. It now blocks unrelated PRs.
- **Proposed fix:** read the crash-evidence artifacts of the crashed jobs (they could not be downloaded from the audit container); make the Windows dump work (ProcDump `-ma -e -x` if WER stays off) and make a failed self-check fail the job; record every crashed-worker re-run in K-44; loop the seven tests 50 times with `-n 0` nightly on Windows and Linux.
- **Decision:** no.
- **Status (F3):** Fixed (#435, merged 2026-12-12; #427 merged 2026-12-12). History: #427 merged with: crash evidence in the job log (Qt's fatal message, Python stacks, exit code); ProcDump dumps on Windows with a self-check that fails the job; the nightly crash loop; the K-44 re-run record. Cause found for the most frequent crash (`test_thermal_views.py`): Run › Thermal's worker threads were Qt children of the page, and deleting the page while one ran made Qt end the process ("QThread: Destroyed while thread '' is still running"; the app could crash the same way when a window closed mid-solve). Fixed in #427 with two tests that crash without the fix. Still open: a second Windows crash (access violation during the app-wide restyle in `test_json_view.py`'s teardown, job 150002098969), whose native stack the next dump should show; the same worker fix is merged in #427 for the 8 other modules outside F1/F2 files (run_history, fsw_workbench_widget, mission_view_widget, data_panel_widget, operations_editor, idm_import_dialog, scenario_explainer_widget, startup_fetch_dialog; DECISIONS K44-10). Remaining part of CQ-01: results_overview, reentry_section, lifetime_widget, design_checks_widget, budget_widget, plan_widget and main_window get the same change after #428 and #429 merge. **Update (2026-12-12, draft PR #435, DECISIONS K44-11):** those seven (main_window: its ProjectJob) and the startup download helper now start their workers with `start_detached`, with no parent; no `QThread` in `gui/` has a widget parent any more. 10 new tests in `tests/gui/test_detached_workers.py` (the 7 detach checks fail before the fix). Still open: the restyle crash. Linux `test (2/2)` on develop cc9a9ea (job 150607585347) died with SIGSEGV at the same line as the Windows one (`qapp.setStyleSheet` in `restored_theme`), native stack `QWidget::style()` under `QApplication.setStyleSheet`: the restyle reads a widget that is gone. **Cause found later the same day (DECISIONS K44-12, also in #435):** the fixtures set the saved style sheet straight over the theme's; Qt then re-polished its style-rule cache, which still held widgets the theme switch had replaced and the fixture had just deleted. It only happens when an earlier test in the process left a sheet set. Reproduced every time locally; fixed with `theme.set_app_style_sheet` (clears the sheet first, as `apply_theme` always did), used by every fixture that restores a sheet; new `tests/gui/test_style_sheet_swap.py` crashes without the fix. The app itself never swapped sheets directly, so no user path changes. The `test_json_view.py` Windows crash is the same fault. #435 merged by Burki 2026-12-12: CQ-01 **Fixed (#435)**.

#### UX-03: Save PNG is dead, and uncaught exceptions are silent

- **Where:** `gui/results_widget.py:710` (`clicked.connect(self._on_save_plot_png)`) and `:2380` (`def _on_save_plot_png(self, fmt="png")`): Qt passes `checked` as `fmt`, so line 2417 raises `AttributeError`; `logging_setup.py:153-161` (the exception hook only logs). The tests call the method directly (`tests/gui/test_results_widget.py:243`).
- **Confirmed:** reproduced (nothing happens; `CRITICAL spacemissionstudio.uncaught` in the log). A scan found no other slot with this problem.
- **Task, error, consequence:** put a plot in a report; the analyst gives up or takes a screen grab, which has no provenance. Any other uncaught error is equally invisible.
- **Proposed fix:** connect through a lambda or a dedicated slot; a GUI test that clicks the button; make the exception hook also call `feedback.report(...)` ("Something went wrong: ... details in the Log").
- **Decision:** no.

### Medium

#### HF-08 (merges UX-09, HF-O3): an epoch with a UTC offset gives a wrong "t0" on plots and stays in the "Epoch (UTC)" field

- **Where:** `gui/results_widget.py:520-526` (`_utc_text` drops the offset), `:1307`, `:1581` (subtitles), `:1886-1887` (`plot_x_to_elapsed_s` subtracts a naive and an aware time); the epoch field on Scenario › General (`schema/epochs.py:33-45` converts correctly).
- **Confirmed:** reproduced (epoch `2030-01-01T08:30:00+02:00`: the engine uses 06:30 UTC, plots say "t0 = 2030-01-01 08:30:00 UTC", the field keeps "+02:00", a click on an epoch-axis plot gives no time, HF-O3). UX also notes the x-axis says "Elapsed time since t0, TDB [h]" under a title with t0 in UTC.
- **Task, error, consequence:** an analyst in Berlin pastes a local time with its offset, then reads pass or burn times off plots one or two hours wrong into an operations note.
- **Proposed fix:** read the epoch through `schema.epochs.parse_epoch_utc` in both places; on leaving the field, rewrite it to UTC with `Z` and show "converted from +02:00".
- **Decision (partly):** the plot fix is a bug fix. Rewriting the saved epoch text, or refusing offsets in a field labelled UTC, changes saved files or accepted input.

#### HF-09 (merges UX-08, SIM-09): one angle in two ranges

- **Where:** `engine/service.py:841-903` (`_mean_elements` copies `clMeanOscMap`'s angles unwrapped), `engine/mean_elements.py:91-115`. (HF-09 cited `mean_elements.py:143-165`, `_wrap_pi`; that function is used only in `osculating_from_mean`, checked for this report, so SIM-09's location is the cause.)
- **Confirmed:** reproduced by three threads: template 22 RAAN 259.42° in, osculating RAAN 259.4°, mean RAAN −100.6° (the first suggested plot of template 22); in template 08 the mean argument of periapsis runs to 920° and jumps by about 4π between samples; the mean true anomaly is in [−π, π].
- **Task, error, consequence:** read and compare orbital elements; a 360° difference or −100° is read as a different plane; a wrong RAAN in a report or a constellation phasing check.
- **Proposed fix:** wrap RAAN, argument of periapsis and anomaly to [0°, 360°) like the osculating set and the inputs; unwrap continuous angles on plots; give the range in the axis title.
- **Decision:** yes: changes output series values and golden files.
- **Status (F8, 2026-12-12):** Fixed (#436, merged 2026-12-13). Decided as recommended (Burki, 2026-12-12): mean RAAN, argument of periapsis and true anomaly wrapped to [0°, 360°) in `_mean_elements`; golden files rewritten (only templates 08 and 23 differ beyond the modulo-2π comparison). Not done: unwrapping on plots and the range in the axis title (plot code, `plot_categories.py`, owned by F9); left for later. **Plot part (F11, #441, merged 2026-12-14):** each wrapping angle's axis title gives its range ("(0 to 360)" or "(unwrapped, read modulo 360)"); RAAN and argument of periapsis are drawn unwrapped when no step is a quarter turn or more; display only.

#### SIM-05: pass and eclipse durations, and "Contact time", are short by about one sample

- **Where:** `engine/events.py:214-252` and every other `make()` there (start = first sample in, end = last sample in); `engine/run_summary.py:290`.
- **Confirmed:** reproduced (Berlin, 10° mask: 1,061 s reference; 930 s at 30 s step (−12 %); 780 s recording every 60 s (−26 %), one pass of 0 s).
- **Consequence:** a figure that goes into reports is biased low; one-sample events show 0 s. Downlinked data is not affected.
- **Proposed fix:** take each edge at the midpoint between the last "off" and first "on" sample, or interpolate the crossing; show the timing resolution next to Contact time.
- **Decision:** yes: changes `events.csv` and summary figures.

#### SIM-06: eclipse and solar-panel series are one dynamics step late

- **Where:** `engine/service.py:1568` (eclipse priority 370), `:1872` (solar panel 50), `:1759` (spacecraft 10): they read the state of the previous tick but are recorded at the current one.
- **Confirmed:** reproduced exactly (template 08: the recorded illumination at t equals an independent computation at t − 10 s). Forces are not affected.
- **Proposed fix:** keep the module order (it would change SRP and power); stamp those recordings with the time of the state they came from, or record them after the spacecraft. Check atmosphere density, magnetic field, CSS and power sinks for the same shift (code reading says yes, not measured).
- **Decision:** yes: changes output timestamps and event times.
- **Status (2026-12-14):** Fixed (#437) for eclipse and panel series. Deferred, not decided: atmosphere density, magnetic field, CSS and power-sink series have the same one-step lag (F9 did not restamp them; the audit only asks to check them and gives no recommendation, and restamping changes output timestamps, so it needs Burki's decision).
- **Status (2026-12-15, release check):** Checked the four series named above against the module order that `spacemissionstudio pipeline` prints (templates 14, 22, 47). Only the atmosphere density still lags: the atmosphere (priority 390, with the geodetic proxy at 395) runs before the spacecraft (10). Reproduced with Basilisk's exponential atmosphere at the app's priorities: the density stamped t equals the model at r(t − 10 s) to 2e-16, and differs from the model at r(t) by up to 21 % (e = 0.02, 300 km). The magnetic field, magnetometers and coarse sun sensors run after the spacecraft (priority −1), so they read the state of their own tick. The power sinks have no series of their own; their power reaches `battery_net_power`, which is restamped already, and a sink's value comes from modules that ran at the previous tick, so it matches that stamp. Side note, not restamped: the coarse sun sensors and the thermal sensor read the eclipse factor of the previous tick, so their output differs only in the one step at a shadow entry or exit. No golden file holds the density series; the atomic-oxygen exposure analysis (`analyses/exposure.py`) reads it. Restamping density is a results change and goes to Burki by decision card.
- **Status (2026-12-15):** Fixed (#437, #448). Burki chose "fix density now, then release" (2026-12-15). #448, the 2.26.0 release pull request, stamps the density series one step earlier (decision SIM6-1); a test on template 28 failed before (9.6 % at a 30 s step) and passes after. The drag force and the orbit do not change, and no golden file changes.
- **Status (2026-12-25, P13):** the lag check is done: CSS and thermal sensor read the eclipse half a step behind (rkf78/dp87/rkf45, mid-step state) or one step behind (fixed-step integrators); recorded as a limitation (AR-8), not changed. Done (#561, merged 2026-12-26, c4dfc7f).
- **Status (2026-12-26, P13):** the sensor lag stays a documented limitation (coordinator's pick, not Burki's): changing it moves run results, and the audit made no recommendation to change it.

#### SIM-03: "Compute RAAN for LTAN" is off by 0.4° plus up to 4°

- **Where:** `engine/orbit_design.py:117-150` (`_sun_right_ascension_deg`, `raan_for_ltan_deg`), used by `gui/orbit_ic_widget.py`.
- **Confirmed:** measured against SPICE: the Sun's RA is of date, not J2000 (0.40 to 0.44° in 2030, about 1.7 min of LTAN), and uses the true Sun, not the mean Sun (equation of time, +3.6° to −4.1°). A 10:30 LTAN in early November gives about 10:47 mean solar time.
- **Task, error, consequence:** design a Sun-synchronous orbit; the analyst trusts the button, the LTAN is off by up to 17 minutes.
- **Proposed fix:** use the mean Sun's RA rotated into J2000; state the LTAN convention in the tooltip and manual.
- **Decision:** yes: changes the helper's computed value (not a saved one).
- **Status (F8, 2026-12-12):** Fixed (#436, merged 2026-12-13). Decided as recommended: the mean Sun's RA in J2000 (ERFA GMST and IAU 2006 precession), within 0.001° of SPICE ITRF93; tooltips and manual state mean solar time and EME2000. The bundled templates keep their RAAN values (frozen copy in the generator).

#### SIM-07: classical elements around other bodies are referred to Earth's J2000 equator

- **Where:** `engine/service.py:320-345` (`_orbit_ic_to_rv`), `:775-838` (osculating elements in N); `gui/orbit_ic_widget.py:80-85`, `:347-352` (labels); manual glossary ("the angle to the equator").
- **Confirmed:** code reading, plus the angle from pck00010 (Mars' pole is 37° from N's z axis; `i = 90°, RAAN = 0` around Mars is 66° from Mars' equator). Template 31 works around it by hand.
- **Task, error, consequence:** set up a Mars, Moon or small-body orbit; a "polar" orbit is not polar.
- **Proposed fix:** offer "body equator of date (IAU)" as the element frame for non-Earth central bodies; until then say on the Orbit page and in the result series that the elements are Earth-equator J2000 elements.
- **Decision (partly):** the label is not. A new frame option is a file-format change.
- **Status (F8, 2026-12-12):** Fixed (#436, merged 2026-12-13). Decided "label now, frame later": Orbit page note for a non-Earth central body, tooltips, manual and glossary. Frame option deferred.
- **Status (2026-12-25, P13):** Fixed (#561, merged 2026-12-26, c4dfc7f): the frame option is built. **Element plane** `eme2000 | body_equator` (scenario schema 28; decisions EF-1..5), in one PR with BLD-01 and the DEC items.

#### SIM-04: OEM export interpolates across impulsive burns

- **Where:** `engine/ccsds_odm.py:880-912` (`oem_from_result`: one segment per spacecraft, Hermite/Lagrange degree 7).
- **Confirmed:** reproduced (template 08, one 50 m/s burn: leave-one-out error 0.7 mm median, 143 m at the state next to the burn).
- **Consequence:** an exported ephemeris is wrong near each burn for GMAT, STK or an ops team; CCSDS 502.0-B-3 expects a new segment at a discontinuity.
- **Proposed fix:** split the OEM into segments at each impulsive and Lambert burn, with the states before and after at the same epoch.
- **Decision:** yes: changes a generated output file.

#### HF-12: routine warnings on every run hide the important ones

- **Where:** the run warnings in `engine/service.py` and `engine/scenario_checks.py`, shown at one level in `gui/workspace_panels.py` and counted in the status bar.
- **Confirmed:** reproduced (a normal run of template 22 has 4 warnings: Earth orientation without IERS data, twice, and the MSFC prediction). BLD adds: template 01 always warns "Earth orientation: predicted (low accuracy)" because its epoch is in the future, and the Earth orientation data bundled in today's installers is "high accuracy until 2027-02-18", after which every run warns until the user fetches new data.
- **Task, error, consequence:** habituation: "4 warnings" is normal, so a warning that invalidates results (HF-01) is missed.
- **Proposed fix:** three levels: Note (a known, accepted approximation), Warning, Results affected; sort by level; count only Warnings and Results affected in the status bar; explain Notes once and offer the IERS download.
- **Decision:** yes: changes what users are warned about and the warning count; check whether the level is written into any saved output.
- **Status (2026-12-12):** Fixed (#428, merged 2026-12-12, cc9a9ea). Burki chose three levels. In PR #428: the level comes from each finding's rule (`engine.findings.level`) and is not written into any saved output.

#### HF-10: Compare shows only scenario differences

- **Where:** `engine/run_comparison.py:64-68` (only `scenario_diff.diff`).
- **Confirmed:** code reading; each run's provenance has versions, data-file hashes, space-weather file and configuration, unused by Compare.
- **Task, error, consequence:** review a colleague's run or explain why a number changed; Compare says nothing differs, the change is blamed on noise or an edit, a non-reproducible result is accepted.
- **Proposed fix:** "Environment differences" in Compare and in the comparison JSON (app and Basilisk versions, each data file whose SHA-256 differs, space-weather file and percentile, configuration file and hash).
- **Decision (partly):** the GUI section is not; adding to the comparison JSON changes an output format.
- **Status (2026-12-13, F7):** Fixed (#438, merged 2026-12-13): Compare › Environment tab, CLI lines, `environment_differences` in the JSON (additive key, decided 2026-12-13 as built).

#### HF-07: the oldest runs are deleted silently, across all scenarios

- **Where:** `engine/run_store.py:67-68`, `:274-288` (newest 20 runs, 2 GB); `gui/run_history.py:255-264`. Documented in the manual; listed but not done in the transparency audit.
- **Confirmed:** code reading.
- **Task, error, consequence:** keep a baseline run, make 20 runs in any scenario; the baseline is gone without a word, and a comparison is made against the wrong run or not at all.
- **Proposed fix:** pinned runs that are never pruned; a toast and Log line naming what was pruned; limits as a setting; prune per scenario.
- **Decision (partly):** the notice is not; pinning, per-scenario pruning and settings change public behaviour (and maybe the run store's files).
- **Status (2026-12-13, F7):** Fixed (#438, merged 2026-12-13): toast + Log name each pruned run; Pin/Unpin in Run › History (`"pinned": true` in run.json; "notice now, plus pinning" decided 2026-12-13 as built). Not done: per-scenario limits, limits as a setting.
- **Status (2026-12-26, P13):** the two parts not done, per-scenario limits and the limits as a setting, are Won't fix (coordinator's pick, following the recommendation, not Burki's): pinning keeps a baseline run from being pruned, which is the error this finding describes.

#### SIM-02: an epoch outside the DE430 ephemeris passes validation, then SPICE ends the process

- **Where:** `schema/scenario.py:4042-4054` checks the ephemeris span only for small bodies.
- **Confirmed:** reproduced with the CLI (template 02, epoch 2700: `SPICE(SPKINSUFFDATA)`, exit 1). The GUI runs in a `QThread` of the same process, so it would close too, with unsaved work lost (code reading; not run in the GUI).
- **Task, error, consequence:** a typo in a year closes the app.
- **Proposed fix:** in `Scenario.validate`, refuse a span (epoch to epoch + duration, and the Mission Sequence's span) outside the loaded planetary ephemeris when any SPICE body is tracked, or always.
- **Decision:** yes: refusing such files at load is a behaviour change.
- **Status (F6, 2026-12-12):** Fixed (#434, merged 2026-12-12). Decided as recommended: with any body other than the central one tracked, an epoch to epoch + Duration outside 1550-01-01 to 2650-01-24 UTC is refused at validation (`schema.ephemeris_span`); a Mission Sequence past it stops with an error in `check_stop_time`. A central-body-only run keeps any epoch.

#### HF-11: exported plot images carry their provenance only invisibly

- **Where:** `output_provenance.py:43-77` (PNG `tEXt`, SVG `<metadata>`), `gui/results_widget.py:2348-2369`.
- **Confirmed:** code reading and screenshots.
- **Task, error, consequence:** hand over plots in slides and e-mail; office tools drop the metadata, the plot cannot be traced to its run, scenario or version, and an old plot is presented as current.
- **Proposed fix:** a small visible footer, on by default: scenario name and file, Run N, run date (UTC), app and Basilisk version, first 8 characters of the scenario hash, and "STALE" when HF-05 applies.
- **Decision:** yes: changes exported images.

#### HF-13: "Lowest altitude" is above the equatorial radius, and the card does not say so

- **Where:** `engine/run_summary.py:388-398`.
- **Confirmed:** code reading and the Overview screenshot.
- **Task, error, consequence:** read the altitude for drag, imaging or a requirement; read as geodetic, it is up to about 21 km off over the poles.
- **Proposed fix:** label the cards "above equatorial radius"; or add the geodetic (WGS-84) altitude and label both.
- **Decision (partly):** the label is not; a new geodetic figure adds to the summary output.
- **Status (F8, 2026-12-12):** Fixed (#436, merged 2026-12-13). Decided "label only": the Overview cards say "above equatorial radius". Monte Carlo outcome titles unchanged (they head exported table columns). No geodetic figure.

#### HF-14: one quantity, different units on different pages

- **Where:** ground station altitude in m (`gui/ground_station_editor.py:101`), observers in m (`gui/model_analyses_editor.py:47`), spacecraft altitudes in km; rates in deg/s (`gui/solar_array_editor.py:43`) and rad/s with a Basilisk name in the label (`gui/spacecraft_editor.py:158`); durations in s, min, h and days. Related: CQ-12 (three formats for one duration).
- **Confirmed:** code reading.
- **Task, error, consequence:** type a value in the unit of the previous page (deg/s in a rad/s field: 57 times too high).
- **Proposed fix:** one display unit per quantity (altitude km, angle deg, rate deg/s) with the suffix in the field; Basilisk names in the tooltip only.
- **Decision:** yes: changes the units users type in (the file can stay as it is if the fields convert).

#### UX-05: run status is wrong during a live run and after New

- **Where:** `gui/main_window.py:2849-2873` (`_refresh_stale_banner`, `_apply_stale_banner`), `:3041` (`on_new`), the header in `_refresh_top_bar`.
- **Confirmed:** reproduced (during a live run after an edit the banner says the results are from a previous version and offers Re-run, which triggers UX-01; after New blank scenario the header and chip still say "Run 6 ... done" and empty views carry the stale banner).
- **Task, error, consequence:** the user cannot tell which run is shown or whether one is going; a colleague taking over reads "done" for a scenario never run.
- **Proposed fix:** while a run is in flight hide the banner and show "Run N running" in the header; on New and Open clear the last-run state, header and chip.
- **Decision:** no.

#### UX-07: reference-data fetch hides failures and leaves the status bar stale

- **Where:** `gui/startup_fetch_dialog.py:436-444` (no status refresh), `:305-334` (summary's first line is support data), `:337-447` (no Cancel), `gui/feedback.py:200-214` (first line only, 6 s), `gui/app_shell.py:556-596`.
- **Confirmed:** reproduced (space weather failed, the toast said only "12/12 support-data files available"; the status bar kept "1 of 18 need attention" until Refresh).
- **Task, error, consequence:** the analyst believes the space-weather file was updated (it was not) and plans the study on that.
- **Proposed fix:** refresh the status items after the fetch; failures first and a failure toast that stays until dismissed; Cancel; the job in the status bar.
- **Decision:** no.

#### UX-06: plots stay blank, with no message, when WebEngine cannot draw

- **Where:** `gui/webengine_setup.py:95-104` (default Chromium flags), `gui/results_widget.py` (no render check).
- **Confirmed:** reproduced in the audit environment only (Xvfb, llvmpipe, no GPU); with `--disable-gpu --disable-gpu-compositing` the plots drew. Needs a check on real Windows and Linux machines (VMs, remote desktops).
- **Task, error, consequence:** the user thinks the run produced no data.
- **Proposed fix:** check that the page drew after `loadFinished` and otherwise fall back to the SVG plot view (`gui/svg_plot.py`) or say how to start with software plots; document it in troubleshooting.
- **Decision:** no (a new start option would be additive; mention it if added).

#### BLD-03: in-app Help sends installer users to a folder they do not have

- **Where:** `gui/help_dialog.py:896` (was 847-856 at the baseline); the bundled `help/USER_MANUAL.md` and `help/models/*.md`.
- **Confirmed:** reproduced by a link check: 80 dead targets at the baseline, **83 on `bb2b0d6`** (rechecked for this report after the manual restructure). The installers install the same texts as PDFs, which the note does not name.
- **Task, error, consequence:** users new to the tool follow the manual's links to the how-to guides and troubleshooting and reach a dead end.
- **Proposed fix:** map each non-bundled path to its PDF and section (`scripts/build_pdf_docs.py --list`) and open the PDF, or bundle the how-to pages; at least name the PDF; a test that every Help link resolves.
- **Decision:** no.
- **Status (2026-12-12):** Fixed (#432, merged into develop 2026-12-12, 4028eec; DECISIONS HLP-1..3). A link to a page in a PDF edition opens that PDF and the note names document, chapter and section; a page in no PDF shows its GitHub address; `help/page_map.json` is written by `sync_help.py`.

#### CQ-05: two writers of a run folder have already drifted

- **Where:** `cli.py:181` (`_write_run_outputs`) and `reproduction.py:138` (`export_bundle`, used by Results › Export › Reproduction bundle).
- **Confirmed:** reproduced (template 08: the CLI folder has `command_summary.csv` and `pipeline.json`, the GUI bundle has neither).
- **Task, error, consequence:** a colleague who gets a bundle from the app gets less than from the CLI, with no sign that something is missing.
- **Proposed fix:** one `write_run_folder(...)` called by both; a test that compares the file sets.
- **Decision:** yes: the GUI bundle gains two files.
- **Status (2026-12-17):** Fixed (#444, merged 2026-12-14). Burki confirmed the decision as recommended on 2026-12-17, after the merge.

#### CQ-06: golden tests hold Windows to 1 % and see 11 samples of 6 hours

- **Where:** `tests/golden_capture.py:131` (`SPAN_DAYS = 0.25`), `:135` (`SAMPLES = 11`), `:145` (1e-2 cross-library tolerance), `:476`.
- **Confirmed:** code reading.
- **Why it matters:** on Windows a result regression under 1 % passes; effects that build up over days (drag decay, station keeping, `long_run` chaining beyond 104 days) are never seen.
- **Proposed fix:** a second baseline per standard library written on the Windows runner (held to 1e-6 against itself); a few long golden cases with sparse sampling and the `slow` mark.
- **Decision:** no (tests only).

#### CQ-07: wall-clock and pixel-exact GUI tests fail on loaded runners

- **Where:** `tests/gui/test_pipeline_view.py:505`, `tests/gui/test_budgets_pointing.py`, `tests/gui/test_shell_chrome.py`, `tests/gui/test_thermal_page_audit.py`, `tests/gui/test_thermal_views.py`.
- **Confirmed:** CI evidence (failed on a run, passed on re-run, in the same 300 runs).
- **Why it matters:** red builds that go green on re-run teach everyone to re-run, which is how CQ-01 stays hidden.
- **Proposed fix:** a `timing` mark run in its own `-n 0` step after the parallel suite (keeping the 50 ms limits); a stated pixel tolerance; wait on the worker's finished signal instead of a fixed 30 s.
- **Decision:** no.
- **Status (F3, 2026-12-12):** Fixed (#427, merged 2026-12-12). Twelve timing tests carry the `timing` marker and run alone (`-n 0`) after the parallel suite on Linux and Windows; limits unchanged. The pixel tolerance (8 px, `test_shell_chrome.py`) and the thermal waits (on the worker's state) were already fixed on 2026-12-08, so #427 leaves them.

#### CQ-02: `SimulationService.build` is one 1,486-line method

- **Where:** `engine/service.py:1150-2636` (`build`, complexity 155, doubled since October), `:3074` (`_extract_results`, 389 lines).
- **Confirmed:** measured (ruff C901, radon, AST).
- **Why it matters:** this is where unit, frame and time mistakes in the Basilisk interface would sit; no part can be tested alone.
- **Proposed fix:** split along its own section comments into private builders, one per PR, each proven by byte-identical golden files and the build-journal test. Do it after the simulation fixes that edit `service.py` (F1, F8, F9).
- **Decision:** no (no change of results intended).

#### CQ-04: import cycles break the documented layering

- **Where:** `docs/developer/architecture.md:9-60`; `schema/scenario.py:72` and `:3958`; `engine/service.py:2191`; `engine/scenario_checks.py:570`; `engine/series_names.py`, `engine/ccsds_adm.py`.
- **Confirmed:** measured (grimp; seven cycles, one of 13 and one of 10 modules).
- **Proposed fix:** move `Finding` and `value_consequences`' data into `schema/` or a small `core/`; inject the plan executor into `service`; a check registry for `scenario_checks`; an import-linter or grimp test.
- **Decision:** no.
- **Status (2026-12-25, P13):** Fixed (#544, merged 2026-12-25, dfc06b6): no import cycles left (`KNOWN_CYCLES` empty), one documented upward import; decisions AR-1..6.

#### CQ-09: `cli.py` is the least-tested large module

- **Where:** `cli.py` (74 %, 614 statements never run; `cmd_plan` 135 of 161 lines), `api.py` 74 %, `plot_categories.py` 76 % (decides axis units), `engine/ccsds_adm.py` 78 %, `operations/verify.py` 79 %.
- **Confirmed:** measured (CI coverage report).
- **Proposed fix:** one smoke test per CLI subcommand and its error exits; a table test that every series name the engine can record gets a category, unit and axis label.
- **Decision:** no.

#### CQ-03: rule C-7 is not enforced and `compliance/metrics.md` is stale

- **Where:** `compliance/docs/coding_standard.md:49`, `compliance/tools/metrics.py:115-130`, `compliance/metrics.md:1-30`, `.github/workflows/spacemissionstudio.yml:348`.
- **Confirmed:** measured and CI evidence (59 functions above complexity 15 now, 19 in the October record; SLOC 122,847 vs 29,153).
- **Why it matters:** the compliance records claim a state four times smaller than the code.
- **Proposed fix:** a committed complexity baseline that `metrics.py` enforces; regenerate `metrics.md` in the drift check.
- **Decision:** no.

#### CQ-08: very large modules and classes

- **Where:** `gui/main_window.py:232` `MainWindow` (241 methods, 3,893 lines); `schema/scenario.py` (4,901 lines; `Scenario.validate` 359 lines, `SpacecraftConfig.validate` 430); `cli.py` (3,559 lines; `build_parser` 617); `gui/spacecraft_editor.py:1085` `_build_power_section` (846 lines).
- **Confirmed:** measured.
- **Proposed fix:** pure moves along existing seams (`RunController`, `DocumentController`, `schema/` per section re-exported from `scenario.py`, `cli/` per command group), each with the suite green. Do it last: it moves code that most fix threads edit.
- **Decision:** no.

### Low

| ID (merged) | Where | Confirmed | What, and the proposed fix | Decision |
|---|---|---|---|---|
| HF-15 | `engine/results.py` CSV writer (header `time_s,x_m,y_m,z_m`); `plot_categories.py:101` ("ECI" vs "EME2000") | reproduced | Task: hand over data. Error: a colleague with one CSV takes `time_s` as UTC seconds or the frame as Earth-fixed; wrong frame or epoch in the next tool. Fix: one frame name (EME2000) everywhere; write the frame, t0 (UTC) and "TDB seconds since t0" in a commented CSV header. | Yes (CSV format) |
| SIM-08 | `engine/fsw.py:1429` (`minimumElevation` is geocentric), `engine/service.py:3412-3428` | reproduced | Access uses geocentric elevation (up to 0.19°), the plotted elevation is geodetic: samples at 10.03° geodetic without access. Fix: compute access from the geodetic elevation in a small module after `groundLocation`. | Yes (access results) |
| SIM-11 | `schema/scenario.py:524-545` | reproduced | Inclination 200° or −10° validates; Basilisk builds the equivalent orbit, so results show another inclination. Related: HF-03. Fix: refuse outside [0, 180]°, or warn. | Partly (refusing is a behaviour change; a warning is not) |
| SIM-12 | `engine/scene3d.py:126-144`, `:229-236`; `gui/ground_map_widget.py` | measured | Ground map and 3D track rotate J2000 by the Earth rotation angle (no precession or nutation) and a mean-of-date Sun: up to 21 km off. Fix: use the run's own Earth-fixed rotation (SPICE `pxform`) and the SPICE Sun. **Fixed (#436):** the run's Earth-fixed frame via `operations.geometry.earth_dcm` and the ERFA Sun, 0.005° from SPICE ITRF93. | No (display only; it moves what the map shows) |
| SIM-10 | `engine/service.py:2764-2768`, `schema/scenario.py:3488`, `gui/propagation_setup_dialog.py:420-430` | reproduced | "Record every" 45 s at a 30 s step gives 60 s, silently. Fix: a validation warning or snap the field; state the effective interval in the provenance. | Partly (the provenance field) |
| HF-16 | `gui/scenario_editor.py:331`, `:1219-1224` | code reading | Task: set up. Error: the epoch 2030-01-01 is never set; eclipses, beta angle, space weather, lifetime are for the wrong date. Fix: list untouched key defaults "to check" on Scenario › Overview; or start with an empty epoch that must be set. | Partly (an empty required epoch) |
| HF-17 | top bar, Inspector, status bar | reproduced | Task: all, on a laptop. Error: not noticing which run is shown or that it is stale (adds to HF-05). UX adds: when all reference data are fine, the status bar hides the "Frames: EME2000 · ITRF93 · UTC" item. Fix: run state before the source file in the top bar; keep the frames visible. | No |
| HF-18 | UI scale setting | code reading | Task: long sessions, reduced vision. UI scale 90 to 125 %, next start only. Fix: up to 200 %, applied at once. | No |
| UX-10 | `gui/main_window.py:2579-2584`, `:2832-2847` | reproduced | Undo to the saved state still says "Unsaved changes", so the flag stops meaning anything. Fix: compare with the last saved hash. | No |
| UX-11 | Compare › Inputs, Undo messages | reproduced | Raw paths (`spacecraft[my-sat].orbit.semi_major_axis_km`) and no unit column. Fix: form labels and a unit column. | No |
| UX-12 | top bar, Run page, Reports area | reproduced | Run mode chosen in two places, three Run buttons, "Reports" lists where exports are made. Fix: one mode selector; rename the area "Exports" or add report actions. | Yes (moves and renames controls) |
| UX-13 | Results › Dashboard | reproduced | "No live telemetry yet" offers Run, which leaves it empty. Fix: offer "Open template 19" and say why. | No |
| UX-14 | `gui/theme/qss.py` | reproduced | Link buttons get a faint 1 px focus box, not the 2 px ring of the design rules. Fix: the same focus ring for the role. | No |
| UX-15 | Environment › Source, epoch error | reproduced | "bundled", "local_file" and "Invalid isoformat string" shown to users. Fix: display labels; keep Python text in the Log. | No |
| UX-16 | Results › Plots | reproduced | The same eclipse note twice, and it stays after New. Fix: one line per note; clear with the views. | No |
| UX-17 | Home › recent scenarios | reproduced | Only a file name ("my22.json"); two `scenario.json` of two studies look the same. Fix: folder and last-saved time. | No |
| UX-18 | template 23 | reproduced | "Complete small-satellite" template has no budgets. Fix: add a budgets section (golden files rule) or say so in its description. | Yes (template change) |
| SIM-13 | `engine/planet_rotation.py:31-33` | measured | Says "within 1 mm of Kepler"; measured 0.10 m. Fix: state the measured figure and orbit. | No |
| SIM-14 | `engine/service.py` `_journal_srp`; `engine/environment_models.py`; `docs/models/constants.md` | reproduced (2026-12-25, from the 42-ideas thread's measurement) | A black 1 m² plate facing the Sun at 1 AU in facetSRPDynamicEffector feels 4.5632e-6 N = 1368 W/m² / c. The cannonball radiationPressure and simpleSolarPanel give 1361 (astroConstants, `constants.SOLAR_FLUX_1AU_W_M2`). The repo's Basilisk source reads 1361 for both, so the binary differs. The build journal recorded 1361 for faceted spacecraft too; tests/test_constants.py only checks the header. Effect of 1368 vs 1361 on faceted runs: template 21 1 cm/day, template 26 9 cm in 2 days. Fix (done): journal names 1368 for faceted spacecraft, docs say a faceted run pushes 0.5 % above 1361, tests/test_srp_flux.py measures all three models. Options: A keep Basilisk's 1368 for faceted runs, documented; B scale the SRP facet areas by 1361/1368 so every run uses 1361 (moves the goldens of the 16 faceted-SRP templates). **Chosen A (coordinator, 2026-12-25). B not taken (coordinator's pick, 2026-12-26, following the recommendation; Burki was told on 2026-12-25 and asked for no change).** | No |
| CQ-10 | `tests/gui/` | measured | 180 direct calls of private handlers, 783 private-attribute reads; a disconnected control can stay green (as UX-03 did). Fix: trigger the action or emit the signal when a test is next touched; a few public read-only properties. | No |
| CQ-11 | `engine/deep_trace.py:251`, `gui/results_widget.py:283`, `engine/ccsds_adm.py:245`, and 19 test-only functions | measured | Dead and test-only code. `aem_from_result` (dead) also writes `"center_name": "EARTH"` for every central body. Fix: delete the dead ones; wire or delete each test-only one; update `SDD_components.md`. | No |
| CQ-12 | `mrp_to_dcm` ×3, `_sha256` ×5, spin-box factories ×11, `_duration_text` ×3 | measured | Duplicated helpers; one duration reads "1.5 h", "90.0 min" and "1 h 30 min" (related HF-14). Fix: one `engine/attitude.py`, one `sha256`, one field factory, one duration format. | No |
| CQ-13 | `pyproject.toml:125-128`; `gui/pipeline_process.py` 53 %, `gui/monte_carlo_process.py` 70 % | measured | Coverage misses spawned children and Windows-only branches. Fix: start coverage in children; coverage on one Windows shard. | No |
| CQ-14 | CI, pre-commit | measured | No type check; a trial mypy gave 93 errors on `schema/` and six engine modules. Fix: mypy or pyright on `schema/` and `engine/` with a baseline. | No |
| CQ-15 | `engine/scenario_checks.py:604-617`, `model3d/model.py:116-143` | code reading | The mesh cache keeps every saved version of an `.obj` for the life of the process. Fix: newest per path, or a small LRU. | No |
| CQ-16 | `tests/` | measured | 234 of 4,455 tests lack the docstring rule C-9 asks for. Fix: add when touched; a meta-test. | No |
| CQ-17 | `schema/scenario.py:537-538`, `tests/test_scenario_schema.py:223` | reproduced | Changing `e < 1` to `e <= 1` passes every test. Fix: test 0.999999, 1.0, 1.000001; a table test over every `_require` limit. | No |
| BLD-02 | `README.md:29`, `SpaceMissionStudio/README.md:32-36`, `docs/getting-started.md:118-128`, `docs/developer/README.md:24-27` | reproduced | The from-source install has no constraints file; today it gets PySide6 6.12.1 and plotly 7.2.0 (the suite passes with them today). Fix: add `-c packaging/constraints.txt` everywhere; a weekly unconstrained job. | No |
| BLD-04 | `packaging/install.sh:70-97`, `packaging/install.ps1` | reproduced (Linux) | With Python 3.13 the script fails after building and leaves a partial venv. Fix: check the version first, take the interpreter as an option, clean up on failure. | No |
| BLD-05 | `.github/workflows/` | code reading | No job runs `install.sh` or `install.ps1`; `install.ps1` has never run. Fix: one Ubuntu and one Windows job on changes under `packaging/`. | No |
| BLD-06 | `packaging/build_wheel.sh:62-64`, release workflow `:104`, `pyproject.toml` | reproduced | `build` and `setuptools` for the release wheel are unpinned. Fix: pin with hashes in `constraints-dev.txt` and apply them in the isolated build. | No |
| BLD-07 | `CLAUDE.md:139-148`, `packaging/build_wheel.sh:62` | reproduced | The uv venv has no pip, so the documented build stops. Fix: use `uv pip` when pip is missing, or add `build` to the install line. | No |
| BLD-08 | `packaging/bundle_python.py:271-274`, `:284-299` | reproduced | A failed step shows no reason; downloads are not retried (two of three local `.deb` builds stopped). Fix: print the child's stderr; retry as `retry_download.py` does. | No |
| BLD-09 | every SpaceMissionStudio workflow | code reading | Actions pinned by tag (also in the release workflow with write and signing permissions); no Dependabot. Fix: pin by commit SHA; Dependabot for `github-actions`. | No |
| BLD-10 | `compliance/performance.md` | code reading + measured | Measured 2026-10-08 on Python 3.11; today's reference case takes 6.0 s (was 12.1 s). Fix: re-measure with `measure_performance.py --write` each release. | No |
| BLD-11 | `packaging/windows/spacemissionstudio.iss:37` | code reading | "Apps & features" support link goes to upstream Basilisk. Fix: this repository or the internal support channel. | No |
| BLD-12 | `packaging/bundle_python.py` (`prune_unused`) | reproduced | 469 MB `.deb`, 1.66 GB installed; Qt translations, Basilisk `.a` files, bokeh and tornado unused, `.so` copies. Fix: prune after checking imports; measure start-up again. | No |
| BLD-13 | `network.py:174-183` | code reading | `network.log` is never rotated. Fix: rotate at a fixed size. | No |
| BLD-14 | `SpaceMissionStudio/AUDIT.md` | code reading | The October audit's section 6 checks a "3.0.0" that never shipped and calls the Windows installer never run. (SIM also noted the name clash; this report is therefore at `docs/audit/2026-12/AUDIT.md`.) Fix: mark it as the superseded October audit, or move it next to this one. | Yes (the owner decides the file's fate) |
| X-01 | `cli.py` (`gui` takes no file), `.desktop` files (`Exec=... gui`, no `%f`, no `MimeType`), Windows setup script (no association) | reproduced (UX, outside its area) | A scenario cannot be opened from the file manager or with `spacemissionstudio gui my.json`. Fix: accept a file argument; `%f` and a MIME type; a Windows file association. | Yes (new CLI argument and file association) |
| X-02 | the epoch field | reproduced (UX, outside its area) | Each keystroke writes a DEBUG traceback ("check data coverage could not run"), 51 in one session. Fix: check only a parsable epoch, or log without a traceback. | No |
| X-03 | template 22's description | reproduced (UX, outside its area) | Says "drag from real space weather" for a 2030 epoch, where the data is an MSFC prediction (the app does warn). Fix: reword. | Yes (template change, golden files rule) |
| X-04 (HF-O6) | `CLAUDE.md` install section; `tests/conftest.py` | reproduced (SIM, CQ, HF, outside their areas) | Without `kernels-status` (and the Earth orientation, small-body and attenuation fetches CI does) a fresh suite run gives about 300 failures that look like bugs; without `libEGL.so.1` even the non-GUI tests stop with an INTERNALERROR; a clean Linux needs the Qt libraries before the GUI imports. Fix: add the four fetch commands and the apt list to CLAUDE.md and the from-source install notes; a session fixture that fails once with the hint. | No |
| HF-O1 | `scripts/capture_ux_audit.py`, `gui/breakout.py:349` | reproduced | The old screenshot script crashes (`AttributeError: QTreeWidgetItem`); `capture_ui_screens.py` works. Fix: fix or delete the old script. | No |
| HF-O5 | Basilisk `utilities/supportDataTools/dataFetcher.py:45-58` (upstream) | code reading | The NAIF kernels are downloaded without a hash; the app records their SHA-256 in the provenance but does not flag a change. Fix: compare with known hashes in `kernels-status` and warn; report upstream. | No |

## Owner questions (not findings)

The build and security thread raised two questions that no fix thread can
answer. Burki answered both on 2026-12-11 (relayed by the project
coordinator):

| ID | Question | Why it matters | Answer |
|---|---|---|---|
| Q-01 | The repository is public, with 35 public releases, and its README calls the app "an independent personal project"; the brief describes an internal tool for colleagues. Will the app, its scenarios or its device catalogue carry company data? | Decide visibility and distribution before the first internal release. | Answered: this is Burki's personal project built on open-source repositories, so a public repository is fine. No action (recorded in PR #440's description). |
| Q-02 | The installer build prints "redistribution right still open" for the CelesTrak and NASA MSFC space-weather files and the Basilisk gravity, albedo and atmosphere tables it bundles (`docs/legal/DATA_TERMS.md`); the licence gate warns and goes on. | A legal question for an internal distribution. | Answered: ship a bundled data file only where its licence allows redistribution, and leave out anything unclear. Done in F10 (PR #440): no package carries CelesTrak `SW-All.txt` or the MSFC table (wheel, sdist, installers), and the installers also leave out GGM03S, GGM2B, both albedo maps and the three atmosphere tables; the app fetches them on first start with consent (the space weather fetch also gets MSFC's newest table from NASA). The licence gate now fails on `open` data without `waived_by`. Recorded in `docs/legal/DATA_TERMS.md` (D2, D4, D6 decided) and DECISIONS PKG-Q02-1/2. Repo copies stay as test fixtures. |

## Decisions needed

31 findings change a file format, public behaviour or simulation results in
full or in part. The questions, with a recommendation each:

| ID | What to decide | Recommendation |
|---|---|---|
| HF-01 | (a) A distinct CLI exit code for "completed, results affected"? (b) Perigee below the surface, inside Earth, escape: block Run, or ask "Run anyway?" | (a) yes; (b) ask "Run anyway?" in the GUI, and a non-zero `validate` exit for these cases |
| HF-04 | Refuse "6,928"-style ambiguous input? | Yes |
| HF-05 | Add `scenario_matches_editor` to export provenance and the export dialog? | Yes (additive) |
| SIM-01 | Remove euler and rk2 from the GUI list, or warn per integrator? | Warn per integrator, keep them listed. **Decided 2026-12-12 as recommended** (#434) |
| HF-06 | Scenario ID in the scenario file, and match runs by it? | Yes, with a migration for files without one |
| BLD-01 | New layout for added cases' message files; HMAC on pickles? | Layout yes; HMAC later. **Decided 2026-12-12 as recommended** |
| HF-08 | Rewrite an offset epoch to UTC `Z` on leaving the field, or refuse offsets? | Rewrite and show the conversion |
| HF-09 | Wrap mean-element angles to [0°, 360°)? | Yes (golden files change). **Decided 2026-12-12 as recommended** (#436) |
| SIM-05 | Event edges at the midpoint between samples (changes `events.csv`, Contact time)? | Yes. **Decided 2026-12-12 as recommended** (#437) |
| SIM-06 | Restamp eclipse and panel series one step earlier? | Yes. **Decided 2026-12-12 as recommended** (#437) |
| SIM-03 | Mean Sun in J2000 for the LTAN helper? | Yes, and state the convention. **Decided 2026-12-12 as recommended** (#436) |
| SIM-07 | Add a body-equator element frame for non-Earth bodies? | Label now, frame option later. **Decided 2026-12-12 as recommended** (#436) |
| SIM-04 | Split OEM segments at impulsive burns? | Yes. **Decided 2026-12-12 as recommended** (#437) |
| HF-12 | Three warning levels; the status bar counts only two? | Yes |
| HF-10 | Environment differences in the comparison JSON? | Yes (additive) |
| HF-07 | Pinned runs, per-scenario pruning, limits as a setting? | Notice now; pinning yes |
| SIM-02 | Refuse a span outside the planetary ephemeris at validation? | Yes. **Decided 2026-12-12 as recommended** (#434) |
| HF-11 | A visible provenance footer on exported images, on by default? | Yes, with a setting to turn it off |
| HF-13 | Add a geodetic altitude figure? | Label now; figure optional. **Decided 2026-12-12: label only** (#436) |
| HF-14 | One display unit per quantity (ground station altitude in km)? | Yes, fields convert, file unchanged. **Decided 2026-12-13 as recommended** (#441) |
| CQ-05 | The GUI bundle gains `command_summary.csv` and `pipeline.json`? | Yes. **Decided 2026-12-17 as recommended** (Burki; built in #444, merged 2026-12-14) |
| HF-15 | Commented header with frame, t0 and time scale in each CSV? | Yes, if no consumer breaks on `#` lines. **Decided 2026-12-12 as recommended** (#437) |
| SIM-08 | Station access from geodetic elevation? | Yes. **Decided 2026-12-12 as recommended** (#437) |
| SIM-11 | Refuse an inclination outside [0, 180]°, or warn? | Warn. **Decided 2026-12-12 as recommended** (#434) |
| SIM-10 | Effective recording interval in the provenance? | Yes (additive). **Decided 2026-12-12 as recommended** (#434) |
| HF-16 | A new scenario starts with no epoch? | No; list untouched defaults instead. **Decided 2026-12-13 as recommended** (#441) |
| UX-12 | One run-mode selector; rename "Reports" to "Exports"? | Yes. **Decided 2026-12-13 as recommended** (#441) |
| UX-18 | Add budgets to template 23? | Yes. **Decided 2026-12-13 as recommended** (#441) |
| BLD-14 | Mark the October `AUDIT.md` as superseded, or move it? | Move it to `docs/audit/2026-10/` with a pointer. **Decided 2026-12-13 as recommended** (#440) |
| X-01 | `gui <file>` argument and file associations? | Yes. **Decided 2026-12-13 as recommended** (#440; Windows: an Open-with entry, not the default handler) |
| X-03 | Reword template 22's description? | Yes. **Decided 2026-12-13 as recommended** (#441) |

## Proposed Phase 2 grouping

Rules: at most three fix threads at a time, highest severity first, no two
running threads edit the same files. Each thread branches from `develop` (the
default branch), opens one draft PR, adds a test that fails before the fix
where practical, runs the full suite, and updates the Status column here.
Findings that need a decision start only with their undecided parts left
out.

Files that many threads touch only to regenerate (`USER_MANUAL.md` and its
Help copy, the generated `compliance/docs/*`, `CHANGELOG.md`,
`docs/ui/TEST_CHANGES.md`) are regenerated on rebase; the coordinator merges
in order.

| Thread | Findings | Main files | Starts after |
|---|---|---|---|
| **Wave 1** | | | |
| F1 Run state and invalid runs | HF-01, UX-01, HF-05, UX-05, HF-12, UX-10 | `gui/main_window.py`, `gui/run_history_view.py`, `gui/results_overview.py`, `gui/workspace_panels.py`, `engine/run_summary.py`, `engine/scenario_checks.py` (warning classes only), `engine/service.py` (the warning entries only), `cli.py` (exit code, if approved) | now |
| F2 Analysis staleness and number entry | HF-02, HF-03, HF-04 | `gui/lifetime_widget.py`, `gui/design_checks_widget.py`, `gui/budget_widget.py`, `gui/widgets.py`, `gui/plan_widget.py`, `gui/sil_dialog.py`, `gui/scenario_editor.py` (Problems for typed values) | now |
| F3 Windows crash and flaky tests | CQ-01, CQ-07 | `.github/workflows/spacemissionstudio.yml`, `tests/crash_evidence.py`, `tests/timing.py`, the timing tests named in CQ-07, `pyproject.toml` (markers), `CLAUDE.md` (re-run rule), `BACKLOG.md` (K-44). If the crash's cause is in GUI code, agree the files with F1 first. | now (it blocks PR #424) |
| **Wave 2** | | | |
| F4 Monte Carlo pickles | BLD-01 | `engine/monte_carlo.py`, `compliance/docs/security_analysis.md`, `docs/user-manual/` Monte Carlo chapter, tests | any wave 1 thread |
| F5 Plots, exports and epoch | UX-03, HF-11, HF-08, UX-16, UX-06, X-02 | `gui/results_widget.py`, `logging_setup.py`, `gui/feedback.py`, `output_provenance.py`, `gui/webengine_setup.py`, the epoch field in `gui/scenario_editor.py` | F2 (shares `gui/scenario_editor.py`) |
| F6 Validation and integrators | SIM-01, SIM-02, SIM-11, SIM-10 | `schema/scenario.py`, `engine/scenario_checks.py`, `gui/propagation_setup_dialog.py`, `config/parameters.py`, manual dynamics chapter | F1 (shares `engine/scenario_checks.py`) |
| **Wave 3** | | | |
| F7 Run identity, history and Compare | HF-06, HF-07, HF-10, UX-11, UX-17 | `gui/main_window.py`, `gui/scenario_editor.py`, `engine/run_store.py`, `gui/run_history.py`, `engine/run_comparison.py`, the Compare view, the Home page | F1, F5 |
| F8 Angles, frames and the LTAN helper | HF-09, SIM-03, SIM-07, SIM-12, HF-13 | `engine/service.py` (`_mean_elements`, `_orbit_ic_to_rv`), `engine/mean_elements.py`, `engine/orbit_design.py`, `engine/scene3d.py`, `gui/ground_map_widget.py`, `gui/orbit_ic_widget.py`, `engine/run_summary.py` (labels), golden files | F1, F6 |
| F9 Event timing and exported data | SIM-05, SIM-06, SIM-08, SIM-04, HF-15 | `engine/events.py`, `engine/run_summary.py`, `engine/service.py` (recorders, access), `engine/fsw.py`, `engine/ccsds_odm.py`, `engine/results.py`, `plot_categories.py`, golden files | F8 (shares `engine/service.py` and the golden files) |
| **Wave 4** | | | |
| F10 Help, install and packaging | BLD-03, BLD-02, BLD-04, BLD-05, BLD-06, BLD-07, BLD-08, BLD-09, BLD-11, BLD-12, BLD-13, BLD-14, X-01, X-04, HF-O5 | `gui/help_dialog.py`, `packaging/*`, `README.md` files, `docs/getting-started.md`, `docs/developer/README.md`, `CLAUDE.md`, `.github/workflows/*`, `network.py`, `cli.py` (`gui` argument), `tests/conftest.py` | F3 (workflows, `CLAUDE.md`). BLD-03 alone can go early. |
| F11 UI consistency and comfort | HF-14, HF-16, HF-17, HF-18, UX-07, UX-12, UX-13, UX-14, UX-15, UX-18, X-03 | the editors named in HF-14, `gui/startup_fetch_dialog.py`, `gui/app_shell.py`, `gui/theme/qss.py`, the top bar in `gui/main_window.py`, templates 22 and 23 and their golden files | F1, F5, F7 |
| F12 Tests and records | CQ-03, CQ-06, CQ-09, CQ-13, CQ-14, CQ-16, CQ-17, BLD-10, SIM-13, HF-O1 | `tests/` (new tests, `golden_capture.py`), `compliance/tools/metrics.py`, `compliance/metrics.md`, `compliance/performance.md`, `pyproject.toml`, `scripts/capture_ux_audit.py` | F3; CQ-06's new baselines after F8 and F9 |
| F13 Structure refactors | CQ-02, CQ-04, CQ-05, CQ-08, CQ-10, CQ-11, CQ-12, CQ-15 | `engine/service.py`, `schema/scenario.py`, `gui/main_window.py`, `cli.py`, `reproduction.py` and many others | last: after every thread above that edits these files |

Wave 1 covers all three critical findings and four of the eight high
ones. Burki's answers on HF-01, HF-04 and HF-05 shape F1 and F2, so those
three are the first decisions to make.
