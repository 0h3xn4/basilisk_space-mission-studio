# Read the results

How to find what a run produced: plots, events, reports, the time cursor
and the exported files.

## Where things are

| Where | What it shows | Needs a run? |
|---|---|---|
| **Results > Overview** | The shown run's headline figures (click one for how it was computed), and its provenance | Yes |
| **Results > Plots** | A catalog of the run's plots and a grid of up to six, with a readout | Yes |
| **Results > Dashboard** | Pointing mode, power and link at a glance (for a comms-pointing spacecraft) | Yes |
| **Results > Output** | What each `report` command in a Mission Sequence recorded | Yes |
| **Results > Monte Carlo** | The spread of a batch (shown when the scenario has Monte Carlo on or a batch is open) | A batch |
| **Results > Model Analyses** | Disturbance torques, blinding, shading and the other analyses on the 3D model (shown after a run that asked for them; [Analyses built on the 3D model](model-analyses.md#analyses-of-a-run)) | Yes |
| **Timeline** | Passes, eclipses, burns and mode changes, as a timeline and a table | Yes |
| **Results > Compare** | Two or more saved runs: a summary with differences, the inputs that differ, events, plots | Two runs |
| **Run > Run** | What the next run uses, for the mode chosen beside **Run** (single, Monte Carlo or SIL) | No |
| **Run > History** | Every run kept, newest first, with its status, start and duration; **Show everything recorded** opens a run's whole record | Yes |
| **Run > Log** | What the app logged in this session, with every message a toast showed; a failed run opens it | No |
| **Run > End of Life** | Orbital lifetime and deorbit check | No |
| **Budgets > Equipment** | The equipment list, power modes, system modes and power settings, as tables you edit ([Equipment list and power budget](budgets.md)) | No |
| **Budgets > Power** | The power budget per system mode: per item, subsystem and bus, with margins and losses | No |
| **Budgets > Mass** | The mass budget with the equipment list and the AIAA S-120 growth allowances | No |
| **Budgets > Propellant** | Delta-V and propellant budget (until 2.10.0: **Run > Budget**) | No (better after a run) |
| **Run > Design Checks** | The 3D model's fields of view, thrusters and plumes, mass budget and launcher envelope ([Check the design](model-analyses.md#check-the-design-no-run)) | No |
| **Reports > Exports** | Every export the app makes, where it is made, and when this machine last wrote one | No |
| **Reports > Flight Software** | Export the flight software, or run it in the loop | No |
| Right: **Inspector** | The field you are in: its value, accepted range and help | No |
| Right: **Calculation** | How a number was computed: its equation, its inputs with their units and sources; **Show calculation** opens it | No |
| **Scenario > Overview** | What the scenario is set up to do, and warnings before you run | No |
| **Scenario > Assumptions** | Every named parameter with its value, unit and source ([Change a parameter](project-configuration.md)) | No |
| Bottom: **Problems** | What does not validate or looks implausible, by severity, field and object; double-click one to go to its field | No |
| **Reference data** window (status bar, or **Settings > Reference data**) | Every reference data file, its status and where it came from | No |

## Find a plot

1. On **Results > Plots**, type a few letters in **Search plots**, for example
   `altitude` or `rw_speeds`, and press Enter, or click a plot in the
   catalog. Hover an entry to see its code name (for example
   `sat-1.position_N`), which is also its CSV file name.
2. Or click one of the **Suggested** buttons: the series the scenario's
   description points at.
3. Tick more plots to see them together (up to six); **Layout** sets the
   grid, and the plots always fill it: clear a tick and the grid shrinks,
   and a spare cell is taken by the last plot. Zooming one zooms them all.
   The grid is kept for the scenario.
4. **X-axis** switches every plot between elapsed time, the calendar date
   and the orbit number. **Events** draws eclipses, passes and burns
   behind the lines.
5. Point at a plot: the readout under the catalog lists every shown
   value at that moment, with units.

## Compare two runs

Run again after a change, then open **Results > Compare**. The run and the one
before it are ticked; tick others to add them. The oldest ticked run is
the base:

* **Summary**: delta-V, propellant, link margin, battery, passes,
  eclipses, data and more, with a **Δ** column per run.
* **Inputs**: what you changed, old to new.
* **Events**: each kind of event counted, with its total time.
* **Plots**: one series of every ticked run, overlaid.

Every run is saved in `~/.spacemissionstudio/runs` (the newest 20), so
you can compare with a run from an earlier session: opening a scenario
lists its own earlier runs (those of a scenario with the same name).
**Delete run...**
removes one. On **Results > Plots**, **Compare with** draws an earlier run's
curves dashed, and **Input differences...** lists what differs.

![Results > Compare with two runs of template 22, one day and two days long: the summary with a difference column](../images/compare_tab.png)

To save the comparison of two runs as a file:

1. Tick exactly two runs in **Results › Compare**.
2. Click **Export JSON...** (or **File › Export Run Comparison...**).
3. Choose the file.

The file is the one that `spacemissionstudio compare A B --out` writes:
the input differences, each figure with `b - a`, the events and the
provenance of the two runs.

### Reproduce a bundle

A reproduction bundle is a folder that runs a result again. To run one
again on this computer and compare it with its results:

1. Click **Reports › Reproduce a Bundle...** (or **File › Reproduce a
   Bundle...**).
2. Choose the bundle's folder. The app checks `bundle.json` and the
   SHA-256 of each file.
3. If the scenario has script blocks, read their code in the dialog.
   Click **Yes** only if you trust it.
4. Wait for the run. **Cancel Run** (`Esc`) stops it.

You should see **Results › Compare** with the bundle's run and the new
run. Above the tables is the report of `spacemissionstudio reproduce`:

* **REPRODUCED** or **NOT REPRODUCED**, and the largest difference;
* **USED:** the copies of the bundle that the run used;
* **DIFFERS:** what is not the same as on the bundle's computer.

The new run stays in **Run › History**.

On the **Timeline**, the search box (**Ctrl+F**) and the station list
narrow the timeline and the table. Each value has its own column with
its unit, such as "Max elevation [deg]". Select rows and press
**Ctrl+C** to paste them into a spreadsheet; the arrow keys move the
time cursor from event to event. **Show calculation** says how the
selected event was found: the series and rule behind it, and the samples
it starts and ends on.

![The Timeline after a run of template 22: a timeline of the Berlin passes and the eclipses, above a table of every event](../images/events_tab.png)

## Look at one moment

Click a plot, or click on the **Timeline**, to set the **time
cursor**, or press **Alt+Right** in Results. A red line marks it
on every view; the Timeline says what is in progress then, and
**Results > Dashboard** shows the values at that moment. In Results
**Alt+Left**/**Alt+Right** move it a sample (with **Shift**, ten),
**Alt+PgUp**/**Alt+PgDown** to the previous or next event, and
**Alt+Home**/**Alt+End** to the run's start or end (the Time Cursor
commands). **Clear Time Cursor**, at the top of Results and the Timeline
(**Alt+Backspace**), removes it.

## Units

Every axis and number shows its unit. The plots use display units
(**Display units (altitudes in km, °, h)**): altitudes and semi-major
axes in km, angles in degrees, body rates in degrees per second, wheel
speeds in RPM, the elapsed time in hours since t0 (TDB, the simulation's
clock). Position stays in m, velocity and delta-V in m/s. To see the values as the run recorded them, in SI (m, rad,
rad/s, s), as the CSV exports hold them, choose **Settings > Appearance >
Plot units > As recorded**. The Thermal plots' time axis follows the same
choice. The exports are SI either way.

Each line of a plot has its own colour, and the first six colours are
easy to tell apart, also with a colour-vision deficiency. A plot with
more than one line always has a legend, so colour is never the only cue.

## Save what you see

| Button | Writes |
|---|---|
| Results: **Export CSV...** | Every series, in SI units, one `.csv` per series |
| Results: **Save PNG...** / **Save SVG...** | The selected plot (click a plot to select it) |
| Results: **Export all...** | Every shown plot as PNG or SVG, with its data as CSV and `provenance.json` |
| Results: **Export all...** › **Reproduction bundle...** | The shown run as a folder that `spacemissionstudio reproduce` runs again and compares: every series, the provenance, the scenario as run and copies of the files it refers to |
| Results: **Export all...** › **CCSDS ephemeris (OEM)...** | Each spacecraft's trajectory as a CCSDS OEM, for GMAT, STK or another tool ([Exchange orbits with other tools](orbit-files.md#in-the-app)) |
| Timeline: **Export CSV...** | The events shown, in seconds and UTC, one column per measured value |
| Timeline: **Ctrl+C** | The selected rows, as tab-separated text |
| Results > Output: **Export CSV...** | Every report, in SI units |
| Results › Compare: **Export JSON...** | The comparison of two ticked runs, as `compare --out` writes it |

Every export records its provenance: the software versions, the
checksum of every input, and the run's warnings, so you can tell later
exactly what produced it and what it was warned of. A run started from a
saved file with no unsaved edits also records the file's name and the
checksum of its bytes, and what loading it changed if it was written by
an older version.

It also records the values the run used that your file does not give
(`effective_defaults` in `provenance.json`). For example, the attitude
gains worked out from the spacecraft's inertia, a sun sensor's 90 deg
field of view, or a wheel's inertia from Basilisk's catalogue
(`device_parameters`). A `null` there means the engine set nothing and
Basilisk's own value applies.
The Results export writes a `provenance.json` into its folder; the
Timeline and Output exports write `<file>.provenance.json` beside
the CSV; PNG and SVG files carry it inside the image. **Reports > Exports**
lists every export with the view that makes it and when it was last
written.

## From the command line

`spacemissionstudio run scenario.json --out-dir out` writes the same CSV
files, `events.csv` and `provenance.json` into `out/`, and
`scenario_as_run.json`, the scenario as it was run. Add `--oem` for the
CCSDS ephemeris, `--bundle` for a reproduction bundle, `--explain` for how
each headline figure was computed, and `--save` to keep the run for
`spacemissionstudio runs` and `compare`.

**More detail:** User Manual section 7,
[Reading the results](../../USER_MANUAL.md#7-reading-the-results).

---

**Next:** [Use the command line](command-line.md) ·
[Monte Carlo](monte-carlo.md)
