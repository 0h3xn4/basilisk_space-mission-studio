# SpaceMissionStudio User Manual

This manual tells you how to use the SpaceMissionStudio app. You do not
need to write code. You do not need to know spacecraft engineering
first. The names in this manual are the names that the app shows.

| You want to | Read |
|---|---|
| Install SpaceMissionStudio on Linux or Windows | [Getting started](docs/getting-started.md) |
| Do one task, step by step | [How-to guides](docs/user-manual/README.md) |
| Find where a feature is in the app | [Feature access](docs/reference/feature-access.md) |
| Know how a number is computed | [Models and methods](docs/models/README.md) |
| See all documents | [Documentation index](docs/README.md) |
| Use the app from Python scripts | [`examples/`](examples/README.md) and [The Python API](docs/api.md) |
| Know what the app can do and how it is verified | [Capabilities and verification](docs/reference/capabilities.md) |
| Know why a feature or a fix is as it is | [`HISTORY.md`](HISTORY.md) |

This manual is about the installed app. In the app, click **Help** on
the navigation rail, or press `F1`, to read it.

## Contents

1. [What is SpaceMissionStudio?](#1-what-is-spacemissionstudio)
2. [Installing it](#2-installing-it)
3. [Starting the app](#3-starting-the-app)
4. [Your first simulation, in five minutes](#4-your-first-simulation-in-five-minutes)
5. [Customize a template](#5-customize-a-template)
6. [The Scenario area](#6-the-scenario-area)
7. [Reading the results](#7-reading-the-results)
8. [Saving your work](#8-saving-your-work)
9. [3D visualization](#9-3d-visualization)
10. [Monte Carlo: running many variations at once](#10-monte-carlo-running-many-variations-at-once)
11. [Common questions and problems](#11-common-questions-and-problems)
12. [A short glossary](#12-a-short-glossary)
13. [Where to go next](#13-where-to-go-next)

---

## 1. What is SpaceMissionStudio?

SpaceMissionStudio is a desktop app that plans and simulates space
missions. It answers questions such as these:

- Which orbit does this satellite need?
- How much propellant keeps a satellite over one point of the Earth?
- How does the pointing change when the spacecraft has other sensors?

You make a **scenario**: one or more spacecraft, their orbits, and as
an option their sensors, actuators and ground stations. Then you click
**Run**. The app gives the trajectories, the propellant used, the
pointing accuracy, the ground-station passes and more.

Each number comes from [Basilisk](https://avslab.github.io/basilisk/),
an astrodynamics simulation framework of the Autonomous Vehicle Systems
(AVS) Lab of the University of Colorado Boulder. SpaceMissionStudio is
a graphical front end on Basilisk. You do not write code, and you do not
use Basilisk directly.

You do not have to be an expert in orbital mechanics. Start with the
templates ([section 4](#4-your-first-simulation-in-five-minutes)): open
one, run it and look at the result. Then build a scenario of your own.

SpaceMissionStudio is an independent personal project. It is not
affiliated with or endorsed by the organisations that its documentation
names. Examples are NASA, ESA, the AVS Lab of the University of Colorado
Boulder, CNES and The Qt Company. SpaceMissionStudio is free of charge
and comes without warranty (Articles 7 and 8 of the EUPL-1.2). Check
its results independently before you use them for a real mission.

### How the pieces fit together

All the work is in one **scenario**: one `.json` file that describes
the mission. **Run** makes results from that description.

```
Scenario (one .json file)
 |- Epoch and simulation mode ... when it starts; orbit only, or orbit + attitude
 |- Environment ................. planet, gravity detail, Sun/Moon, atmosphere, duration
 |- Spacecraft (one or more)
 |   |- Orbit ................... where it starts: orbital elements, position/velocity or a TLE
 |   |- Mass and shape .......... mass, inertia, drag and sunlight areas (or flat plates)
 |   |- Hardware ................ sensors, wheels, torque rods, thrusters, tank, battery, radio
 |   |- 3D model (optional) ..... parts, mass properties, equipment, stowed configuration
 |   '- Control ................. pointing mode, station keeping, formation keeping
 |- Ground stations ............. where on Earth, lowest usable elevation, receiver
 |- Mission sequence (optional) . coast, burn, report, step by step
 |- Operations (optional) ....... targets, activities, requests, scheduler
 '- Monte Carlo (optional) ...... which values vary between runs, and by how much
          |
          |  Run: Basilisk computes the physics
          v
Results: a plot of every quantity, a timeline of events, mission reports,
         a dashboard, CSV export, a 3D view of the run
```

Where you edit each piece, and the template that shows it best:

| Piece | Where you edit it | Templates |
|---|---|---|
| Simulation mode, epoch | **Scenario › General** | 01 (orbit only), 06 (attitude) |
| Gravity, Sun and Moon, atmosphere, duration | **Scenario › Environment** | 02, 18, 42, 45 |
| The orbit and mass of a spacecraft | **Scenario › Spacecraft ›** (name) **› Orbit / mass** | 01, 22, 39 |
| Sensors and actuators | **Scenario › Spacecraft ›** (name) **› Sensors / actuators** | 07, 12, 13, 14, 41, 47 |
| Where it points | **Scenario › Spacecraft ›** (name) **› Attitude control** | 06, 15, 19, 41 |
| Power, thrusters, radio | **Scenario › Spacecraft ›** (name) **› Power / propulsion / link budget** | 07, 17, 18, 19, 40 |
| Instruments, memory, downlink | **Power / propulsion / link budget**, group **Data handling** | 26 |
| 3D model, equipment, design checks | **Scenario › Spacecraft ›** (name) **› 3D model**, or **Tools › 3D Model...** | 28, 32, 43 |
| Equipment list, system modes, power, mass and pointing budgets | The **Budgets** area (`Ctrl+5`) | 38 |
| Ground stations | **Scenario › Ground stations ›** (name) | 19, 22 |
| Mission sequence | **Scenario › Mission sequence** | 08, 16, 23, 46 |
| Monte Carlo | **Scenario › Monte Carlo** | 09, 25, 37, 44 |
| Operations planning: targets, activities, requests, scheduler | **Scenario › Operations** and its pages | 35, 36 |
| Results | The **Results** and **Timeline** areas ([section 7](#7-reading-the-results)) | all |

**Orbit only or full attitude?**

| Simulation mode | What it simulates | Use it for |
|---|---|---|
| **Orbit only** | Where each spacecraft goes. Fast | Orbits, drag, station keeping, formations, ground passes |
| **Full attitude** | Also which way each spacecraft points. It needs a small time step and runs slower | Sensors, wheels, torque rods, pointing modes, flat-plate shapes, power from a Sun-facing panel |

Start with **Orbit only**. Change to **Full attitude** when you need the
pointing.

## 2. Installing it

If the app is already installed on your computer, go to
[section 3](#3-starting-the-app).

| System | How to install |
|---|---|
| Linux | Double-click the `.deb` file, or type `sudo apt install ./spacemissionstudio_<version>_amd64.deb` in a terminal. Then find **SpaceMissionStudio** in the application menu |
| Windows 10 or 11 | Run `spacemissionstudio-<version>-setup.exe`. It installs for your user only, without administrator rights. Then start **SpaceMissionStudio** from the Start menu |

The files are on the
[releases page](https://github.com/0h3xn4/basilisk_space-mission-studio/releases).
The newest release is 2.17.0.

The installers contain all that the app needs:

- their own Python (3.14);
- the Basilisk simulation engine (2.12.0);
- the reference data: planet positions, leap seconds, the gravity fields
  of the Earth and Mars, the magnetic field of the Earth, and the Earth
  orientation.

The computer does not need Python or an internet connection. The app
works offline from the start.

To install without an installer, or from the source code, read
[Getting started](docs/getting-started.md). It gives the commands, a
check that the installation works, and what to do when it does not. An
installation from source needs Python 3.14.

## 3. Starting the app

| You installed it | Start it |
|---|---|
| With an installer or the install script | Open **SpaceMissionStudio** from the application menu (the Start menu on Windows) |
| From source | In a terminal in the project folder, type `spacemissionstudio gui` (or `python3 -m spacemissionstudio.gui.app`) |

The window opens on **Home**, with no scenario open. The app does not
open the scenario of the last session again. On **Home**, start with
one of these:

- **New blank scenario**;
- **Open a scenario file...**;
- a scenario of the **Recent scenarios** list;
- a template.

While no scenario is open:

- the title says "no scenario open";
- the areas **Scenario**, **Run**, **Results**, **Timeline** and
  **Reports** show "No scenario is open", with **New Scenario**,
  **Open...** and **Go to Home**;
- the commands that need a scenario (**Save**, **Run**, the exports) are
  not available;
- **Settings** and **Help** work as usual.

The window keeps its size, position and panels from the last session.

If the app did not close correctly the last time, it first offers to
restore the unsaved changes of the scenario. The app saves them every
30 s while you edit. **Open** restores and opens that scenario.
**Discard** starts on **Home** as usual.

**Reference data at the start.** Each time the app starts, the card
**Fetch or update reference data?** is at the top of **Home**. It offers
to check for newer reference data: support data, space weather and
Earth orientation.

1. Tick the data that you want.
2. Click **Fetch now**.
   The download runs while you work. A note at the bottom right tells
   what changed when it is done.

**Not now** hides the card and downloads nothing. To download later,
use **Settings › Reference data**.

![Home: the navigation rail on the left; Start from scratch, Open and the recent scenarios; the template cards in groups by category, with the category list and the filter above them; template 22 selected and its description on the right](docs/images/load_scenario_tab.png)

### The parts of the window

| Part | Where | What it does |
|---|---|---|
| Navigation rail | Left edge | The buttons of the areas (`Ctrl+1` to `Ctrl+7`). **Settings** and **Help** are at the bottom. The last button shows the areas as icons only, or with their names |
| Top bar | Top, under the menu bar | The scenario name and its state, **Undo**, **Redo**, **Save**, **Run** with the run mode, and **Search...** (the command palette) |
| Menu bar | Top edge | **File**, **Edit**, **View**, **Go**, **Run**, **Tools**, **Help** |
| **Inspector** panel | Right (`Ctrl+I`) | The field that you are in: its value, the range that it accepts and its help |
| **Calculation** panel | A tab beside the **Inspector** | How a computed number was found (**View › Calculation**) |
| **Problems** panel | Bottom (`Ctrl+J`) | The errors and warnings of the scenario and of the run shown |
| Status bar | Bottom edge | The run in progress, the problem count, the Basilisk version, the reference data and the frames |

In this manual, a path such as **Budgets › Propellant** is an area of
the navigation rail and its page. When the window is too short for the
area names, the navigation rail shows only the icons. Put the pointer
on an icon to see its name.

### The areas

| Area | Keys | What it holds |
|---|---|---|
| **Home** | `Ctrl+1` | Start a scenario: **New blank scenario**, **Open a scenario file...**, **Recent scenarios**, and a card for each template ([Home](#home)) |
| **Scenario** | `Ctrl+2` | The scenario tree and the page of the node that you select; **Form** and **JSON**; **3D Model**; **Change History** ([section 6](#6-the-scenario-area)) |
| **Run** | `Ctrl+3` | **Run**, the run mode, **Cancel Run**, **Open Monte Carlo Results** and **Check Reference Data**; the tabs **Run**, **End of Life**, **Design Checks**, **Thermal**, **Plan**, **History** and **Log** ([The Run area](#the-run-area)) |
| **Results** | `Ctrl+4` | The run shown: **Overview**, **Plots**, **3D View**, **Dashboard**, **Output**, **Compare**; also **Model Analyses** and **Monte Carlo** when the run has them ([section 7](#7-reading-the-results)) |
| **Budgets** | `Ctrl+5` | The budgets of a spacecraft, without a run: **Equipment**, **Power**, **Mass**, **Pointing**, **Propellant** ([The Budgets area](#the-budgets-area)) |
| **Timeline** | `Ctrl+6` | The events of the run: passes, eclipses, burns, modes ([The Timeline area](#the-timeline-area)) |
| **Reports** | `Ctrl+7` | **Exports** (each file that the app writes) and **Flight Software**; **Reproduce a Bundle** ([The Reports area](#the-reports-area)) |
| **Settings** | `Ctrl+,` | **Appearance**, **Reference data**, **Network**, **Change history**, **Layout**, **Keyboard**, **About** ([Settings](#settings)) |
| **Help** | `F1` | This manual |

Each area has its title at the top, with its commands beside it. When
there is no space for their names, the commands show only their icons.
Put the pointer on an icon to see its name.

### The Run area

The top of the **Run** area has **Run**, the run mode (**Single**,
**Monte Carlo**, **SIL**), **Cancel Run**, **Open Monte Carlo Results**
and **Check Reference Data**. Its tabs:

| Tab | What it holds |
|---|---|
| **Run** | What the next run uses, for the run mode that you chose. A single run: **Live plot** and **Show in 3D View while running** with its pace. A Monte Carlo batch: the archive folder. A SIL run: the spacecraft and the program. Each change applies at once |
| **End of Life** | The lifetime, the deorbit and the re-entry estimates ([section 11](#11-common-questions-and-problems)) |
| **Design Checks** | The checks of the 3D model ([Analyses built on the 3D model](#analyses-built-on-the-3d-model)) |
| **Thermal** | The thermal solution of the last run ([Thermal analysis](#thermal-analysis)) |
| **Plan** | The operations plan ([Operations planning](#operations-planning)) |
| **History** | Each run of the scenario: its status, mode, start, duration and whether it is saved ([The run history](#the-run-history)) |
| **Log** | The messages of this session: each start and end of a run, its warnings and where it is saved |

The **Log** uses a fixed-width font. You can filter it by level and by
text, and **Copy** copies it. A failed run opens the **Log** at its
warnings and errors. The progress of a run is in the status bar, not in
the **Log**. **Open log file** opens the log file, which keeps every
line.

### The Budgets area

The **Budgets** area gives the budgets of a spacecraft without a run.
With more than one spacecraft, select the spacecraft at the top.

| Tab | What it gives |
|---|---|
| **Equipment** | The equipment list, the power modes, the system modes and the power settings, in tables |
| **Power** | The power budget of each system mode |
| **Mass** | The mass budget |
| **Pointing** | The pointing error budget ([The pointing error budget](#the-pointing-error-budget)) |
| **Propellant** | The delta-V and propellant budget ([section 11](#11-common-questions-and-problems)) |

**Run › Budget** in the menu bar also opens **Budgets › Propellant**.
Read [Equipment list and power budget](docs/user-manual/budgets.md) for
the steps.

### The Reports area

**Reports** has two tabs:

- **Exports**: a table of each file that the app writes.
- **Flight Software**: export the attitude flight software and fly it
  in the loop ([Exporting the flight software](#exporting-the-flight-software)).

**Reproduce a Bundle**, at the top, runs a reproduction bundle again
and compares the two runs ([Reproduce a bundle](#reproduce-a-bundle)).

The **Exports** table lists these files:

- plot data (CSV) and plot images (PNG, SVG, **Export all...**);
- the reproduction bundle;
- the events and the mission output;
- the Monte Carlo runs table and the batch report;
- the lifetime estimate, the propellant budget and the re-entry estimate;
- the design checks, the model analyses and the thermal analysis;
- the operations plan, the operations products and the plan robustness
  batch;
- the flight-software project and the SIL report;
- the 3D model, the CCSDS orbit files (the starting orbits and the
  ephemeris) and the run comparison (JSON).

Each row gives these items:

| Column | What it gives |
|---|---|
| **Export** | The name of the file |
| **Last written [UTC]** | When this computer last wrote one (put the pointer on it for the path) |
| **Format** | The file format |
| **Made in** | The view and the button that make it |
| **Default destination** | Where it goes when you do not choose |
| **Provenance** | The record written with it: the versions, the run or the SHA-256 of the scenario, and the time |

Double-click a row, or select it and press `Enter`, to open the view
that makes the file. A long entry goes on a second line. A text that is
too long for its column ends in "…": put the pointer on it to read all
of it.

### Settings

| Section | What it holds |
|---|---|
| **Appearance** | **Theme**, **UI scale**, **Reduce motion**, **Plot units** (below) |
| **Reference data** | The reference data files; **Reference Data...** opens the **Reference data** window ([The Reference data window](#the-reference-data-window)) |
| **Network** | **Work offline: no downloads**, the hosts that each download can contact, and **Open the network log** ([Network use and offline mode](docs/reference/network.md)) |
| **Change history** | **Author**: the name that each save writes in the change history. Empty: your user name |
| **Layout** | Check boxes for the menu bar, the **Inspector** and **Problems** panels, all the details of the status bar and the navigation rail as icons only; **Reset Layout** |
| **Keyboard** | Each shortcut, by category. `Ctrl+C` copies the rows that you select |
| **About** | The version and the licence; **Third-Party Licences...** shows the EUPL-1.2 text and the licences of each component of the package |

The settings of **Appearance**:

| Setting | Values |
|---|---|
| **Theme** | **System** (light or dark, as your desktop is; the default), **Light** or **Dark**. A new theme applies at once to every open view. **View › Theme** gives the same choice |
| **UI scale** | 90, 100, 110 or 125 %, from the next start. The environment variable `QT_SCALE_FACTOR` sets the scale when it is set |
| **Reduce motion** | Notifications come and go without a fade |
| **Plot units** | **Display units (altitudes in km, °, h)**, the default, or **As recorded** |

**Plot units** applies to the plots, the run comparison and the time
axis of the thermal plots:

| Plot units | Units |
|---|---|
| **Display units (altitudes in km, °, h)** | Altitudes, semi-major axes and distances in km; angles in degrees; body rates in °/s; wheel speeds in RPM; elapsed time in hours. Position stays in m, velocity and delta-V in m/s |
| **As recorded** | The values and units that the run recorded: SI (m, rad, rad/s), elapsed time in seconds |

The exports are always in SI units.

On **Network**, **Work offline: no downloads** stops all downloads. It
is locked, with the reason, when your administrator or the environment
variable `SPACEMISSIONSTUDIO_OFFLINE` sets it.

### The menu bar

The menu bar holds every command. A menu item shows its shortcut. It is
not available when its command is not available.

| Menu | Items (shortcut) |
|---|---|
| **File** | **New Scenario** (`Ctrl+N`), **Open...** (`Ctrl+O`), **Open Recent**, **Save** (`Ctrl+S`), **Save As...** (`Ctrl+Shift+S`), **Change History...**, **Export Orbits as CCSDS...**, **Export Ephemeris as CCSDS OEM...**, **Export Reproduction Bundle...**, **Export Run Comparison...**, **Reproduce a Bundle...**, **Quit** |
| **Edit** | **Undo** (`Ctrl+Z`), **Redo** (`Ctrl+Shift+Z` on Linux, `Ctrl+Y` on Windows), **Settings...** (`Ctrl+,`) |
| **View** | **Inspector** (`Ctrl+I`), **Calculation**, **Problems** (`Ctrl+J`), **Explain**, **Own Windows** ([below](#open-a-view-in-its-own-window)), **3D View** (**Show Globe**, **Show Map**, **Show Globe and Map**), **Menu Bar**, **Status Bar: All Details**, **Navigation: Icons Only**, **Theme: System**, **Theme: Light**, **Theme: Dark**, **Reset Layout**, **Command Palette...** (`Ctrl+K`) |
| **Go** | **Go to Home** to **Go to Reports** (`Ctrl+1` to `Ctrl+7`); **Time Cursor** ([The time cursor](#the-time-cursor)) |
| **Run** | **Run** (`Ctrl+R`), **Cancel Run** (`Esc`), **Run Mode** (**Single run**, **Monte Carlo**, **SIL (flight software in the loop)**), **Live plot**, **End of Life**, **Budget**, **Design Checks**, **Thermal**, **Plan**, **Open Monte Carlo Results...**, **Run This Case** (`Ctrl+Shift+R`) |
| **Tools** | **3D Model...**, **Flight Software**, **Scenario**, **Budgets**, **Pointing Budget**, **Link Budget at a Geometry...**, **Check a CCSDS File...**, **Reference Data...**, **Check Reference Data**, **Space-Weather File of the Run** |
| **Help** | **User Manual** (`F1`), **Keyboard Shortcuts** (`Ctrl+/`), **Third-Party Licences...**, **About SpaceMissionStudio** |

The three submenus of **Tools**:

| Submenu | Items (shortcut) |
|---|---|
| **Scenario** | **Add Spacecraft**, **New Spacecraft from Template...**, **Generate Walker Constellation...**, **Generate Phasing Formation...**, **Generate ROE Formation...**, **Add Ground Station**, **Add Operations Section**, **Add Activity Type**, **Add Target**, **Add Request**, **Add What-if Event** |
| **Budgets** | **Add Equipment Item** (`Ctrl+Shift+N`), **Remove Equipment Item** (`Ctrl+Del`), **Copy as CSV** (`Ctrl+Shift+C`) |
| **Pointing Budget** | **Add Pointing Budget**, **Add Pointing Requirement** (`Ctrl+Shift+E`), **Remove Pointing Requirement**, **Add Pointing Contributor** (`Ctrl+Shift+T`), **Remove Pointing Contributor**, **Add Scenario Sensors to Pointing Budget** |

Each command of **Tools › Scenario** shows its page and does what the
button on that page does.

**About SpaceMissionStudio** is a small window with the version, the
Basilisk version and the licence. It has buttons for the third-party
licences and for this manual.

**View › Menu Bar** hides the menu bar. The window keeps this choice.
The shortcuts and the command palette still work. To show the menu bar
again, use **Settings › Layout** or the command palette ("menu bar").

### The command palette

The command palette finds each command. Press `Ctrl+K`, or click
**Search...** in the top bar. Then type a part of the name, for example
"save as", "budget" or the name of a spacecraft. The palette also finds
these items:

- each area, page, panel and section of **Settings** ("Go to ›");
- each template;
- each export ("Export ›"): it opens the view that makes the export;
- each series of the run shown;
- the spacecraft and ground stations of the scenario.

Use the arrow keys to select an entry, and `Enter` to run it. Each row
shows its shortcut at the right. A command that cannot run now is grey,
with the reason under its name, for example "No run is going.".

[Feature access](docs/reference/feature-access.md) gives the place in
the app of each feature.

### Fields and lists

- **A field shows its unit after the number:** "550.0 km", "97.59°",
  "1.000 m²". A field without a unit is a plain number, for example a
  coefficient or a fraction.
- This manual and the messages of the app name a field with its unit in
  brackets: "Dry mass [kg]", as the scenario file does.
- When you type a number, only the number changes. The unit stays.
- An optional group (for example **Station keeping**, **Power budget**)
  shows only its title while it is off. Tick it to see and set its
  fields.
- **A drop-down list** opens below its field. It shows 12 rows or fewer,
  with a scroll bar.
- A list of 12 entries or more has a **Type to filter** field at its
  top. Type while the list is open: only the entries that contain the
  text stay. The first entry is selected. The arrow keys move, `Enter`
  selects and `Esc` closes.

### The panels

**The Inspector panel** (`Ctrl+I`) shows the field that you are in: its
value, the range that it accepts and its help. A button or a tab shows
nothing there. A new window narrower than 1440 px, or on a narrower
screen, opens without the **Inspector**, to give the space to the page.
`Ctrl+I` shows it.

**The Problems panel** (`Ctrl+J`) is a table of the problems:

- the fields that are not valid;
- the values that do not look correct;
- the warnings of the run shown in **Results**.

It is the only place that writes out a warning. The top bar and the
status bar only count them.

| Column | What it gives |
|---|---|
| **Severity** | An icon and the word: error or warning |
| **ID** | The field that the problem is about |
| **Object** | The scenario, the environment, a spacecraft, a ground station, the mission sequence, or the run of a run warning |
| **Message** | What is wrong |

The errors come first. The warnings stay in the list while there is an
error. Click a column heading to sort by that column. `Ctrl+C` copies
the selected rows.

To go to the field of a problem:

1. Double-click the row, or select it and press `Enter`.
   The field opens on its page in the **Scenario** area, or in the 3D
   model editor. The problem is named at the top and under the field.

Put the pointer on a warning to see its rule. The rule tells what it
is and what it found against its limit. It also tells why it is
important, how to correct it and how to override it. The rule also names the parameter that sets the limit.
An error past one of the limits of the scenario file shows its rule in
the same way. Examples are a run longer than 10 years, more than 1000
spacecraft, or a name longer than 64 characters
([The scenario file's limits](docs/models/scenario-limits.md)).

A new window opens without the **Problems** panel. An edit that makes
the scenario not valid opens it, and so does a run that cannot start. A
warning, or a problem of a file that you open, only adds to the count in
the status bar and the top bar. Click the count to open the panel.

**The Calculation panel** shows how a computed number was found. It is a
tab beside the **Inspector**. These open it:

- the button **Show calculation**. It is on **Budgets › Propellant**,
  **Run › End of Life**, **Results › Dashboard** (beside the link budget)
  and the **Timeline**. The **Link Budget at a Geometry** window has it
  too;
- a card of **Results › Overview**.

It gives the result, the equation and the standard that the equation
comes from. Then it gives each input and each intermediate value with
its unit and its source:

| Source | What it is |
|---|---|
| `scenario:` | A field of the scenario |
| `parameter:` | A named parameter, at the value in effect |
| `constant:` | A physical constant |
| `last run:` | A series of the last run |
| `computed:` | A value computed on the way |

An input that is also a computed number has an **Open** button to its
own calculation. **Back** goes back. **Copy** copies the calculation as
text, as the `--explain` option of the command line prints it. A new
window opens without this panel.

**Panels in general.** `Ctrl+I` and `Ctrl+J` show and hide their panel.
A panel that they show gets the keyboard focus. The title bar of each
panel has two buttons:

- **Float** puts the panel in a window of its own. The button then reads
  **Dock** and puts the panel back.
- **Close** hides the panel.

`Tab` goes to these buttons and `Space` pushes them. To move a panel,
drag it by its title. **Settings › Layout › Reset Layout** puts all
panels back as a new window has them. The app keeps the layout (the
panels, the navigation rail, the dividers) for each scenario file. When
you open the file again, its layout comes back. A file without a layout
keeps the layout on the screen.

### The top bar and the status bar

**The top bar** is under the menu bar. On its left, it shows:

- the name of the scenario;
- its state, with an icon: "Unsaved changes", "Unchanged", "Saved" or
  "Not saved yet";
- where it came from: "from template 22", or the file name;
- when it last ran, how the run ended and how long it took;
- under that, where you are: "Scenario › Spacecraft › sat-1".

Put the pointer on the line to read all of it when it is cut. On its
right, the top bar has these items:

- the number of problems, while the scenario has problems (a click opens
  the **Problems** panel);
- **Undo** and **Redo**;
- **Save**;
- **Run** with its run mode. **Run** is the one blue button. It is grey
  when no run can start: no scenario open, an error in the scenario, or
  a run in progress. Put the pointer on it to read why;
- **Search...**, the command palette.

The app numbers the runs of a session: "Run 2, 12:19". The top bar, the
provenance line of the plots and the traces of a comparison use these
names.

**The status bar** is at the bottom edge. While a run goes on, it shows:

- what the run does: "Propagating: day 0.4 of 1";
- a progress bar, the time so far and an estimate of the time left;
- **Cancel** (`Esc`).

When no run goes on, a tag tells how the last run ended. Examples are
**No run yet**, **Run 2: done in 6 s**, **Failed** and **Run 2:
cancelled**. While a
scenario is open, the status bar shows its problems ("1 error · 2
warnings", or "No problems"). Click the count to open the **Problems**
panel. With no scenario open, the tag and the problems are not shown.

A message that names a file shows the file name. A longer message is cut
in the middle, so that its end stays in view. Put the pointer on the
status bar to read all of it.

The status bar always shows these items:

- the Basilisk version, with "(not qualified)" when it is not the
  verified 2.12.0;
- the reference data: "all OK", or how many files need attention (click
  it to open the **Reference data** window);
- the date to which the Earth orientation data is high accuracy;
- the frames that runs use: EME2000 for orbits and results, ITRF93 or
  IAU_EARTH for ground stations, UTC for dates.

**View › Status Bar: All Details** shows each entry of the status bar.

### Notes and messages

When a run ends, a note at the bottom right tells you, for example "Run
2 complete in 6 s: 4 passes, 15 eclipses". A note is in the work area,
above the status bar and beside or above the panels. It moves up so that
it covers no button or field. When you click the note, the click goes
to what is under it.

A run that cannot start (for example, Monte Carlo is off) or that fails
tells why in a note and in the status bar. It then opens the place where
you correct the cause. This is the field in the **Problems** panel, the
Monte Carlo page, or the **Log** at its errors. The message stays in the
**Log**. Message boxes are only for questions, for example "replace this
file?".

### Home

**Home** is where you start. Its first choice, **Start from scratch**
(**New blank scenario**), does what **File › New Scenario** (`Ctrl+N`)
does. It opens an empty mission with a guide on its page
([Building your own scenario, step by step](#building-your-own-scenario-step-by-step)).

**Recent scenarios** lists the last 10 scenario files that you opened
or saved, newest first.

- A template opens as an unsaved scenario. It is in the list after you
  save it (`Ctrl+S` asks where). Its card stays on **Home**.
- `Enter` or a double-click opens an entry. Put the pointer on it to see
  its folder.
- A file that was moved or deleted shows **(missing)** with a warning
  icon.
- `Delete` removes the selected entry from the list. The file stays
  where it is. **Clear** empties the list.

**The template cards** are in groups by category, in this order:

1. **Getting started**
2. **Orbits and orbit keeping**
3. **Maneuvers and Mission Sequence**
4. **Attitude and control**
5. **Power, communications and data**
6. **Spacecraft model, thermal and budgets**
7. **Operations planning**
8. **Uncertainty (Monte Carlo)**
9. **Deep space and navigation**

Each group has a heading with one line about its templates. The
templates in a group go from simple to advanced. The numbers in the
names only identify the templates; they are not an order. The count
beside **Templates** is the number of templates (47). While a filter
hides some, it says "6 of 47".

Each card gives these items. All of them come from the template file:

- the attitude mode (**Orbit only**, or **Full attitude** with its
  pointing mode) and the number of spacecraft;
- the central body and the orbit: the altitude, the inclination, and
  "Sun-synchronous" when the orbit is Sun-synchronous. An orbit that is
  not circular shows the altitudes of its lowest and highest points;
- the first sentence of the description of the template.

Two filters above the cards make the list shorter. A card must pass the
two filters:

- the category list: **All categories**, or one category;
- **Filter templates**: each word that you type must be in the card, for
  example "monte carlo", "formation", "mars".

When no template passes, **Home** tells you, with **Show all
templates**. That button clears the two filters.

**Select a card.** Click a card to select it. The selected card has an
accent edge. Its full description is on the right, with **Open
template** and **Customize and open...**.

| Do this | The result |
|---|---|
| **Open template**, a double-click on the card, or `Enter` | The template opens as it is |
| **Customize and open...** | A dialog asks for the key settings of the template first. The result opens as a new, unsaved scenario ([section 5](#5-customize-a-template)) |

The keyboard goes to the cards with `Tab`. The arrow keys move between
the cards. `Up` and `Down` move one row on the screen, also into the
next or the previous group. `Enter` opens a card. The headings are not
`Tab` stops.

### Open a view in its own window

Three large views can open in a window of their own, beside the main
window or on a second screen:

- **Results › 3D View**;
- **Run › Thermal**;
- the **Budgets** area.

The 2D map of the 3D View can also go to its own window
([section 9](#the-2d-map)).

To open a view in its own window:

1. Show the view.
2. Press `Ctrl+Shift+D`, or click **Open in Own Window** at the right end
   of the bar of the view. For **Budgets**, the button is at the right of
   its tabs.

**View › Own Windows** has the same commands:

- **Open in Own Window** (`Ctrl+Shift+D`): the view shown;
- **Open 3D View in Own Window**;
- **Open Thermal in Own Window**;
- **Open Budgets in Own Window**;
- **Open Map in Own Window**.

The command palette (`Ctrl+K`, type "own window") has them too.

- It is the same view, not a copy. It keeps its run, its camera, its
  playback, its tables and the text that you typed. A run shown live
  continues in the window.
- In the main window, the tab of the view says "3D View is in its own
  window", with **Bring Back** and **Show Window**.
- To put the view back, press `Ctrl+Shift+D` in its window. You can also
  click **Bring Back** in the main window or on the bar of the view, or
  close the window.
- The window keeps its size and position for the next time. When that
  position was on a screen that is not there now, the window opens over
  the main window. On Wayland the desktop chooses the position; the app
  keeps only the size.
- The window has the same theme. The main shortcuts work there too:
  `Ctrl+K`, `Ctrl+S`, `Ctrl+R`, `Esc` (**Cancel Run**) and, for
  **Budgets**, the keys of the budgets.
- Each view starts in the main window. When you close the scenario, and
  when you quit, each view goes back.
- **Budgets** in its own window counts as shown. The app computes it
  after each edit, and **Remove Equipment Item** and **Copy as CSV** act
  on it. Its **Spacecraft** list goes with it.

| Keys | What they do |
|---|---|
| `Ctrl+Shift+D` | Open the view shown in its own window; in that window, put it back |
| `Ctrl+K` | The command palette, over the window that you are in |

## 4. Your first simulation, in five minutes

1. **Select a template.** On **Home**, click a template card once.
   Its description is on the right. It tells what the template shows
   and what to look at.
   "01 - Two-body circular orbit", in the group **Getting started**, is
   the simplest case: one satellite, one orbit, nothing else. It is a
   good first choice.
2. Click **Open template**, or press `Enter` on the card, or
   double-click it.
   The **General** page of the mission opens. Its name is in the
   **Name** field at the top.
3. Click **Run** in the top bar, or press `Ctrl+R`.
   The run mode beside **Run** is **Single run**. The status bar shows
   what the run does ("Propagating: day 0.40 of 1"). It also shows the
   progress, the time so far and the time left. **Cancel** (`Esc`) stops
   the run. This run takes some seconds.
4. When the run ends, the **Results** area opens on **Plots**. Click a
   plot in the list on the left, for example the position of a
   spacecraft.
   The plot opens. Tick more plots to see them side by side. Put the
   pointer on a plot to read its values.
5. To keep the data, click **Export CSV...**.
   The app saves each quantity as a `.csv` file, which a spreadsheet can
   open.

That is the full loop: **select, open, run, read the results.** All the
other features of the app start from this loop. Run some more
templates. Their descriptions and the
[template catalog](spacemissionstudio/scenarios/templates/README.md)
tell what each one teaches.

**Nothing happened when you clicked Run?** Read
[section 11](#11-common-questions-and-problems). The usual cause is that
Basilisk, the simulation engine, is not installed. The app tells you
when this is the cause.

The how-to page [Run a template](docs/user-manual/run-a-template.md)
gives the same steps.

### Which template next?

Each template shows one idea. **Home** and the
[template catalog](spacemissionstudio/scenarios/templates/README.md)
put them in categories, each from simple to advanced. Work down a
category, or select the template that you need:

| Category | Templates, simple to advanced | What you learn |
|---|---|---|
| Getting started | 22, 23, 01, 02 | A realistic satellite with drag and a ground station; a complete small satellite with hardware, a radio link and a Mission Sequence; an ideal orbit; what the shape of the Earth, the Sun and the Moon do to it |
| Orbits and orbit keeping | 39, 42, 45, 18, 03, 40, 04, 05, 24, 29 | An orbit from a TLE or a state vector; drag from a tabular atmosphere, and the lifetime; the Sun at the 95th percentile in a run longer than 104 days; station keeping against drag (low orbit) and drift (geostationary); continuous low thrust; a Walker constellation; a formation held by two different control laws; a passively safe formation in relative orbital elements |
| Maneuvers and Mission Sequence | 08, 16, 46 | Mission Sequences: an impulsive burn, a Lambert transfer; assignments, a loop, a check and a script block |
| Attitude and control | 06, 07, 41, 15, 10, 11, 17, 12, 13, 14, 47, 21 | Attitude control, ideal and with real hardware; velocity pointing with a magnetometer and navigation errors; pointing at the Moon; gravity-gradient torque; thrusters for pointing and the propellant that they use; momentum unloading with thrusters or torque rods; Sun acquisition with sun sensors; sensor faults; surface torques from a facet model |
| Power, communications and data | 19, 26 | Power and a radio link together; data from the instrument to the ground |
| Spacecraft model, thermal and budgets | 28, 43, 32, 38, 27, 20, 33, 34 | A 3D model and the mass properties from its parts; cylinders, spheres and an imported mesh; mounted equipment, with fields of view, a plume and the mass budget; an equipment list with the power, mass, pointing and propellant budgets; flexible wings that swing in a turn; thermal sensors; a thermal model in hot, cold and safe-mode cases; flexible arrays in the thermal model |
| Operations planning | 35, 36 | A week of planned operations: targets, passes and calibrations scheduled against the battery, the memory and a contact budget, flown and checked in the simulation; three spacecraft that share two stations |
| Uncertainty (Monte Carlo) | 09, 25, 37, 44 | Monte Carlo batches: mass, orbit insertion, drag; requirements, statistics and sensitivity; attitude, inertia, body rate, SRP and density |
| Deep space and navigation | 30, 31 | An orbit around Mars estimated from camera images of the planet; a flight around the asteroid Eros with the gravity of its shape, and navigation from its landmarks |

**Do you start a mission of your own?**

1. Open template **22** or **23**.
   Template 22 is a realistic satellite, orbit only. Template 23 is a
   complete small satellite with hardware, a radio link and a Mission
   Sequence.
2. Click **File › Save As...** (`Ctrl+Shift+S`) and give a new name.
3. Change it one step at a time ([section 6](#6-the-scenario-area)).

## 5. Customize a template

Use the Customize dialog when a template is almost what you want. For
example, you want a lower orbit or a heavier satellite.

![The Customize dialog for template 22: its key settings first, every other setting below, with a section list and a filter on the left](docs/images/customize_wizard.png)

1. On **Home**, select the card of the template.
2. Click **Customize and open...** in its description on the right.
   The dialog **Customize:** (name) opens. It shows each setting of the
   template, with the current values. The most important settings are
   under **Key settings** at the top. The other settings follow, by
   spacecraft and by topic.
3. To go to a section, click it in the list on the left. To find a
   setting, type a part of its name in the filter box, for example
   "drag" or "duration".
4. Change the settings.
5. Click **Open in editor**.
   The result opens in the **Scenario** area as a new, unsaved scenario,
   ready to run.

The app never changes the template file. You can always start again from
a clean copy. The how-to page
[Customize a template](docs/user-manual/customize-a-template.md) has
the same steps.

## 6. The Scenario area

You can use SpaceMissionStudio without knowing each field. Most users
start from a template ([section 4](#4-your-first-simulation-in-five-minutes))
or the Customize dialog ([section 5](#5-customize-a-template)). This
section is for a scenario of your own, and for the meaning of a field.

![The scenario tree with template 22 loaded and its Scenario page open](docs/images/scenario_editor_tab.png)

### The scenario tree

The **Scenario** area has the scenario tree on the left. Select a node
to edit its page. An edit applies while you type. **Edit › Undo**
(`Ctrl+Z`) cancels it. When a value is not valid, the app marks the
field and lists the problem in the **Problems** panel. The scenario
cannot run until you correct it.

The nodes, top to bottom:

| Node | What it holds |
|---|---|
| **Overview** | Explain: what the scenario does, and the checks before a run ([Explain: the scenario before a run](#explain-the-scenario-before-a-run)) |
| **General** | The name, the **Simulation mode**, the **Epoch**, the **Build your mission** guide and the **Description** |
| **Environment** | The central body, the gravity, the other bodies, the integrator, the duration, the atmosphere and the space weather |
| **Spacecraft** | The list of spacecraft, and a node for each spacecraft with a node for each part of its page |
| **Ground stations** | The list of ground stations, and a node for each station |
| **Mission sequence** | An optional list of commands, step by step |
| **Operations** | Only while the scenario has an operations section ([Operations planning](#operations-planning)) |
| **Monte Carlo** | The batch: runs, dispersions, requirements ([section 10](#10-monte-carlo-running-many-variations-at-once)) |
| **Assumptions** | The rules and margins of the analyses, and the project configuration file |

A node with problems shows how many after its name. The number is red
when one of the problems is an error, and yellow when all are warnings.
Put the pointer on the node to see how many of each there are.

At the top of the area:

- **Form** and **JSON** change between the pages and the scenario as
  text ([The JSON page](#the-json-page)).
- **3D Model** opens the 3D model editor for a spacecraft
  ([A 3D model of the spacecraft](#a-3d-model-of-the-spacecraft)).
- **Change History** shows what each save changed
  ([section 8](#8-saving-your-work)).

There is no message line at the bottom of the area. A field with an
error is marked, with the message under it. The **Problems** panel
lists each problem, and the top bar and the status bar count them. A
message names a field as its form does, after its section:

> my-sat: Station keeping: Reboost thrust [N] must be > 0

The command line and the **Log** give the same message with the name of the
field in the scenario file (`station_keeping.thrust_n`).

A value in a file can be outside the range of its field. An example is a
station 12 000 m high, where the field goes to 9000 m. The app keeps the
value: it does not cut it to the range.

The field shows the nearest
value that it accepts and is marked. The **Problems** panel tells which
value the scenario keeps. When you change the field, the new value
replaces it. The app checks the fields of a spacecraft when you first
open its page.

### General

| Field | What it is |
|---|---|
| **Name** | The name of the mission |
| **Simulation mode** | **Full attitude** for sensors, actuators and pointing control; **Orbit only** for trajectories only. A blank scenario starts in **Orbit only** |
| **Epoch** | The calendar date and time (UTC) at which the simulation starts |
| **Build your mission** | The guide: the steps to a first run, and what else the app does ([Building your own scenario, step by step](#building-your-own-scenario-step-by-step)) |
| **Description** | Free text |

### Environment

The **Environment** page holds these settings:

- the central body;
- how detailed its gravity is: spherical harmonics for the Earth (to
  degree 180) and for Mars (to degree 80);
- the gravity of other bodies (third bodies): the Sun, the Moon and
  others;
- the numerical integrator and the dynamics step;
- the duration of the run;
- the atmosphere for drag, and the space weather.

| **Atmosphere model** | What it is |
|---|---|
| NRLMSISE-00 | The model with real space weather |
| Exponential | A simple exponential density |
| **Tabular** | A published profile that Basilisk supplies (**Atmosphere table**): the US Standard Atmosphere 1976 to 86 km, Earth-GRAM 2016 to 200 km, NRLMSISE-00 to 499.5 km. Above the top of the table there is no drag |

Template 42 flies the tabular model and compares it with the others
([Environment data](docs/models/environment-and-data.md)).

**The space-weather file the run reads** is under the space-weather
fields. It shows the file before you run:

- the file and its days: the days of the run and 10 days on each side;
- the data file that it comes from, and the days of that file;
- the MSFC prediction, when the run needs it;
- the notes about the data, for example a forecast and its percentile.

It is the file that `spacemissionstudio spaceweather-resolve` names. The
app finds it again when you change the source, a file, the solar
activity, the duration or the epoch. When a run cannot read its space
weather, the sheet tells why. **Tools › Space-Weather File of the Run**
opens it.

**Duration with a Mission Sequence.** The steps of a Mission Sequence
decide how long the run is. A note under **Duration [days]** then tells how
long, for example "58 min + 2 event or condition stops". **Overview**
shows the same.

**The integrator and the step.**

- The rkf45 and rkf78 integrators change their step inside each
  dynamics step, to a relative error of 1e-10. The provenance of the run
  records this value. A project configuration can change it
  (`dynamics.integrator_relative_tolerance`).
- Euler and RK2 use fixed steps.
- Keep the dynamics step at 60 s or less. Above that, the orbit is less
  accurate with each integrator. A one-day test orbit was 11 m wrong at
  300 s and 8.6 km wrong at 1800 s. Explain tells you.

**Random seed** (default 0). The noise of each sensor, the navigation
error and the random faults use their own seeds. The app makes each
seed from this one and the name of the device, so no two devices have
the same noise. The same seed gives the same run. Change it to get
another sample of the noise. The provenance of the run lists each seed.

### Spacecraft

The **Spacecraft** node holds the list of spacecraft. Each spacecraft
has a node under it, with a node for each part of its page:

| Page | What it holds |
|---|---|
| **Orbit / mass** | The orbit, the mass, the inertia, the drag and sunlight areas, **Surface facets**, **Flexible solar arrays** |
| **Sensors / actuators** | The sensors and actuators, and their faults (**Full attitude** only) |
| **Attitude control** | The pointing mode (FSW mode) and **Navigation error** (**Full attitude** only) |
| **Power / propulsion / link budget** | Power, thrusters and tank, the RF link and antenna pattern, **Data handling**, station keeping and formation control, optical and landmark navigation |
| **3D model** | The 3D model, **Model analyses**, **Thermal model** |
| **Budget (AD10)** | The inputs of the delta-V and propellant budget ([section 11](#11-common-questions-and-problems)) |

The buttons of the list:

| Button | What it does |
|---|---|
| **Edit** (or a double-click) | Goes to the node of the spacecraft |
| **Add** | Adds a spacecraft with the default values and opens its node. **Remove** or **Undo** takes it back |
| **New from template...** | Adds a complete spacecraft from a preset of 100 to 500 kg, and opens its node |
| **Generate Walker constellation...** | Adds a Walker constellation. It can hold the spacing of each plane (**Hold each plane's spacing**) |
| **Generate phasing formation...** | Adds a follower that holds its distance from a chief ([Formation control laws](#formation-control-laws)) |
| **Generate ROE formation...** | Adds a follower on a formation in relative orbital elements ([Formations in relative orbital elements](#formations-in-relative-orbital-elements)) |

The commands of **Tools › Scenario** do the same.

**Sensors / actuators.** Select a device in a list to edit it in the form
under the list. **Add** adds a device of the first kind with the values
of its template. When you change its **Kind**, the form shows the
parameters of that kind. An edit applies while you type, when it is
valid. An edit that is not valid (for example a name that is already in
use) does not apply, and the form tells why.

**The orbit.** You can give the orbit in one of three forms:

| Form | What you give |
|---|---|
| Classical orbital elements | Semi-major axis, eccentricity, inclination, RAAN, argument of periapsis, true anomaly |
| Cartesian | Position and velocity |
| TLE | A two-line element set, the format in which tracked satellites are published |

When you change the form, the app asks first:

- **Convert and switch** keeps the same orbit. It shows the values
  before and after. Basilisk's `orbitalMotion` converts them at the
  scenario epoch.
- **Use the page's values** uses the values that the other page already
  has.

The app never makes a TLE from the other forms: a TLE holds SGP4 mean
elements fitted to tracking data. Template 39 flies one orbit of each
form. **Import CCSDS OPM/OMM...** sets the orbit from an orbit file that
another tool or an operator wrote
([Exchange orbits with other tools](docs/user-manual/orbit-files.md)).

**Surface facets** on **Orbit / mass** describes the spacecraft as flat
plates. **Box + solar array...** adds a bus and an array. The drag and the
solar pressure then change with the attitude. A plate that is not
centred adds a torque that the wheels must absorb (template 21).

The how-to page [Attitude and hardware](docs/user-manual/attitude-and-hardware.md)
tells how to add sensors, actuators and a pointing mode.

### Ground stations

Ground stations are optional. A ground station gives the contact windows
of each spacecraft and the link margin. Each station is a node with its
own page: its name, latitude, longitude and lowest usable elevation.
**Add** adds a station and opens its page.

### Mission sequence

The Mission Sequence is an optional list of commands, for example coast
for a time, do a burn, record a report. Use it for a mission that is not
only "propagate for N days". The how-to page
[Mission Sequence](docs/user-manual/mission-sequence.md) tells how to
write one.

- Each step reads as a sentence, with the icon of its kind: "Propagate
  until sat-1's next pass over berlin-gs starts".
- Select a step to edit it in the form beside the list (under the list
  in a narrow window). An edit applies while you type.
- **Add step** adds a step after the selected step. **Add inside** adds
  a step inside an `if` or a `while`.
- To move a step, drag it (also into an `if` or a `while`). You can also
  use **Move up** and **Move down** (`Alt+Up`, `Alt+Down`).
- Clear the tick of a step to leave it out of the run. The app still
  checks it for problems. A sequence with all steps cleared runs for the
  set duration, as a scenario without a sequence.
- A step with a problem is red, with the problem above its form.

**Propagate** stops after a duration, at an epoch, or at an event. The
events are periapsis, apoapsis, and the start or end of the next pass
over a ground station (`pass_start`, `pass_end`). A `pass_start` that starts during a
pass waits for the next pass. **Overview** lists the first pass of each
station and how long it lasts.

The steps decide how long the run is. But the app loads the space
weather for the **Duration [days]** and 10 days after it. It also checks
the Earth orientation files for the run. A sequence that goes further stops
with a message that tells where. It does not continue on held values.
Set the **Duration [days]** to cover the full sequence.

A `maneuver` or `lambert_transfer` burn is an instant change of velocity
only. It uses no propellant, and the mass does not change. For the
propellant, use **Budgets › Propellant**
([section 11](#11-common-questions-and-problems)), or a tank with
station keeping or constant thrust (continuous low thrust in the orbit
frame; template 40).

### Operations

The **Operations** node is in the tree only while the scenario has an
operations section. Its page holds the planning horizon and the
geometry. Under it, there is a page for each of these parts:

- **Activity types**, **Targets**, **Requests**;
- **Station planning**, **Spacecraft planning**;
- **Scheduler**, **What-if events**, **Verification**.

Read [Operations planning](#operations-planning).

### Assumptions

The **Assumptions** page lists the rules and margins that the analyses
use. Each has its value in effect, its unit and its source. It also
names the project configuration file of the scenario.

| Button | What it does |
|---|---|
| **Choose...** | Uses a configuration file that you have |
| **New...** | Writes a file that lists each parameter (as comments) |
| **Remove** | Removes the file from the scenario |
| **Set** | Gives the selected parameter a value. The app checks the value and writes it in the file, on its own line, so the comments of the file stay |
| **Reset to default** | Puts the default value back |
| **Changed values only** | Lists only the changed values. Changed values are bold in the list |

Select a parameter to see what it controls and the values that it
accepts. Read [Change a parameter](docs/user-manual/project-configuration.md).

The page also names the installed plugins (your organization's own
parameters, checks and models), under the file field. It names the
plugins that could not load too. Read
[Add your own models and rules](docs/user-manual/plugins.md).

### The JSON page

**JSON**, at the top of the area, shows the scenario as text, as the
app saves it. You can edit the text there.

- An edit applies to the pages 0.5 s after you stop typing. The app
  checks it as it checks a file that you open.
- An edit on a page shows in the text.
- Text that is not JSON (for example a missing comma) does not apply.
  The app marks its line, and the banner tells where and what is wrong.
  The count of errors is on **JSON**.
- While the text is not valid, the scenario cannot run or be saved. Do
  one of these: correct the text, click **Discard** (the text of the
  scenario comes back), or open another scenario.
- **Form** applies an edit that waits. It does not change to the form
  while the text is not valid.

The text has colours for keys, text values, numbers and `true`,
`false`, `null`. It has line numbers. The line of the cursor is shaded,
and the bracket that matches the bracket at the cursor is bold.

Each problem of the **Problems** panel is also marked in the text, at
its value or key:

- a red wavy line for an error, amber for a warning;
- a dot of the same colour beside the line number.

Put the pointer on the mark to read the message. Or put the cursor on
it: the message then shows under the text ("At the cursor: ...").
`F8` goes to the next problem, `Shift+F8` to the previous one. A problem
of the scenario as a whole has no place in the text: it is only in the
**Problems** panel. `Enter` keeps the indentation of the line, and adds
two spaces after `{` or `[`.

![Template 22 on the JSON page with "dry_mass_kg" misspelt: the key underlined in red with a dot beside line 33, and under the text "At the cursor: 'dry_mas_kg' is not a field of SpacecraftConfig; did you mean 'dry_mass_kg'? (Ctrl+. offers fixes)"](docs/images/json_page.png)

**Completion.** Inside a key or a text value, or anywhere with
`Ctrl+Space`, a list shows what you can type there:

- the fields that the object can still have, each with its default,
  selected so that you can type over it;
- the choices of a field that takes one of some values (the `type` of an
  orbit, the `kind` of a sensor);
- the names that a field refers to: a ground station, a spacecraft, a
  part of the 3D model;
- `true` or `false`.

`Enter` or `Tab` inserts the selected entry. `Esc` closes the list. The
tooltip of each entry describes the field.

When the cursor is on a key, the line under the text describes its
field. It gives the type, the default and the meaning, with the unit. Put the
pointer on the key, or press `Ctrl+Shift+Space`, to read all of it.

Inside the `params` of a device, the list gives the parameters that its
form has for its `kind`. For a wheel, these are `u_max`, `Js`, the
`rw_type` models and more. Inside a mission step, it gives the `kind` values
and, in its `params`, what that kind of step reads (for a maneuver,
`spacecraft`, `delta_v_m_s`, `frame`). A step parameter that its kind
does not read is marked amber: the run ignores it.

**Commands of a code editor** (also in the context menu):

| Key | What it does |
|---|---|
| `F2` | Renames the spacecraft, ground station or 3D model part whose name is at the cursor. The new name goes everywhere the scenario names it, as a rename on its form does. The text then has the layout of a saved file. One `Ctrl+Z` in the text cancels it |
| `F12` | Goes to where the name at the cursor is defined |
| `Ctrl+.` | Lists quick fixes for the key or value at the cursor. A key that the object does not have ("did you mean ...?") can become the field that it is near to, or go. A value that is not one of its choices, or a name that the scenario does not have, can become one that is |
| `Shift+Alt+F` | Gives the text its layout again: two spaces, one value on each line |

A name at the cursor can be its own `name`, or a field that names it.
Examples are the `chief_spacecraft` of a follower and the `part` of a
mount.

### Building your own scenario, step by step

The fastest way to a mission of your own is a starter template (22 or
23) and **Save As...**. To start from an empty scenario, do these steps.
The how-to page [Build your own scenario](docs/user-manual/build-your-own-scenario.md)
gives the same steps in short.

1. Click **File › New Scenario** (`Ctrl+N`), or **New blank scenario**
   on **Home**.
   The **General** page opens with the guide **Build your mission**. The
   guide lists the steps below, each with its state (*Needed*,
   *Optional*, *Done*, *Ready*) and a button to its page. Its part
   **There is more** lists what else the app does, each with a button to
   where you set it.
2. Give the scenario a **Name**.
3. Set the **Epoch (UTC)**.
   The date sets where the Sun and the Moon are and how dense the upper
   atmosphere is. It also sets when ground stations see the spacecraft.
4. Keep the **Simulation mode** *Orbit only*, the simplest
   ([section 1](#1-what-is-spacemissionstudio)). Change to *Full
   attitude* when the mission needs attitude, sensors, actuators or
   power. **Switch to Full attitude** in the guide does the same.
5. On **Environment**, for a satellite around the Earth, tick **Enable
   spherical-harmonics gravity (Earth, Mars)** with degree 10.
6. Tick **Sun** and **Moon** in **Third-body perturbers**. Set the
   **Duration [days]** to 1. Keep the atmosphere on the real space-weather data that the app
   supplies.
7. On **Spacecraft**, click **Add**, or **New from template...** for a
   preset of 100 to 500 kg.
   The spacecraft has its own node in the tree. In *Orbit only*, a
   preset keeps its mass, inertia and drag areas, and leaves out its
   hardware.
8. On **Orbit / mass**, set the semi-major axis: the radius of the Earth
   (6378 km) plus the altitude.
   For 550 km, the semi-major axis is 6928 km.
9. For an Earth-observation orbit, click **Compute Sun-sync inclination
   for this altitude**. Then click **Compute RAAN for LTAN...** (10:30
   is the usual local time).
10. Set the **Dry mass [kg]**. Tick **Enable atmospheric drag** with its area,
    and **Enable solar radiation pressure**.
11. On **Ground stations**, click **Add**. Give its name, latitude,
    longitude and lowest usable elevation (10° is usual).
12. Look at the top bar. When **Run** is available, the scenario is
    valid. A warning does not stop a run.
13. Click **File › Save As...** (`Ctrl+Shift+S`), then **Run**
    (`Ctrl+R`).
14. Make the scenario larger one step at a time, and run after each
    step. For example, change to *Full attitude* and select a pointing
    mode on **Attitude control**. Then add sensors and actuators, station
    keeping, and a Mission Sequence.
    When a result changes, you know which step changed it. Template 23
    is this process, complete.

**A spacecraft from a preset** tells so on its page, with how many of
the values of the preset it still has. Put the pointer on it to see the
changed values.

**Computed values.** A value that **Compute Sun-sync inclination for
this altitude** or **Compute RAAN for LTAN...** computes has a note under
its field: "Computed: Sun-synchronous inclination at ...". Put the
pointer on the note to see its source.

- When you edit the value, the note reads "Edited (computed 97.59°)",
  with **Give a reason...**.
- The reason that you give marks the value as overridden. The scenario
  and the provenance of each run keep it.
- A line under the note tells what the change does. This is the line for
  98° instead of a computed 97.87° at 7000 km:

  > Not Sun-synchronous: the node moves +0.0157 deg/day against the Sun,
  > so its local time moves +0.06 min/day ...
- The computed elements of a Walker constellation, and the inclination
  that the Customize dialog computes again, have the same marks.
- **Scenario › Overview** lists the values used instead of computed
  ones. A run that used one tells so at the end of its provenance line
  in **Results**.

Read [Computed and overridden values](docs/models/value-marks.md).

**A TLE from a real satellite.** Select the TLE orbit type and paste the
two lines.

**When Run is not available**, the **Problems** panel names the field to
correct. Click the problem count in the top bar, or press `Ctrl+J`. The
field is red with the message under it, and its node in the tree shows a
count. Double-click the problem to go to the field. **Overview**, the
first node of the tree, already shows the orbit type, the ground passes
and what the environment includes, before a run.

### Formation control laws

A follower holds its distance ahead of a chief with **Phasing keeping**,
on the **Power / propulsion / link budget** page of the follower. Set
one of three laws in **Control law**. All three laws use the
station-keeping thruster and the tank of the follower. No law fires in
eclipse.

| Law | How it works | Use it for |
|---|---|---|
| Drift orbit (default) | When the separation goes out of its tolerance, a burn lowers or raises the orbit a little. The follower drifts back, and a second burn stops it | Long missions; the fewest firings |
| Mean orbital elements | Basilisk's `meanOEFeedback`: continuous feedback on the six mean orbital elements | A separation held to tens of metres, for much more delta-V. Only the Earth with J2 (gravity degree 2 or more) |
| Hill-frame PD | Basilisk's `hillFrameRelativeControl`: holds a fixed point near the chief | Close formations, about a kilometre, for short phases |

Measured on template 05: 550 km, 405 kg, a 0.05 N thruster, 90 days with
degree-10 gravity, the Sun, the Moon and drag.

| Law | Result |
|---|---|
| Drift orbit | Within 5 km of 50 km (2.3 km RMS), for 0.014 m/s |
| Mean orbital elements | Within 65 m (26 m RMS), for 3.3 m/s: about 230 times as much. Started 5 km off, it closes the gap in less than a day, for 2.6 m/s |
| Hill-frame PD | Holds 1 km for about 0.9 m/s a day. It acts against each natural relative motion, J2 too |

Hill-frame PD cannot hold the 50 km of template 05. Its straight-line
feedforward needs 6.5e-4 m/s² there, five times what the thruster
gives. When it asks for more than the thruster gives, it diverges.
Explain (**Overview**) gives a warning before you run.

The Basilisk laws were not designed for a thrust limit:

- The app cuts their requests to the thrust of the thruster.
- It does not fire a request smaller than half a minimum impulse bit.
- The Basilisk gains are in the same group.
- The tolerances of the drift orbit apply to the drift orbit only.
- With a Basilisk law, the station keeping of the follower never fires:
  the law follows the reboosts of the chief itself.

Read [Orbit keeping and formations](docs/user-manual/orbit-keeping-and-formations.md)
for the steps.

### Formations in relative orbital elements

**ROE formation (relative orbital elements)**, on the **Power /
propulsion / link budget** page of the follower, holds a follower in a
formation around a chief. You give the formation as six numbers in
metres. Each is the semi-major axis of the chief times a
quasi-nonsingular relative orbital element (D'Amico).

| Numbers | Element | What it does |
|---|---|---|
| **a·δa** | Relative semi-major axis | The follower drifts along-track while it is not zero |
| **a·δλ** | Relative mean longitude | Where along the track the centre of motion of the follower is; + is ahead |
| **a·δex**, **a·δey** | Eccentricity vector | An ellipse around that centre: this half-size radially, and twice it along-track |
| **a·δix**, **a·δiy** | Inclination vector | The cross-track motion |

When the two vectors are parallel, the orbits never cross in the
radial and cross-track plane. A lost along-track spacing then cannot
bring the two spacecraft together: the formation is *passively safe*.
The app shows the closest radial and cross-track approach under the
targets table, in the generator and in Explain (**Overview**). Explain
also draws the vectors.

**Targets** is a schedule. Each row applies from its start day to the
next row. Thus a follower can approach first and then move to a helix.
**Generate ROE formation...**, under the list of spacecraft, adds a
follower that is already on its formation (Basilisk's mean-to-osculating
J2 mapping). It starts from a passively safe shape or from the six
numbers.

Two control laws fire the station-keeping thruster of the follower,
never in eclipse. The station keeping of the follower then never fires.

| Law | How it works |
|---|---|
| Impulsive burns (planned with the J2 model), default | When the mean ROE go out of their tolerances: along-track burns for a·δa and the eccentricity vector, a cross-track burn for the inclination vector, and a drift for the along-track offset. Planned with the J2 state transition matrix (Koenig, Guffanti and D'Amico 2017), fired only in sunlight |
| Continuous (Basilisk meanOEFeedback) | Basilisk's mean-element feedback, aimed at the elements of the target. A closer hold for more delta-V |

Measured on template 29: two 150 kg satellites at 550 km with 0.05 N
thrusters. The follower goes from 2 km behind to a 300 m helix on day 1.

| Law | Result |
|---|---|
| Impulsive | On target 1.5 days after the change, for 0.56 m/s. Then within 13 m along-track, for 0.026 m/s in 1.5 days |
| Continuous | On target in 0.4 days and within 3 m from day 2, for 1.85 m/s in 4 days |

Limits:

- The chief must be near-circular (eccentricity 0.01 or less) and
  inclined, around the Earth with J2.
- One run is 100 days or less.
- A follower cannot also have phasing keeping.

**Differential drag.** When the two spacecraft have different drag, the
impulsive law measures how fast their relative semi-major axis
decreases. **Compensate differential drag** is on by default. The law
then sets the relative semi-major axis so that the along-track offset
swings evenly about its target between corrections.

An example: the
follower of template 05 with three times the drag area of the chief.
In 3 days it stays within 13 m along-track, for 30 burns and 0.036 m/s.
Without the compensation it is 27 m, 60 burns and 0.044 m/s.

Read [Fly a formation with relative orbital elements](docs/user-manual/roe-formation.md)
for the steps.

### Optical navigation

**Optical navigation (camera on the central body)** gives a spacecraft
a camera that sees the disk of the central body. It is on the **Power /
propulsion / link budget** page.

1. For each image, the app computes where the centre of the disk is and
   how large the disk is. It uses the true geometry and adds pixel noise.
   It does not render an image.
2. Basilisk's `pixelLineConverter` changes that into a position relative
   to the body. The size of the disk gives the range.
3. Basilisk's `relativeODuKF`, a Kalman filter with two-body dynamics,
   estimates the position and the velocity.

Conditions and results:

- The central body is the Earth, the Mars barycentre or the Jupiter
  barycentre, with the Sun in the run.
- The filter does not use images taken past the **Largest phase angle**
  (90° by default: the night side).
- In an orbit-only run, the camera points at the body perfectly. With
  attitude, point it with **locationPointing** on the central body, along
  the boresight of the camera.
- The results are under `{spacecraft}.optical_navigation.`. They are the
  error of the filter and its 3-sigma bounds, and the error of one image.
  They also give the disk on the detector, and whether the filter used
  each image.

Measured on template 30: an 18 000 km × 0.2 orbit around Mars, a 40°
camera of 512 px, 0.5 px noise. One image alone is accurate to 56 km
(median). The filter starts 68 km off. It is within 2 km by day 1, and
1.6 km (median) after that. It is up to 12 km off immediately after
each pass over the night side.

Read [Navigate from camera images of a planet](docs/user-manual/optical-navigation.md)
for the steps.

### Small bodies and landmark navigation

**433 Eros** can be the central body (**Environment**, **Gravity**). It
needs two files from the **Reference data** window
(**Download...** › **Small bodies**):

- its ephemeris, a JPL Horizons solution from NAIF (1900 to 2100);
- Gaskell's NEAR shape model.

**Gravity from the shape model (small bodies)** gives the gravity of the
shape at constant density (Basilisk's `polyhedralGravityModel`), not a
point mass. Near an elongated body, the difference is tens of percent.

- Eros turns once in 5.27 h.
- The results include the position in its frame
  (`{spacecraft}.position_P`).
- A position inside the shape is an impact.
- A run around Eros is one simulation of 100 days or less.

**Landmark navigation**, on the **Power / propulsion / link budget**
page, puts landmarks on the shape. Basilisk's `pinholeCamera` gives the
pixel of each landmark that it sees (lit, facing the camera, on the
detector). The Kalman filter of the app estimates the position and the
velocity from them. It predicts with the gravity of the shape. It needs
the gravity of the shape and the Sun in the run. The results are under
`{spacecraft}.landmark_navigation.`.

Measured on template 31: a 35 km orbit over the poles of Eros, 100
landmarks, a 30° camera of 1024 px. The filter starts 100 m off. It is
within 0.35 m (median) after the first image. It is up to 4.8 m off
immediately after the passes over the night side.

Read [Fly around an asteroid and navigate from its landmarks](docs/user-manual/small-body-navigation.md)
for the steps.

### Data handling and the downlink

**Data handling**, on the **Power / propulsion / link budget** page,
gives a spacecraft instruments, an onboard memory and a transmitter.
They are Basilisk modules (`simpleInstrument`, `partitionedStorageUnit`,
`spaceToGroundTransmitter`).

- Each instrument writes at a constant rate into its own part of the
  memory. For an instrument that does not operate all the time, give its
  orbit-average rate. Housekeeping telemetry is an instrument too.
- A full memory accepts no more data. The data that does not go in is
  lost, and the run counts it.
- With **Downlink RF link budget** on, the transmitter sends at the data
  rate of the link to each ground station where the link closes. The
  link closes when the station is in view and the Eb/N0 margin is 0 dB
  or more.
- The parameter `link.required_margin_db` sets the margin; a project
  can require more. The transmitter empties the fullest part of the
  memory first.
- Instruments and the transmitter can take power from the power budget.

**The link budget after a run.** **Results › Dashboard** shows the link
budget at the time cursor (or else at the end of the run). It shows it
while the station is in view and **Comms pointing** has turned the
spacecraft to it.

- Its **Show calculation** opens how the margin was computed, with the
  range and the pointing error from the run.
- **What if...** beside it opens the **Link Budget at a Geometry**
  window at the range, elevation and pointing error of the cursor.
- The **Show calculation** of the Power card opens how its figures were
  read. It gives the battery series and the sample at the cursor. It
  gives the state of charge from the capacity of the battery.

**The Link Budget at a Geometry window** (**Tools › Link Budget at a
Geometry...**) gives the budget at a geometry that you choose, without
a run. Its fields are the spacecraft, the ground station, the **Range**,
the **Elevation** and the **Pointing error**. **Slant range of the orbit
at the elevation** replaces the range, for an orbit given as classical
elements.

The window shows each figure with its unit, and whether the
link closes. **Show calculation** opens how each figure was computed.
The numbers are those of `spacemissionstudio link-budget`.

**Atmospheric gases.** The link budget takes no loss for the atmosphere,
unless a project selects ITU-R P.676-13
(`link.atmospheric_loss: itu_r_p676` in its configuration file). The
app then computes the oxygen and water-vapour attenuation at the
elevation of each step, for the surface conditions of the station
(`link.surface_*`). The **Dashboard** then shows an **Atmospheric gases**
row. Read
[RF link, data handling and power](docs/models/link-data-and-power.md#the-atmospheric-gases-atmospheric_loss).

**Antenna pattern**, in the same group as the link budget, tells how the
gain of the antenna decreases away from its boresight. The margin then
uses the gain toward the station at each step, from the simulated
attitude.

| Pattern | Gain toward the station | Use it for |
|---|---|---|
| Fixed gain | The TX antenna gain, always | An antenna that tracks the station (comms pointing), or a first estimate |
| Patch (cos^n) | The peak gain times cos^n of the angle off boresight, n from the peak gain. Behind the ground plane: the front-to-back ratio below the peak | A patch antenna on a body face, before you have its datasheet |
| Gain table | The gain of the datasheet against the angle, interpolated in dB | A real antenna |

The cos^n model takes the gain as the directivity. The gain of a real
patch is less than its directivity. Thus, for the same gain, its beam is
narrower than that of the model (120° wide at half power for 6 dBi). A
datasheet table is nearer to the real antenna. The app does not use
Basilisk's own antenna model (`simpleAntenna`): it needs a directivity
above 9 dB, and a patch does not have that.

The run records these series:

| For each | Series |
|---|---|
| Spacecraft | `<sc>.data_handling.stored` (in total and for each instrument), `.downlink_rate`, `.data_generated`, `.data_downlinked`, `.data_lost` |
| Station | `<gs>.access_to_<sc>.link_margin_db`, `.antenna_off_boresight`, `.link_closed` |

The **Timeline** lists each downlink and how much data it sent.
`spacemissionstudio run` prints the totals. Template 26 shows all of it.

Not modelled:

- rates that change over an orbit;
- more than one transmitter, or adaptive coding;
- rain and polarisation losses in the link budget (add them to the
  implementation loss);
- the pointing of the ground antenna, which is perfect.

Read [Power, link and data](docs/user-manual/power-link-and-data.md) for
the steps.

### A 3D model of the spacecraft

These open the 3D model editor:

- **3D Model** at the top of the **Scenario** area, or **Tools › 3D
  Model...** (with more than one spacecraft, it asks which one first);
- the command palette (`Ctrl+K`, "3d model");
- **Open 3D model editor...** on the **3D model** page of a spacecraft;
- a model problem in the **Problems** panel, or the "3D model" badge in
  Explain.

In the editor, you can do these tasks:

- Build the spacecraft from boxes, prisms (an octagonal bus), cylinders,
  cones, spheres and panels. Give each part its mass.
- Import an `.obj` file from a CAD or modelling tool. **Export .obj...**
  writes the model as an `.obj` file.
- Import the full spacecraft from an IDM-CIC model (IDM-CIC is © CNES)
  with its masses: **Import IDM-CIC model...**. You can import its later versions and keep your edits.
- Type the mass properties, or import them from a JSON or CSV file.

The IDM-CIC import can also do these tasks:

- add the sensors and actuators that the model names, along the axes
  that its shapes show;
- put its thrusters from their plume cones, for the design checks;
- set the power budget from its power modes and solar arrays;
- read the values that your team keeps as properties;
- put the origin of the body frame at the centre of gravity.

Read [Import from IDM-CIC](docs/user-manual/idm-cic.md).

The model then sets the dry mass, the centre of mass, the inertia and
the surface facets of the spacecraft. It also sets the look of the
spacecraft in the 3D views. On the **3D model** page, **Apply the model**
writes the mass properties and the facets of the model into the
spacecraft. **Remove the model** keeps the values that it gave, and you
can edit them again.

| Tab or form | What it holds |
|---|---|
| **Equipment** | Items and the devices of the spacecraft mounted on the model, drawn with their field-of-view and plume cones |
| **Stowed** | The pose of each part folded for launch; shows either configuration |
| **Materials** | The materials of the model |
| **Budget and launcher** | The maturity categories and the launcher envelope |
| The part form | The material, the maturity and the properties of each face |

Read [Build a 3D model](docs/user-manual/3d-model.md) for the steps.
Template 28 is an example.

![The 3D model editor: the parts on the left, the selected part's settings in the middle, the model in 3D on the right and its mass properties below](docs/images/model_editor.png)

### Analyses built on the 3D model

A 3D model can carry these data:

- its equipment: the sensors, actuators and antenna of the spacecraft
  with a `mount`, and items of its own in `equipment`;
- a stowed configuration (`stowed`);
- materials, maturity categories and a launcher envelope.

With them, the app gives three analyses:

| Analysis | Where | What it does |
|---|---|---|
| Design checks | **Run › Design Checks** | Checks without a run: the parts in each field of view, the torque arms and authority of the thrusters, plume impingement (geometry only), the mass budget with the AIAA S-120-2006 growth allowances, and the stowed spacecraft against the launcher envelope. Its findings also show in the **Problems** panel |
| Model analyses | The **3D model** page of the spacecraft, group **Model analyses**, chooses what a run computes. After the run: **Results › Model Analyses**, the plots and the **Timeline** | The disturbance torques (drag and sunlight as Basilisk computes them, gravity gradient, residual dipole) with the momentum and the sizes of the wheels and magnetorquers; sensor blinding by the Sun, the Earth and the Moon; antenna obstruction during passes; array shading and its power; atomic oxygen and sun hours for each face; the brightness seen from the ground |
| Re-entry casualty | **Run › End of Life › Re-entry casualty (preliminary)** | Which parts survive re-entry, and the casualty risk, with the **Population density** that you give or the default. **Save...** writes the estimate. It is a preliminary estimate, not a replacement for DAS, DRAMA or SESAM |

Each number has its method and its source
([Model analyses](docs/models/model-analyses.md),
[Re-entry](docs/models/reentry.md)). Ray-cast results have their
sampling error. Template 32 shows them all. On the command line:
`check-design`, `model-analyses` and `reentry`. Read
[Analyses built on the 3D model](docs/user-manual/model-analyses.md)
for the steps.

### The pointing error budget

**Budgets › Pointing** holds the pointing error budget of a spacecraft.
It tells how far the spacecraft can point from where it must point
(performance). It also tells how far it can point from where it thinks
it points (knowledge), and with which probability. It needs no run.

The ideas are the public ideas of
the ECSS control performance standard (ECSS-E-ST-60-10C), in the words
of this app. Each number has a source or reads **TBD**. The app guesses
no number.

The commands:

| Command | What it does |
|---|---|
| **Add Pointing Budget** | Starts a budget. When the spacecraft has no budgets section, the new section holds the pointing budget only |
| **Add Requirement**, **Remove Requirement** | A row of **Requirements** (menu: **Add Pointing Requirement**, `Ctrl+Shift+E`) |
| **Add Contributor**, **Remove Contributor** | A row of **Contributors** (menu: **Add Pointing Contributor**, `Ctrl+Shift+T`) |
| **Add Scenario Sensors** | Adds the star trackers, gyroscopes and sun sensors of the spacecraft as knowledge contributors |
| **Copy as CSV** | Copies the result with the provenance of the scenario |

**Tools › Pointing Budget** and the command palette ("pointing") have
each command of this page. From another area, a command opens this page
first.

**Requirements** has one row for each limit:

| Column | What it is |
|---|---|
| **Index** | The error that it looks at: *absolute* (at each instant), *mean* (over the window), *relative* (about the mean of the window), *drift* and *reproducibility* (the change of the mean of the window between two windows) |
| **Axis** | A body axis, or the *line of sight* (a half-cone) |
| **Limit [arcsec]**, **Probability** | The limit and its probability (for example 0.9973), each with its source. A new requirement has no probability: it reads **TBD** until you give one |
| **Window [s]**, **Stability [s]** | The observation period, and the shorter window of a relative index |
| **Interpretation**, **Modes** | Temporal, ensemble or mixed; the modes. The app records them with the requirement |

**Contributors** has one row for each source of error:

| Column | What it is |
|---|---|
| **Kind** | Performance, knowledge or both |
| **Behaviour** | Bias, random, periodic, drift or transient |
| **Distribution** | The distribution of the values |
| **Spread**, **Mean** | For each axis: a 1-sigma, a half-width or an amplitude, and a mean, in arcsec |
| **Period [s]** | Needed for a periodic contributor |
| **Source** | The source of all its values |
| **Group** | Contributors with the same group are correlated |
| **Enters** | Which indices the behaviour enters |

The command **Add Scenario Sensors** gives each sensor its noise and
the source of the noise. The source is the catalog product that the name
of the sensor names, or else the scenario. The noise of a gyroscope is a rate, so its angle
reads **TBD** until you give it. **Line of sight along** is the body
axis of the line of sight. A half-cone requirement adds the errors about
the two axes across it.

**Result per requirement** gives these values in arcsec: the mean and
the standard deviation; the value at the probability of the requirement;
the limit and the margin. It also gives a **Status** (an icon and a
word): *met*, *not met*, *TBD* or *no contributor*. Select a row to see
the contributors that enter it, with their share, and why a value is
**TBD**.

How the values add, for each index and axis:

- The means add.
- The deviations of independent contributors add as a root sum of
  squares. Those of a group add linearly.
- A periodic contributor enters a window by the share of its amplitude
  that the window sees.

The rules and their reasons are in
[`docs/developer/pointing-error-budget-design.md`](docs/developer/pointing-error-budget-design.md)
and [`docs/DECISIONS.md`](docs/DECISIONS.md) (PE-1 to PE-20). On the
command line: `spacemissionstudio budgets scenario.json --pointing`
(`--csv` for CSV). From Python: `api.pointing_budget(scenario)`.

### Thermal analysis

A spacecraft with a 3D model can have a thermal model: the **3D model**
page of the spacecraft, group **Thermal model**. It holds these items:

- a node for each part, made from the model with its masses, materials
  and contacts (**Generate from the 3D model**);
- the optical properties of each face, MLI and radiators;
- conductors and heat pipes;
- the heat that each unit dissipates, and thermostatic heaters;
- the limits of each node.

Its tables are on six tabs:

| Tab | What it holds |
|---|---|
| **Nodes** | The nodes and their limits |
| **Faces** | The optical properties of each face |
| **Couplings** | Conductors, heat pipes, radiative links |
| **Heat loads** | Dissipation, heaters |
| **Cases** | The cases, with the thermal Monte Carlo |
| **Solver** | The environment and the solver |

The column headings are short, with the unit. **C [J/K]** is the
capacitance and **cp** the specific heat. **G** is a conductance, **L**
the length and **A** the cross-section. **Ac** and **hc** are the
contact area and coefficient. **cp(T)** and **k(T)** are the tables by
temperature.

Put the pointer on a heading to see its full name. A table
too wide for the window scrolls sideways.

**Run › Thermal** solves the model after a run (**Solve**; tick **Size
the heaters** to size them). It uses a nominal, a hot and a cold case (NASA/TM-2001-211221), or the cases that you define. It
uses the orbit, the attitude and the eclipses of the run. The heat on
each face comes from sunlight, the albedo of the planet (Basilisk's
`albedo` module) and its infrared.

Its tabs:

| Tab | What it shows |
|---|---|
| **Temperatures** | The temperatures of each node, with their limits |
| **Heat flows** | The heat flows |
| **Summary** | A status for each node (an icon and words such as **Below operating**) |
| **Heaters and radiators** | The duty and sized power of the heaters, and the heat that the radiators reject |
| **3D model** | The 3D model coloured by temperature |
| **Studies** | Sweep, sensitivity and thermal Monte Carlo (below) |
| **Notes** | The solution checks of each case, in a table |

The limit violations go to the **Timeline**. The findings and the checks
go to the **Problems** panel. An example is the faces that other parts
can shade: the model does not include this shade. A chip counts the
findings, and **Show in Problems** opens the panel. **Save...** exports
each result with its provenance.

The button **Show on 3D View** colours the spacecraft in **Results › 3D
View** by the temperatures of a case. The colours change while the view
plays the run.

**Studies.** On the same run, without a new Basilisk run, you can do
these studies:

- a sweep of a parameter;
- a sensitivity: the parameters in the order of their effect, one at a
  time;
- a seeded thermal Monte Carlo, which opens in the **Monte Carlo** view.

In the **Monte Carlo** view, the **Node limits** tab looks at each node
with an operating or survival range. It counts the runs that go out of
the range at a time step. It gives the rate k/N. When the thermal Monte Carlo
has a **Confidence** (on the **Cases** tab; no default), it also gives
the exact upper bound of that rate, as for a requirement. A run whose
draw the model refuses counts as out of each range. The **Runs** table
lists it with the status "failed".

Flexible solar arrays are nodes whose faces turn with their hinge. The
specific heat of a node and the conductivity of a conductor can follow a
table of temperature. Templates 33 and 34 show the thermal analysis.
Read [Thermal analysis](docs/user-manual/thermal.md) for the steps and
[the thermal model](docs/models/thermal.md) for the method. On the
command line: `thermal`.

### Operations planning

A scenario can have an operations section. It holds these items:

- a planning horizon and the source of the geometry;
- the activity types: acquisitions, contacts, calibrations, momentum
  management, maneuvers and user activities;
- the targets to image (points or polygons), with their priorities and
  limits;
- the requests for the other activities;
- the masks, the capacity and the setup time of the ground stations;
- the limits of each spacecraft: the lowest planned state of charge;
  the activities per orbit and per day; the contact time per day; the
  exclusion windows; the agility and the contingency rules;
- the settings of the scheduler, the what-if events and the tolerances
  of the verification.

**Edit the section.** The **Scenario** area shows the section as the
node **Operations**, with a page for each part.

- A list page has a table with **Add**, **Duplicate** and **Remove**,
  and the form of the row that you select.
- An edit applies when you stop typing. **Edit › Undo** cancels it.
- **Import...** on the **Targets** page reads targets from a CSV or
  GeoJSON file.
- The **JSON** page shows the same section as text.
- A scenario without the section gets one from **Add Operations
  Section**: on the empty **Run › Plan** page, or in **Tools ›
  Scenario**. The empty page also has **Open Template 35**.
- **Remove Operations Section**, on the **Operations** page, removes the
  section. **Undo** puts it back.

**Make the plan.** **Plan**, on **Run › Plan**, finds the target windows,
the passes and the eclipses, and schedules the horizon. With **Geometry
from the last run**, it uses the geometry of the last run.

- It obeys the slews (from a model of the attitude controller), the
  battery, the memory, the limits and the stations that spacecraft share.
- It lists each request that it could not put in the plan, with the
  reason.
- The plan is a chart for each spacecraft and station, with the state
  of charge and the memory.
- At the time cursor, its status shows the activity in progress, the
  next one, the mode, the resources and the progress.
- Its activities are on the **Timeline**, and its problems in the
  **Problems** panel.

**Work with the plan.**

| Command | What it does |
|---|---|
| **Lock**, **Unlock**, **Delete**; drag in the chart | Locks, unlocks, deletes or moves (in its window) an activity |
| **Fly and verify** | Flies the plan in the simulation and compares the flight with the plan |
| **Export...** | Writes the pass schedule (CSV, iCalendar), the activity timeline, a time-tagged command schedule, pointing predictions, CCSDS OEM and AEM, and a report |
| **Lose this pass**, **Replan** | Plans again from a time |
| **Run robustness** | Runs a seeded batch of lost passes, link margins, slew times and initial charge (**Replan each draw** as an option). **Save batch...** saves it |
| **Compare with...** | Shows two plans side by side |
| **Save plan...**, **Open plan...** | Saves a plan, or opens a saved plan |

A plan is a planning product. It is never a command load.

Templates 35 and 36 show operations planning. Read
[Operations planning](docs/user-manual/operations.md) for the steps and
[the operations model](docs/models/operations.md) for the method. On the
command line: `plan` (`plan schedule`, `verify`, `export`, `replan`,
`robustness`, `compare`).

### Flexible solar arrays

**Flexible solar arrays**, on the **Orbit / mass** page, lists deployed
arrays that bend. Each is a flat panel on a hinge with a spring and a
damper (Basilisk's `hingedRigidBodyStateEffector`). When the spacecraft
turns, the panel swings, and its swing pushes back on the attitude.

| Column | Meaning |
|---|---|
| Mass, Span, Width | The panel; the span is its length out from the hinge |
| Hinge at | Where the hinge is, in the body frame |
| Extends toward | The direction of the panel out from the hinge |
| Cell-side normal | The cell side, perpendicular to "Extends toward" |
| First mode, Damping ratio | The first bending frequency of the panel with the spacecraft held still, and its damping as a fraction of critical |
| Initial deflection, Initial rate | The hinge angle and rate at the start; positive turns the tip toward the cell side |
| Generates power | Whether the cells of the panel supply the power budget |

- **The dry mass includes the arrays.** The hub gets the rest. Set the
  inertia of the spacecraft to that of the hub alone. The attitude
  control uses the inertia of the hub plus that of the arrays that are
  not deflected.
- **First mode and damping** come from the test or the analysis of the
  array. On the spacecraft, the panel vibrates faster than its first
  mode, because the hub moves too (template 27: 0.26 Hz for a 0.2 Hz
  wing).
- **Power.** With a power budget, each generating panel has its own
  solar cells, at the deflected attitude of the panel. The panel of the
  power budget stays as cells on the body.
- **Integrator.** Flexible arrays need the rkf45 or rkf78 integrator. A
  fixed-step integrator was not stable in trial runs. Explain
  (**Overview**) gives a warning when the recording interval is too long
  to show the bending. That is more than half a period of the fastest
  first mode.
- A long run carries the angle and the rate of each panel from segment
  to segment.

The run records `<sc>.solar_array.<array>.deflection` and
`.deflection_rate`, and `.power` for a generating panel. Template 27
shows all of it.

Not modelled: more than one mode for each panel, twist, and panels that
deploy or are driven during the run.

### Navigation error

By default, the flight software gets the true state. To see how it
operates with imperfect navigation:

1. Open the **Attitude control** page of the spacecraft.
2. Tick **Navigation error**.
   Basilisk's navigation model (`simpleNav`) then adds an error to what
   the flight software gets.

| Row | What it changes |
|---|---|
| Attitude, Body rate | The attitude and the rate that the controller uses |
| Sun heading | The Sun direction (Sun-safe pointing) |
| Position, Velocity | The position and the velocity of the orbit |

Each error, on each axis, is a random walk. At each flight-software
step, it changes by a random amount (**Step per update**, one standard
deviation). It stays within **Bound**. A row with a step needs a bound.
A row left at zero has no error. **Random seed** makes runs repeatable:
the same seed gives the same errors.

With errors on, the attitude, body-rate and Sun-heading plots still show
the true values. New plots under "Navigation Error" show the difference
between what the flight software got and the truth. Each plot is one
magnitude: attitude, rate and Sun heading in degrees; position in m;
velocity in m/s.

- A run longer than one segment starts the errors at zero again in each
  segment, with a new seed. Basilisk keeps the error state inside its
  navigation module and clears it when a segment starts, so the app
  cannot carry it over.
- The errors build up again in about 0.41 × (bound / step)² steps of the
  slowest channel (measured with Basilisk's module). Explain
  (**Overview**) tells how long that is for your run.
- In a Monte Carlo batch, Basilisk gives each run its own random seed
  (it does not use the seed of the scenario). Thus the runs have
  different errors.
- Software in the loop gives the program the same navigation, with the
  noise, as the modules of the simulation.

Template 41 flies velocity pointing with navigation errors. It shows how
far the errors turn the spacecraft.

### Exporting the flight software

The **Flight Software** page (**Reports › Flight Software**, or **Tools
› Flight Software**) writes the attitude flight software of a spacecraft
as a standalone C project. It has the same Basilisk C modules that the
simulation runs, with each parameter that the scenario gives them. You
can build it without Python or Basilisk. From a terminal:
`spacemissionstudio export-fsw`.

1. Prepare and check the spacecraft as usual: pointing mode, gains,
   actuators.
2. On the **Flight Software** page, click **Export...** on the card of
   the spacecraft.
3. Choose an empty folder.
4. Build and test the project:

   ```sh
   cmake -S <folder> -B <folder>/build
   cmake --build <folder>/build
   ctest --test-dir <folder>/build
   ```

The export records a short run of the scenario (200 flight-software
steps). It writes these files:

| In the folder | What it is |
|---|---|
| `basilisk/` | The Basilisk 2.12.0 sources of the modules, not changed, with the ISC licence of Basilisk |
| `generated/fsw_config.c` | Each module parameter and fixed configuration message, each with the scenario field and the GUI control that it comes from |
| `generated/fsw_scheduler.c` | `fsw_init`, `fsw_reset` and `fsw_step`: the modules in the order of the simulation, at its step |
| `host/fsw_host.c` | `fsw_host info` lists the ports; `fsw_host replay` runs a recorded input trace; `fsw_host sil` runs it in the loop |
| `adapter/` | A template that puts flight software of your own behind the same ports (`ADAPTER_GUIDE.md`) |
| `SIL_CONTRACT.md` | How the app and a flight-software program talk in the loop |
| `tests/` | One unit test for each module, and a replay of the recorded run |
| `ICD.md` | Each input, output, telemetry and configuration message: fields, units, producer, consumers, rate |
| `TRACEABILITY.md` | GUI parameter, scenario field, symbol and line in `fsw_config.c`, Basilisk source file |
| `manifest.json` | The configuration hash, the Basilisk revision, a SHA-256 of each file |

`ctest` checks each module alone against what it computed at the first
step of the recorded run. It checks the full flight software against
each step. On Linux with GCC and Clang, the exports of all the templates
give the same results as the simulation.

**Stay in step.** The scenario keeps a record of each export. Save the
scenario to keep it. The card then shows a badge:

| Badge | Meaning |
|---|---|
| **Up to date** | The export agrees with the flight-software settings of the scenario |
| **Stale** | A setting changed after the export. The card names which (gains, pointing, actuators, inertia, sun sensors, the dynamics step) |
| **Changed on disk** | A file in the folder is not the same as the export |
| **Folder missing** | The folder or its `manifest.json` is not there |

The orbit, the duration, other spacecraft and star trackers do not make
an export stale: the flight software does not use them.
`spacemissionstudio fsw-status <scenario>` gives the same status.

**What the export includes.** The attitude modules:

- inertial, Hill, velocity, Sun-safe and location pointing;
- tracking error and MRP feedback;
- the command mapping of reaction wheels, thrusters and torque rods;
- momentum dumping and magnetic momentum management;
- the Sun heading estimated from sun sensors.

The export refuses comms pointing (its mode switch is Python) and a
spacecraft without attitude flight software, with the reason. Station
keeping, phasing, formation control and the data-handling gate run in
Python in the app. The ICD lists them as not exported.

Read [Flight software and SIL](docs/user-manual/flight-software-and-sil.md)
for the steps in short.

### Running the flight software in the loop

A run in **SIL** mode runs the scenario with the flight software of one
spacecraft in a separate program: software in the loop (SIL). At each
step, the app sends the program the inputs of the spacecraft and waits
for its commands. It gives the commands to the wheels, thrusters or
torque rods in the same step. **Results › 3D View** shows the run as
usual.

The modules of the spacecraft continue to run on the same inputs
as the reference. Thus the app can compare each command with what
they computed. From a terminal: `spacemissionstudio sil`.

1. Export the flight software and build it (above).
   The program is `<folder>/build/fsw_host`. For flight software of your
   own, build `fsw_adapter_host` from the `adapter/` folder of the export
   (its `ADAPTER_GUIDE.md`).
2. Set the run mode to **SIL** on the **Run** area.
   Beside **Run** in the top bar, it is **SIL (flight software in the
   loop)**.
3. On **Run › Run**, choose the spacecraft.
   The list holds the spacecraft whose flight software the app can
   export. With none, it tells you that **Reports › Flight Software**
   gives the reason.
4. The page finds the `fsw_host` of the export. To use another program,
   choose it.
   The page shows the SHA-256 of the program.
5. Tick that you trust the program. It runs with the rights of your user.
6. Click **Run**.
   Until you choose and confirm the program, **Run** tells so and does
   not start. The run goes as each run goes: the progress in the status
   bar, live plots, **Cancel**. At the end, the **Flight Software** page
   shows the comparison.

| In the comparison | What it is |
|---|---|
| Steps, Dropped steps | The steps run; the steps whose answer missed the deadline |
| Max \|residual\| | The largest difference between the values of the program and of the modules (external − reference), over each signal and step, with the unit and the name of that signal: the signals have different units |
| Round trip p99, Jitter | The time from sending a step to its answer: 99th percentile and standard deviation |
| Flight-software step | The time of the program for each step, as it reports it |
| Signals | Each output and telemetry value: the largest and RMS residual, when, the size of the reference, the steps not written, and its **Unit**, as the message header of Basilisk writes it ("-" when it gives none) |
| Residuals | The residuals over time, one plot for each message |
| Program output | What the program printed |

**Save report...** writes the full report (JSON) and the sampled
residuals (CSV). From the command line:

```sh
spacemissionstudio sil scenario.json --spacecraft sat-1 --binary <folder>/build/fsw_host \
    --report sil.json --max-error 1e-9
```

With `--max-error`, the exit status is 5 when a residual is larger, or
when the program never wrote a command. You can use this as a check in
CI.

**Options.**

| Option | What it does |
|---|---|
| Step deadline (off by default) | A late answer counts as a dropped step, and the previous commands stay |
| Step timeout (10 s) | Stops the run when the program does not answer |

On Linux the link is a Unix-domain socket that only you can open. On
Windows it is TCP on 127.0.0.1.

**The run stops, with the reason,** in these cases:

- the program uses another contract version, runs at another step, or
  has other ports or payload layouts than the spacecraft (the app names
  each difference);
- the program exits, closes the link or reports an error;
- the timeout.

An export older than the settings of the scenario still runs, with a
"stale export" warning. Its residuals then show what the changed
settings do.

**Results.** On Linux, the exported `fsw_host` in the loop gives the
same results as the normal run, bit for bit, with zero residuals. This
is true for the attitude templates tested (06, 12 and 13). On the test computer, one
step took 0.17 to 0.19 ms on average, there and back. SIL does not run
the mission sequence or Monte Carlo: the scenario runs its set duration
once.

Limits:

- The navigation inputs are what `simpleNav` of the simulation gives:
  the true state, or the true state with the navigation error of the
  spacecraft ([Navigation error](#navigation-error)).
- There is one rate group: the dynamics step.
- The payloads are in the byte order of the host.

## 7. Reading the results

When a run ends, the **Results** area opens on **Plots**. There are
these exceptions:

- with **Show in 3D View while running**, the **3D View** stays open;
- after a Mission Sequence with a `report` step, **Output** opens;
- after a SIL run, **Reports › Flight Software** opens with the
  comparison.

The views of **Results**:

| View | What it shows | Before the first run |
|---|---|---|
| **Overview** | The headline figures of the run, and its provenance | |
| **Plots** | Each recorded series as a plot | **Run** |
| **3D View** | The run in 3D, and the 2D map ([section 9](#9-3d-visualization)) | **Run** |
| **Dashboard** | Live status values at the time cursor, and the link budget | **Run**, **Open Template 19** |
| **Output** | What each `report` step of a Mission Sequence recorded | **Go to Mission Sequence** |
| **Compare** | Two or more runs side by side | **Run** |
| **Model Analyses** | The model analyses of the run, when the run has them | |
| **Monte Carlo** | A Monte Carlo batch, when the scenario has Monte Carlo on or a batch is open ([section 10](#10-monte-carlo-running-many-variations-at-once)) | |

The **Timeline** area shows the events of the run
([The Timeline area](#the-timeline-area)). The how-to page
[Read the results](docs/user-manual/read-the-results.md) gives a short
tour.

### Overview

**Overview** shows the headline figures of the run as cards of one size,
each with its unit. It shows only the figures that the run recorded:

- the run length and the orbital period;
- the altitude above the equatorial radius of the central body (the
  lowest and the highest altitude when they are different);
- the delta-V and the propellant used;
- the change of the mean semi-major axis;
- the lowest link margin and the lowest battery charge;
- the passes and the contact time, the eclipses and the eclipse time;
- the data downlinked.

The summary of **Compare** has the same figures, but not the period and
the altitude.

A card is red, with an icon and its reason, only where the scenario
sets the limit:

- a link margin below the required margin. The required margin is 0 dB,
  unless the project configuration sets `link.required_margin_db`. The
  margin already includes the required Eb/N0.
- a battery that was empty, or that went down to the depth-of-discharge
  limit of a project (`results.battery_critical_fraction`).

The app judges a run by the values that it ran with.
[Reading a run's results](docs/models/reading-results.md) tells how the
app reads each figure.

Click a card, or select it and press `Enter`, to see how its figure was
computed. The **Calculation** panel opens. It gives the series that the
figure comes from, at which time, and the parameters and constants that
it used.

**Provenance**, beside the name of the run, shows what made the run: the
versions, the integrator and the step, the data files. Its **Show
everything recorded** opens the full record in a window. The record
contains these items:

- the SHA-256 of each data file, and the hashes of the scenario;
- the random seed of each model;
- the time scales, the frames and the transformations, and the frame of
  each series;
- the configuration.

Type in its filter to find a value (`sha256`, `rng`, `J2000`). **Copy as
JSON** copies the record as `provenance.json` holds it.

### The plots

**Plots** has the list of the plots of the run on the left and the
plots in a grid beside it. A readout is under the list.

**The list** has levels:

1. the topic: Orbit, Attitude, Power, Link, Data, Thermal, Propellant,
   Sensors, Monte Carlo;
2. the spacecraft, when the run has more than one;
3. a group of related plots. Examples are Osculating elements, Mean
   elements (first-order J2), Station keeping, Disturbances, Array
   shading, and Sun, Moon and planets;
4. the plot, with the name that its parents do not give: "RAAN" under
   Mean elements.

- Each level shows how many plots it holds. A click opens a group. A
  group also opens when one of its plots shows.
- **Search plots** filters by title, code name or level, and opens the
  levels that hold a match. `Enter` shows the first match.
- Put the pointer on an entry to see its code name, for example
  `sat-1.position_N`. It is also the name of its CSV file.
- Click a name to show that plot in the selected cell. Tick it to add it
  to the grid. Clear the tick to remove it.
- With ground stations, the Link group also has **Ground Station Access
  Timeline**: the passes of each station over each spacecraft in one
  chart.

**The bar above the plots** has **Layout**, **X-axis**, **Events**, the
exports and **Compare with**. It is one row in a wide window, and goes
on a second row only when the pane is narrow.

| Control | What it does |
|---|---|
| **Layout** | How many plots the grid shows: from 1 × 1 to 3 × 2 (six or fewer). When you tick more plots than fit, the grid gets larger. When you clear a tick, it gets smaller. The plots always fill the area. The app keeps the layout and the plots for each scenario, after the next run too |
| **Suggested** | Shortcuts to the series that the description of the scenario names under "What to look at" (for template 19: the access window, the pointing error, the battery and the link margin). A new run opens on the first of them. In your own scenarios, write series names in that part of the **Description** |
| **X-axis** | Elapsed time, the calendar date (UTC), or **Orbit number** (below) |
| **Events** | Eclipses, passes, burns, thruster firings, mode changes and downlinks behind the plots of each spacecraft (below) |
| **Export CSV...** | Saves each series (not only the shown ones) as `.csv` files in SI units |
| **Save PNG...**, **Save SVG...** | Save the selected plot as an image |
| **Export all...** | Saves each shown plot as a PNG or SVG image, numbered in grid order, with the series of each plot as CSV and the `provenance.json` of the run, in one folder. It also has **CCSDS ephemeris (OEM)...** and **Reproduction bundle...** (below) |
| **Compare with** | When there is an earlier run: draws the same series from it, dashed, in the same colours. **Input differences...** lists each scenario input that is different between the two runs, for example `spacecraft[sat-1].orbit.semi_major_axis_km` |

**X-axis.** With elapsed time, each title has the line "t0 =" with the
epoch in UTC under it. It is the
clock of the simulation: TDB seconds from t0. It stays within some
milliseconds of UTC, apart from a leap second. The `time_s` column of
the CSV is the same clock. The calendar date (UTC) takes both into
account.

**Orbit number** counts the revolutions of one spacecraft from
the ascending node. Orbit 0 is the one in progress at the epoch. An
equatorial orbit counts from the inertial X axis.

**Events** draws the events as grey bands (a mode change as a dashed
line), so that no band has the colour of a line. Each button turns its
kind on or off. When a kind has more than 400 events on one plot, the
app does not draw it, and a note tells you.

**Export all...** also writes two kinds of files:

- **CCSDS ephemeris (OEM)...** writes the trajectory of each spacecraft
  as a CCSDS orbit file for another tool
  ([Exchange orbits with other tools](docs/user-manual/orbit-files.md)).
  **File › Export Ephemeris as CCSDS OEM...** does the same.
- **Reproduction bundle...** saves the shown run as a folder: each
  series, the provenance, the scenario as run and copies of the files
  that it refers to. **File › Export Reproduction Bundle...** does the
  same.

`spacemissionstudio reproduce <folder>`, or **Reports › Reproduce a
Bundle** ([Reproduce a bundle](#reproduce-a-bundle)), runs a bundle again
on a computer and tells what is different
([Use the command line](docs/user-manual/command-line.md#reproduce-a-result)).

**Work with a plot.**

- Click a plot to select it (a blue frame). **Save PNG...** and **Save
  SVG...** save the selected plot. A click also sets the time cursor.
- Put the pointer on a plot to read exact values. Use the mouse wheel to
  zoom, and drag to pan.
- When you zoom or pan one plot, the others do the same: their time axes
  are linked. The access timeline, always in elapsed hours, is not
  linked.
- The line of a reaction wheel has the name of the wheel in the
  scenario ("rw-1"). Its CSV column stays `wheel_0`.
- A series that changes very little gets an axis at least a millionth
  of its value wide, so that the tick labels stay short ("97.03001").
  The values do not change.

**The readout** lists the value of each shown series with its unit. It
gives the value at the time under the pointer while the pointer is on a
plot, or else at the time cursor. The app interpolates values between
two samples. A mode, a state or an angle that wraps at 360° shows the
last sample.

**The line under the buttons** names what made the result: the
versions, the integrator and the step, the run time.

**Warnings of the run.** The warnings of a run are rows of the
**Problems** panel, with the run as their object. Examples:

- a re-entry;
- the propellant is empty;
- the run read forecast space weather;
- in an orbit-only run, the energy or the angular momentum drifts by
  more than 1 % (`dynamics.conservation_tolerance`). Try a smaller
  dynamics step or a higher-order integrator.

Put the pointer on a row to see the rule of the warning. Double-click
it to go back to the plots of the run.

**Results of an older scenario.** When you change the scenario after a
run, a yellow banner is above **Results** and the **Timeline**. It
tells that the results are from an older version, with **Re-run**. The banner goes
when you undo back to the scenario that ran. While the scenario has a
problem, the banner tells so, and **Re-run** waits until you correct it.

### Mission output

**Output** shows what each `report` command of a Mission Sequence
recorded ([Mission sequence](#mission-sequence)). It has one row for
each quantity and one column for each report, in the units of the plots.

- With exactly two reports (for example "Before burn" and "After burn"),
  a **Change** column shows the difference.
- Type in **Filter** to show only a report or a quantity.
- **Export CSV...** always writes each report, in SI units.

A scenario without a Mission Sequence has no output.

### Tables

The tables of **Results** (**Output**, the Monte Carlo runs, the
summary, inputs and events of **Compare**) and the **Budgets** pages
work in the same way:

- `Ctrl+C` copies the selected rows, or each row shown, as text with
  tabs and the headings. It pastes into a spreadsheet as columns.
- Right-click a heading to show or hide its column.
- Numbers are on the right of their cell. The unit of each column is in
  its heading.

### Compare

**Compare** puts two or more runs side by side.

**The saved runs.** The app saves each run when it ends, in
`~/.spacemissionstudio/runs`.

- When you open a scenario, **Compare** also lists its runs of earlier
  sessions ("Run 7, 13 Oct 17:30"). These are the saved runs of a
  scenario with the same name. The runs of a template show when you open
  that template. **New Scenario** starts with none.
- When you open another scenario, the list shows its runs. The others
  stay saved.
- The numbers of new runs continue from the last one.
- The app keeps the newest 20 runs, 2 GB or less together.
  The oldest go first.
- The app saves a run, and removes the oldest, in the background. The
  window does not wait for the disk when a run ends.
- **Delete run...** removes the selected run from the disk. It cannot
  remove the run shown.
- When the folder cannot be written, the app keeps the run for this
  session only, and a notice tells you.

**Compare the runs.**

1. Tick the runs to compare. `Space` ticks the selected run.
   After a run, the app ticks it and the run before it.
2. The oldest ticked run is the **base**. The app compares each other
   run with it.

| Tab | What it shows |
|---|---|
| **Summary** | The run length, delta-V, propellant used, the change of the mean semi-major axis (averaged over the first and the last orbit), the lowest link margin, the lowest battery charge, passes and contact time, eclipses and eclipse time, data downlinked; each with its unit, for each run, with a **Δ** column for each run. A figure shows only when the run recorded it |
| **Inputs** | Each input that is different from the base, from old to new; "(same)" where a run agrees with the base |
| **Events** | Each kind of event ("pass over berlin-gs", "eclipse (umbra)") counted, with its total time and the difference |
| **Plots** | One series of each ticked run on one plot: the base solid, the others dashed |

The orbital lifetime is not a run result: use **Run › End of Life**
([section 11](#11-common-questions-and-problems)).

With the run shown and one other run ticked, **Plots** draws the other
run dashed. When you choose a run in **Compare with**, the app ticks the
pair here.

**Export JSON...** (also **File › Export Run Comparison...**) saves the
comparison of two ticked runs to a JSON file. The older run is `a`.

The file has the input differences, each figure with `b - a`, the events and
the provenance of the two runs. It is the file that
`spacemissionstudio compare A B --out` writes. With one or three runs
ticked, the button is off, and its tooltip tells why.

### Reproduce a bundle

**Reports › Reproduce a Bundle** (also **File › Reproduce a Bundle...**)
runs a reproduction bundle again on this computer and compares the
results, as `spacemissionstudio reproduce` does.

1. Choose the folder of the bundle.
   The app checks the bundle: `bundle.json`, and the SHA-256 of each
   copied file and of the scenario. A folder that is not a bundle, or a
   changed file, stops here. The **Log** tells why.
2. If the scenario of the bundle has script blocks, a dialog shows their
   code. It asks if they can run (the `--allow-scripts` option of the
   command line). **No** stops here.
3. The scenario runs again, with the progress at the bottom of the
   window.
   **Cancel Run** (`Esc`) stops it at the next step. The app keeps
   nothing.

**Results › Compare** then opens. The run of the bundle (the base) and
the new run are ticked. The report above the tables has the lines that
the command line prints:

- **REPRODUCED** or **NOT REPRODUCED**, with the number of series and the
  tolerance (1e-6 of the scale of each series);
- the largest difference, or each series that is different;
- **USED:** each copy of the bundle that the run used;
- **DIFFERS:** what is not the same as on the computer that made the
  bundle: versions, platform, data files.

The new run stays in **Run › History** (mode **Reproduction**). The run
of the bundle stays in its folder: you cannot delete it from **Compare**.

### The run history

**Run › History** lists the runs of the open scenario, newest first.

| Column | What it gives |
|---|---|
| Status | **Done**, **Cancelled**, **Failed**, or **Done, some failed** for a Monte Carlo batch with failed runs; each with its icon |
| Run | The name of the run |
| Scenario | The scenario |
| Mode | **Single**, **SIL**, **Monte Carlo** or **Reproduction**; not recorded for a run of an earlier session |
| Start, duration | When it started (UTC) and how long it took |
| Saved | **Saving...** while the app writes it, then **Saved** |

- The app does not keep failed runs and Monte Carlo batches with the
  saved runs. The list shows them for the session in which they ran.
- **Provenance** shows what made the selected run: versions, integrator,
  step, data files. **Show everything recorded** opens the full record.
- A double-click draws the run dashed beside the run shown in
  **Results**.
- **Copy** (or `Ctrl+C`) copies the rows as text with tabs.
- A run whose files cannot be read back is named in the status line and
  the **Log**.

### The Timeline area

The **Timeline** area lists the events of the run:

- ground-station passes, with the highest elevation of each;
- eclipses (umbra or penumbra);
- station-keeping, GEO and phasing burns, with the delta-V of each;
- thruster firings and mode changes (Sun or ground-station pointing,
  phasing drift);
- downlinks, model-analysis events, thermal limits and planned
  activities.

The events are on a timeline, one row for each spacecraft and kind,
above a table. You can sort the table by each column.

- Each heading gives the time system or the unit: "Start (UTC)",
  "Duration [min]".
- Each measured value has its own column: "Max elevation [°]", "Lowest
  sunlight [%]", "Delta-V [m/s]", "Data [Gbit]". A column shows only
  when an event has a value for it.

| Do this | The result |
|---|---|
| Clear the tick of a kind | The kind is hidden |
| Type in the search box (`Ctrl+F`) | Only the events that match each word stay |
| Select a ground station | Only its events stay |
| Put the pointer on a bar or a row | Its details |
| Mouse wheel, or `+` and `-` | Zoom |
| `Shift`+wheel, the arrow keys, or drag with the right mouse button | Move |
| **Fit** (or `0`) | The full run again |
| `Ctrl+C` | Copies the selected rows with the headings, as text with tabs |
| **Export CSV...** | Writes the events shown, in seconds and UTC, with one column for each measured value and a `.provenance.json` file beside them |
| **Show calculation** | Shows how the event of the selected row was found (below) |

The axis of the timeline is in UTC ("08:00Z", the date at midnight) when
the run has an epoch. Ten thousand events (a year of passes) filter and
sort without a pause.

**Show calculation** opens the **Calculation** panel for the selected
event. It gives the series and the rule that says that the event is on
(`has_access != 0`, `illumination_factor < 1`). It gives the samples
where the event starts and ends, and the samples on each side: this
tells how precisely the app knows its times. With **Open**, it tells how
the app read the delta-V, the data, the elevation or the lowest
sunlight.

When the run could not make a kind of event, the app names the kind
with the reason. An example: no eclipses when the Sun is not one of the
third bodies.

### The time cursor

The time cursor is the same in each view of a run. To set it, click a
plot in **Results**, or click or drag on the **Timeline**.

- A red line marks it on the plot and on the timeline.
- The **Timeline** tells which events are in progress.
- The **Dashboard** shows the values at that time, not at the end of the
  run.
- **Output** marks the last report before it. Click the column heading
  of a report to go there.
- A table row of the **Timeline** (clicked, or reached with the arrow
  keys) moves the cursor to the start of its event.
- The status bar shows the time of the cursor.
- A saved PNG or SVG includes the line when it shows.

| Keys (in **Results**) | Command (**Go › Time Cursor**) |
|---|---|
| `Alt+Right`, `Alt+Left` | **Next Sample**, **Previous Sample** |
| `Alt+Shift+Right`, `Alt+Shift+Left` | **Ten Samples On**, **Ten Samples Back** |
| `Alt+PgDown`, `Alt+PgUp` | **Next Event**, **Previous Event** |
| `Alt+Home`, `Alt+End` | **Start of the Run**, **End of the Run** |
| `Alt+Backspace` (`Esc` in the **Timeline**) | **Clear Time Cursor** |

**Clear Time Cursor** is also at the top of **Results** and of the **Timeline**. It is available
only while a cursor is set.

### The Reference data window

The **Reference data** window lists each reference data file that the
app uses. These open it:

- **Tools › Reference Data...**, or **Settings › Reference data**;
- **Check Reference Data** (in the **Run** area, or **Tools › Check
  Reference Data**);
- the reference data entry of the status bar.

The files are SPICE kernels, the gravity fields, the magnetic model, the
albedo maps and the atmosphere tables. They also include the space
weather, the Earth orientation and ITU-R P.676-13 Part 1. For each file, the window gives
these items:

| Column | What it gives |
|---|---|
| Kind | The kind under which Basilisk files it |
| Status | A word and its icon: **Present**, **Out of date**, **Missing**, **Not downloaded** |
| Dates | The dates that it covers ("–" for data without dates) |
| Source | Where it came from |
| SHA-256 | Its checksum |

The window marks the files that are missing or out of date. It is the
only place where the app downloads data:

| Button | What it does |
|---|---|
| **Download...** | Asks first, with the source, the files and their size. After the download, it tells what changed. The items: support data, space weather, Earth orientation, small bodies, gaseous attenuation |
| **Import file...** | Installs a space-weather file, Earth orientation files, the 433 Eros ephemeris or the ITU-R P.676-13 Part 1 file that you already have (for example from a USB stick) |
| **Roll back...** | Puts back the space weather or the Earth orientation that the last download or import replaced |
| **Refresh** | Reads the files on this computer again. No network |

When **Run** tells you that a file is missing, read
[section 11](#11-common-questions-and-problems) and
[Reference data](docs/user-manual/reference-data.md).

### Explain: the scenario before a run

**Explain** is the **Overview** node of the scenario tree (**View ›
Explain**). It needs no run. It follows your edits: 0.25 s after you
stop typing, the app computes it again in the background, so that your
typing never waits.

It is a short summary of what the scenario does now:

- some stat tiles: the number of spacecraft, the duration, the gravity
  model and more;
- coloured badges for what is on: station keeping, Sun-synchronous,
  drag and more;
- with two or more spacecraft, a table that compares them.

The glossary ([section 12](#12-a-short-glossary)) explains the terms of
the badges. The **Description** on **General** is free text that a
person wrote. Explain comes from the fields of the scenario each time,
so it is always current. Use it to check that a scenario of your own does
what you intended.

Explain also checks the scenario before you run it:

- **Ground stations** lists the predicted passes of each station in
  this run, for example "berlin-gs: 2 passes, first at 10 min (peak 61
  deg)". The prediction uses the starting orbit of each spacecraft, with
  the J2 drift of the Earth when the gravity model includes it.
  Maneuvers and drag are not included.
- **Check before running** is at the top when something cannot work as
  set. Its name in the tree then reads "Overview (1 to check)".

Examples of **Check before running**:

- a station that is never in view during the run, or whose first pass
  comes late;
- a Sun-pointing spacecraft without a sun sensor on its Sun-facing side;
- station keeping with drag off, whose deadband can then never trip.

These are warnings only: the run still works. Put the pointer on one to
see its rule, as in the **Problems** panel
([Pre-run checks](docs/models/pre-run-checks.md)).

## 8. Saving your work

| Command | What it does |
|---|---|
| **File › Save** (`Ctrl+S`, or **Save** in the top bar) | Writes the scenario to its `.json` file |
| **File › Save As...** (`Ctrl+Shift+S`) | Writes the scenario to a new file or folder |
| **File › Open...** (`Ctrl+O`) | Opens a scenario file |
| **File › New Scenario** (`Ctrl+N`) | Starts a new, empty scenario |

**A template is never written.** When you started from a template or
the Customize dialog, **Save** asks where to keep your copy. The dialog
starts in your home folder, with the file name of the template. The app
refuses a save into the folder of the templates. Thus you can always
start again from a clean copy.

**The change history.** Each save also records what it changed: the old
and the new value, when, who, and the reason of an override. The record
is in a file beside the scenario, `mission.history.jsonl`. The scenario
file itself does not change.

- **Change History** at the top of the **Scenario** area, or **File ›
  Change History...**, shows the record, newest first. You can filter it
  by spacecraft or by field.
- `spacemissionstudio history mission.json` prints it.
- **Settings › Change history › Author** sets the name that each save
  records.

Read [The change history](docs/user-manual/change-history.md).

**Undo and redo.** **Undo** (`Ctrl+Z`) and **Redo** (`Ctrl+Shift+Z` on
Linux, `Ctrl+Y` on Windows) go through your scenario edits. Each edit is
one step, after you stop typing.

- While the cursor is in a text field, `Ctrl+Z` first cancels the typing
  in that field. **Undo** in the top bar always cancels the last
  scenario edit.
- **Undo** and **Redo** name the edit that they change ("Undo
  dry_mass_kg (sat-1)"). Their tooltip has the old and the new value.
- The status bar tells what was undone.
- **New**, **Open** and a template start a new history.

## 9. 3D visualization

**Results › 3D View** shows the last run in 3D, in the app. You install
nothing, and the app sends nothing to a network. It shows the run after
it ends, or while it runs ([While it runs](#while-it-runs)). It draws
these items:

- **The Earth** (NASA's Blue Marble), turning and lit by the Sun, with
  the thin blue rim of its atmosphere, under NASA's star map. Also the
  glow of the Sun and the Moon, in an Earth-centred run. Other central
  bodies are plain spheres.
- **Each spacecraft**: its [3D model](docs/user-manual/3d-model.md) (or
  else a 1 m cube), turned by the attitude of the run. Also its path over
  the run and its trail (the last tenth of the run).
- On each spacecraft: its body axes (x red, y green, z blue), and arrows
  to the Sun, to nadir and along its velocity. Also the fields of view of
  its instruments and the plumes of its thrusters.
- **The ground stations**: a glyph with the name of the station. The
  glyph is a triangle on a mast, with an outline so that it shows on
  clouds and ice. A line goes to each spacecraft that it sees above its minimum
  elevation.
- For each station and spacecraft, a ring on the surface: the edge of
  what the station sees at the altitude of the spacecraft now. The ring
  is brighter and green while the spacecraft is in view.
- **The ground track** of each spacecraft (geocentric latitude), on by
  default: solid where the spacecraft has flown, dashed where it is
  still to fly.
- **Labels**, and a panel with the time (ISO 8601 UTC), the time from
  the start and the playback speed. When you follow a spacecraft, the
  panel also gives its altitude [km] and speed [km/s].

**Play** (`Space`) plays the run, at the speed beside it. The speed is
simulated time per second, set so that a run plays in about 30 s. The
slider selects a time. The slider and the time cursor
([section 7](#the-time-cursor)) move together.

**View** chooses the camera (`[` and `]` go through the list):

| View | Camera |
|---|---|
| **Whole orbit** | Around the central body. The spacecraft are drawn larger than they are, so that you can see them. The line under the controls tells by how much. Its tooltip has the notes of the view: a spacecraft without attitude in the run, or a 3D model that the app could not build |
| **Follow** | Around a spacecraft, at its true size |
| **Earth-fixed** | Around the Earth, turning with it |
| **From** | From a spacecraft along a body axis, or from one of its instruments, with the field of view of that instrument |

| Do this | The result |
|---|---|
| Drag | Turns the view |
| Mouse wheel | Zoom |
| Right-drag | Pan |
| Double-click (or `Home`) | Resets the view |
| **Show** | Turns each part on or off (the app keeps the choice) |
| **Reduced quality** | Smaller textures, no atmosphere rim, one pixel for each screen pixel |

The edges are smooth only when the view opens in full quality. The view
changes to reduced quality by itself when a frame takes more than 50 ms
to draw.

On a computer without a graphics card (a software renderer such
as SwiftShader or llvmpipe), the view starts in reduced quality. A
choice in **Show** has priority over the choice of the view.

Without an attitude in the run, the app draws a spacecraft aligned with
the inertial axes, and the note tells so. The rotation of the Earth, the
Sun and the Moon come from standard formulas. They are accurate enough
to see where things are, not to measure them. The plots and the exports
hold the numbers of the run.

The how-to page [3D View](docs/user-manual/3d-view.md) gives the steps.

### The 2D map

**Globe**, **Map** and **Both** show the globe, a flat map of the run,
or the two side by side. The control is beside the speed. The keys in
the view are `G`, `M` and `B`. **View › 3D View** and the command
palette have the same commands. The app keeps the choice.

The map is NASA's Blue Marble in an equirectangular projection:
longitude −180° to 180° across, latitude 90° to −90° down. It draws
these items:

- the ground track of each spacecraft in its colour, cut at the date
  line: solid where flown, dashed where still to fly;
- a dot where the spacecraft is at the time shown, and a legend with the
  names;
- the glyph and the name of each ground station, and a line to each
  spacecraft that it sees;
- the visibility circle of each station for each spacecraft. It holds
  the points where that spacecraft, at its altitude now, is at the
  minimum elevation of the station. The circle is green and thicker while the
  spacecraft is in view;
- the night side, shaded, and a 30° grid with its labels.

The circle uses the Earth central angle `acos(R / (R + h) cos e) - e`
(Wertz and Larson, *Space Mission Analysis and Design*, section 5.2).
The latitudes are geocentric, as on the globe. They are different from
geodetic latitudes by 0.19° or less.

- The **Show** menu of the map turns these items on or off: the tracks,
  the stations, day and night, the grid and the labels. The app keeps
  the choice.
- The map follows **Play**, the slider and the time cursor. It is drawn
  live while a run goes on.
- A worker draws the map, so the window always responds.

The button **Open in Own Window** on the bar of the map puts the map in
a window of its own. **View › Own Windows › Open Map in Own Window** does
the same. It can be
beside the globe or on another screen. The window has its own **Play**
(`Space`), the time and **Go live** (`End`). Put it back as each view
([Open a view in its own window](#open-a-view-in-its-own-window)). It
then shows beside the globe.

### While it runs

On **Run › Run**, tick **Show in 3D View while running**. The app keeps
the choice. Each single run then opens **Results › 3D View** and shows
the run while the app computes it:

- the spacecraft, with their paths and ground tracks growing;
- the Earth turning and the Sun moving with the simulated time;
- a **LIVE** badge in the panel;
- the 2D map, drawn live too.

This works for usual runs, Mission Sequences and runs longer than 100
days (run in segments). It does not work in SIL mode.

- **Pace:** **As fast as possible** (the default), or **1× real time**,
  **10× real time**, **100× real time** or **1000× real time**. The run
  waits so that it goes no faster than that. A run slower than its pace
  goes at its own speed. You can change the pace during the run.
- The view follows the newest state. **Pause** (`Space`), the slider or
  the time cursor keep the view where it is while the run continues.
  **Go live** (`End`) goes back to the newest state. **Play** continues
  from where it is until it is at the newest state.
- The run sends the state of its spacecraft about 200 times an orbit
  (more often with a pace). It sends it 20 000 times or fewer in a run
  (100 000 with a pace).
- When the run ends, or is cancelled, its result replaces what the view
  drew live, in the same view. The view shows the end of the run, or the
  time that you looked at. **Cancel** (`Esc`) stops at once a run that
  waits for its pace.
- Watching does not change the run. Its results are the same, number
  for number, with the view or without it.

## 10. Monte Carlo: running many variations at once

The mass, the attitude and the orbit of a real spacecraft are never
known exactly. A **Monte Carlo** batch runs the scenario many times,
each time with small random changes, and gives the spread of the
results. Most users do not need it for a first mission. The how-to
page [Monte Carlo](docs/user-manual/monte-carlo.md) gives the steps in
short.

| Template | What it shows |
|---|---|
| 09, 25 | Ready-made batches: mass, orbit insertion, drag |
| 37 | A batch seed, two requirements, the statistics and the sensitivity (30 runs, about a minute in one process) |
| 44 | Attitude, inertia, body rate, SRP and density |

### Prepare and run a batch

1. On the **Monte Carlo** page of the scenario tree, tick **Enabled**.
2. Set the **Number of runs** (100 000 or fewer).
3. Set **Processes**: how many runs go in parallel, each in its own
   process.
   The app uses one process for each CPU or fewer.
4. Add one or more dispersions: which quantity changes, and by how much.
   **Add** adds one. The form of the selected dispersion is under the
   list.
5. Set the run mode beside **Run** to **Monte Carlo**.
6. On **Run › Run**, set the archive folder (**Browse...**).
   The app keeps it for each scenario. When it is empty, **Run** asks for
   a folder.
7. Click **Run**.

While Monte Carlo is off, the **Run** page tells you, with **Enable
Monte Carlo**. That button turns it on and opens the **Monte Carlo**
page.

**During the batch.** The progress in the status bar counts the cases
done. **Cancel** (or `Esc`) stops the batch and keeps the runs that are
complete. The **Monte Carlo** view then shows them. When you close the
window during a batch, the app asks: **Cancel and close** or **Keep
running**. At the end, the **Monte Carlo** view of **Results** opens on
the batch.

**Batch seed.**

| Batch seed | The draws |
|---|---|
| **Not set** | Each run draws what Basilisk's own seeding gives it: the number of the run times 10. Two batches of the same scenario draw the same values |
| A number (0 to 2147483647) | Each run draws from the seed and the number of the run. Another seed gives other draws. The same seed gives the same batch again, with one process or many |

The summary of the batch and its provenance (`archive.provenance.json`,
`monte_carlo_seed`) record the seed. The line under the title of the
**Monte Carlo** view names it.

**Check that the batch is the one that you mean.** A dispersion of the
dry mass, the drag coefficient or the SRP coefficient keeps its own
numbers. When you edit the spacecraft after that, the batch still draws
around the old value.

- While Monte Carlo is on, the **Problems** panel gives a warning in two
  cases. The bounds of such a dispersion do not contain the value of the
  spacecraft. Or its mean (for a normal dispersion) is not that value.
- Double-click the warning to go to the field of the spacecraft.
- A batch can open (or end) while the open scenario is not the one that
  it ran with. A warning under the title of the view then tells so.
  It gives the SHA-256 of the scenario now and at the batch. The numbers
  of the batch are those of its own scenario.

### The Monte Carlo view

![The Monte Carlo view for template 25: tiles with the spread at the end, and every run's along-track offset from the batch mean](docs/images/monte_carlo_tab.png)

The **Monte Carlo** view of **Results** is there while the scenario has
Monte Carlo on, or while a batch is open.

| Part | What it shows |
|---|---|
| Tiles | How many runs succeeded and how many failed (which ones: the tooltip of the tile, and the **Status** column of **Runs**). How far apart the runs ended (1-sigma) along the orbit, radially and across it. The range of the final altitudes |
| **Plots** | The altitude of each run and its offsets from the mean of all runs, as one family of thin lines, and the 1-sigma spread over time. The offsets are along the orbit: "along-track" is how far a run is ahead of or behind the others |
| **Runs** | A table of what each run drew (semi-major axis, drag coefficient, mass and more), where it ended, and its outcomes |
| **Statistics** | Each outcome of the batch, with N, the minimum, the percentiles and the maximum |
| **Sensitivity** | How each drawn value goes with each outcome |
| **Requirements** | Each requirement of the scenario judged on the runs ([Requirements](#requirements)) |
| **Node limits** | For a thermal batch: the runs that go out of the range of each node ([Thermal analysis](#thermal-analysis)) |

**The 1-sigma** is the population standard deviation of the runs,
unless the project configuration selects the sample one
(`monte_carlo.spread_statistic`). The line under the title names it
([Monte Carlo statistics](docs/models/monte-carlo-statistics.md)).

**Runs.** The outcomes are the figures that **Results › Overview** shows
for a single run. Examples are the run length, the orbital period, the
lowest and the highest altitude, delta-V, the lowest battery charge and
the passes.
Each shows only when the run recorded what it comes from.

- A crashed run is in the table too, with what it drew, the status
  "crashed" and no outcomes. Thus you can see which inputs made it
  fail. Runs that **Cancel** stopped are not crashed.
- Click a column to sort by it. For example, see which drawn value goes
  with the largest offset or the lowest altitude.
- **Export table CSV...** saves the table.
- **Run This Case** runs the selected run again on its own
  ([Run one case again](#run-one-case-again)).
- **Meets all requirements** tells, for each run, yes, no or not
  evaluated.

**Statistics.** Each outcome of the batch has a row: where each run
ended against the mean, and its **Overview** figures.

- N is the number of runs that recorded the outcome. A crashed run has
  none.
- The row gives the minimum, the percentiles (P1, P5, P50, P95, P99) and
  the maximum, in the unit of the row.
- Select a row to plot its empirical distribution. The plot gives the
  fraction of runs at or below each value: a step plot that ends at 1.
- The percentiles are the NumPy default (linear interpolation, Hyndman
  and Fan's definition 7). The project parameter
  `monte_carlo.percentiles` sets which percentiles show.

**Sensitivity.** Spearman's rank correlation of each drawn value and
each outcome, over the runs that recorded both (N, for each pair).

| Value | Meaning |
|---|---|
| +1 | The outcome always increases with the value |
| −1 | The outcome always decreases |
| Near 0 | They are not related |
| "—" | The value does not change. An example: the mass of template 09 changes no outcome of its orbit without drag |

The strongest correlations come first, of either sign. Select a row for
the scatter plot of the runs. Put the pointer on a point for the number
of the run. A correlation is not a cause. A project file can select
Pearson's correlation (`monte_carlo.sensitivity_measure`). The app
computes the **Statistics** and **Sensitivity** in the background, the
first time that one of them shows for a batch.

The button **Export report...** is beside **Open results...**. It
writes the report of the batch: Markdown (`.md`) to read, or JSON
(`.json`) for a script. It
contains these items:

- the settings: the runs asked for and done, the processes, the batch
  seed, an override from the command line;
- the dispersions and the spread at the end;
- each requirement with its estimate, bound and verdict;
- the statistics of the outcomes with their percentile method, and the
  sensitivity with its measure;
- the crashed runs, with what they drew;
- the provenance: the SHA-256 of the scenario and of each data file, and
  the versions.

Its numbers are those of the view, from the same code.

The app writes
the report in the background, and a message tells where it is.
**Reports › Exports** lists it. A batch made by 2.14.2 or earlier did not
keep its processes and dispersions, and its report tells so.

**Bands of a thermal or an operations batch.** These batches plot the
mean of the runs with a band. The labels are "mean - 3 standard
deviations (not a probability bound)" and "mean + 3 standard deviations
(not a probability bound)". The band is three standard deviations of the
runs on each side of the mean, at each step.

The band assumes no distribution. Thus it tells nothing about how probable a value is. For that, use the
**Statistics** tab, a requirement or the **Node limits** tab.

### Requirements

**Requirements**, under the dispersions on the **Monte Carlo** page,
lists limits on one outcome of each run. An example: "the lowest
altitude of sat-1 at least 400 km".

1. Click **Add requirement** (**Add** when the list has requirements).
   The form of the new requirement opens.
2. Give the **Name**, the **Spacecraft** and the **Outcome**.
3. Set the **Limit**: **At least** or **At most**, in the unit of the
   outcome.
4. Set the **Confidence [-]** of the bound.
5. As an option, tick **Judge against an allowed probability**.
6. Then set the **Allowed probability [-]**: the probability of not
   meeting the requirement that you accept.

The limit and the confidence start at **Not set**. There is no default:
you choose them. The scenario is not valid until you do. The
**Problems** panel names the field.

After the batch, the **Requirements** tab shows these items for each
requirement:

| Column | What it is |
|---|---|
| **Evaluated** (N) | The runs judged: those that recorded the outcome, and the crashed runs. A run that did not record the outcome is **Not evaluated**, and is not in N |
| **Not met** (k), **Of which crashed** | A crashed run has no outcome. It counts as not meeting each requirement |
| **Estimate**, **Upper bound** | k/N, and the exact (Clopper-Pearson) upper bound of the probability of not meeting the requirement, at its confidence ([Monte Carlo statistics](docs/models/monte-carlo-statistics.md)) |
| **Verdict** | With an allowed probability: **met** when the upper bound is at or below it, else **not shown** |

A tile counts the requirements met. Read the bound, not only the
estimate. An example: 20 runs without a failure give an estimate of 0.
At a confidence of 0.95, they only show that the probability of failure
is below 0.139. More runs make the bound lower.

### Run one case again

1. In the **Runs** table, select one run.
2. Click **Run This Case** (the button under the table, the context
   menu, `Ctrl+Shift+R`, or **Run** in the command palette).
   The case runs again as a usual run, with the values and random seeds
   that it drew in the batch. Thus its outcomes are those of the batch.
   It opens in **Results** with each series, the events, the
   **Overview** and the **Dashboard**. **Run › History** lists it as
   "Monte Carlo case 7".

A case that crashed in the batch crashes again with its own error. The
**Log** shows the full error.

The case does not run in these conditions. The **Problems** panel then
tells why:

- **The scenario changed after the batch.** The open scenario must be
  the scenario of the batch, without changes. With a change (a new
  dispersion, another duration, any edit), the same case number is a
  different case. The panel gives the SHA-256 of the scenario now and at
  the batch. Open the scenario file of the batch, and try again.
- **A reference data file changed after the batch.** Examples are a
  newer space-weather download, Earth orientation files installed or
  updated, or another support-data file. The case then flies with other
  data. The panel names the file, with its SHA-256 now and at the batch.
  Put the files of the batch back (roll back a download in **Settings ›
  Reference data**), or run the batch again.

The app does this check when it builds the case, after the window
started it. Thus the run shown before is already cleared. A batch made
by 2.13.1 or earlier did not keep its data files, and the app does not
check its cases for them. The provenance of the run names the batch
folder, the case and the hash of the scenario of the batch.

### Open a batch and the command line

**Open Monte Carlo Results...** (the **Run** area, or the **Run** menu)
shows a batch that you ran before, from the folder where you saved it.
It reads only the summary that the batch wrote (`batch_results.npz` and
`.json`), never Basilisk's own archive files. From Python,
[`examples/monte_carlo_spread.py`](examples/monte_carlo_spread.py) reads
the same summary.

| Command | What it does |
|---|---|
| `spacemissionstudio monte-carlo scenario.json --archive-dir mc_results` | Runs the batch |
| `--report report.md` (or `.json`) | Writes the report |
| `--csv runs.csv` | Writes the **Runs** table of the first spacecraft, with `runs.csv.provenance.json` beside it |
| `--runs 200`, `--processes 8` | Changes the number of runs and processes for this batch only. The scenario file does not change. `archive.provenance.json` records the value of the file and the value used (`monte_carlo_settings`) |
| `--summarize mc_results` | Runs nothing. Prints an earlier batch, writes its **Runs** table to `monte_carlo_runs.csv` (or the `--csv` file) and, with `--report`, its report. Nothing in the folder changes |
| `--case 7 --out-dir case7` (with `--archive-dir`) | Runs case 7 again and writes what `run --out-dir` writes |

The command prints the lowest and the highest value of each outcome over
the runs and the requirements table. It also prints the statistics of
the outcomes and the ten strongest correlations. Its exit status:

| Status | When |
|---|---|
| 0 | The batch is complete, and each requirement with an allowed probability is shown met |
| 3 | A run failed (this status comes before 5) |
| 5 | A requirement with an allowed probability is not shown met |
| 1 | `--summarize` with a folder without a batch; `--case` when the scenario or a data file changed after the batch |

[Use the command line](docs/user-manual/command-line.md) lists each
option.

### What can vary

Each quantity varies for each spacecraft on its own. The density scale
varies for the full atmosphere.

| Quantity | What varies | Kinds |
|---|---|---|
| `dry_mass_kg` | The dry mass [kg] | uniform, normal |
| `attitude_sigma_bn` | The starting attitude, as random Euler angles [°] (the file keeps radians) | uniform |
| `orbit_elements` | Each orbital element around the starting orbit of the spacecraft: semi-major axis [km], eccentricity, inclination, RAAN, argument of periapsis, true anomaly [°] | normal (1-sigma), uniform (half-width) |
| `inertia_kg_m2` | Each diagonal element of the inertia [kg·m²], and as an option a small rotation that adds products of inertia | normal |
| `angular_rate_bn_b` | The starting body rate on each axis [°/s], added to the rate of the scenario | normal, uniform |
| `drag_coeff`, `srp_coeff` | The drag or the radiation-pressure coefficient | uniform, normal |
| `density_scale` | A scale on the atmospheric density that drag reads (no unit; 1 is the density of the model): one draw for each run, for each spacecraft with drag | uniform, normal |

- The orbit varies as orbital elements, never as raw position and
  velocity. Thus each run starts on a real orbit. An element left at 0
  does not vary.
- For a near-circular orbit, put an along-track spread on the true
  anomaly only. Its argument of periapsis is not well defined.
- Inertia and body rate need **Full attitude**.
- The coefficients need drag or solar pressure on, and a spacecraft
  without surface facets. Facets have their own coefficients.
- The density scale belongs to the atmosphere, so it names no
  spacecraft. The form hides the field. It works with each atmosphere
  model and with facets. It needs one or more spacecraft with drag. A
  scenario has one or none.
- A scale cannot be below 0. The app holds a normal draw at 0 or above.

## 11. Common questions and problems

**Run says that Basilisk is not installed or not built.** The window of
SpaceMissionStudio opens without Basilisk, but a run needs the Basilisk
engine. The installers and the install script install it. If you
installed in another way, read [Getting started](docs/getting-started.md).
The app tells you clearly when Basilisk is the cause. A message that
names Basilisk tells the cause: it is not a bug.

**Run says that a support-data file is not installed.** A run never
downloads data.

- The installers contain the standard reference files: the SPICE kernels
  (leap seconds, planet positions), the gravity fields and the magnetic
  model, about 116 MB. The install script downloads them once.
- When they are missing (for example in a development copy, or after
  you cleared the cache), do these steps:

1. Open the **Reference data** window: **Tools › Reference Data...**, or
   **Check Reference Data** in the **Run** area.
2. Click **Download...** › **Support data**.
   The app asks before it downloads.

`spacemissionstudio kernels-status` does the same check from the
command line. Read [Reference data](docs/user-manual/reference-data.md).

**The plot area of Results stays blank after a run.** The plots show in
an embedded web component. A very small Linux installation can need
some more system libraries.
[Troubleshooting](docs/troubleshooting.md#the-results-plot-stays-blank)
gives the names of the packages.

**A run takes too long, or you started the wrong one.** Click **Cancel**
in the status bar (`Esc`, or **Run › Cancel Run**). The run stops safely
at the next checkpoint, not at once. The app keeps the partial results
that the run made.

**You want to simulate years, not weeks.**

1. On **Scenario › Environment**, set the **Duration [days]** (up to
   about 10 years).
2. Set **Record every** (for example 600 s).
   Without it, the results fill the memory.

Past 100 days, the app divides the run into segments of 90 days or less,
one after the other. The result is still one run. An example: 5 years of
station keeping in LEO took about 50 min and 450 MB. Mission sequences,
phasing keeping and Monte Carlo are limited to 100 days.

**You want to know your version.** **Settings › About**, or **Help ›
About SpaceMissionStudio**, shows it. In a terminal,
`spacemissionstudio --version` prints it with the Basilisk and Python
versions.

**You want to know the licence.** SpaceMissionStudio has the EUPL-1.2
licence (releases up to 2.6.0: ISC). Basilisk keeps its own ISC licence.
**Settings › About › Third-Party Licences...**, or **Help › Third-Party
Licences...**, shows the texts.

**You do not know what a field means.** Put the pointer on the field.
Most fields have a tooltip. The **Inspector** shows its help, its value
and the range that it accepts. When a value is not valid, the message
under the field and the **Problems** panel tell what is wrong.

### When does the spacecraft come down?

**Run › End of Life** estimates the orbital lifetime and the deorbit.
The how-to page [Lifetime and propellant budget](docs/user-manual/lifetime-and-budget.md)
gives the steps in short.

1. Click **Run › End of Life**.
2. Select the spacecraft.
3. Click **Estimate lifetime**.
   The page gives the re-entry date. It tells whether the estimate meets
   the 5-year rule (ESA's Zero Debris approach, the FCC). It also tells
   whether it meets the 25-year guideline (IADC).

Options:

| Option | What it does |
|---|---|
| **End of last run** | Starts from where a run ended, with the propellant that it left. Before you estimate, the page lists what it takes from the run: the time of the state, the mean perigee, apogee and inclination, and the propellant left. The tooltip of each gives where it came from. The page tells you when the scenario changed after that run |
| **Propellant at the start** › **Set to** | Uses your own value. The calculation records it as edited |
| **Lower perigee to** | Plans a deorbit burn with the orbit thruster. When the propellant is not sufficient, it tells how low the perigee gets |
| **Drag coefficient** | 2.2 by default, the end-of-life value of ESA AD10 (the parameter `lifetime.default_drag_coeff`). The templates fly at 3.0, its operations value. **The spacecraft's own** uses the value of the spacecraft |
| **Show calculation** | Opens how the lifetime was computed (the orbit, the mass, the ballistic coefficient, the burn and each rule) in the **Calculation** panel |
| **Export JSON...** | Writes the estimate with its options, rules, traces, decay curve and provenance, as `spacemissionstudio lifetime --out` does |

The estimate takes seconds. It agrees with full simulations to about
2 %. It uses the atmosphere of the scenario and real space weather: the
observed record, then NASA MSFC's prediction. The last solar cycle of
the prediction repeats after 2041.

The group **Re-entry casualty (preliminary)** on the same page estimates
which parts survive re-entry
([Analyses built on the 3D model](#analyses-built-on-the-3d-model)).

### A delta-V and propellant budget

**Budgets › Propellant** gives the delta-V and propellant budget of a
spacecraft, by ESA AD10.

1. Write the inputs on the **Budget (AD10)** page of the spacecraft
   (**Scenario › Spacecraft ›** (name) **› Budget (AD10)**).
2. Run the mission, if possible for its full length.
   An ESA AD10 budget needs the drag coefficient 3.0 and the **Solar
   activity** **Conservative: MSFC 95th percentile (AD10 operations)**.
3. On **Budgets › Propellant**, click **Compute budget**.
   The page lists each contributor in each mission phase, with its
   margin, and the total. Notes tell each point that is not as the
   guideline says.

| Command | What it does |
|---|---|
| **Copy as CSV** | Copies the table |
| **Show calculation** | Opens how the delta-V of the selected row was computed (with no row selected, the propellant total) in the **Calculation** panel |
| **Launch delays** | Computes the budget again for launches 1 to 5 years late, as AD10 asks (below) |
| **Altitude trade** | Finds which orbit fits the tank (below) |

Without a run, the app estimates the orbit control of a LEO station
keeper from the drag on its orbit. Full runs used about 5 % more.

The margins and the rules of the budget are those of AD10 by default,
for example ×4 on collision avoidance and a 1 % residual. A project
changes them in a configuration file that the scenario names, one by
one or as a margin policy. An example:
`propellant_budget.margin_policy: ad10_summary_table` gives the 10 %
residual and the 20 % uncertainty that the summary table of AD10 prints.
`spacemissionstudio assumptions` lists them
([Change a parameter](docs/user-manual/project-configuration.md); each
rule with its source in [Propellant budget](docs/models/propellant-budget.md)).

**Launch delays.** A later launch meets a different part of the solar
cycle.

The app scales the orbit control by how much more (or less) drag
each window has. It computes the disposal again from each end of life.
The worst launch date is bold. Select a row for its full budget. It
takes a minute or two.

**Altitude trade.** The app runs the launch delays at several
altitudes. Type them in **Altitudes [km]**. Or leave the field empty:
the app then uses five altitudes, 50 km apart, around the altitude of the
spacecraft.

- The table shows the worst launch date of each altitude, its
  propellant, and whether that fits the tank.
- A Sun-synchronous orbit stays Sun-synchronous at each altitude.
- The lowest altitude that fits is bold. Select a row for its launch
  dates.
- The altitudes run in parallel. It takes about ten minutes.

From the command line: `spacemissionstudio budget <scenario>
--altitudes 400,450,500`.

## 12. A short glossary

Terms that you find in the app, in plain words. The full list is the
[glossary](docs/glossary.md).

| Term | Meaning |
|---|---|
| **Attitude** | Which way a spacecraft points, not where it is. "Attitude control" keeps a spacecraft pointed at a target: the ground, the Sun, a planet |
| **Center of mass** | The point on which the mass of the spacecraft balances. A force that does not go through it turns the spacecraft |
| **Delta-V** | How much the velocity of a spacecraft changes in a maneuver or a burn. It is the usual measure of "how much propellant does this cost", independent of the spacecraft |
| **Drag coefficient (Cd)** | How strongly the thin upper atmosphere pulls back on a spacecraft for its size. ESA AD10 uses 3.0 for operations (conservative: more drag) and 2.2 for end of life |
| **Epoch** | The calendar date and time at which a simulation starts, for example `2030-01-01T00:00:00` UTC. The gravity of the Sun and the Moon, the density of the atmosphere, and the position of a satellite above the ground all depend on the time |
| **Facet model** | The spacecraft as flat plates, each with its area, direction and centre of pressure. Drag and solar pressure push on each plate that faces the flow or the Sun. Thus both depend on the attitude and can turn the spacecraft |
| **Flexible appendage** | A large, light part of a spacecraft, for example a solar-array wing, that bends and swings when the spacecraft turns. Its **first mode** is its lowest bending frequency. Its **damping ratio** tells how fast the swing stops by itself |
| **FSW (flight software) mode** | The pointing behaviour that a spacecraft uses, for example nadir (down to the ground), the Sun, or a ground station |
| **Ground station** | A fixed point on the surface of the Earth that a spacecraft can communicate with. The app computes when each spacecraft is visible to each station |
| **Interface control document (ICD)** | A document that lists each message that software reads and writes: its fields, units, producer and readers. Each flight-software export has one |
| **Link margin** | How much stronger the received radio signal is than the receiver needs (Eb/N0 above the required value, in dB). At 0 dB or more the link closes and data can go; below 0 dB it cannot. A project can require more (`link.required_margin_db`) |
| **Moments of inertia** | How hard the spacecraft is to turn about each axis: the rotational equivalent of mass, in kg·m² |
| **Monte Carlo** | The same scenario run many times with small random changes, to see a range of results, not one answer ([section 10](#10-monte-carlo-running-many-variations-at-once)) |
| **Operations plan** | The activities of each spacecraft over a horizon (images, contacts, calibrations) with their times, checked against the battery, the memory and the slews. **Run › Plan** makes one |
| **Opportunity, window, pass, contact** | An opportunity is a time when an activity can occur: a target *window* (the target is in reach and lit) or a station *pass* (the station sees the spacecraft). A *contact* is a pass that the plan uses to send data down |
| **Orbit (classical) elements** | Six numbers that give the size, shape and orientation of an orbit: semi-major axis (about the average size), eccentricity (how elliptical), inclination (the tilt to the equator), RAAN and argument of periapsis (the orientation), and an anomaly (where the spacecraft starts on the orbit) |
| **Orbital lifetime** | How long drag takes to bring an orbit down to re-entry (here: the perigee at 120 km). Disposal rules limit it after the end of the mission: 5 years for ESA's Zero Debris approach and the FCC, 25 years for the older IADC guideline |
| **Passive safety** | A formation whose two spacecraft never meet in the radial and cross-track plane, even when the along-track spacing is lost: its eccentricity and inclination vectors are parallel |
| **Patch antenna** | A flat antenna on a face of the spacecraft, as most small satellites have. Its gain is highest straight out of the face (its boresight) and decreases to the sides. Thus the link depends on where the spacecraft points |
| **Phasing (along-track separation)** | How far ahead of or behind another spacecraft (the "chief") a satellite is on the same orbit, as a distance along the direction of travel. "Phasing keeping" holds that separation |
| **Relative orbital elements (ROE)** | Six numbers that describe the orbit of one spacecraft relative to another: a drift, an along-track offset, and two small vectors (eccentricity and inclination) that set the radial and cross-track motion |
| **Replanning** | A new plan that keeps what already occurred and plans the rest again |
| **Sensors, actuators** | Hardware of a spacecraft. Sensors (star trackers, sun sensors) measure where it points. Actuators (reaction wheels, thrusters, magnetic torque rods) change where it points or correct its orbit |
| **Software in the loop (SIL)** | The real flight software, as its own program, flies the simulated spacecraft step by step. The simulation sends it the sensor values and flies the spacecraft with its commands |
| **SPICE kernels** | Reference data files (planet positions, leap seconds) that Basilisk needs for time and position calculations ([section 11](#11-common-questions-and-problems)) |
| **Spherical-harmonics gravity** | A more detailed model of the gravity of a planet than a point mass. It includes the real shape of the planet (the Earth is larger at the equator). A higher degree gives more detail and takes more computation |
| **Station keeping** | Small thruster burns from time to time that correct the orbit of a satellite as it drifts (from gravity irregularities, drag), so that it stays where it must be |
| **Sun-synchronous orbit** | An orbit whose plane turns (because the gravity of the Earth is not spherical) at the same rate as the Sun moves across the sky in a year. The satellite crosses a given latitude at the same local solar time on each pass. It is the usual choice for Earth observation, because the light on the ground stays the same |
| **Third-body perturbation** | The small pull on a spacecraft from a body other than the one that it orbits, for example the Sun or the Moon on a satellite of the Earth |
| **TLE** | "Two-line element set": the short text format in which the orbits of tracked satellites are published, for example by [CelesTrak](https://celestrak.org). Another way to give a starting orbit |

## 13. Where to go next

| You want | Read |
|---|---|
| More templates to learn from | The [template catalog](spacemissionstudio/scenarios/templates/README.md): what each of the 47 templates teaches, in more detail than the description on **Home** |
| Short pages for one task each | [How-to guides](docs/user-manual/README.md) |
| Where each feature is in the app | [Feature access](docs/reference/feature-access.md) |
| How each number is computed | [Models and methods](docs/models/README.md) |
| Scripts in Python | [The Python API](docs/api.md) (`spacemissionstudio.api`): load, check and run a scenario, and compute lifetimes, budgets and comparisons. [`examples/`](examples/README.md): build a scenario in code, run templates, write a Mission Sequence, sweep a parameter, read the summary of a Monte Carlo batch |
| The command line | [Use the command line](docs/user-manual/command-line.md): each command |
| An installation on another computer, or a problem after the installation | [Getting started](docs/getting-started.md) and [Troubleshooting](docs/troubleshooting.md) |
| The full list of features and the technical details | [Capabilities and verification](docs/reference/capabilities.md) |
| Why a feature or a fix is as it is, with the bugs found on the way | [`HISTORY.md`](HISTORY.md) |

---

**Next:** [How-to guides](docs/user-manual/README.md) ·
[Documentation index](docs/README.md)
