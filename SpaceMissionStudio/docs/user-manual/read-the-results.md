# Read the results

Find what a run made: the plots, the events, the reports, the time
cursor and the exported files.

## Where the results are

| Where | What it shows | Needs a run? |
|---|---|---|
| **Results › Overview** | The headline figures of the shown run (click one to see how it was computed), and its provenance | Yes |
| **Results › Plots** | A catalog of the plots of the run, and a grid of up to six plots, with a readout | Yes |
| **Results › 3D View** | The run in 3D and on a map ([3D View](3d-view.md)) | Yes |
| **Results › Dashboard** | The pointing mode, the power and the link at the time cursor (for a comms-pointing spacecraft) | Yes |
| **Results › Output** | What each `report` command of a Mission Sequence recorded | Yes |
| **Results › Compare** | Two or more saved runs: a summary with the differences, the inputs that differ, the events, the plots | Two runs |
| **Results › Monte Carlo** | The spread of a batch. Shown when the scenario has Monte Carlo on, or a batch is open | A batch |
| **Timeline** | The passes, eclipses, burns and mode changes, as a timeline and a table | Yes |
| **Run › Run** | What the next run uses, for the run mode beside **Run** (**Single run**, **Monte Carlo** or **SIL**) | No |
| **Run › History** | Every kept run, newest first, with its status, start and duration. **Show everything recorded** opens the full record of a run | Yes |
| **Run › Log** | What the app logged in this session, with each message of a notification. A failed run opens it | No |
| **Orbit › Lifetime and disposal** | The orbital lifetime and the deorbit check ([Lifetime](lifetime-and-budget.md)) | No |
| **Spacecraft model › Results** | The surface exposure and the brightness of the 3D model, after a run that asked for them. The other analyses of the 3D model are in the **Attitude**, **Power** and **Comms** areas ([Analyses of a run](model-analyses.md#analyses-of-a-run)) | Yes |
| **Spacecraft model › Design checks** | The fields of view, thrusters and plumes, mass budget and launcher envelope of the 3D model ([Check the design](model-analyses.md#check-the-design-no-run)) | No |
| **Run › Thermal** | The thermal analysis of the last run ([Thermal analysis](thermal.md)), also on **Thermal › Solve** and **Results** | Yes |
| **Run › Plan** | The operations plan ([Operations planning](operations.md)) | No |
| **Spacecraft model › Equipment list** | The equipment list, the power modes, the system modes and the power settings, as tables that you edit ([Equipment list and power budget](budgets.md)) | No |
| **Power › Power budget** | The power budget of each system mode: by item, subsystem and bus, with margins and losses | No |
| **Spacecraft model › Mass budget** | The mass budget with the equipment list and the AIAA S-120 growth allowances | No |
| **Attitude › Pointing budget** | The pointing error budget | No |
| **Orbit › Delta-V and propellant** | The delta-V and propellant budget | No (better after a run) |
| **Orbit › Coverage** | How often each place on the Earth is seen, on a map and by latitude ([See what a constellation covers](orbit-keeping-and-formations.md#see-what-a-constellation-covers)) | Yes |
| **Orbit › Radiation belts** | The flux of the trapped protons and electrons along the orbit, on a map and over time, and their dose behind a shield ([Radiation belts](lifetime-and-budget.md#radiation-belts)) | Yes |
| **Orbit › Orbit knowledge** | How well tracking gives the orbit of the run ([See how well the orbit can be known](orbit-keeping-and-formations.md#see-how-well-the-orbit-can-be-known)) | Yes |
| **Orbit › TLE from a run** | The TLE closest to the run, and how far it is from it ([Get a TLE from a run](orbit-files.md#get-a-tle-from-a-run)) | Yes |
| **Exports › All exports** | Every export of the app, where the app makes it, and when this computer last wrote one | No |
| **Software › Projects** | Export the flight software | No |
| **Software › SIL runs** | The SIL runs of this session and their comparison | Yes |
| **Inspector** (at the right, `Ctrl+I`) | The field that you are in: its value, its allowed range and its help | No |
| **Trace** panel (at the right) | How a number was computed: its equation, and its inputs with units and sources. **Show calculation** opens it | No |
| **Scenario › Overview** | What the scenario does, and the warnings before you run | No |
| **Scenario › Assumptions** | Every named parameter with its value, unit and source ([Change a parameter](project-configuration.md)) | No |
| **Problems** panel (at the bottom, `Ctrl+J`) | What does not validate or looks wrong, by severity, field and object. Double-click a problem to go to its field | No |
| **Reference data** window (**Tools › Reference Data...**) | Every reference data file, its status and its source | No |

## Find a plot

1. Click **Results** on the navigation rail, then the tab **Plots**.
2. Type some letters in **Search plots**, for example `altitude` or
   `rw_speeds`, and press `Enter`. Or click a plot in the catalog.
   Put the pointer on an entry to see its code name, for example
   `sat-1.position_N`. It is also the name of its CSV file.
3. Or click one of the buttons after **Suggested:**.
   They show the series that the description of the scenario names.
4. To show more plots together (up to six), tick them.
   **Layout:** sets the grid. The plots always fill it. When you clear a
   tick, the grid becomes smaller, and the last plot takes a spare cell.
   When you zoom one plot, all of them zoom. The app keeps the grid for
   the scenario.
5. To change the time axis of every plot, use **X-axis:**: the elapsed
   time, the calendar date or the orbit number.
6. To draw events behind the lines, use the buttons after **Events:**:
   **Passes**, **Eclipses**, **Burns**, **Thruster firings**, **Modes**,
   **Downlinks**.
7. Put the pointer on a plot.
   The readout under the catalog lists each shown value at that time,
   with its unit.

## Compare two runs

1. Change the scenario and run it again.
2. Click **Results › Compare**.
   The run and the one before it are ticked. Tick other runs to add
   them. The oldest ticked run is the base.

| Tab | What it shows |
|---|---|
| **Summary** | Delta-V, propellant, link margin, battery, passes, eclipses, data and more, with a **Δ** column for each run |
| **Inputs** | What you changed, old to new |
| **Events** | The number of each kind of event, with its total time |
| **Trajectory** | How far apart each spacecraft is in the two runs: radial, along-track, cross-track and the distance |
| **Plots** | One series of each ticked run, one over the other, or a trajectory difference over time |

The app keeps the newest 20 runs in `~/.spacemissionstudio/runs`
(**Settings › Runs › Saved runs** sets the number). So you can compare with a run of an earlier session. When you open a scenario,
the app lists its earlier runs (the runs of a scenario with the same
name). **Delete run...** removes one.

On **Results › Plots**, **Compare with:** draws the curves of an earlier
run as dashed lines, and **Input differences...** lists what differs.

![Results › Compare with two runs of template 22, one day and two days long: the summary with a difference column](../images/compare_tab.png)

To check a run against another tool or real data:

1. Click **Add ephemeris...** under the list of runs.
2. Choose the CCSDS OEM file.
   You should see how far apart the two are on **Trajectory**.
3. Click **Show plot** to see the difference over time.

To save the comparison of two runs as a file:

1. Tick exactly two runs in **Results › Compare**.
2. Click **Export JSON...** (or **File › Export run comparison...**).
3. Choose the file.

The file is the one that `spacemissionstudio compare A B --out` writes:
the input differences, each figure with `b - a`, the events and the
provenance of the two runs.

### Reproduce a bundle

A reproduction bundle is a folder that runs a result again. To run one
again on this computer and compare it with its results:

1. Click **Exports › Reproduce a bundle...** (or **File › Reproduce a
   Bundle...**).
2. Choose the folder of the bundle.
   The app checks `bundle.json` and the SHA-256 of each file.
3. If the scenario has script blocks, read their code in the dialog.
   Click **Yes** only if you trust it.
4. Wait for the run. **Cancel run** (`Esc`) stops it.

You should see **Results › Compare** with the run of the bundle and the
new run. Above the tables is the report of `spacemissionstudio reproduce`:

| Line | What it tells |
|---|---|
| **REPRODUCED** or **NOT REPRODUCED** | The number of series, and the largest difference or each series that differs |
| **USED:** | A copy of the bundle that the run used |
| **DIFFERS:** | What is not the same as on the computer of the bundle: versions, platform, data files |

The new run stays in **Run › History**.

## Use the Timeline

1. Press `Ctrl+6`, or click **Timeline** on the navigation rail.
2. To find events, type in **Search events (Ctrl+F)**, or choose a
   station.
   The search and the station narrow the timeline and the table.
3. Read the table.
   Each value has its own column with its unit, for example
   "Max elevation [deg]".
4. To copy rows into a spreadsheet, select them and press `Ctrl+C`.
5. To see how the app found an event, select it and click
   **Show calculation**.
   You should see the series and the rule, and the samples where the
   event starts and ends.

The arrow keys move the time cursor from event to event.

![The Timeline after a run of template 22: a timeline of the Berlin passes and the eclipses, above a table of every event](../images/events_tab.png)

## Look at one time

1. To set the time cursor, click a plot or the **Timeline**.
   Or press `Alt+Right` in the **Results** area.
   You should see a red line on each view. The **Timeline** tells what
   happens at that time, and **Results › Dashboard** shows the values.
2. Move the cursor with the keys (**Go › Time Cursor**):

   | Keys | Moves the cursor |
   |---|---|
   | `Alt+Left`, `Alt+Right` | One sample back or on |
   | `Alt+Shift+Left`, `Alt+Shift+Right` | Ten samples back or on |
   | `Alt+PgUp`, `Alt+PgDown` | To the previous or the next event |
   | `Alt+Home`, `Alt+End` | To the start or the end of the run |

3. To remove the cursor, press `Alt+Backspace`, or click
   **Clear time cursor** at the top of the **Results** area or the
   **Timeline**.

## Units

Each axis and each number shows its unit. By default, the plots use
display units (**Display units (altitudes in km, °, h)**):

| Quantity | Display unit |
|---|---|
| Altitudes, semi-major axes | km |
| Angles | deg |
| Body rates | deg/s |
| Wheel speeds | RPM |
| Elapsed time | h since t0 (TDB, the clock of the simulation) |
| Position | m |
| Velocity, delta-V | m/s |

You can see the values as the run recorded them, in SI units (m, rad,
rad/s, s) as in the CSV exports. Go to **Settings › Plots › Plot units**.
Choose **As recorded (SI, as the CSV exports)**. The time axis of the
**Thermal** plots follows the same choice. The exports are in SI units
in all cases.

Each line of a plot has its own colour. The first six colours are easy to
tell apart, also with a colour-vision deficiency. A plot with more than
one line always has a legend, so colour is never the only sign.

## Save what you see

| Where | Button | Writes |
|---|---|---|
| **Results › Plots** | **Export... › Export CSV...** | Every series, in SI units, one `.csv` for each series |
| **Results › Plots** | **Export... › Save PNG...**, **Save SVG...** | The selected plot (click a plot to select it) |
| **Results › Plots** | **Export... › Export all** | Every shown plot as PNG or SVG, with its data as CSV and `provenance.json` |
| **Results › Plots** | **Export... › Export all › Reproduction bundle...** (or **File › Export reproduction bundle...**) | The shown run as a folder that `spacemissionstudio reproduce` runs again and compares: each series, the provenance, the scenario as run and copies of the files that it refers to |
| **Results › Plots** | **Export... › Export all › CCSDS ephemeris (OEM)...** (or **File › Export ephemeris as CCSDS OEM...**) | The trajectory of each spacecraft as a CCSDS OEM, for GMAT, STK or another tool ([Exchange orbits with other tools](orbit-files.md#in-the-app)) |
| **Timeline** | **Export CSV...** | The events shown, in seconds and UTC, one column for each measured value |
| **Timeline** | `Ctrl+C` | The selected rows, as tab-separated text |
| **Results › Output** | **Export CSV...** | Every report, in SI units |
| **Results › Compare** | **Export JSON...** (or **File › Export run comparison...**) | The comparison of two ticked runs, as `compare --out` writes it |

**Exports › All exports** lists every export with the view that makes it,
and when the app last wrote it.

### What each export records

Each export records its provenance: the software versions, the checksum
of each input, and the warnings of the run. So you can tell later what
made it and what it was warned of.

- A run from a saved file without unsaved edits also records the name of
  the file and the checksum of its bytes. If an older version wrote the
  file, it records what loading changed.
- It records the values that the run used and that your file does not
  give (`effective_defaults` in `provenance.json`). Examples are the
  attitude gains from the inertia of the spacecraft and the 90 deg field
  of view of a sun sensor. Another is the inertia of a wheel from the
  Basilisk catalogue (`device_parameters`). A `null` there means
  that the engine set nothing, and the Basilisk value applies.

| Export | Where its provenance is |
|---|---|
| **Results › Plots** exports | `provenance.json` in the folder |
| **Timeline** and **Results › Output** exports | `<file>.provenance.json` beside the CSV |
| PNG and SVG files | In the image, and in a footer under the plot |

An exported PNG or SVG image also has a footer under the plot. The
footer names the scenario and its file, the run and its time in UTC. It
also gives the app and Basilisk versions and the start of the SHA-256 of
the scenario. A slide or an e-mail drops the record inside the file, but
the footer stays with the image. To turn it off, go to **Settings ›
Plots › Exported plots**. For light colours on a white page, or a larger
image, use **Exported colours** and **Exported size** there.

## From the command line

`spacemissionstudio run scenario.json --out-dir out` writes the same CSV
files, `events.csv` and `provenance.json` into `out/`, and
`scenario_as_run.json`: the scenario as the run used it.

| Flag | Adds |
|---|---|
| `--oem` | The CCSDS ephemeris |
| `--bundle` | A reproduction bundle |
| `--explain` | How each headline figure was computed |
| `--save` | Keeps the run for `spacemissionstudio runs` and `compare` |

**More detail:** User Manual chapter 7,
[Read the results](../../USER_MANUAL.md#7-read-the-results).

---

**Next:** [Use the command line](command-line.md) ·
[Monte Carlo](monte-carlo.md)
