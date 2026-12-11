# Human factors audit (Phase 1, area 5)

Read-only audit of SpaceMissionStudio on `develop` at `c48228f` (2026-12-11).
No code was changed. NEPTUNE (parked, #417) and firmware in the loop (#424)
are future work and are not audited here.

## How it was done

- **Built and ran the app** in a Linux container: Python 3.14, Basilisk
  2.12.0, PySide6 6.11.2, Qt offscreen, the support data fetched with
  `spacemissionstudio kernels-status`. The IERS Earth orientation files
  were not installed, so every run carries that warning (as on a fresh
  install).
- **Walked the real tasks**, not the screens: set up a scenario (from a
  template and by editing fields), run it, read the results, compare runs,
  hand the results over (exports, Compare, reproduction).
- **Probes:** ten scripted sessions drove the real `MainWindow` offscreen
  and recorded what a user would see (field text, stored value, banners,
  status chip, Overview cards, listed runs). The probe scripts are in the
  project files (`/mnt/project-files/audit/human-factors-probes/`). Also
  the screenshot harness `scripts/capture_ui_screens.py` (131 screens) and
  the CLI (`validate`, `run`).
- **Code reading** for what probes could not reach.
- **Not done:** no real users were observed, no screen reader was used, and
  no real desktop window manager was used (offscreen Qt only). The
  usability test plan at the end covers what a review cannot.

"Confirmed" says how each finding was checked: **reproduced** (a probe
or a CLI run showed it), or **code reading** only.

### Severity: by the consequence of the human error

| Severity | Meaning |
|---|---|
| **Critical** | The error is likely, the app gives no strong signal, and a wrong result can reach a design decision or report unnoticed. |
| **High** | A wrong input or a misread result is likely; only a careful user notices it. |
| **Medium** | A misreading, lost work or a wrong attribution is possible; the user can usually notice and recover. |
| **Low** | Effort, discomfort, delay; no wrong result follows. |

## Summary

| ID | Severity | Task | The human error it enables |
|---|---|---|---|
| HF-01 | Critical | Run, interpret | A non-physical or cut-short run reads as a normal, green "done" run |
| HF-02 | Critical | Interpret, hand over | An End of Life verdict (5/25-year rule) is read after the design changed |
| HF-03 | High | Set up | A typed out-of-range value is silently stored as a different number |
| HF-04 | High | Set up | A thousands separator is read as a decimal comma (6,928 km → 6.928 km) |
| HF-05 | High | Interpret, hand over | Headline figures on Overview are copied after an edit, with no stale warning |
| HF-06 | High | Compare, hand over | Runs of another study are listed and compared as this scenario's runs |
| HF-07 | Medium | Compare, review | The baseline run is deleted silently by the 20-run limit |
| HF-08 | Medium | Interpret | A plot's "t0 = ... UTC" is wrong by the offset when the epoch has one |
| HF-09 | Medium | Interpret | The same angle is shown in two ranges (RAAN 259.42° in, −100.6° out) |
| HF-10 | Medium | Review, hand over | Compare says "no input differences" for runs that used different data or versions |
| HF-11 | Medium | Hand over | A pasted plot image cannot be traced to its run, scenario or version |
| HF-12 | Medium | Interpret | Routine warnings on every run train users to ignore the warning count |
| HF-13 | Medium | Interpret | "Lowest altitude" read as geodetic altitude (it is above the equatorial radius) |
| HF-14 | Medium | Set up | One quantity in different units on different pages (altitude km/m, rate deg/s/rad/s) |
| HF-15 | Low | Hand over | A CSV sent alone has no frame, epoch or time scale |
| HF-16 | Low | Set up | A forgotten default epoch (2030-01-01) or orbit drives the results |
| HF-17 | Low | All | Run state, frames and Inspector are hidden on small screens |
| HF-18 | Low | Long sessions | Text size is capped at 125 % and needs a restart |

What works well and should be kept: the stale-results banner on most run
views, the Problems panel with jump-to-field, the Trace panel and
provenance, units in every field, the frame shown on the orbit page, the
epoch labelled UTC, templates protected from Save, autosave and crash
recovery, confirmation before deleting a run, Undo after removing a
spacecraft (verified), a categorical palette checked for colour-vision
deficiency, and close blocked while a run is in progress.

## Findings

### HF-01 Critical: a non-physical or cut-short run is reported as a normal "done" run

- **File and line:** `spacemissionstudio/gui/main_window.py:3775-3782`
  (status "done", toast "Run N complete"),
  `spacemissionstudio/gui/run_history_view.py:49` (done = normal tone),
  `spacemissionstudio/gui/results_overview.py` (no card or state for run
  warnings), `spacemissionstudio/engine/scenario_checks.py:463` (perigee
  below the surface is a warning only),
  `spacemissionstudio/engine/service.py:3109-3115` (re-entry is a
  warning in the list).
- **Confirmed:** reproduced. Template 22 with `semi_major_axis_km` 550
  (an altitude typed into the semi-major-axis field): `validate` prints
  "OK" and exits 0; in the GUI the run shows the green chip "Run 2: done
  in 0 s", the toast and status "Run 2 complete: 19 result series", and
  Overview shows four neutral cards (Passes 0, Contact time 0.0 min,
  Eclipses 0, Eclipse time 0.0 min) with no run length card. The
  re-entry warning "re-entered ... at t = 0.00 days -- the run stopped
  there" is one of six warnings and not in the visible rows of Problems.
  Template 01 (no drag) with the same error runs the full day through the
  Earth, warns "later results are not physical", and `spacemissionstudio
  run` exits 0.
- **Affected task:** run the scenario and read the results.
- **Likely human error:** a slip at set-up (altitude for semi-major axis,
  wrong unit, a decaying orbit in a long run), then reading the run as
  valid because everything says "done" and the numbers look plausible
  (zeros, or values up to the stop time).
- **Consequence:** results of a run that stopped early or went through
  the Earth are used in a trade or a report. In a scripted study, the
  exit code 0 lets the batch continue.
- **Proposed fix:** give run warnings a consequence class. A warning that
  makes results invalid or partial (`run.reentry_stopped`,
  `run.reentry_after`, `orbit.perigee_below_surface`, and similar) sets
  the run state to "Done with problems" (caution tone, icon and text),
  shows a persistent banner on every run view ("Results after t = 0.00 d
  are not physical: my-sat re-entered"), adds a caution card to Overview
  ("Run stopped at 0.00 of 1.0 days"), and asks before a run starts when
  an initial perigee is below the surface ("Run anyway?"). The CLI
  returns a distinct exit code for "completed, results affected" (the
  transparency audit's plan item 1c). The exit code is public behaviour:
  owner decision.

### HF-02 Critical: End of Life results stay on screen after the design changes

- **File and line:** `spacemissionstudio/gui/lifetime_widget.py:376-388`
  (`set_scenario` keeps the result), `:427-448` (`_computed_for`, no
  check later); same pattern by code reading in
  `gui/design_checks_widget.py:209-218`; check Propellant
  (`gui/budget_widget.py`), Thermal and Plan in the fix.
- **Confirmed:** reproduced for End of Life: template 22, Compute gives
  "17.3 years", "Re-entry 2047-04-09", "5-year rule: not met", "25-year
  guideline: met". After the semi-major axis is changed from 6928 to
  6578 km (about 200 km altitude), the page still shows the same
  figures and verdicts; no banner, no mark. Design Checks: code reading
  only.
- **Affected task:** interpret and hand over the disposal and design
  checks.
- **Likely human error:** the analyst changes mass, area or orbit, looks
  at End of Life again and reads the old verdict as the new one. Budgets
  refresh by themselves, so the user expects End of Life to do the same.
- **Consequence:** a wrong debris-mitigation verdict (5-year or 25-year)
  goes into a design review or a compliance statement.
- **Proposed fix:** store the scenario hash with each computed analysis;
  when the editor's hash differs, show the stale banner on that page
  ("Computed for an earlier version of the scenario") with
  **Recompute**, set the verdict badges to a neutral "not current" state,
  and mark an export made from a stale result. Or recompute
  automatically (debounced, in the worker) where it is cheap.

### HF-03 High: a typed out-of-range value is silently stored as a different number

- **File and line:** `spacemissionstudio/gui/widgets.py:304-318`
  (`PreciseDoubleSpinBox.validate` returns Intermediate out of range),
  with Qt's default keyboard tracking and "correct to previous value"
  (no `setKeyboardTracking` or `setCorrectionMode` in `gui/`).
- **Confirmed:** reproduced on the orbit page of template 22:
  - Inclination: type `197.59`, press Enter: the field shows 19.0000°,
    the scenario holds 19.0°.
  - Inclination: type `197.59`, move the focus: the field still shows
    "197.59°" (offscreen), the scenario holds 19.0°.
  - RAAN: type `400`: the scenario holds 40.0°.
  - Eccentricity: type `1.2`: the scenario keeps 0.0.
  No error mark, no Problems row, no message. The value kept is the last
  prefix of what was typed that was in range. On a real desktop the
  focus-out text may revert to "19.0000°"; this was not checked.
- **Affected task:** set up a scenario.
- **Likely human error:** a value outside a field's range (an
  inclination past 180°, a longitude-style angle, a larger mass or power
  than the field allows, a typo).
- **Consequence:** the run uses a number the user did not type, and
  nothing says so. Wrong orbit plane, mass or rate goes into the study.
- **Proposed fix:** never commit a partial value: turn keyboard tracking
  off for number fields (commit on Enter or focus-out), and when the
  typed text is out of range keep the text, mark the field as an error
  with the range ("197.59° is outside 0 to 180°"), list it in Problems and
  block Run, as is done for values from a file
  (`scenario_editor.py:1455-1475`).

### HF-04 High: a comma is always read as a decimal point

- **File and line:** `spacemissionstudio/gui/widgets.py:289-296`
  (`_number_part` replaces "," with ".").
- **Confirmed:** reproduced: `6,928` typed into the semi-major axis
  gives 6.928 km.
- **Affected task:** set up a scenario; paste a value from a spreadsheet
  or a document.
- **Likely human error:** a team that writes both "6,928" (English
  thousands) and "6,928" (German decimal) types or pastes one meaning
  and the app reads the other. "1,500 kg" becomes 1.5 kg; "42,164 km"
  becomes 42.164 km.
- **Consequence:** a value off by a factor of 1000. Some are caught later
  (a perigee below the surface), many are not (mass, power, data rate).
- **Proposed fix:** treat a comma followed by exactly three digits and no
  other separator as ambiguous: refuse it with a message that offers
  both readings ("6,928: 6928 or 6.928?"). Accept a single comma
  elsewhere. Show the parsed value with its unit as the user leaves the
  field. Also see O-4 (two widgets follow the system locale instead).

### HF-05 High: no stale warning on Results › Overview, 3D View and Reports › Exports

- **File and line:** `spacemissionstudio/gui/main_window.py:2865-2873`
  (`_apply_stale_banner`: `run_views` leaves out `results_overview`,
  `mission_view_widget`, `exports_page` and the Model Analyses tab).
- **Confirmed:** reproduced: after a run of template 22 and one edit,
  the banner shows on Plots, Dashboard, Output and Compare, and not on
  Overview, 3D View or Reports › Exports. Overview then shows Run length,
  altitudes, passes and eclipses of the old scenario; the only hint is
  "Unsaved changes" in the top bar.
- **Affected task:** interpret the headline figures and export them.
- **Likely human error:** edit, then copy the Overview figures or make a
  calculation report, believing they are current.
- **Consequence:** headline numbers of an earlier design go into a report.
- **Proposed fix:** show the banner on every view that shows a run
  (Overview, 3D View, Model Analyses, Reports › Exports, own windows of
  these views). Mark exports of a run whose scenario differs from the
  editor's (a line in the export dialog, and `"scenario_matches_editor":
  false` in its provenance).

### HF-06 High: runs are matched to a scenario by its name, not its file

- **File and line:** `spacemissionstudio/gui/main_window.py:1266-1274`
  (`_of_open_scenario`, `_listed_runs`);
  `spacemissionstudio/gui/scenario_editor.py:1219-1224` (every new
  scenario is named "new scenario"); `main_window.py:3176-3190` (Save As
  keeps the name, also from a template).
- **Confirmed:** reproduced: template 22 saved as `study_A.json` and run;
  template 22 again, semi-major axis 7000 km, saved as `study_B.json` and
  run. Opening `study_A.json` lists both runs as its own:
  `[('Run 1', 6928.0), ('Run 2', 7000.0)]`. The manual documents the rule
  ("the saved runs of a scenario with the same name").
- **Affected task:** compare runs, review, hand over.
- **Likely human error:** compare "my last two runs" when one belongs to
  another study (or a colleague's copy); after a run, Compare ticks the
  new run and the one before it automatically.
- **Consequence:** a difference is attributed to the wrong change, or a
  result of another study is reported as this one's.
- **Proposed fix:** match runs by the scenario file (path, or better a
  scenario ID written in the file: a file-format change, owner
  decision); show the file of each run in Compare, History and "Compare
  with"; ask for a name on Save As from a template or a new scenario.

### HF-07 Medium: the oldest runs are deleted silently, across all scenarios

- **File and line:** `spacemissionstudio/engine/run_store.py:67-68,
  274-288` (newest 20 runs, 2 GB); `gui/run_history.py:255-264`.
- **Confirmed:** code reading; documented in the manual (section 7). The
  transparency audit listed it ("pruned silently", planned "configurable,
  with notice") and it is still open.
- **Affected task:** compare against a baseline, review a study later.
- **Likely human error:** the analyst keeps a baseline run for
  comparison, then makes 20 runs (in any scenario, or a few Monte Carlo
  cases with Run This Case); the baseline is gone without a word.
- **Consequence:** lost work and a comparison made against the wrong
  run, or not at all.
- **Proposed fix:** let the user keep (pin) runs that are never pruned;
  say what was pruned in a toast and the Log; make the limits a setting;
  prune per scenario.

### HF-08 Medium: an epoch with a UTC offset gives a wrong "t0" on plots

- **File and line:** `spacemissionstudio/gui/results_widget.py:520-526`
  (`_utc_text` drops the offset), `:1307` and `:1581` (subtitles),
  `:1886-1887` (`plot_x_to_elapsed_s` subtracts a naive and an aware time).
- **Confirmed:** reproduced: epoch `2030-01-01T08:30:00+02:00`. The
  engine uses 06:30 UTC (`utc_iso_to_spice_string`), but every plot
  shows "t0 = 2030-01-01 08:30:00 UTC", and a click on an epoch-axis plot
  gives no time (`None`), so the time cursor does not move.
- **Affected task:** read event times from a plot.
- **Likely human error:** an analyst in Berlin types or pastes a local
  time with its offset (allowed by the field); then converts "hours after
  t0" to UTC with the wrong t0.
- **Consequence:** times read off plots are wrong by the offset (one or
  two hours), for example a pass or a burn time put in an operations
  note.
- **Proposed fix:** read the epoch through `schema.epochs.parse_epoch_utc`
  in both places; normalise the epoch field on leaving it to UTC with
  `Z` and show the conversion ("08:30+02:00 = 06:30Z").

### HF-09 Medium: one angle in two ranges (input 0-360°, mean RAAN −180 to 180°)

- **File and line:** `spacemissionstudio/engine/mean_elements.py:143-165`
  (`_wrap_pi`); the osculating series come from Basilisk in 0 to 2π.
- **Confirmed:** reproduced: template 22 has RAAN 259.42°. The CSV of
  the osculating RAAN starts at 4.5277 rad (259.4°); the mean RAAN
  starts at −1.7555 rad (−100.6°). The plot of the mean RAAN, the first
  "Suggested" plot of template 22, has an axis from −100.6 to −99.6°.
- **Affected task:** read and compare orbital elements.
- **Likely human error:** comparing the mean RAAN with the input or with
  the osculating RAAN and seeing a 360° difference, or reading −100° as
  a different plane.
- **Consequence:** confusion and lost time at least; a wrong RAAN in a
  hand-written report or in a constellation phasing check at worst.
- **Proposed fix:** one range for every angle series, the one the inputs
  use (0 to 360°); unwrap continuous angles on plots. This changes output
  series values: owner decision.

### HF-10 Medium: Compare shows only scenario differences

- **File and line:** `spacemissionstudio/engine/run_comparison.py:64-68`
  (`scenario_diff.diff` of the two scenarios only).
- **Confirmed:** code reading. The provenance of each run has the
  versions, the data-file hashes, the space-weather file and the project
  configuration, but the Inputs tab and "Input differences..." do not
  use them.
- **Affected task:** review a colleague's run, reproduce a result,
  explain why a number changed.
- **Likely human error:** two runs of the same scenario differ (a new
  MSFC prediction file, new Earth orientation data, another app or
  Basilisk version, another configuration file), Compare says nothing is
  different, and the reviewer blames numerical noise or their own edit.
- **Consequence:** wrong attribution of a change; a result that cannot be
  reproduced is accepted.
- **Proposed fix:** add "Environment differences" to Compare and to the
  comparison JSON: app and Basilisk versions, each data file whose
  SHA-256 differs, the space-weather file and percentile, the
  configuration file and its hash.

### HF-11 Medium: exported plot images carry their provenance only invisibly

- **File and line:** `spacemissionstudio/output_provenance.py:43-77`
  (PNG `tEXt` chunk, SVG `<metadata>`);
  `spacemissionstudio/gui/results_widget.py:2348-2369`.
- **Confirmed:** code reading; the visible image has the title, "t0 =
  ..." and the axis titles only (screenshots).
- **Affected task:** hand over results in slides, reports, e-mail.
- **Likely human error:** a reader of a slide takes a plot for the
  current design; office tools drop the PNG metadata when the image is
  pasted.
- **Consequence:** a plot cannot be traced to its run, scenario file or
  version; an old or stale plot is presented as current.
- **Proposed fix:** a small visible footer on exported images, on by
  default: scenario name and file, "Run N", run date (UTC), app and
  Basilisk version, the first 8 characters of the scenario hash, and
  "STALE" when HF-05 applies.

### HF-12 Medium: routine warnings on every run hide the important ones

- **File and line:** the run warnings in `engine/service.py` and
  `engine/scenario_checks.py`, shown with one level in the Problems panel
  (`gui/workspace_panels.py`) and counted in the status bar.
- **Confirmed:** reproduced: a normal run of template 22 has 4 warnings
  (Earth orientation without IERS data, twice; MSFC prediction in use),
  the run in HF-01 has 6. All are "Warning" with the same icon; the
  re-entry warning is not in the first visible rows.
- **Affected task:** run and interpret.
- **Likely human error:** habituation: the user learns that "4 warnings"
  is normal and stops reading them.
- **Consequence:** a warning that invalidates results is missed (HF-01).
- **Proposed fix:** three levels: **Note** (a known, accepted
  approximation: no IERS data, a prediction in use), **Warning**, and
  **Results affected**. Sort by level; count only Warnings and Results
  affected in the status bar; say once per session or per installation
  what a Note means, and offer to download the IERS data.

### HF-13 Medium: "Lowest altitude" is above the equatorial radius, and the card does not say so

- **File and line:** `spacemissionstudio/engine/run_summary.py:388-398`.
- **Confirmed:** code reading and the Overview screenshot ("Lowest
  altitude 542.2 km" for a 6928 km circular orbit). The trace and the
  manual say "above the equatorial radius"; the card does not.
- **Affected task:** read the altitude for drag, imaging or a
  requirement check.
- **Likely human error:** reading it as geodetic altitude, which is up to
  about 21 km higher over the poles for the same radius.
- **Consequence:** an altitude figure in a report that is off by up to
  21 km from what the reader assumes.
- **Proposed fix:** label the cards "above equatorial radius", or add
  geodetic altitude (WGS-84) and label both.

### HF-14 Medium: one quantity, different units on different pages

- **File and line:** ground station altitude in m
  (`gui/ground_station_editor.py:101`) and observers in m
  (`gui/model_analyses_editor.py:47`), spacecraft altitudes in km; rates
  in deg/s (`gui/solar_array_editor.py:43`) and rad/s with a Basilisk
  name in the label ("commanded spin rate about sHatBdyCmd [rad/s]",
  `gui/spacecraft_editor.py:158`); durations in s, min, h and days
  (Duration [days] for the run, [s] for activities, [min] on the Timeline,
  [h] on plots, s in CSV).
- **Confirmed:** code reading.
- **Affected task:** set up, and compare numbers between views.
- **Likely human error:** a value typed in the unit used on the previous
  page (deg/s into a rad/s field gives a rate 57 times too high).
- **Consequence:** a wrong rate or altitude; time spent converting.
- **Proposed fix:** one display unit per quantity (altitude km, angle
  deg, rate deg/s) with the suffix in the field; Basilisk parameter names
  in the tooltip only.

### HF-15 Low: a CSV sent alone has no frame, epoch or time scale

- **File and line:** the CSV writer of `engine/results.py` (header
  `time_s,x_m,y_m,z_m`); `plot_categories.py:101` names the frame "ECI"
  where the orbit page says "EME2000 (SPICE J2000)".
- **Confirmed:** reproduced (CSV header of `my-sat.position_N.csv`).
  `provenance.json` beside the CSV has the facts.
- **Affected task:** hand over data to another tool or a colleague.
- **Likely human error:** a colleague who gets one CSV takes `time_s` as
  UTC seconds, or the frame as Earth-fixed.
- **Consequence:** a wrong frame or epoch in the next tool.
- **Proposed fix:** one frame name everywhere (EME2000); write the frame,
  t0 (UTC) and "TDB seconds since t0" into the CSV, for example as a
  commented header. This changes an output file format: owner decision.

### HF-16 Low: defaults that look like real inputs

- **File and line:** `spacemissionstudio/gui/scenario_editor.py:331,
  1219-1224` (epoch 2030-01-01T00:00:00 in every new scenario).
- **Confirmed:** code reading.
- **Affected task:** set up a new scenario.
- **Likely human error:** the user never sets the epoch, so eclipses,
  beta angle, space weather and lifetime are for 1 January 2030.
- **Consequence:** results for the wrong season or solar activity.
- **Proposed fix:** list untouched key defaults (epoch, duration, orbit)
  in Scenario › Overview "to check"; or start a new scenario with an
  empty epoch that must be set.

### HF-17 Low: state is cut off or hidden on small screens

- **Confirmed:** reproduced in the 1280 x 720 screenshot: the top bar
  cuts "from templat..." and drops the run state; the Inspector is hidden
  below 1440 px; the frames show in the status bar only with "All
  Details" (manual, section 3).
- **Affected task:** all, on a laptop or a shared screen.
- **Likely human error:** not noticing which run is shown or that it is
  stale.
- **Consequence:** small; it adds to HF-05.
- **Proposed fix:** give the run state priority in the top bar over the
  source file; keep the frames entry visible.

### HF-18 Low: text size

- **Confirmed:** code reading and manual: UI scale 90 to 125 %, from the
  next start; body text 13 px, tables 12 px, captions 11 px.
- **Affected task:** long sessions, small screens, users with reduced
  vision.
- **Proposed fix:** scale up to 200 % and apply it at once.

## Found outside this area

| ID | Area | What | Confirmed |
|---|---|---|---|
| O-1 | Code quality | `scripts/capture_ux_audit.py` crashes: `main_window.show_view` → `breakout.detached_at` (`gui/breakout.py:349`) gets an object without `parentWidget()` (`AttributeError: QTreeWidgetItem`). The current harness `capture_ui_screens.py` works. | reproduced |
| O-2 | Simulation correctness | `spacemissionstudio run` exits 0 for a run that re-entered at t = 0 or whose results are "not physical" (see HF-01). `validate` prints "OK" for a perigee 5828 km below the surface. | reproduced |
| O-3 | Simulation correctness | The time-cursor click on an epoch axis fails for an epoch with an offset (HF-08): TypeError caught, returns None. | reproduced |
| O-4 | GUI | `gui/plan_widget.py:311-319` and `gui/sil_dialog.py` use a plain `QDoubleSpinBox`, which follows the system locale (a German desktop shows and wants "0,50"), unlike every other number field. | code reading |
| O-5 | Build and data | Basilisk's data fetcher downloads the NAIF kernels without a hash (`Basilisk/utilities/supportDataTools/dataFetcher.py:45-58`, upstream). The app records their SHA-256 in the provenance, so a change is visible there but not flagged. | code reading |
| O-6 | Build | A clean container needs `libegl1` and the other Qt libraries before the GUI imports; the error is `ImportError: libEGL.so.1`. Worth a line in the Linux install notes if the installer does not bring them. | reproduced |

## Usability test with real users

A review cannot replace watching people use the tool. A short test
before the first release:

- **Participants:** 5 to 6 mission analysts and systems engineers who
  know orbital mechanics and have not used the app; at least one who
  works on a laptop screen and one with a German keyboard and locale.
- **Set-up:** the installer build on the participants' own machines, a
  fresh profile, 60 minutes each, think-aloud, screen and audio
  recorded, one moderator and one note-taker.
- **Tasks** (with a written brief, as from a project lead):
  1. Make a 550 km, 10:30 LTAN Sun-synchronous satellite with a given
     mass and area, epoch from the brief, and run one day. (HF-01, 03,
     04, 14, 16)
  2. Tell me the number of passes over Berlin and the time of the first
     one in UTC. (HF-08, 13, 15)
  3. Will it meet the 25-year rule? Now change the area and tell me
     again. (HF-02)
  4. Change the orbit and give me the new headline figures for a slide,
     with one plot. (HF-05, 11)
  5. Compare with the first run and say what changed and why. (HF-06,
     09, 10)
  6. Interruption: after task 3, the moderator interrupts for 5 minutes,
     then asks the participant to continue where they were. (state
     visibility, HF-05, HF-17)
  7. Hand over: send the scenario and results to a colleague (a second
     participant) who must reproduce the passes figure. (HF-10, 11, 15)
- **Measures:** task success and errors (wrong value reported, wrong run
  compared, stale figure used), time on task, whether and when each
  error was noticed, the warnings read, SUS or a short questionnaire at
  the end.
- **Seeded checks:** one brief value given with a comma and one out of
  range; one brief epoch given in local time.
- **Output:** the errors observed, ranked by consequence as above, and
  which findings of this audit they confirm or refute.
