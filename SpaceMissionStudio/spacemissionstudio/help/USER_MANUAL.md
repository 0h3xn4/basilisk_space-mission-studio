# SpaceMissionStudio User Manual

A beginner-friendly, step-by-step guide to using the SpaceMissionStudio app –
no programming and no prior spacecraft-engineering background assumed.
Every screenshot and command name below is taken directly from the real
application.

**Looking for something else?**

* Installing SpaceMissionStudio: [Getting started](docs/getting-started.md),
  step by step for Linux and Windows.
* Short task-by-task pages ("How do I…?"): [How-to guides](docs/user-manual/README.md).
* Every document in one place: [Documentation index](docs/README.md).
* Using it from Python scripts: [`examples/`](examples/README.md).
* The full technical capability list and verification status:
  [Capabilities and verification](docs/reference/capabilities.md).
* The story of how a specific feature or bug came to be: [`HISTORY.md`](HISTORY.md).

This manual only covers *using the app once it's installed*.

## Contents

1. [What is SpaceMissionStudio?](#1-what-is-spacemissionstudio)
2. [Installing it](#2-installing-it)
3. [Starting the app](#3-starting-the-app)
4. [Your first simulation, in five minutes](#4-your-first-simulation-in-five-minutes)
5. [Tweaking a template without the full editor](#5-tweaking-a-template-without-the-full-editor)
6. [A tour of the Scenario Editor](#6-a-tour-of-the-scenario-editor)
7. [Reading the results](#7-reading-the-results)
8. [Saving your work](#8-saving-your-work)
9. [3D visualization](#9-3d-visualization)
10. [Monte Carlo: running many variations at once](#10-monte-carlo-running-many-variations-at-once)
11. [Common questions and problems](#11-common-questions-and-problems)
12. [A short glossary](#12-a-short-glossary)
13. [Where to go next](#13-where-to-go-next)

---

## 1. What is SpaceMissionStudio?

SpaceMissionStudio is a desktop application for planning and simulating space
missions – things like "what orbit should this satellite be in?",
"how much fuel does it take to keep a satellite parked over one spot on
Earth?", or "how does this spacecraft's pointing behave if I swap its
sensors?". You build a **scenario** (one or more spacecraft, their
starting orbits, optional sensors/actuators/ground stations), click
**Run**, and get back real physics: trajectories, fuel use, pointing
accuracy, ground-station visibility, and more.

Under the hood, every number comes from [Basilisk](https://avslab.github.io/basilisk/),
a real astrodynamics simulation framework built by the University of
Colorado Boulder's Autonomous Vehicle Systems (AVS) Lab – the same kind
of software used for real mission analysis. SpaceMissionStudio is a friendly
graphical front end over it: you never write code or touch Basilisk
directly.

You do **not** need to be an orbital-mechanics expert to get useful
results. The built-in template missions (Section 4) are a safe, guided
way to learn by doing – pick one, run it, and see what happens before
you ever build a scenario from scratch.

SpaceMissionStudio is an independent personal project. It is not
affiliated with or endorsed by the organisations named in its
documentation, such as NASA, ESA, the AVS Lab of the University of
Colorado Boulder, CNES or The Qt Company. SpaceMissionStudio is free of
charge and comes without warranty; see Articles 7 and 8 of the EUPL-1.2.
Check its results independently before you use them for a real mission.

### How the pieces fit together

Everything revolves around one **scenario**: a single `.json` file that
describes the whole mission. **Run** turns that description into results.

```
Scenario (one .json file)
 |- Epoch and simulation mode ... when it starts; orbit only, or orbit + attitude
 |- Propagation setup ........... planet, gravity detail, Sun/Moon, atmosphere, duration
 |- Spacecraft (one or more)
 |   |- Orbit ................... where it starts: orbital elements, position/velocity or a TLE
 |   |- Mass and shape .......... mass, inertia, drag and sunlight areas (or flat plates)
 |   |- Hardware ................ sensors, wheels, torque rods, thrusters, tank, battery, radio
 |   |- 3D model (optional) ..... parts, mass properties, equipment, stowed configuration
 |   '- Control ................. pointing mode, station keeping, formation keeping
 |- Ground stations ............. where on Earth, lowest usable elevation, receiver
 |- Mission sequence (optional) . coast, burn, report, step by step
 '- Monte Carlo (optional) ...... which values vary between runs, and by how much
          |
          |  Run: Basilisk computes the physics
          v
Results: a plot of every quantity, a timeline of events, mission reports,
         a dashboard, CSV export, a 3D view of the run
```

Where each piece lives in the app, and which template shows it best:

| Piece | Where you edit it | Learn it from template |
|---|---|---|
| Simulation mode, epoch | Scenario tree > **General** | 01 (orbit only), 06 (attitude) |
| Gravity, Sun and Moon, atmosphere, duration | Scenario tree > **Environment** | 02, 18, 42, 45 |
| A spacecraft's orbit and mass | Scenario tree > **Spacecraft** > its name > **Orbit / mass** | 01, 22, 39 |
| Sensors and actuators | ... > **Sensors / actuators** | 07, 12, 13, 14, 41, 47 |
| Where it points | ... > **Attitude control** | 06, 15, 19, 41 |
| Power, thrusters, radio | ... > **Power / propulsion / link budget** | 07, 17, 18, 19, 40 |
| Instruments, memory, downlink | ... > **Power / propulsion / link budget** > Data handling | 26 |
| 3D model, equipment, design checks | ... > **3D model**, or **3D Model...** at the top of the Scenario area | 28, 32, 43 |
| Equipment list, system modes, power, mass and pointing budgets | the **Budgets** area (`Ctrl+5`) | 38 |
| Ground stations | Scenario tree > **Ground stations** > its name | 19, 22 |
| Mission sequence | Scenario tree > **Mission sequence** | 08, 16, 23, 46 |
| Monte Carlo | Scenario tree > **Monte Carlo** | 09, 25, 37, 44 |
| Operations planning: targets, activities, requests, scheduler | Scenario tree > **Operations** and its pages | 35, 36 |
| Results | the Results and Timeline areas, Results > Compare (Section 7) | any |

**Orbit only or full attitude?** *Orbit only* simulates where each
spacecraft goes: fast, and enough for orbits, drag, station keeping,
formations and ground passes. *Full attitude* also simulates which way it
points, so sensors, wheels, torque rods, pointing modes, flat-plate
shapes and power from a Sun-facing panel become available; it needs a
small time step and runs slower. Start with orbit only and switch when
you need pointing.

## 2. Installing it

If someone already installed SpaceMissionStudio for you, skip to
[Section 3](#3-starting-the-app).

**Linux:** double-click the `.deb` file you were given, or the one
from the [releases page](https://github.com/0h3xn4/basilisk_space-mission-studio/releases) (or run
`sudo apt install ./spacemissionstudio_<version>_amd64.deb` in a terminal), then
find **SpaceMissionStudio** in your application menu like any other program.

**Windows 10/11:** run `spacemissionstudio-<version>-setup.exe` and click
through it; it installs for your user only, with no administrator
rights. Then start **SpaceMissionStudio** from the Start Menu.

The installers bring everything with them: their own Python (3.14), the
Basilisk simulation engine and its reference data (planet positions,
leap seconds, Earth's and Mars's gravity fields, Earth's magnetic field,
Earth orientation). They need no Python on the computer and no internet,
and the app works offline from the start. (This holds from 1.1.1; the
1.1.0 installers were not like this yet: they downloaded Basilisk and the data while installing,
and the 1.1.0 Windows setup also needed Python 3.11.)

**No installer, or want to run it from source?**
[Getting started](docs/getting-started.md) walks through every way to
install it, with copy-and-paste commands, how to check that it works,
and what to do when it doesn't. Installing from source needs Python 3.14;
3.11 to 3.13 are no longer supported.

## 3. Starting the app

* **Installed with an installer or the install script:** open
  **SpaceMissionStudio** from your application menu (the Start Menu on
  Windows), same as any other program.
* **Running from source:** open a terminal in the project folder and run
  `spacemissionstudio gui` (or `python3 -m spacemissionstudio.gui.app`).

The window opens on **Home**, with no scenario open: the app does not
reopen the last session's scenario or list its runs. Start from Home with
**New blank scenario**, **Open a scenario file...**, a recent scenario or
a template. Until you do, the title says "no scenario open", the other
areas (**Scenario**, **Run**, **Results**, **Timeline**, **Reports**) show
"No scenario is open" with **New Scenario**, **Open...** and **Go to
Home**, and the commands that need a scenario (Save, Run, the exports)
are greyed out; **Settings** and **Help** work as always. The window
keeps its size, position and panels from the last time. If the app did
not close cleanly last time, it first offers to restore the scenario's
unsaved changes (saved every 30 seconds while you edit); **Open**
restores and opens that scenario, **Discard** starts on Home as usual.

Each time the app starts, a card at the
top of Home, **Fetch or update reference data?**, offers to check for
newer reference data (support data, space weather, Earth orientation).
Tick what you want and press **Fetch now**: the download runs while you
carry on, and a note at the bottom right sums it up when it is done.
**Not now** hides the card, and nothing is downloaded (**Settings >
Reference data** downloads later). Home looks like this:

![Home: the navigation rail on the left; Start from scratch, Open and the recent scenarios; the template cards in groups by category, with the category list and the filter above them; template 22 selected and its description on the right](docs/images/load_scenario_tab.png)

A few things to notice right away:

* The **navigation rail** on the left holds the app's areas, top to
  bottom (`Ctrl+1` to `Ctrl+7`):
  * **Home**: where you start. **Start from scratch** (**New blank
    scenario**), **Open a scenario file...** and your **Recent
    scenarios** on the left; a card per template in the middle, in
    groups by category (**Getting started** first, each group from
    simple to advanced), with a category list and a text filter above
    them; the selected template's description on the right.
  * **Scenario**: the scenario tree on the left and the page of the node
    you pick beside it: **Overview** (Explain: what the scenario does, end
    of Section 7), **General**, **Environment**, **Spacecraft** with
    a node per spacecraft, and under each one a node per part of its page
    (**Orbit / mass**, **Sensors / actuators**, **Attitude control**,
    **Power / propulsion / link budget**, **3D model**,
    **Budget (AD10)**; orbit-only scenarios have no sensors or attitude
    control), **Ground stations** with a node per station, **Mission
    sequence**, **Monte Carlo** and **Assumptions** (Section 6). A node with
    problems shows how many after its name: in red when one of them is an
    error, in yellow when they are all warnings. Hover over it to see how
    many of each there are. At the top, **Form · JSON** switches between
    these pages and the scenario as text (Section 6), and **3D Model...**
    opens the 3D model editor for a spacecraft.
  * **Run**: Run, the run mode (**Single · Monte Carlo · SIL**),
    **Cancel Run**, **Open Monte Carlo Results...** and
    **Check Reference Data** at the top; under them the **Run** page
    (what the next run uses, for the mode chosen: **Live plot** and
    **Show in 3D View while running** with its pace for a single run,
    the archive folder for a Monte
    Carlo batch, the spacecraft and program for a SIL run; each applies
    as you change it), **End of Life** (the re-entry estimates,
    Section 11), **Design Checks**, **Thermal** and **Plan** (Section 6),
    **History** (every run: its
    status, mode, start, how long it took and whether it is saved; see
    Section 7, Compare) and the **Log** (what the app logged in this
    session: each run's start, end, warnings and where it is saved, in a
    fixed-width font, filterable by level and text, with **Copy**; a
    failed run opens it at its warnings and errors). A run's progress is
    in the status bar, not in the Log; the log file (**Open log file**)
    keeps every line.
  * **Results**, which fills in when you run something (Section 7), with
    the run's **Overview** (its headline figures), the **Plots**, the
    **Dashboard**, the mission **Output**, **Compare**: your saved runs,
    the open scenario's, of this session and earlier ones, side by side (a summary with
    differences, the inputs that differ, the events and overlaid plots),
    and, last, a **Monte Carlo** view when the scenario has Monte Carlo
    on or a batch is open (Section 10).
  * **Budgets** (`Ctrl+5`): the budgets of a spacecraft, without a run.
    **Equipment** edits its equipment list, its power modes, its system
    modes and its power settings in tables; **Power** gives its power
    budget per system mode; **Mass** its mass budget; **Pointing** its
    pointing error budget (Section 6, "The pointing error budget");
    **Propellant** its delta-V and propellant budget (Section 11; until
    2.10.0 this was **Run > Budget**). With several spacecraft, pick one
    at the top ([Equipment list and power budget](docs/user-manual/budgets.md)).
  * **Timeline**: passes, eclipses, burns and mode changes (Section 7).
  * **Reports**: **Exports** and **Flight Software** (export the
    attitude flight software and run it in the loop, Section 6). The
    header's **Reproduce a Bundle...** runs a reproduction bundle again
    and compares it with the bundle (Section 7, "Reproduce a bundle").
    **Exports** lists every file the app writes: plot data (CSV), plot
    images (PNG, SVG, **Export all**), the reproduction bundle
    (`spacemissionstudio reproduce` runs it again, Section 7), events,
    mission output, the Monte Carlo runs table, the lifetime estimate,
    the budget, the flight-software project, the SIL report, the 3D
    model, the CCSDS orbit files and the run comparison (JSON). A long entry wraps onto a second
    line, so every entry reads whole. Each row gives the
    format, the view and button that make it, where it goes by default,
    the provenance written with it (the versions, the run or the
    scenario's SHA-256 and the time, in the file or beside it; the 3D
    model has none), and when this computer last
    wrote one, in UTC (hover for the path). Double-click a row, or select
    it and press `Enter`, to open the view that makes it. The table fits
    the window: a text too long for its column ends in "…", and the
    pointer over it shows it whole.
  * **Settings**, at the bottom: **Appearance** (**Theme**, three
    segments: **System**, light or dark as your desktop is, the default;
    **Light** or **Dark**; a new theme applies at once, to every open
    view, and **View > Theme** is the same choice; the **UI scale**,
    90, 100, 110 or 125 %, from the next start, unless the
    `QT_SCALE_FACTOR` environment variable sets one; **Reduce motion**:
    notifications appear and go without fading; **Plot units**: the
    plots, the run comparison and the Thermal plots' time axis in
    **Display units (altitudes in km, °, h)**, the default: altitudes,
    semi-major axes and distances in km, angles in degrees, body rates in
    degrees per second, wheel speeds in RPM and the elapsed time in hours
    (position stays in m, velocity and delta-V in m/s); or
    **As recorded**, the values and units the run recorded and the CSV
    exports hold, SI (m, rad, rad/s), with the elapsed time in seconds;
    the exports are SI either way), **Reference data**,
    **Network** (**Work offline**: no download can start; locked, with
    the reason, when your administrator or the
    `SPACEMISSIONSTUDIO_OFFLINE` environment variable sets it; the hosts
    each download may contact; **Open the network log**, every network
    use allowed or refused: [Network use and offline mode](docs/reference/network.md)),
    **Change history** (**Author**: the name each save records in the
    scenario's change history, the command line's too; empty: your user
    name), **Layout** (check boxes: **Panels**, the menu bar, the
    **Inspector** and **Problems** panels; **Status bar**, all details;
    **Navigation rail**, icons only; each does what its **View** menu
    item and shortcut do; then **Reset Layout**),
    **Keyboard** (every shortcut, by category; `Ctrl+C` copies the rows
    you select) and **About** (the version and the
    licence; **Third-Party Licences...** shows the EUPL-1.2 text and the
    licences of everything the package contains).
  * **Help**, at the bottom: this manual (`F1`). The rail's last button
    shows the areas as icons only, or with their names.

  In this manual, a path such as **Budgets > Propellant** is an area of
  the rail and its page. When the window is too short for the area names,
  the rail shows only the icons; point at one for its name.
* **Fields show their unit after the number**: "550.0 km", "97.59°",
  "1.000 m²"; a field with no unit is a plain number (a coefficient, a
  fraction). This manual and the app's messages name a field with its
  unit in brackets, "Dry mass [kg]", as the scenario file does. Typing a
  number replaces the number only; the unit stays. An optional group
  (Station keeping, Power budget, Monte Carlo, ...) shows only its title
  while it is off; tick it to see and set its fields.
* The **menu bar** at the top holds every command, by menu:
  * **File**: New Scenario, Open..., **Open Recent** (the same recent
    scenarios as Home), Save, Save As..., Change History..., Export Orbits
    as CCSDS..., Export Ephemeris as CCSDS OEM... and Export Reproduction
    Bundle... (the run shown, as Results › Plots › Export all... does),
    Export Run Comparison... (Results › Compare's **Export JSON...**),
    Reproduce a Bundle... (Section 7) and Quit.
  * **Edit**: Undo, Redo and **Settings...** (`Ctrl+,`).
  * **View**: the Inspector, Calculation and Problems panels, Explain,
    **Own Windows** (a view in a window of its own, below), **3D View**
    (Show Globe, Show Map, Show Globe and Map), the menu bar itself, the
    rail as icons only, the theme, Reset Layout and the command palette.
  * **Go**: the seven areas (`Ctrl+1` to `Ctrl+7`) and the **Time Cursor**
    moves of Results.
  * **Run**: Run, Cancel Run, the run mode, Live plot, End of Life,
    Budget, Design Checks, Thermal, Plan, Open Monte Carlo Results... and
    Run This Case (`Ctrl+Shift+R`, below).
  * **Tools**: 3D Model..., Flight Software, three submenus, Link Budget
    at a Geometry... (Section 6, "Data handling and the downlink"), Check
    a CCSDS File..., Reference Data..., Check Reference Data and
    Space-Weather File of the Run (Section 6, Environment). The
    submenus:
    * **Scenario**: Add Spacecraft, New Spacecraft from Template...,
      Generate Walker Constellation..., Generate Phasing Formation...,
      Generate ROE Formation..., Add Ground Station, Add Operations
      Section, Add Activity Type, Add Target, Add Request and Add What-if
      Event. Each command shows its page and does what the button on
      that page does.
    * **Budgets**: Add Equipment Item, Remove Equipment Item and Copy as
      CSV.
    * **Pointing Budget**: the commands of the pointing budget (Section 6,
      "The pointing error budget").
  * **Help**: this manual, Keyboard Shortcuts, Third-Party Licences... and
    About (a small window with the version, the Basilisk version and the
    licence, and buttons for the third-party licences and this manual).

  A menu item shows its shortcut and is greyed out when its command is.
  **View > Menu Bar** hides the menu bar (the window remembers it); every
  shortcut and the command palette still work, and **Settings > Layout**
  or the palette ("menu bar") shows it again.
* Every command is also in the **command palette**: press `Ctrl+K`, or
  click the search field in the top bar, and type part of its name
  ("save as", "budget", or a spacecraft's name). The palette also lists
  these items:
  * each page, panel and Settings section ("Go to ›");
  * each template;
  * each export ("Export ›"): it opens the view that makes the export,
    as a double-click in **Reports › Exports** does;
  * the series of the run shown.

  [Feature access](docs/reference/feature-access.md) gives the place in
  the app of each feature.
* **Drop-down lists** open below their field, at most 12 rows high with a
  scroll bar. A list of 12 entries or more has a **Type to filter** field
  at its top: just type while it is open and only the entries containing
  what you typed stay; the first is selected, the arrow keys move, `Enter`
  picks, `Esc` closes.
* The **Inspector** panel on the right (`Ctrl+I`): the field you are in,
  its value, the range it accepts and its help (a button or tab shows
  nothing there). A new window narrower than 1440 pixels, or on a
  narrower screen, starts without it, to leave the room to the page;
  `Ctrl+I` shows it. **Explain**, a live
  summary of what the scenario does, is the scenario tree's **Overview**
  (end of Section 7); its name in the tree says how many things there are
  to check.
* The **Problems** panel at the bottom (`Ctrl+J`): what does not validate,
  what looks implausible, and the warnings of the run shown in Results, as
  a table (it is the one place where a warning is written out; the top bar
  and the status bar only count them): **Severity** (an icon and the
  word), **ID** (the field it is about), **Object** (the scenario, the
  propagation setup, a spacecraft or ground station, the mission
  sequence, or the run a run warning comes from) and **Message**. Errors come first, and the warnings stay
  listed while there is an error; click a column's heading
  to sort by it, and `Ctrl+C` copies the selected rows. Double-click a row,
  or select it and press `Enter`, to go where it is fixed: the field on
  its page of the Scenario area (the **General** or **Environment** page,
  a spacecraft's or ground station's page, the mission sequence step), or
  a spacecraft's 3D model editor, with the problem named at the top and
  under the field. A new window starts without it: an edit that makes the
  scenario invalid opens it, and so does a run that cannot start.
  Warnings, and the problems of a file just opened, only add to the count
  in the status bar and the top bar; click the count to open the panel.
  Hold the pointer over a warning to see the rule behind it: what it is,
  what it found against its limit, why it matters, how to fix it and how
  to override it, with the parameter that sets the limit. An error past
  one of the scenario file's limits (a run over 10 years, more than 1000
  spacecraft, a name over 64 characters) shows its rule the same way
  ([The scenario file's limits](docs/models/scenario-limits.md)).
* The **Calculation** panel, a tab beside the Inspector: how a computed
  number was reached. **Show calculation** on the **Propellant** and **End of
  Life** pages, and beside the link budget on the Dashboard, opens it, and
  so does a card of the run's **Overview**. The **Link Budget at a
  Geometry** window has one too. It gives the result, the equation and the standard it comes from, then
  each input and intermediate value with its unit and, under it, its
  source: a scenario field (`scenario:`), a named parameter at the value
  in effect (`parameter:`), a physical constant (`constant:`), a series
  of the last run (`last run:`), or a value computed on the way
  (`computed:`). An input that is another computed number has an
  **Open** button to its own calculation; **Back** returns. **Copy** puts
  the calculation on the clipboard as text, as the command line's
  `--explain` prints it. A new window starts without it.
* `Ctrl+I` and `Ctrl+J` show and hide their panel, and a panel they show
  takes the keyboard. Each panel's title bar has two buttons: **Float**
  puts the panel in a window of its own (its button then reads **Dock**
  and puts it back), and **Close** hides it. `Tab` reaches them and
  `Space` presses them; point at one to read what it does. Drag a panel
  by its title elsewhere, or put them all
  back as a new window has them with **Settings > Layout > Reset
  Layout**. The app remembers the layout (the panels, the rail, the
  dividers' positions) for each scenario file: open a file again and its
  layout comes back. A file without one keeps the layout on screen.
* A **top bar** across the window, under the menu bar and above the
  panels, names the scenario and says whether it
  has unsaved changes ("Unsaved changes", "Unchanged", "Saved" or "Not
  saved yet", with an icon), where it came from ("from template 22", or
  the file's name) and when it last ran, how it ended and how long it
  took; under that, where you are ("Scenario › Spacecraft › sat-1").
  Point at the line to read all of it when it is cut. On its right:
  while the scenario has any, the number of problems (a click opens
  **Problems**), then **Undo** and **Redo**, **Save**, **Run** with its
  mode and the search field of the command palette. **Undo**, **Redo**
  and **Save** are framed buttons; **Run** is the one
  blue button. It is grey when no run can start (no scenario open, an
  error in the scenario, a run going); point at it to read why.
* Every area has its title at the top, with its commands beside it. When
  they have no room for their names they show their icons; point at one
  to read its name. Runs are numbered in the session
  ("Run 2, 12:19"): the top bar, the plots' provenance line and the
  traces of a comparison name them.
* When a run ends, a note at the bottom right says so: "Run 2 complete
  in 6 s: 4 passes, 15 eclipses". A note sits in the work area, above
  the status bar and beside or above the panels, and moves up so that it
  covers no button or field; a click on it goes to what is under it. A run that cannot start once it is
  asked for (Monte Carlo turned off, for example) or that
  fails says why in a note and the status bar and opens where it is
  dealt with: **Problems** at the field, the Monte Carlo page, or the
  **Log** at its errors. The message stays in the Log. Message boxes are
  kept for questions such as replacing a file.
* The status bar at the bottom shows the run going on: what it is doing
  ("Propagating: day 0.4 of 1"), a progress bar, the time so far and an
  estimate of the time left, and **Cancel** (`Esc`). When no run is going,
  a tag there says how the last one went: **No run yet**, **Run 2: done
  in 6 s**, **Failed** or **Run 2: cancelled**. While a scenario is open
  it shows the problems ("1 error · 2 warnings", or
  "No problems"; click it to open **Problems**); with none open, neither
  the tag nor the problems show. A message that names a file shows the
  file's name; a longer message is shortened in the middle, so its end
  stays in view, and pointing at the bar shows all of it. It always
  shows the Basilisk
  version ("(not qualified)" when it is not the verified 2.12.0), the
  reference data ("all OK", or how many files need attention; click it
  to open the **Reference data** window), how far the Earth orientation data is high
  accuracy, and the frames runs use (EME2000 for orbits and results,
  ITRF93 or IAU_EARTH for ground stations, UTC for dates).

The app opens on **Home** deliberately: picking a
starting point is the natural first move for everyone, whether you end
up using a template as-is or editing it into something new. Its first
choice, **Start from scratch** (**New blank scenario**), does what
**New Scenario** (Ctrl+N) does: an empty mission, with a guide to it on
its Scenario page ("Building your own scenario, step by step", below).

* **Recent scenarios** lists the last 10 scenario files you opened or
  saved, newest first, at once. A template opens as an unsaved scenario,
  so it is listed once you save it (`Ctrl+S` asks where); its card stays
  on Home. With no file yet, the list says so. `Enter` or a double-click
  opens one; hover over it for its
  folder. A file that was moved or deleted says **(missing)** with a
  warning icon; `Delete` takes the selected entry off the list (the file
  stays where it is) and **Clear** empties it.
* The **template cards** are in groups by category, in this order:
  **Getting started**, **Orbits and orbit keeping**, **Maneuvers and
  Mission Sequence**, **Attitude and control**, **Power, communications
  and data**, **Spacecraft model, thermal and budgets**, **Operations
  planning**, **Uncertainty (Monte Carlo)** and **Deep space and
  navigation**. Each group has a heading with one line on what its
  templates show, and goes from simple to advanced. The numbers in the
  names only identify the templates (they tell in which order they were
  added); they are not an order. The count beside **Templates** is the
  number of templates; while a filter hides some, it says "6 of 37".
* Each **template card** says, all read from the template file itself:
  the attitude mode (**Orbit only** or **Full attitude**, with its
  pointing mode) and how many spacecraft; the central body and the
  orbit (its altitude, or the altitudes of its lowest and highest points
  when it is not circular, the inclination, and "Sun-synchronous" when
  it is); and the first sentence of the template's description. Two
  filters above the cards narrow them, and a card must pass both: the
  category list (**All categories**, or one category) and the **Filter
  templates** box (every word you type must be in the card: "monte
  carlo", "formation", "mars"). When no template passes, Home says so,
  with **Show all templates**, which clears both.
* Click a card to select it: the selected card has an accent edge, and
  its whole description appears on the right, with **Open template** and
  **Customize and open...**. **Open template** (or a double-click on the
  card, or `Enter`) opens the template as it is. **Customize and
  open...** first asks for the template's key settings in a short
  wizard, then opens the result as a new, unsaved scenario (Section 5).
  The keyboard reaches the cards with `Tab`; the arrow keys move between
  them (`Up` and `Down` by a row on the screen, also into the next or
  the previous group) and `Enter` opens one. The headings are not `Tab`
  stops.

### Open a view in its own window

Three bigger views can open in a window of their own, beside the main
window or on a second screen: **Results › 3D View**, **Run › Thermal**
and the **Budgets** area. The 3D View's 2D map can too, on its own
(Section 9).

* Show the view and press `Ctrl+Shift+D`, or click the **Open in Own
  Window** button at the right end of the view's toolbar (Budgets: at the
  right of its tabs). **View > Own Windows** and the command palette
  (`Ctrl+K`, type "own window") have the same commands, one per view.
* It is the same view, not a copy: it keeps its run, its camera, its
  playback, its tables and what you typed. A run shown live goes on in
  the window.
* In the main window, the view's tab says "3D View is in its own
  window", with **Bring Back** and **Show Window**.
* To bring the view back: press `Ctrl+Shift+D` in its window, click
  **Bring Back** (in the main window or on the view's toolbar), or close
  the window.
* The window remembers its size and place for the next time. If that
  place was on a screen that is gone, the window opens over the main
  window. On Wayland the desktop places the window; only its size is
  kept.
* The window has the same theme, and the main shortcuts work there too:
  `Ctrl+K`, `Ctrl+S`, `Ctrl+R`, `Esc` (Cancel Run) and, for Budgets, the
  Budgets keys.
* Every view starts in the main window. With no scenario open, and when
  you quit, every view goes back.
* Budgets in its own window counts as shown: it is computed after each
  edit, and **Remove Equipment Item** and **Copy as CSV** act on it. Its
  **Spacecraft** list goes with it.

| Keys | Does |
|---|---|
| `Ctrl+Shift+D` | Open the view shown in its own window; in that window, bring it back |
| `Ctrl+K` | The command palette, over the window you are in |

## 4. Your first simulation, in five minutes

1. **Pick a template.** Home shows the built-in example missions as
   cards, in groups by category, each group from simple to advanced. The
   numbers only name the templates; they are not an order. In the first
   group, **Getting started**, "01 - Two-body circular orbit" is the
   simplest possible case (one satellite, one orbit, nothing else going
   on) and a good first choice. To see one group only, pick it in the
   category list above the cards (**All categories** shows them all);
   the filter beside it finds a word in the templates' names and
   descriptions. Click the card once; its description appears on the
   right, explaining what it demonstrates and what to look for.
2. Click **Open template** (or press Enter on the card, or double-click
   it). The
   app shows the mission's **General** page – you don't need to look at
   or understand it yet, just confirm something loaded (its name appears
   in the "Name" field at the top).
3. Click **Run** in the top bar (or press `Ctrl+R`).
   The mode beside it says what Run starts: **Single run** here. While it
   runs, the status bar shows what it is doing ("Propagating:
   day 0.40 of 1"), how far it is, the time so far and, once it can tell,
   about how long is left; **Cancel** (`Esc`) stops it. A short run like
   this one finishes in seconds.
4. When it finishes, the app switches to the **Results** area
   automatically. Click a plot in the catalog on the left (e.g. a
   spacecraft's position) to see it, or tick several to see them side by
   side. Hover over a plot to read exact values at any point.
5. Done exploring? **Export CSV...** saves every plotted
   quantity to a folder of `.csv` files you can open in a spreadsheet.

That's the whole loop: **pick -> open -> run -> look at Results.**
Every other feature in the app builds on top of this one. Try a few
more templates before moving on – the cards' descriptions (and
[`spacemissionstudio/scenarios/templates/README.md`](spacemissionstudio/scenarios/templates/README.md))
tell you what each one teaches, from simple circular orbits up through
constellations, formation flying, attitude control, and propellant
tracking.

**Nothing happened when you clicked Run?** See
[Section 11](#11-common-questions-and-problems) – the most common
cause is that Basilisk, the simulation engine itself, isn't installed
yet; the app will say so clearly rather than failing silently.

### Which template next?

Each template shows one idea, so a few at a time is plenty. Home and the
[template catalog](spacemissionstudio/scenarios/templates/README.md) put
them in categories, each from simple to advanced. Work down a category,
or pick the one you need:

| Category | Templates, simple to advanced | What you learn |
|---|---|---|
| Getting started | 22, 23, 01, 02 | A realistic satellite with drag and a ground station; a complete small satellite with hardware, a radio link and a Mission Sequence; an ideal orbit; what Earth's shape, the Sun and the Moon do to it |
| Orbits and orbit keeping | 39, 42, 45, 18, 03, 40, 04, 05, 24, 29 | An orbit from a TLE or a state vector; drag from a tabular atmosphere and the lifetime; the Sun at the 95th percentile over a run past 104 days; station keeping against drag (low orbit) and drift (geostationary); continuous low thrust; a Walker constellation; a formation held by two different control laws; a passively safe formation in relative orbital elements |
| Maneuvers and Mission Sequence | 08, 16, 46 | Mission Sequences: an impulsive burn, a Lambert transfer; assignments, a loop, a check and a script block |
| Attitude and control | 06, 07, 41, 15, 10, 11, 17, 12, 13, 14, 47, 21 | Attitude control, ideal and with real hardware; velocity pointing with a magnetometer and navigation errors; pointing at the Moon; gravity-gradient torque; thrusters for pointing and the propellant they use; unloading wheels with thrusters or torque rods; finding the Sun with sun sensors; sensor faults; surface torques from a facet model |
| Power, communications and data | 19, 26 | Power and a radio link working together; data from instrument to ground |
| Spacecraft model, thermal and budgets | 28, 43, 32, 38, 27, 20, 33, 34 | A 3D model and the mass properties from its parts; cylinders, spheres and an imported mesh; equipment mounted, with fields of view, a plume and the mass budget checked; an equipment list with the power, mass, pointing and propellant budgets; flexible wings swinging in a turn; thermal sensors; a thermal model in hot, cold and safe-mode cases; flexible arrays in the thermal model |
| Operations planning | 35, 36 | A week of planned operations: targets, passes and calibrations scheduled against the battery, the memory and a contact budget, flown and checked in the simulation; three spacecraft sharing two stations |
| Uncertainty (Monte Carlo) | 09, 25, 37, 44 | Monte Carlo batches: mass, orbit insertion, drag; requirements, statistics and sensitivity; attitude, inertia, body rate, SRP and density |
| Deep space and navigation | 30, 31 | Estimating an orbit around Mars from camera images of the planet; flying around asteroid Eros with its shape's gravity and navigating from its landmarks |

**Starting your own mission?** Open **22** (a realistic satellite, orbit
only) or **23** (a complete small satellite with hardware, a radio link
and a Mission Sequence), use **Save As...** (Ctrl+Shift+S), and change it step
by step (Section 6).

## 5. Tweaking a template without the full editor

Say "22 - Starter: your first LEO satellite" is close to what you
want, but you'd like a lower orbit or a heavier satellite, without
learning the full Scenario Editor. Select the template's card on Home,
then click **Customize and open...** in its description on the right:

![The Customize dialog for template 22: its key settings first, every other setting below, with a section list and a filter on the left](docs/images/customize_wizard.png)

It opens one window with every setting of that template, pre-filled
with its current values: the handful that matter most under **Key
settings** at the top, then everything else grouped by spacecraft and
topic. The list on the left jumps to a section; the filter box finds a
setting by name ("drag", "duration"). Change what you like, then
**Open in editor**: the result opens in the Scenario Editor, ready to
run. The original template file on disk is never modified, whether you
use this dialog or the full editor – so you can always come back to a
clean copy later.

## 6. A tour of the Scenario Editor

You don't need to understand every field here to use SpaceMissionStudio –
most people start from a template (Section 4) or its customize wizard
(Section 5) and never touch most of this. This section is for when you
want to build something more specific, or just want to know what you're
looking at.

![The scenario tree with template 22 loaded and its Scenario page open](docs/images/scenario_editor_tab.png)

The scenario is a tree on the left of the **Scenario** area, in roughly
the order you'd fill it out for a brand-new scenario. Pick a node to edit
its page; what you change there applies as you type (Undo, Ctrl+Z, takes
it back), and a page whose values do not validate marks the field, lists
it in **Problems**, and keeps the scenario from running until it is
fixed:

* **General** – the mission's name, its **Simulation mode**
  ("Full attitude" if you need sensors/actuators/pointing control, or
  the simpler "Orbit only" if you just care about trajectories; a blank
  scenario starts in Orbit only), the **Epoch** (the real calendar
  date/time the simulation starts, in UTC), the **Build your mission**
  guide (the steps to a first run, and what else the tool does) and a
  free-text **Description**.
* **Environment** – which planet you're orbiting, how detailed its
  gravity model is (spherical harmonics for Earth, to degree 180, and
  Mars, to degree 80), which other bodies' gravity to include (Sun, Moon,
  ...), the numerical integrator, how long to simulate, and atmospheric
  drag/space-weather settings. **Atmosphere model**: NRLMSISE-00 with
  real space weather, the simple exponential, or **Tabular**, one of the
  published profiles Basilisk ships (**Atmosphere table**: the US
  Standard Atmosphere 1976 to 86 km, Earth-GRAM 2016's to 200 km,
  NRLMSISE-00's to 499.5 km), with no drag above its top
  ([Environment data](docs/models/environment-and-data.md); template 42 flies the tabular model and
  compares it with the others).

  **The space-weather file the run reads**, under the space-weather
  fields, shows the file before you run:
  * the file and its days: the run's days and 10 days on each side;
  * the data file that it is made from, and the days of that file;
  * the MSFC prediction, when the run needs it;
  * the notes on the data, for example a forecast and its percentile.

  It is the file that `spacemissionstudio spaceweather-resolve` names.
  The app finds it again when you change the source, a file, the solar
  activity, the duration or the epoch. When a run cannot read its space
  weather, the sheet says why. **Tools › Space-Weather File of the Run**
  opens it. With a Mission Sequence its steps decide
  how long the run is; a note under **Duration** then says how long
  ("58 min + 2 event or condition stops"), and Overview shows the same. The rkf45 and rkf78 integrators adapt
  their steps inside each dynamics step to a relative error of 1e-10
  (recorded in the run's provenance; a project configuration can change
  it, `dynamics.integrator_relative_tolerance`); Euler and RK2 take fixed
  steps.
  Keep the dynamics step at 60 s or less: above that the orbit loses
  accuracy whatever the integrator (a one-day test orbit was 11 m off at
  300 s and 8.6 km at 1800 s), and Explain says so. **Random seed**
  (default 0): each sensor's noise, the navigation error and random
  faults draw from a seed of their own, derived from this one and the
  device's name, so no two devices draw the same noise. The same seed
  gives the same run; change it for another realisation of the noise. The
  run's provenance lists every seed.
* **Spacecraft** – the list of spacecraft in the mission, and under it a
  node for each one. A spacecraft's page has a node per part: **Orbit /
  mass**, **Sensors / actuators**, **Attitude control**, **Power /
  propulsion / link budget**, **3D model** and **Budget (AD10)**
  (Section 11). In the list,
  **Edit** (or a double-click) goes to the spacecraft's node, and
  **Add** adds one with the default values and opens its node, ready to
  set up (Remove or Undo take it back). **New from template...** adds a complete
  spacecraft from a 100-500 kg preset instead of a blank one, and opens
  its node too. On **Sensors / actuators**, pick a device in a list to
  edit it in the form under the list; **Add** adds one of the first kind
  with its template's values, and changing its **Kind** shows that kind's
  parameters. An edit applies as you type, once it is valid; one that is
  not (a name already taken) is not applied, and the form says why. An orbit can be specified as classical orbital
  elements (semi-major axis, eccentricity, inclination, ...), Cartesian
  position/velocity, or a TLE (the format real tracked satellites are
  published in) – pick whichever you have on hand. Switching between
  them asks first: **Convert and switch** keeps the same orbit (it shows
  the values before and after, converted by Basilisk's own `orbitalMotion`
  at the scenario epoch), or **Use the ... page's values** takes what that
  page already holds. A TLE is never made from the other forms: it holds
  SGP4 mean elements fitted to tracking data. Template 39 flies one orbit
  of each form. **Import CCSDS OPM/OMM...**
  sets the orbit from an orbit file another tool or an operator wrote
  ([Exchange orbits with other tools](docs/user-manual/orbit-files.md)).
  There are also **Generate Walker constellation...** and **Generate
  phasing formation...** buttons here for building multi-satellite setups
  automatically instead of adding spacecraft one at a time; a Walker
  constellation can hold its spacing (**Hold each plane's spacing**).
  On the **Orbit / mass** page, **Surface facets** describes the spacecraft as
  flat plates (**Box + solar array...** fills in a bus and an array).
  Drag and solar pressure then follow the attitude, and an off-centre
  plate adds a torque the wheels must absorb (template 21).
* **Ground stations** – optional stations on the ground to check
  visibility/communication with (each spacecraft's contact windows,
  signal link margin, etc.), each a node with its own page. **Add** adds
  one and opens its page.
* **Mission sequence** – an optional, ordered list of commands (coast
  for a while, do a burn, take a snapshot, ...) for missions more
  complex than "just propagate forward for N days". Each step reads as a
  sentence ("Propagate until sat-1's next pass over berlin-gs starts"),
  with its kind's icon. Pick a step to edit it in the form beside (or,
  on a narrow window, under) the list; it applies as you type. **Add
  step** adds one after the selected step, **Add inside** one inside an
  `if` or `while`; drag a step to move it (into an `if`/`while` too), or
  use **Move up**/**Move down** (Alt+Up, Alt+Down). Untick a step to
  leave it out of the run, as if it were not there; it is still checked
  for problems, and a sequence with every step unticked runs for the
  set duration like a scenario without one. A step with a problem is
  shown in red, the problem over its form. A propagate can stop
  after a duration, at an epoch, or at an event: periapsis, apoapsis, or
  the start or end of the next pass over a ground station
  (`pass_start`/`pass_end`). A `pass_start` issued during a pass waits
  for the next one. Explain (**Overview**) lists each station's first pass and
  how long it lasts. The steps decide how long the run is, but the space
  weather for drag is loaded for the **Duration** and 10 days after it,
  and the Earth orientation files are checked for the run: a sequence
  that would go further stops with a message saying where, rather than
  run on held values. Set the Duration to cover the whole sequence.
  A `maneuver` or `lambert_transfer` burn is an
  instant change of velocity only: it uses no propellant and leaves the
  mass unchanged. For propellant, use the **Budgets > Propellant** page (Section 11)
  or a fuel tank with station-keeping or constant thrust (continuous
  low thrust in the orbit frame; template 40).
* **Operations** – only while the scenario has an operations section
  (Section 6, "Operations planning"): the planning horizon and the
  geometry, and a page each for the activity types, targets, requests,
  station planning, spacecraft planning, the scheduler, the what-if
  events and the verification tolerances.
* **Monte Carlo** – see Section 10.
* **Assumptions** – the rules and margins the analyses use, each with
  its value in effect, unit and source, and the project configuration
  file the scenario names: **Choose...** an existing one, **New...** to
  write one listing every parameter (commented out), or **Remove**.
  Select a parameter to see what it controls and the values it may take,
  then **Set** a value or **Reset to default**; the value is checked and
  written into the file, on its own line, so the file's comments stay.
  Changed values are in bold, and **Changed values only** lists just
  those. See [Change a parameter](docs/user-manual/project-configuration.md).
  Installed plugins (your organization's own parameters, checks and
  models) are named under the file field, with any that could not be
  loaded; see [Add your own models and rules](docs/user-manual/plugins.md).

**Form · JSON**, at the top of the area, shows the scenario as it is
saved, as text you can edit, in place of the tree. An edit there applies
to the pages half a second after you stop typing, checked as when a file
is opened; an edit on a page shows there. Text that is not JSON (a
missing comma) is not applied: its line is marked, the banner says where
and what is wrong (its count shows on **JSON**), and the scenario cannot
run or be saved until it is fixed, discarded or another scenario is
opened. Going back to **Form** applies an edit still waiting, and is
refused while the text is not valid: fix it, or press **Discard** to put
the scenario's own text back.

The text is coloured by what each part is (keys, text values, numbers,
`true`/`false`/`null`), with line numbers, the cursor's line shaded and
the bracket matching the one at the cursor in bold. Each problem the
**Problems** list shows is also marked in the text, at the value or key
it is about: a wavy red underline for an error, amber for a warning,
and a dot of the same colour beside the line number. Point at it to read
its message, or put the cursor on it: the message then shows under the
text ("At the cursor: ..."). **F8** goes to the next problem and
**Shift+F8** to the previous one. A problem about the scenario as a
whole, with no single place, stays in Problems only. Enter keeps the
line's indentation (two spaces more after `{` or `[`).

![Template 22 on the JSON page with "dry_mass_kg" misspelt: the key underlined in red with a dot beside line 33, and under the text "At the cursor: 'dry_mas_kg' is not a field of SpacecraftConfig; did you mean 'dry_mass_kg'? (Ctrl+. offers fixes)"](docs/images/json_page.png)

The editor also suggests what can be typed. Inside a key or a text
value, or anywhere with **Ctrl+Space**, a list shows what fits there:
the fields that object can still have (each inserted with its default,
selected so you can type over it), the choices of a field that takes
one of a few values (an orbit's `type`, a sensor's `kind`), the names a
field refers to (a ground station, a spacecraft, a part of the 3D
model), or `true`/`false`. **Enter** or **Tab** inserts the one chosen,
**Escape** closes the list. Each entry's tooltip describes the field.
When the cursor is on a key, the line under the text describes its
field: its type, its default and what it means, with its unit; point at
the key, or press **Ctrl+Shift+Space**, to read it all.

Commands of a code editor work there too (also in the right-click menu):

- **F2** renames the spacecraft, ground station or 3D model part whose
  name is at the cursor (its own `name`, or a field that names it, such
  as a follower's `chief_spacecraft` or a mount's `part`), everywhere the
  scenario names it, as renaming it on its form does. The text is then
  laid out as the file is saved; one **Ctrl+Z** in the text undoes it.
- **F12** goes to where the name at the cursor is defined.
- **Ctrl+.** lists quick fixes for the key or value at the cursor: a key
  the object does not have (marked in red: "did you mean ...?") can be
  changed to the field it is close to, or removed; a value that is not
  one of its choices, or a name the scenario does not have, can be
  replaced by one that is.
- **Shift+Alt+F** lays the text out again (two spaces, one value a line).

Inside a device's `params`, the list offers the parameters its form has
for its `kind` (a wheel's `u_max`, `Js`, ... and its `rw_type` models);
inside a mission step, its `kind`s and, in its `params`, what that kind
of step reads (a maneuver's `spacecraft`, `delta_v_m_s`, `frame`). A
step parameter its kind does not read is marked in amber: the run would
ignore it.

A **validation message** at the very bottom of the Scenario area updates live as
you type, in plain language (e.g. naming exactly which field is missing
or invalid) – you don't have to guess why Run is unavailable. It names
the first problem and how many more there are; **Problems** lists them
all. A message names a field as its form does, after its section ("my-sat:
Station keeping: Reboost thrust [N] must be > 0"); the command line and the
Log give the same message with the field's name in the scenario file
(`station_keeping.thrust_n`).

A value in a file outside the range a field takes (a station 12 000 m
up, where the field goes to 9000 m) is kept, not cut to the range: the
field shows the nearest value it takes, is marked, and Problems says
which value the scenario keeps. Changing the field replaces it. The
spacecraft's fields are checked when its page is first opened.

### Building your own scenario, step by step

The quickest way to a mission of your own is a starter template (22 or
23) and **Save As**. To start from an empty scenario instead:

1. **New Scenario** (Ctrl+N), or **New blank scenario** on **Home**. The Scenario page opens with **Build your mission**: the steps
   below, each with its state (*Needed*, *Optional*, *Done*, *Ready*) and
   a button to its page, and **There is more**: what else the tool does
   (Full attitude, the mission sequence, constellations and formations,
   Monte Carlo, the analyses, other central bodies, the templates), each
   with a button to where it is set. Give the scenario a **Name** and set
   the **Epoch (UTC)**: the date decides where the Sun and Moon are, how
   dense the upper atmosphere is and when ground stations see you. A blank
   scenario starts in **Simulation mode** *Orbit only*, the simplest
   (Section 1 explains the choice); switch to *Full attitude* (or press
   **Switch to Full attitude** in the guide) when the mission needs
   attitude, sensors, actuators or power.
2. **Environment**: for a satellite around Earth, tick
   **Enable spherical-harmonics gravity** with degree 10, add **sun** and
   **moon** as third-body perturbers, start with a **Duration** of 1 day,
   and leave the atmosphere on the bundled, real space-weather data.
3. **Spacecraft**: **Add**, or **New from template...** for a 100-500 kg
   preset (in *Orbit only* mode it keeps the preset's mass, inertia and
   drag areas and leaves its hardware out); the spacecraft then has its
   own node in the tree. A spacecraft made from a preset says so on its
   page, with how many of the preset's values it still has (hover for the
   ones changed). On its **Orbit / mass** page: the semi-major axis is Earth's
   radius (6378 km) plus the altitude, so 6928 km for 550 km. For an
   Earth-observation orbit, press **Compute Sun-sync inclination for
   this altitude** and **Compute RAAN for LTAN...** (10:30 is the usual
   local time). A value they compute is marked so under its field
   ("Computed: Sun-synchronous inclination at ..."; hover for its source).
   Edit it and the note reads "Edited (computed 97.59°)", with **Give a
   reason...**: the reason you give marks the value overridden, and it is
   kept with the scenario and in every run's provenance. A line under the
   note says what the change does (for 98° in place of a computed
   97.87° at 7000 km: "Not Sun-synchronous: the node moves +0.0157
   deg/day against the Sun, so its local time moves +0.06 min/day ...")
   ([Computed and overridden values](docs/models/value-marks.md)). A
   Walker constellation's computed elements, and a template wizard's
   recomputed inclination, are marked the same way. Scenario > Overview
   lists the values used in place of computed ones, and a run that used
   one says so at the end of its provenance line in Results. Have a
   real satellite's TLE? Choose the TLE orbit type
   and paste it. Then set the **Dry mass**, and tick **Enable atmospheric
   drag** with its area (and **Enable solar radiation pressure**).
4. **Ground stations**: **Add**, then its name, latitude, longitude and the
   lowest usable elevation (10° is common).
5. Look at the top bar: when **Run** is available, the scenario is valid
   (a warning does not stop a run). Otherwise the **Problems** panel (click
   the problem count in the top bar, or `Ctrl+J`) names the field to fix,
   the field is marked in red with the message under it, and its node in
   the tree shows a count (double-click the problem to go to the field). **Overview** (Explain), first in the tree,
   already shows the orbit type, the ground passes and what the
   environment includes, before anything runs.
6. **Save As...** (Ctrl+Shift+S), then **Run** (`Ctrl+R`).
7. Grow it one step at a time, running after each: switch to *Full
   attitude* and pick a pointing mode on **Attitude control**; add
   sensors and actuators; add station keeping on **Power / propulsion /
   link budget**; add a Mission Sequence. When a result changes, you know
   which step changed it. Template 23 is this process, finished.

### Formation control laws

A follower's **Phasing keeping** (the spacecraft's **Power / propulsion /
link budget** page) holds its distance ahead of the chief with one of three laws, set
in **Control law**. All three use the follower's station-keeping
thruster and tank, and none fires in eclipse.

| Law | How it works | Good for |
|---|---|---|
| Drift orbit (default) | When the separation leaves its tolerance, a burn lowers or raises the orbit slightly, the follower drifts back, and a second burn stops it. | Long missions; the fewest firings. |
| Mean orbital elements | Basilisk's `meanOEFeedback`: continuous feedback on all six mean orbital elements. | Holding a separation to tens of metres, at a much higher delta-V. Earth with J2 (gravity degree 2 or more) only. |
| Hill-frame PD | Basilisk's `hillFrameRelativeControl`: holds a fixed point next to the chief. | Close formations, about a kilometre, for short phases. |

Measured on template 05 (550 km, 405 kg, 0.05 N thruster; 90 days with
degree-10 gravity, Sun, Moon and drag):

* Drift orbit kept the follower within 5 km of 50 km (2.3 km RMS) for
  0.014 m/s.
* Mean orbital elements kept it within 65 m (26 m RMS) for 3.3 m/s, about
  230 times as much. Started 5 km off, it closes the gap within a day for
  2.6 m/s.
* Hill-frame PD holds 1 km for about 0.9 m/s a day. It fights every
  natural relative motion, J2's included.
* Hill-frame PD cannot hold template 05's 50 km. Its straight-line
  feedforward needs 6.5e-4 m/s² there, five times what the thruster
  gives. When it asks for more than the thruster can give, it diverges;
  Explain (**Overview**) warns before you run.

Neither Basilisk law was designed for a thrust limit. Their requests are
cut to the thruster's thrust, and requests under half a minimum impulse
bit are not fired. The Basilisk gains are in the same group. The drift
orbit's tolerances apply to the drift orbit only. With a Basilisk law,
the follower's own station keeping never fires: the law follows the
chief's reboosts itself.

### Formations in relative orbital elements

An **ROE formation (relative orbital elements)** (the follower's **Power /
propulsion / link budget** page) holds a follower in a formation around a chief,
given as six numbers in metres: the chief's semi-major axis times each
quasi-nonsingular relative orbital element (D'Amico).

* **a·δa**, the relative semi-major axis: the follower drifts along-track
  while it is not zero.
* **a·δλ**, the relative mean longitude: where along the track the
  follower's centre of motion sits, + ahead.
* **a·δex, a·δey**, the eccentricity vector: an ellipse around that
  centre, this half-size radially and twice it along-track.
* **a·δix, a·δiy**, the inclination vector: the cross-track motion.

With the two vectors parallel the orbits never cross in the
radial/cross-track plane, so a lost along-track spacing cannot bring the
two together: the formation is *passively safe*. The app shows the
closest radial/cross-track approach under the targets table, in the
generator and in Explain (**Overview**), which also draws the vectors.

**Targets** is a schedule: each row holds from its start day to the
next, so a follower can approach and then move to a helix. **Generate ROE
formation...** under the Spacecraft list adds a follower already placed
on its formation (Basilisk's mean-to-osculating J2 mapping), from a
passively safe shape or from the six numbers.

Two control laws fire the follower's station-keeping thruster (its station
keeping itself then never fires), never in eclipse:

| Law | How it works |
|---|---|
| Impulsive burns (planned with the J2 model), default | When the mean ROE leave their tolerances: along-track burns for a·δa and the eccentricity vector, a cross-track burn for the inclination vector, and a drift for the along-track offset. Planned with the J2 state transition matrix (Koenig, Guffanti and D'Amico 2017), fired only in sunlight. |
| Continuous (Basilisk meanOEFeedback) | Basilisk's mean-element feedback, aimed at the elements the target gives. A tighter hold for more delta-V. |

Measured on template 29 (two 150 kg satellites at 550 km, 0.05 N
thrusters, from 2 km behind to a 300 m helix on day 1): the impulsive law
is on target 1.5 days after the switch for 0.56 m/s, then holds within
13 m along-track for 0.026 m/s in 1.5 days; the continuous law is on
target in 0.4 days and within 3 m from day 2, for 1.85 m/s in 4 days.

The chief must be near-circular (eccentricity up to 0.01) and inclined,
around Earth with J2; one run is at most 100 days; a follower cannot
also have phasing keeping.

**Differential drag.** When the two spacecraft feel different drag, the
impulsive law measures how fast their relative semi-major axis decays
(**Compensate differential drag**, on by default) and sets it so the
along-track offset swings evenly about its target between corrections.
With three times the chief's drag area on template 05's follower, a
3-day hold stays within 13 m along-track for 30 burns and 0.036 m/s,
against 27 m, 60 burns and 0.044 m/s without it. See
[Fly a formation with relative orbital elements](docs/user-manual/roe-formation.md).

### Optical navigation

**Optical navigation (camera on the central body)** (the spacecraft's
**Power / propulsion / link budget** page) gives a spacecraft a camera that sees the
central body's disk. Each image is reduced to where the disk's centre is
and how large it is, computed from the true geometry with pixel noise (no
image is rendered). Basilisk's `pixelLineConverter` turns that into a
position relative to the body (the range from the disk's size), and
Basilisk's `relativeODuKF`, a Kalman filter with two-body dynamics,
estimates position and velocity.

The central body must be Earth, the Mars barycentre or the Jupiter
barycentre, with the Sun in the run: images from beyond the **Largest
phase angle** (90° by default, the night side) are not used. In an
orbit-only run the camera points at the body perfectly; with attitude,
point it with **locationPointing** on the central body along the
camera's boresight. Results are under `{spacecraft}.optical_navigation.`:
the filter's error and 3-sigma bounds, one image's error, the disk on the
detector and whether each image was used.

Measured on template 30 (an 18 000 km x 0.2 orbit around Mars, a 40°
512 px camera, 0.5 px noise): one image alone is good to 56 km (median);
the filter, started 68 km off, is within 2 km by day 1 and 1.6 km
(median) after it, up to 12 km just after each night-side stretch. See
[Navigate from camera images of a planet](docs/user-manual/optical-navigation.md).

### Small bodies and landmark navigation

**433 Eros** can be the central body (the **Environment** page, **Gravity**). It needs
two files from **Reference data** (**Download...**, **Small bodies**): its
ephemeris, a JPL Horizons solution from NAIF (1900 to 2100), and Gaskell's
NEAR shape model. **Gravity from the shape model** gives its gravity from
the shape at constant density (Basilisk's `polyhedralGravityModel`)
instead of a point mass; close to an elongated body the difference is
tens of percent. Eros turns once every 5.27 h; results include the
position in its frame (`{spacecraft}.position_P`), and a position inside
the shape is reported as an impact. Runs around Eros are one simulation
of at most 100 days.

**Landmark navigation** (the spacecraft's **Power / propulsion / link
budget** page) places landmarks on the shape. Basilisk's `pinholeCamera` reports the
whole pixel of each one it sees (lit, facing the camera, on the
detector), and the app's own Kalman filter estimates position and
velocity from them, predicting with the shape's gravity. It needs the
shape's gravity and the Sun in the run. Results are under
`{spacecraft}.landmark_navigation.`.

Measured on template 31 (a 35 km orbit over Eros's poles, 100 landmarks,
a 30° 1024 px camera): the filter, started 100 m off, is within 0.35 m
(median) after the first image, up to 4.8 m just after the night-side
stretches. See
[Fly around an asteroid and navigate from its landmarks](docs/user-manual/small-body-navigation.md).

### Data handling and the downlink

**Data handling** (the spacecraft's **Power / propulsion / link budget**
page) gives a spacecraft instruments, an onboard memory and a transmitter,
all Basilisk modules (`simpleInstrument`, `partitionedStorageUnit`,
`spaceToGroundTransmitter`):

* Each instrument writes at a constant rate into its own part of the
  memory. For an instrument that does not run all the time, give its
  orbit-average rate. Housekeeping telemetry is an instrument too.
* A full memory takes nothing more: what does not fit is lost, and the
  run counts it.
* With the **Downlink RF link budget** on, the transmitter sends at the
  link's data rate to any ground station whose link closes: the station is
  in view and the Eb/N0 margin is 0 dB or more (the parameter
  `link.required_margin_db`; a project can require more). It empties the
  fullest part of the memory first.
  After a run, the Dashboard shows the link budget at the time cursor
  (else the run's end) while the station is in view and **Comms
  pointing** has turned the spacecraft to it; its **Show calculation** opens how the margin was
  computed, the range and pointing error taken from the run. **What
  if...** beside it opens **Tools › Link Budget at a Geometry...** at the
  cursor's range, elevation and pointing error. That window gives the
  budget at a geometry that you choose, without a run. Its fields are
  the spacecraft, the ground station, the **Range**, the **Elevation**
  and the **Pointing error**. **Slant range of the orbit at the
  elevation** replaces the range, for an orbit given as classical
  elements. The window shows each figure with its unit and if the link
  closes. **Show calculation** opens how each figure was computed. The
  numbers are those of `spacemissionstudio link-budget`. The Power
  card's **Show calculation** opens how its figures were read: the
  battery series and sample at the cursor, and the state of charge from
  the battery's capacity.
* Instruments and the transmitter can draw power from the power budget.
* The link budget takes nothing for the atmosphere unless a project
  chooses ITU-R P.676-13 (`link.atmospheric_loss: itu_r_p676` in its
  configuration file): the oxygen and water-vapour attenuation at each
  step's elevation, for the station's surface conditions
  (`link.surface_*`). The Dashboard then shows an **Atmospheric gases**
  row. See [RF link, data handling and power](docs/models/link-data-and-power.md#the-atmospheric-gases-atmospheric_loss).

**Antenna pattern** (same group as the link budget) says how the
antenna's gain falls off away from its boresight. The margin then uses
the gain toward the station at every step, from the simulated attitude:

| Pattern | Gain toward the station | Use it for |
|---|---|---|
| Fixed gain | The TX antenna gain, always | An antenna that tracks the station (comms pointing), or a first estimate |
| Patch (cos^n) | The peak gain times cos^n of the angle off boresight, n from the peak gain; behind the ground plane, the front-to-back ratio below the peak | A patch antenna on a body face, before you have its datasheet |
| Gain table | The datasheet's gain against angle, interpolated in dB | A real antenna |

The cos^n model takes the gain as the directivity. A real patch's gain
is below its directivity, so for the same gain its beam is narrower than
the model's (120° wide at half power for 6 dBi): a datasheet table is
closer. Basilisk's own antenna model (`simpleAntenna`) is not used: it
needs a directivity above 9 dB, which a patch does not have.

The run records, per spacecraft, `<sc>.data_handling.stored` (in total and
per instrument), `.downlink_rate`, `.data_generated`, `.data_downlinked`
and `.data_lost`; and per station `<gs>.access_to_<sc>.link_margin_db`,
`.antenna_off_boresight` and `.link_closed`. The Timeline lists each
downlink and how much it sent, and `spacemissionstudio run` prints the
totals. Template 26 shows all of it.

Not modelled: rates that change over an orbit; more than one transmitter,
or adaptive coding; atmosphere, rain and polarisation losses in the link
budget (lump them into the implementation loss); ground antenna pointing,
which is assumed perfect.

### A 3D model of the spacecraft

**3D Model...** at the top of the Scenario area (or `Ctrl+K`, "3d model") opens the
3D model editor; with several spacecraft it first asks which one. The
**3D model** page of a spacecraft opens it too. In the editor,
build the spacecraft from boxes, prisms (an octagonal bus), cylinders,
cones, spheres and panels, or import an `.obj` from a CAD or modelling
tool, and give each part its mass; or import the whole spacecraft from
an IDM-CIC model (IDM-CIC is © CNES) with its masses, and later versions
of it without losing your edits. The import can also add the sensors and
actuators the model names, along the axes its shapes show, place its
thrusters from their plume cones for the design checks, set the power
budget from its power modes and solar arrays, read the values your team
keeps as properties, and put the body frame's origin at the center of
gravity ([Import from IDM-CIC](docs/user-manual/idm-cic.md)). The model then sets the spacecraft's
dry mass, center of mass, inertia and surface facets, and its look in
the 3D views; mass properties can also be typed in or imported from a file.
A model problem in **Problems**, or the "3D model" badge in **Explain**,
opens the editor for that spacecraft too. Its **Equipment** tab mounts
items and the spacecraft's devices on the model, drawn in the view with
their field-of-view and plume cones, and its **Stowed** tab gives parts
their pose folded for launch and shows either configuration. Its
**Materials** and **Budget and launcher** tabs, and the part form's
material, maturity and per-face properties, edit the rest of the model's
data. Step by step:
[Build a 3D model](docs/user-manual/3d-model.md); template 28 is a
worked example.

![The 3D model editor: the parts on the left, the selected part's settings in the middle, the model in 3D on the right and its mass properties below](docs/images/model_editor.png)

### Analyses built on the 3D model

A spacecraft's 3D model can carry its equipment (the sensors, actuators
and antenna already defined, given a `mount`, and items of its own in
`equipment`), a stowed configuration (`stowed`), materials, maturity
categories and a launcher envelope. With them:

- **Run › Design Checks** checks without running: the parts in each field
  of view, the thrusters' torque arms and authority, plume impingement
  (geometry only), the mass budget with AIAA S-120-2006 growth
  allowances, and the stowed spacecraft against the launcher envelope.
  Its findings also show in the Problems panel.
- The spacecraft editor's **3D model** page, group **Model analyses**,
  chooses what a run computes: the disturbance torques (drag and sunlight
  as Basilisk computes them, gravity gradient, residual dipole) with the
  momentum and the wheel and magnetorquer sizing; sensor blinding by the
  Sun, Earth and Moon; antenna obstruction during passes; array shading
  and its power; atomic oxygen and sun hours per face; the brightness
  seen from the ground. After the run they are in **Results › Model
  Analyses**, the plots and the Timeline.
- **Run › End of Life › Re-entry casualty (preliminary)** estimates which
  parts survive re-entry and the casualty risk. It is a preliminary
  estimate, not a substitute for DAS, DRAMA or SESAM.

Every number comes with its method and source
(`docs/models/model-analyses.md`, `docs/models/reentry.md`); ray-cast
results come with their sampling error. Template 32 shows them all. On
the command line: `check-design`, `model-analyses` and `reentry`.

### The pointing error budget

**Budgets › Pointing** (the tab after **Mass**) holds a spacecraft's
pointing error budget: how far the spacecraft can point from where it
should (performance) or from where it believes it points (knowledge),
and with what probability. It needs no run. The ideas are the public
ones of the ECSS control performance standard (ECSS-E-ST-60-10C), in
this app's own words. Every number has a source or reads **TBD**; the
app guesses none.

- **Add Pointing Budget** starts one. If the spacecraft has no budgets
  section yet, the new section holds the pointing budget and nothing
  else.
- **Tools › Pointing Budget** and the command palette ("pointing") have
  each command of this page. **Add Pointing Requirement** has
  `Ctrl+Shift+E`. **Add Pointing Contributor** has `Ctrl+Shift+T`. From
  another area, a command opens this page first.
- **Requirements**: one row per limit. **Index** is the error looked at:
  *absolute* (at any instant), *mean* (over the window), *relative*
  (about the window's mean), *drift* and *reproducibility* (the change
  of the window's mean between two windows). **Axis** is a body axis or
  the *line of sight* (a half-cone). Give the **Limit [arcsec]**, the
  **Probability** (for example 0.9973) and their sources. A new
  requirement has no probability: it reads **TBD** until you give one.
  **Window [s]** and **Stability [s]** are the observation period and
  the shorter window of a relative index. **Interpretation** (temporal,
  ensemble, mixed) and **Modes** are recorded with the requirement.
- **Contributors**: one row per source of error: its **Kind**
  (performance, knowledge or both), its **Behaviour** (bias, random,
  periodic, drift, transient), its **Distribution** and, about each
  axis, a **Spread** (a 1-sigma, a half-width or an amplitude) and a
  **Mean**, in arcsec. A periodic one needs its **Period [s]**. **Source**
  is the source of all its values. Contributors with the same **Group**
  are correlated. **Enters** says which indices the behaviour enters.
- **Add Scenario Sensors** adds the spacecraft's star trackers,
  gyroscopes and sun sensors as knowledge contributors, with their noise
  and where it comes from: the catalog product the sensor's name names,
  else the scenario. A gyroscope's noise is a rate, so its angle reads
  **TBD** until you give it.
- **Line of sight along** is the body axis of the line of sight: a
  half-cone requirement adds the errors about the two axes across it.

**Result per requirement** gives the mean, the standard deviation, the
value at the requirement's probability, the limit and the margin, all in
arcsec, and a **Status** (an icon and a word): *met*, *not met*, *TBD*
or *no contributor*. Pick a row to see the contributors that enter it,
with their share, and why a value is **TBD**. Per index and axis the
means add, the deviations of independent contributors add as a root sum
of squares, and those of a group add linearly. A periodic contributor
enters a window by the share of its amplitude that the window sees. The
rules and their reasons are in `docs/developer/pointing-error-budget-design.md`
and `docs/DECISIONS.md` (PE-1 to PE-20). **Copy as CSV** copies the
result with the scenario's provenance. On the command line:
`spacemissionstudio budgets scenario.json --pointing` (`--csv` for CSV);
from Python, `api.pointing_budget(scenario)`.

### Thermal analysis

A spacecraft with a 3D model can carry a thermal model (the spacecraft
editor's **3D model** page, group **Thermal model**): a node per part,
generated from the model with its masses, materials and contacts, then
the optics of every face, MLI, radiators, conductors, heat pipes, the
heat each unit dissipates, thermostatic heaters and each node's limits.
Its tables are on six tabs: **Nodes**, **Faces**, **Couplings**
(conductors, heat pipes, radiative links), **Heat loads** (dissipation,
heaters), **Cases** (with the thermal Monte Carlo) and **Solver** (the
environment and the solver). The headings are short, with the unit:
**C [J/K]** is the capacitance, **cp** the specific heat, **G** a
conductance, **L** the length, **A** the cross-section, **Ac** and
**hc** the contact area and coefficient, **cp(T)** and **k(T)** the
tables by temperature. The pointer over a heading names it in full. A
table too wide for the window (the conductors or the nodes, with the
Inspector open at 1280 px) scrolls sideways on its own.
After a run, **Run › Thermal** solves it in a nominal, a hot and a cold
case (NASA/TM-2001-211221), or the cases you define, from the run's
orbit, attitude and eclipses: sunlight, the planet's albedo (Basilisk's
`albedo` module) and its infrared on every face.

It shows, on one tab each, each node's temperatures with their limits,
the heat flows, the summary, the heaters' duty and sized power and the
heat the radiators reject; limit violations go to the Timeline, and the
findings and checks (including faces that other parts can shade, which
the model does not account for) to the Problems panel. The plots fill
their tab and follow the theme. The summary gives each node a status (an
icon and words such as **Below operating**), and the **Notes** tab has
each case's solution checks in a table. A chip counts the findings, and
**Show in Problems** opens the panel. Everything exports with its
provenance, from the one **Save...** menu of the page.

On the same run, without running Basilisk again, you can sweep any
parameter, rank the parameters by their effect (a one-at-a-time
sensitivity), and run a seeded thermal Monte Carlo that opens in the
Monte Carlo view. There, the **Node limits** tab counts, for each node
with an operating or survival range, the runs whose temperature leaves
the range at any time step, with the rate k/N and, when the thermal
Monte Carlo has a **Confidence** (Cases page; no default), the exact
upper bound on that rate at it, as for a requirement. A run whose draw
the model refuses counts as leaving every range, and the **Runs** table
lists it with the status "failed". The 3D model can be coloured by temperature, and
**Results › 3D View** can colour the spacecraft by a case's temperatures
as it plays the run back. Flexible
solar arrays are nodes whose faces turn with their hinge, and a node's
specific heat or a conductor's conductivity can follow a table of
temperature. Templates 33 and 34 show it; see
[Thermal analysis](docs/user-manual/thermal.md) and the method in
`docs/models/thermal.md`. On the command line: `thermal`.

### Operations planning

A scenario can have an operations section. It holds:

* a planning horizon and the source of the geometry;
* the activity types: acquisitions, contacts, calibrations, momentum
  management, maneuvers and user activities;
* the targets to image (points or polygons) with their priorities and
  limits;
* the requests for the other activities;
* the masks, capacity and setup of the ground stations;
* the limits of each spacecraft: the lowest planned state of charge, the
  activities per orbit and per day, the contact time per day, the
  exclusion windows, the agility and the contingency rules;
* the settings of the scheduler, the what-if events and the tolerances
  of the verification.

The **Scenario** area shows the section as the node **Operations**, with
a page for each part. A list page has a table with **Add**,
**Duplicate** and **Remove**, and the form of the row that you select.
An edit applies when you stop typing, and **Edit › Undo** takes it
back. **Import...** on the **Targets** page reads targets from a CSV or
GeoJSON file. A scenario without the section gets one from **Add
Operations Section** (on **Run › Plan**, or **Tools › Scenario**). The
**JSON** page shows the same section as text.

**Run › Plan** finds the target windows, the passes and the eclipses,
and schedules the horizon. It respects the slews (from a model of the
attitude controller), the battery, the memory, the limits and the
stations shared between spacecraft. Every request it could not place is
listed with the reason. The plan is shown as a chart per spacecraft and
station, with the state of charge and the memory. Its status at the time
cursor shows the activity in progress, the next one, the mode, the
resources and the progress. Its activities are on the Timeline and its
problems in the Problems panel.

You can lock, move (within its window) or delete an activity. **Fly and
verify** flies the plan in the simulation and compares the flight with
the plan. **Export...** writes the pass schedule (CSV, iCalendar), the
activity timeline, a time-tagged command schedule, pointing predictions,
CCSDS OEM and AEM and a report. **Lose this pass** and **Replan** plan
again from a time. **Robustness** runs a seeded batch of lost passes,
link margins, slew times and initial charge. **Compare with...** sets two
plans side by side. A plan is a planning product, never a command load.

Templates 35 and 36 show it; see
[Operations planning](docs/user-manual/operations.md) and the method in
[the operations model](docs/models/operations.md). On the command line:
`plan` (`plan schedule`, `verify`, `export`, `replan`, `robustness`,
`compare`).

### Flexible solar arrays

**Flexible solar arrays** (the spacecraft's **Orbit / mass** page) lists
deployed arrays that flex. Each is a flat panel on a hinge with a spring
and a damper (Basilisk's `hingedRigidBodyStateEffector`): when the
spacecraft turns, the panel swings, and its swinging pushes back on the
attitude.

| Column | Meaning |
|---|---|
| Mass, Span, Width | The panel; span is its length out from the hinge |
| Hinge at | Where the hinge sits, in the body frame |
| Extends toward | The way the panel points out from the hinge |
| Cell-side normal | The cell side, perpendicular to "Extends toward" |
| First mode, Damping ratio | The panel's first bending frequency with the spacecraft held still, and its damping as a fraction of critical |
| Initial deflection, Initial rate | The hinge angle and rate at the start; positive turns the tip toward the cell side |
| Generates power | Whether the panel's cells feed the power budget |

* **Dry mass includes the arrays.** The hub gets the rest; set the
  spacecraft's inertia to the hub's alone. The attitude control uses the
  hub's inertia plus the undeflected arrays'.
* **First mode and damping** come from the array's test or analysis.
  Flexible on the spacecraft, the panel rings faster than its first mode
  says, because the hub moves too (template 27: 0.26 Hz for a 0.2 Hz
  wing).
* **Power.** With a power budget, each generating panel has its own
  solar cells at the panel's own deflected attitude. The power budget's
  panel stays as body-mounted cells.
* **Integrator.** Flexible arrays need the rkf45 or rkf78 integrator; a
  fixed-step integrator went unstable in trial runs. Explain (**Overview**)
  warns when the recording interval is too long to show the flexing
  (more than half a period of the fastest first mode).
* Long runs carry each panel's angle and rate from segment to segment.

The run records `<sc>.solar_array.<array>.deflection` and
`.deflection_rate`, and `.power` for a generating panel. Template 27
shows all of it.

Not modelled: more than one mode per panel, twisting, and panels that
deploy or are driven during the run.

### Navigation error

By default the flight software is told the true state. To see how it copes
with imperfect navigation, open the spacecraft's **Attitude control** page
and tick **Navigation error**. Basilisk's navigation model (`simpleNav`)
then adds an error to what the flight software is told:

| Row | Perturbs |
|---|---|
| Attitude, Body rate | The attitude and rate the controller works from |
| Sun heading | The Sun direction (Sun-safe pointing) |
| Position, Velocity | The orbit position and velocity |

Each error, per axis, is a random walk. At every flight-software step it
changes by a random amount (**Step per update**, one standard deviation)
and is held within **Bound**. A row with a step needs a bound; a row left
at zero has no error. **Random seed** makes runs repeatable: the same seed
gives the same errors.

With errors on, the attitude, body-rate and Sun-heading plots still show
the true values. New plots under "Navigation Error" show the difference
between what the flight software was told and the truth, as one magnitude
each: attitude, rate and Sun heading in degrees, position in m, velocity in
m/s. A run longer than one segment restarts the errors at zero in each
segment, with a new seed: Basilisk keeps the error state inside its
navigation module and clears it when a segment starts, so it cannot be
carried over. They build up again within about 0.41 x (bound / step)^2
steps of the slowest channel (measured with Basilisk's module); the
Explain (**Overview**) says how long that is for your run. In a Monte Carlo batch Basilisk gives every run
its own random seed (the scenario's seed is not used there), so the runs see
different errors. Software in the loop gives the program the same noisy
navigation as the simulation's own modules. Template 41 flies velocity
pointing with navigation errors and shows how far they turn the
spacecraft.

### Exporting the flight software

The **Flight Software** page (**Reports** in the navigation rail;
`spacemissionstudio export-fsw` from a terminal) writes a
spacecraft's attitude flight software as a standalone C project: the same
Basilisk C modules the simulation runs, with every parameter the scenario
gives them, ready to build without Python or Basilisk.

1. Set up and check the spacecraft as usual (pointing mode, gains,
   actuators).
2. On the **Flight Software** page, press **Export...** on its card and
   choose an empty folder.
3. Build and test it:

   ```sh
   cmake -S <folder> -B <folder>/build
   cmake --build <folder>/build
   ctest --test-dir <folder>/build
   ```

The export records a short run of the scenario (200 flight-software steps)
and writes:

| In the folder | What it is |
|---|---|
| `basilisk/` | The Basilisk 2.12.0 sources of the modules, unchanged, with Basilisk's ISC licence |
| `generated/fsw_config.c` | Every module parameter and fixed configuration message, each with the scenario field and GUI control it comes from |
| `generated/fsw_scheduler.c` | `fsw_init`, `fsw_reset` and `fsw_step`: the modules in the simulation's order, at its step |
| `host/fsw_host.c` | `fsw_host info` lists the ports; `fsw_host replay` runs a recorded input trace; `fsw_host sil` runs it in the loop |
| `adapter/` | A template that puts flight software of your own behind the same ports (`ADAPTER_GUIDE.md`) |
| `SIL_CONTRACT.md` | How the tool and a flight-software program talk in the loop |
| `tests/` | One unit test per module and a replay of the recorded run |
| `ICD.md` | Every input, output, telemetry and configuration message: fields, units, producer, consumers, rate |
| `TRACEABILITY.md` | GUI parameter, scenario field, symbol and line in `fsw_config.c`, Basilisk source file |
| `manifest.json` | The configuration hash, the Basilisk revision, a SHA-256 of every file |

`ctest` checks each module alone against what it computed at the first
step of the recorded run, and the whole flight software against every
step. On Linux with GCC and Clang, all the templates' exports reproduce
the simulation exactly.

**Staying in step.** The scenario remembers each export (save the
scenario to keep it). The card then shows:

| Badge | Meaning |
|---|---|
| Up to date | The export matches the scenario's flight-software settings |
| Stale | A setting changed since; the card names which (gains, pointing, actuators, inertia, sun sensors, the dynamics step) |
| Changed on disk | A file in the folder differs from the export |
| Folder missing | The folder or its `manifest.json` is gone |

The orbit, the duration, other spacecraft and star trackers do not make
an export stale: the flight software does not depend on them.
`spacemissionstudio fsw-status <scenario>` reports the same.

**What can be exported.** The attitude modules: inertial, Hill, velocity,
Sun-safe and location pointing; tracking error; MRP feedback; reaction
wheel, thruster and torque-rod command mapping; momentum dumping and
magnetic momentum management; sun-heading estimation from sun sensors.
Refused, with the reason: comms pointing (its mode switch is Python), and
spacecraft without attitude flight software. Station keeping, phasing,
formation control and the data-handling gate run in Python in the tool
and are listed in the ICD as not exported.

### Running the flight software in the loop

**Run** in **SIL** mode (choose **SIL** in the Run area, or beside
**Run** in the top bar; the **Run** page asks which spacecraft when more
than one can), or `spacemissionstudio sil` runs
the scenario with that spacecraft's flight software in a separate
program: software in the loop (SIL). Each step the tool sends the
program the spacecraft's inputs, waits for its commands, and gives them
to the wheels, thrusters or torque rods in that same step. Results › 3D
View shows the run as usual. The spacecraft's own modules keep running on the same
inputs as the reference, so every command can be compared with what
they computed.

1. Export the flight software and build it (above): the program is
   `<folder>/build/fsw_host`. For flight software of your own, build
   `fsw_adapter_host` from the export's `adapter/` (its `ADAPTER_GUIDE.md`).
2. Choose **SIL** (the Run area's run mode). The **Run** page lists the
   spacecraft whose flight software can be exported (with none, it says
   that **Reports › Flight Software** says why). It finds the
   export's `fsw_host`, or choose another program. It shows the
   program's SHA-256. Tick that you trust it (it runs with your user's
   rights) and press **Run**. Until the program is chosen and confirmed,
   Run says so and does not start.
3. The run goes as any other run (progress in the status bar, live plots, Cancel). At
   the end the Flight Software page shows the comparison.

| In the comparison | What it is |
|---|---|
| Steps, Dropped steps | Steps run; steps whose answer missed the deadline |
| Max \|residual\| | The largest difference between the program's and the modules' values (external - reference), over every signal and step, with that signal's unit and name: the signals' units differ |
| Round trip p99, Jitter | The time from sending a step to its answer, 99th percentile and standard deviation |
| Flight-software step | The program's own time per step, as it reports it |
| Signals | Every output and telemetry value: largest and RMS residual, when, the reference's size, steps not written, and its **Unit**, as Basilisk's message header writes it ("-" where it gives none) |
| Residuals | The residuals over time, one plot per message |
| Program output | What the program printed |

**Save report...** writes the full report (JSON) and the sampled
residuals (CSV). From the command line:

```sh
spacemissionstudio sil scenario.json --spacecraft sat-1 --binary <folder>/build/fsw_host \
    --report sil.json --max-error 1e-9
```

`--max-error` makes the exit status 5 when any residual is larger, or a
command was never written: a check for CI.

**Options.** The **step deadline** (off by default) counts a late answer
as a dropped step, and the previous commands stay in place. The **step
timeout** (10 s) stops the run when the program does not answer at all.
On Linux the link is a Unix-domain socket only you can open;
on Windows, TCP on 127.0.0.1.

**It stops, with the reason,** when the program speaks another contract
version, runs at another step, or has other ports or payload layouts
than the spacecraft (each difference is named); when it exits, closes
the link or reports an error; and at the timeout. An export older than
the scenario's settings still runs, with a "stale export" warning: its
residuals then show what the changed settings do.

**Results.** On Linux, the exported `fsw_host` in the loop reproduces
the normal run exactly, bit for bit, for the attitude templates tested
(06, 12 and 13), with zero residuals. On this test machine one step
took 0.17 to 0.19 ms on average there and back. The mission sequence and
Monte Carlo are not run in SIL: the scenario runs its set duration once.

Limits: the navigation inputs are what the simulation's `simpleNav`
gives: the true state, or the true state with the spacecraft's navigation
error (above); one rate group, the dynamics step; payloads in the host's
byte order.

## 7. Reading the results

After a run finishes, the **Results** area opens on **Plots**: a catalog
of the run's plots on the left, the plots in a grid beside it, and a
readout under the catalog. Before the first run, the run views (Plots,
3D View, the map, Timeline, Compare, Dashboard) show a **Run** button.
**Output** shows **Go to Mission Sequence**: a Report step fills it.
**Dashboard** also shows **Open Template 19**.

**Overview**, the first view of Results, shows the run's headline
figures as cards of one size, each with its unit: run length, the orbital
period and the altitude (the lowest and the highest when they differ,
above the central body's equatorial radius), delta-V and propellant
used, the change of the mean semi-major axis, the lowest link margin and
battery charge, passes and contact time, eclipses and eclipse time, and
data downlinked (only those the run recorded; Compare's summary has the
same figures but the period and the altitude). A card is red, with an icon and its reason, only where the
scenario sets the limit: a link margin below the required margin (0 dB
unless the project configuration sets `link.required_margin_db`; the
margin already includes the required Eb/N0) and a battery that ran empty,
or fell to a project's depth-of-discharge limit
(`results.battery_critical_fraction`). A run is judged by the values it
was run with. [Reading a run's results](docs/models/reading-results.md)
says how each figure is read. Click a card (or focus it and press
`Enter`) to see in the Calculation panel how its figure was computed: the
series it was read from, at which time, and the parameters and constants
it used. **Provenance**
beside the run's name shows what produced it: the versions, the
integrator and step, the data files. Its **Show everything recorded**
opens the whole record in a window, nothing left out: each data file's
SHA-256, the scenario's hashes, every model's random seed, the time
scales, the frames and transformations, each series' frame, and the
configuration. Type in its filter to find a value (`sha256`, `rng`,
`J2000`); **Copy as JSON** copies the record as `provenance.json` holds
it.

* **The catalog** lists every plot in levels: the topic (Orbit,
  Attitude, Power, Link, Data, Thermal, Propellant, Sensors, Monte
  Carlo), then the spacecraft when the run has several, then a group of
  related plots (Osculating elements, Mean elements (first-order J2),
  Station keeping, Disturbances, Array shading, Sun, Moon and planets),
  then the plot, named by what its parents leave ("RAAN" under Mean
  elements). Each level shows how many plots it holds; a group opens with
  a click, and opens by itself when one of its plots is shown. **Search
  plots** filters by title, code name or level and opens the levels that
  hold a match; Enter shows the first match. Hover an entry to see its code
  name (e.g. `sat-1.position_N`), which is also its CSV file name.
  Click a name to show that plot in the selected cell; tick it to add it
  to the grid, clear the tick to take it out. With ground stations the
  Link group also has **Ground Station Access Timeline**: every
  station's passes over every spacecraft in one chart.
* **Layout** – how many plots the grid shows, from 1 x 1 to 3 x 2 (six
  at most). Ticking more plots than fit picks a bigger layout by itself,
  and clearing a tick makes the grid smaller again, so the plots always
  fill the area: one plot takes all of it, two share it, and three in a
  2 x 2 grid let the third span the bottom row. The layout and the plots
  shown are kept for each scenario and come back after the next run.
* **The toolbar** above the plots (Layout, X-axis, Events, the exports,
  Compare with) is one row on a wide window and wraps onto a second only
  when the pane is narrow.
* **Click a plot** to select it (a blue frame): **Save PNG...** and
  **Save SVG...** save the selected plot. A click also sets the time
  cursor. Zooming or panning one plot does the same to the others: their
  time axes are linked (the access timeline, always in elapsed hours, is
  not).
* **Lines and axes:** a reaction wheel's line is named after the wheel
  in the scenario ("rw-1"); its CSV column stays `wheel_0`. A series that
  hardly changes gets an axis at least a millionth of its value wide, so
  the tick labels stay short ("97.03001"); the values are not changed.
* **The readout** lists every shown series' value with its unit: at the
  time under the pointer while it is over a plot, else at the time
  cursor. Values between two samples are interpolated; a mode, a state or
  an angle that wraps at 360° shows the last sample instead.
* **Suggested** – one-click shortcuts to the series the scenario's own
  description points at under "What to look at" (e.g. template 19's
  access window, pointing error, battery and link margin). A new run
  opens on the first of them. For your own scenarios, write series names
  in that section of the Description and they show up here too.
* **X-axis** – for every plot: elapsed time (with "t0 = ... UTC" under
  each title; it is the simulation's clock, TDB seconds since t0, which
  runs within a few milliseconds of UTC's apart from a leap second; the
  CSV's `time_s` is the same clock), the calendar date (UTC, both taken
  into account), or **Orbit number**: one
  spacecraft's revolutions counted from the ascending node (orbit 0 is
  the one in progress at the epoch; an equatorial orbit counts from the
  inertial X axis).
* **Events** – eclipses, passes, burns, thruster firings, mode changes
  and downlinks drawn behind each spacecraft's plots, as grey bands (a
  mode change as a dashed line), so no band shares a colour with a line;
  each button switches its kind on or off. A kind with
  more than 400 events on one plot is not drawn, and a note says so.
* **Export CSV...** – saves every series (not just the shown ones) to
  `.csv` files in SI units, for a spreadsheet or another tool.
  **Export all...** saves every shown plot as a PNG or SVG image,
  numbered in grid order, with each plot's series as CSV and the run's
  `provenance.json`, into one folder. Its **CCSDS ephemeris (OEM)...**
  writes each spacecraft's trajectory as a CCSDS orbit file for another
  tool ([Exchange orbits with other tools](docs/user-manual/orbit-files.md)).
  Its **Reproduction bundle...** saves
  the shown run as a folder (every series, the provenance, the scenario
  as run and copies of the files it refers to) that
  `spacemissionstudio reproduce <folder>` runs again on any computer and
  says what differs ([Use the command line](docs/user-manual/command-line.md#reproduce-a-result)).
* **Compare with** – once there is an earlier run: draws the same
  series from it, dashed, in the same colours. **Input differences...**
  lists every scenario input that differs between the two runs, e.g.
  `spacecraft[sat-1].orbit.semi_major_axis_km`.

**Compare** (a view of Results, after Output) puts two or more runs side by side. Every run is saved as it
ends, in `~/.spacemissionstudio/runs`. Opening a scenario lists its runs
of earlier sessions too ("Run 7, 13 Oct 17:30"): the saved runs of a
scenario with the same name (a template's runs show when you open that
template; **New Scenario** starts with none). Opening another scenario
lists that one's runs instead; the others stay saved. Runs are numbered
on from the last one. The newest 20 runs are kept, at most 2 GB together; the oldest
go first. Tick the runs to compare (Space ticks the selected one); after a
run, it and the run before it are ticked. The oldest ticked run is the
**base**, and each other run is compared with it:

* **Summary**: run length, delta-V, propellant used, the change of the
  mean semi-major axis (averaged over the first and the last orbit),
  the lowest link margin, the lowest battery charge, passes and contact
  time, eclipses and eclipse time, and data downlinked, each with its
  unit, for every run, with a **Δ** column per run. A figure shows only
  when the run recorded it. The orbital lifetime is not a run result:
  see the End of Life analysis.
* **Inputs**: every input that differs from the base, old to new;
  "(same)" where a run matches the base.
* **Events**: each kind of event ("pass over berlin-gs", "eclipse
  (umbra)") counted, with its total time, and the difference.
* **Plots**: one series of every ticked run on one plot, the base solid
  and the others dashed.

With the run shown and one other ticked, Results draws that other run
dashed; choosing a run under **Compare with** ticks the pair here.

**Export JSON...** (also **File › Export Run Comparison...**) saves the
comparison of two ticked runs to a JSON file. The older run is `a`. The
file has the input differences, each figure with `b - a`, the events and
the provenance of the two runs. It is the file that
`spacemissionstudio compare A B --out` writes. With one or three runs
ticked, the button is off and its tooltip says why.

### Reproduce a bundle

**Reports › Reproduce a Bundle...** (also in the **File** menu) runs a
reproduction bundle again on this computer and compares the results, as
`spacemissionstudio reproduce` does:

1. Choose the bundle's folder.
2. The app checks the bundle: `bundle.json`, the SHA-256 of each copied
   file and of the scenario. A folder that is not a bundle, or a changed
   file, stops here; the Log says why.
3. If the bundle's scenario has script blocks, a dialog shows their
   code. It asks if they can run (the command line's `--allow-scripts`).
   **No** stops here.
4. The scenario runs again with the progress at the bottom of the window.
   **Cancel Run** (`Esc`) stops it at the next step; nothing is kept.

Results › Compare then opens. The bundle's run (the base) and the new
run are ticked. The report above the tables has the lines that the
command line prints:

* **REPRODUCED** or **NOT REPRODUCED**, with the number of series and the
  tolerance (1e-6 of the scale of each series);
* the largest difference, or each series that differs;
* **USED:** each copy of the bundle that the run used;
* **DIFFERS:** what is not the same as on the computer that made the
  bundle: versions, platform, data files.

The new run stays in **Run › History** (mode **Reproduction**). The
bundle's run stays in its folder: you cannot delete it from Compare.

**History** (the Run area) lists the open scenario's runs, newest first: its status
(**Done**, **Cancelled**, **Failed**, or for a Monte Carlo batch with
failed runs **Done, some failed**, each with its icon), the run, the
scenario, the mode (**Single**, **SIL** or **Monte Carlo**; not recorded
for a run of an earlier session), when it started (UTC) and how long it
took, and whether it is saved (**Saving...** while it is written, then
**Saved**). Failed runs and Monte Carlo batches are not kept with the
saved runs; they are listed for the session they ran in. **Provenance**
shows what produced the selected run (versions, integrator, step, data
files; **Show everything recorded** for the whole record); a double-click draws the run dashed beside the run shown in
Results; **Copy** (or Ctrl+C) copies the rows as tab-separated text.
A run is saved, and the oldest pruned, in the background: the window
does not wait for the disk when a run ends.
**Delete run...** (on **Compare**) removes the selected run from disk (not the run shown).
A run whose files cannot be read back is named in the status line and
the Log. If the folder cannot be written, the run is kept for this
session only and a notice says so.

If you change the scenario after a run, a yellow banner above Results
and the Timeline says the results are from a previous version of it, with **Re-run**. It
goes away if you undo back to the scenario that ran. While the scenario
has a problem, the banner says so and Re-run waits until it is fixed.

A line under the buttons names what produced the result (versions,
integrator and step, run time). The run's warnings are rows of the
**Problems** panel, its object the run: a re-entry, propellant running
out, the forecast space weather it read, or an orbit-only run whose energy
or angular momentum drifts by more than 1 % (`dynamics.conservation_tolerance`;
try a smaller dynamics step or a higher-order integrator). Hover over a
row to see the warning's rule: what it found against its limit, why it
matters and the fix; double-click it to come back to the run's plots.

The plot is interactive: hover to see exact values, and use your
scroll wheel/drag to zoom and pan.

**Output** (a view of Results, after the Dashboard) shows what each `report`
command in a Mission Sequence run (Section 6) recorded: one row per
quantity and one column per report, in the same units as the plots.
With exactly two reports (e.g. "Before burn" / "After burn") a
**Change** column shows the difference. Type in **Filter** to narrow it
to a report or a quantity; **Export CSV...** always writes every report
in SI units. Without a Mission Sequence you can ignore this view.

The tables of Results (Output, the Monte Carlo runs, Compare's summary,
inputs and events) and the Budgets pages work the same way: `Ctrl+C` copies the
selected rows, or every row shown, as tab-separated text with the
headings, ready to paste into a spreadsheet; right-click a heading to
show or hide its column; numbers are right-aligned, each column's unit in
its heading.

The **Timeline** area lists what happened during the run: ground-station passes
(with each one's highest elevation), eclipses (umbra or penumbra),
station-keeping, GEO and phasing burns (with the delta-V each added),
thruster firings and mode changes (Sun or ground-station pointing,
phasing drift). They are drawn as a timeline, one row per spacecraft and
kind, above a table you can sort by any column. Each heading gives the
time system or the unit ("Start (UTC)", "Duration [min]"), and each
measured value has its own column ("Max elevation [°]", "Lowest
sunlight [%]", "Delta-V [m/s]", "Data [Gbit]"); a column shows only when
some event has a value for it. Untick a kind to hide it; type in the
search box (**Ctrl+F**; every word must match) or pick a ground station
to narrow the timeline and the table; hover a bar or a row for its
details. The timeline's axis is in UTC ("08:00Z", the date at midnight)
when the run has an epoch. The mouse wheel (or `+` and `-`) zooms it;
Shift+wheel, the arrow keys or dragging with the right mouse button moves
it; **Fit** (or `0`) shows the whole run again. Ten thousand events (a
year of passes) filter and sort without a pause. **Ctrl+C** copies the selected rows, with the headings, as
tab-separated text that pastes into a spreadsheet as columns. **Export
CSV...** writes the events shown, in seconds and UTC with one column per
measured value, with a `.provenance.json` file beside them.
**Show calculation** opens how the selected row's event was found in the
Calculation panel: the series and the rule that says it is on
(`has_access != 0`, `illumination_factor < 1`, ...), the samples it
starts and ends on and the samples either side (so you see how precisely
its times are known), and, with **Open**, how its delta-V, data,
elevation or lowest sunlight was read.
A kind the run could not produce is named with the reason, e.g. no
eclipses when the Sun is not one of the third-body perturbers.

**The time cursor** is shared by every view of a run. Click a plot in
Results, or click or drag on the Timeline, to set it: a
red line marks it on the plot and the timeline, the Timeline says
which events are in progress, the Dashboard shows the values at
that moment instead of the end of the run, and the Output marks the
last report before it (click a report's column header to jump there). A
table row of the Timeline (clicked, or reached with the arrow keys)
moves the cursor to that event's start. From the keyboard, in
Results: **Alt+Right** and **Alt+Left** move
it one sample, with **Shift** ten samples, **Alt+PgDown** and
**Alt+PgUp** to the next or previous event, **Alt+Home** and **Alt+End**
to the start and end of the run. The
status bar shows the cursor's time; **Clear Time Cursor** (at the top of
Results and the Timeline; **Alt+Backspace**, or Esc in the Timeline) clears it. It is
enabled only while a cursor is set. A saved PNG or SVG includes the line if
it is showing.

The **Reference data** window (the status bar's reference data entry,
**Settings > Reference data** or **Check Reference Data** (the Run area)) lists every reference data file the app uses (SPICE kernels,
gravity field, magnetic model, albedo maps, atmosphere tables, space
weather, Earth orientation, ITU-R P.676-13 Part 1) with its kind, its
status (a word and its icon: **Present**, **Out of date**, **Missing**,
**Not downloaded**), the dates it covers ("–" for data without dates),
where it came from and its SHA-256. The kind is the one Basilisk files it
under. Files that are missing or out of date are marked. This is the only place
the app downloads anything: **Download...** asks first, naming the
source, the files and their size, and afterwards says what changed.
**Import file...** installs a space-weather, Earth orientation or ITU-R
P.676-13 Part 1 file you already have (for example from a USB stick), and **Roll back...** puts
back the version the last download or import replaced. See
[Section 11](#11-common-questions-and-problems) if Run ever says a file
is missing.

**Explain** (the scenario tree's **Overview**) is different from the
other views: it doesn't need a run at all, and it follows your edits: a
quarter of a second after you stop typing, worked out in the background
so typing never waits for it. It's a
short, at-a-glance recipe of what the CURRENT scenario is actually
configured to do – a handful of stat tiles (spacecraft count,
duration, gravity model, ...), colored badges for what's turned on
(station-keeping, Sun-synchronous, drag, ...), and, once a scenario has
two or more spacecraft, a side-by-side comparison table. It never shows
prose – where a badge uses a term you don't recognize (Sun
-synchronous, spherical-harmonics gravity, ...), check the glossary in
[Section 12](#12-a-short-glossary). Unlike the free-text Description
box at the top of the Scenario Editor (which is hand-written and only
really meaningful for the bundled templates), Explain is built fresh
from the scenario's actual current fields every time, so it's never out
of date – useful for checking that a bespoke scenario you built from
scratch actually ended up configured the way you intended.

Explain also checks the scenario before you run it:

* **Ground stations** lists each station's predicted passes in this run,
  e.g. "berlin-gs: 2 passes, first at 10 min (peak 61 deg)". The
  prediction uses each spacecraft's starting orbit (with Earth's J2 drift
  when the gravity model includes it), so maneuvers and drag aren't
  included.
* **Check before running** appears at the top when something can't work
  as configured, and its name in the tree then reads "Overview (1 to check)":
  a station that is never in view during the run, or whose first pass
  comes late; a Sun-pointing spacecraft with no sun sensor on its
  Sun-facing side; or station-keeping with drag off, whose deadband may
  never trip. These are warnings only; the run still works. Hold the
  pointer over one to see its rule, as in the Problems panel
  ([Pre-run checks](docs/models/pre-run-checks.md)).

## 8. Saving your work

**Save** (Ctrl+S, or the top bar's save button) (or **Save As...** for a new file/location) writes your
current scenario to a `.json` file you choose. **Open...** (Ctrl+O) loads
one back. **New Scenario** (Ctrl+N) clears the editor and starts fresh.

Each save also records what it changed (old and new value, when, who,
and an override's reason) in a file beside the scenario,
`mission.history.jsonl`; the scenario file itself is unchanged
([The change history](docs/user-manual/change-history.md)). **Change
History...** (the Scenario area's commands, or the command palette) shows
it, newest first, filtered by spacecraft or field;
`spacemissionstudio history mission.json` prints it.

If you started from a template or its customize wizard, **Save** asks
where to keep your copy: the dialog starts in your home folder under the
template's file name. The built-in templates are never written to (a
save into their folder is refused), so you can always start over from a
clean copy.

**Undo** (Ctrl+Z) and **Redo** (Ctrl+Shift+Z, or Ctrl+Y on
Windows) step through your scenario edits, one step for each edit once
you pause typing. While the cursor is in a text field, Ctrl+Z first
undoes that field's own typing; the top bar's Undo always undoes the last
scenario edit. Undo and Redo name the edit they change back ("Undo
dry_mass_kg (sat-1)"; their tooltip has the old and the new value), and
the status bar says what was undone. New, Open and loading a template
start a fresh history.

The command palette (Ctrl+K, or the top bar's search) finds any command, area,
page, spacecraft, ground station, setting, template or result series by a
few letters of its name ("save as", "events", "sat-1", "05 formation",
"velocity"). Arrows choose, Enter runs it. Each row shows its shortcut at
the right. A command that cannot run now is grey, with the reason under
its name ("No run is going.").

## 9. 3D visualization

**Results › 3D View** shows the last run in 3D, inside the app, with
nothing to install and nothing sent anywhere, after the run or while it
runs (below). It draws:

* the Earth (NASA's Blue Marble), turning, lit by the Sun, with the thin
  blue rim of its atmosphere, under NASA's star map; the Sun's glow and
  the Moon (Earth-centred runs). Other central bodies are plain spheres;
* each spacecraft: its [3D model](docs/user-manual/3d-model.md) (else a
  1 m cube) turned by the run's attitude, its path over the run, its
  trail (the last tenth of the run), its body axes (x red, y green, z
  blue), arrows to the Sun, to nadir and along its velocity, its
  instruments' fields of view and its thrusters' plumes;
* the ground stations: a glyph (a triangle on a mast, outlined so it
  shows on clouds and ice) with the station's name, a line to each
  spacecraft it sees above its minimum elevation, and a ring on the
  surface per spacecraft: the edge of what the station sees at that
  spacecraft's altitude now, brighter and green while the spacecraft is
  in view;
* each spacecraft's ground track (geocentric latitude), on by default:
  solid where it has flown, dashed where it is still to fly;
* labels, and a panel with the time (ISO 8601 UTC), the time since the
  start, the playback speed and, when you follow a spacecraft, its
  altitude [km] and speed [km/s].

**Play** (Space) plays the run, at the speed beside it (simulated time
per second, chosen so a run plays in about 30 s); the slider picks a time.
The slider and the shared time cursor (Section 7) move together.

**View** chooses the camera (`[` and `]` step through the list):

* **Whole orbit:** around the central body. The spacecraft are drawn
  larger than they are, so they can be seen; the line under the controls
  says by how much, and its tooltip has the view's notes (a spacecraft
  with no attitude in the run, a 3D model that could not be built).
* **Follow** a spacecraft: around it, at its true size.
* **Earth-fixed:** around the Earth, turning with it.
* **From** a spacecraft along a body axis, or from one of its
  instruments, with that instrument's field of view.

Drag to turn the view, scroll to zoom, right-drag to pan; double-click
(or Home) resets it. **Show** switches each part on or off (remembered
for next time) and **Reduced quality**: smaller textures, no atmosphere
rim, one pixel per screen pixel (edges are smoothed only when the view
opens in full quality). The view chooses reduced quality by itself when
a frame takes longer than 50 ms, as on a computer without a graphics
card.

On a computer without a graphics card (a software renderer such as
SwiftShader or llvmpipe) the view starts in reduced quality. A choice
made in **Show** is kept over the view's own.

### The 2D map

**Globe**, **Map** and **Both** (the control beside the speed; keys `G`,
`M` and `B` in the view; **View > 3D View**; the palette) show the globe,
a flat map of the run, or both side by side. The choice is kept.

The map is NASA's Blue Marble in an equirectangular projection
(longitude -180° to 180° across, latitude 90° to -90° down). It draws:

* each spacecraft's ground track in its colour, solid where flown and
  dashed where still to fly, cut cleanly at the date line, and a dot
  where the spacecraft is at the time shown; a legend names them;
* each ground station's glyph and name, a line to each spacecraft it
  sees, and its visibility circle per spacecraft: the points where that
  spacecraft, at its altitude now, is at the station's minimum elevation
  (Earth central angle `acos(R / (R + h) cos e) - e`, Wertz and Larson,
  *Space Mission Analysis and Design*, section 5.2); green and thicker
  while the spacecraft is in view;
* the night side, shaded, and a 30° grid with its labels.

Latitudes are geocentric, as on the globe. They differ from geodetic
latitudes by at most about 0.19°. The map's **Show** menu switches the
tracks, the stations, day and night, the grid and the labels (kept). It
follows Play, the slider and the time cursor, and it is drawn live while
a run runs. A worker draws it, so the window stays responsive.

**Open in Own Window** on the map's bar (or **View > Own Windows > Open
Map in Own Window**) puts the map in a window of its own, beside the
globe or on another screen, with its own **Play** (Space), the time and
**Go live** (End). Bring it back as any view (below); it then shows
beside the globe.

### While it runs

On the Run area's **Run** page, check **Show in 3D View while running**
(remembered). Each single run then opens Results › 3D View and shows the
run as it is computed: the spacecraft, their paths and ground tracks
growing, the Earth turning and the Sun moving with the simulated time,
and a **LIVE** badge in the panel; the 2D map is drawn live too. This works for ordinary runs, Mission Sequences and runs
longer than 100 days (run in segments); not in SIL mode.

* **Pace:** **As fast as possible** (the default), or **1×**, **10×**,
  **100×** or **1000× real time**: the run waits so that it goes no
  faster than that, to be watched. A run slower than its pace goes at
  its own speed. The pace can be changed during the run.
* The view follows the newest state. **Pause** (Space), the slider or the
  time cursor leave it where it is while the run goes on; **Go live**
  (End) returns to the newest state, and **Play** goes on from where it
  is until it catches up.
* The run sends its spacecraft's state about 200 times an orbit (more
  often with a pace), at most 20,000 times a run (100,000 with a pace).
* When the run ends, or is cancelled, its result replaces what was
  drawn live, in the same view, at the run's end (or the time you were
  looking at). **Cancel** (Esc) stops a run that is waiting for its pace
  at once.
* Watching does not change the run: its results are the same, number
  for number, with the view or without it.

Without an attitude in the run a spacecraft is drawn aligned with the
inertial axes, and the note says so. The Earth's turning, the Sun and
the Moon come from standard formulas, close enough to see where things
are, not to measure them: the plots and exports hold the run's numbers.

## 10. Monte Carlo: running many variations at once

Real spacecraft never have perfectly known mass, attitude, etc. –
**Monte Carlo** mode runs your scenario many times with small, randomized
variations and reports the spread of outcomes, instead of one single
result. On the scenario tree's **Monte Carlo** page, check
**Enabled**, set how many runs (up to 100 000) and how many to run in
parallel (**Processes**: each run in its own process; at most one per
CPU is used), and add one or more **dispersions** (which quantity varies, and by how much;
**Add** adds one, and the selected one's form is under the list) –
then set the run mode beside **Run** to **Monte Carlo** and press
**Run**. While Monte Carlo is off, the Run page says so, with **Enable
Monte Carlo**, which turns it on and opens this page. This is a more advanced feature; most people won't need it
for a first mission. Templates 09 and 25 are ready-made batches;
template 37 adds a batch seed, two requirements, the statistics and the
sensitivity (30 runs, about a minute in one process).

**Batch seed.** Left at **Not set**, every run draws what Basilisk's own
seeding gives it, the run's number times 10: two batches of the same
scenario then draw exactly the same values. Give the **Batch seed** a
number (0 to 2147483647) for an independent batch: each run's draws
then come from the seed and the run's number, so another seed gives
other draws, and the same seed gives the same batch again, with one
process or many. The batch's summary and its provenance
(`archive.provenance.json`, `monte_carlo_seed`) record the seed, and the
line under the Monte Carlo view's title names it.

A Monte Carlo run saves every run in the archive folder on the Run
area's **Run** page (with **Browse...**; remembered for each scenario;
left empty, Run asks for one) (the
progress in the status bar counts the cases done; **Cancel** (or Esc)
stops the batch and keeps the runs finished, which the Monte Carlo view
then shows; closing the window during a batch asks **Cancel and close**
or **Keep running**), and opens the
**Monte Carlo** view of Results on the batch (the view is there
whenever the scenario has Monte Carlo on, or a batch is open):

![The Monte Carlo view for template 25: tiles with the spread at the end, and every run's along-track offset from the batch mean](docs/images/monte_carlo_tab.png)

* **Tiles:** how many runs succeeded, how many failed (which ones: the
  tile's tooltip, and the **Runs** table's **Status** column), and how far apart
  the runs ended (1-sigma) along the orbit, radially and across it, plus
  the range of final altitudes. The 1-sigma is the population standard
  deviation of the runs unless the project configuration chooses the
  sample one (`monte_carlo.spread_statistic`); the line under the title
  names it ([Monte Carlo statistics](docs/models/monte-carlo-statistics.md)).
* **Plots:** every run's altitude and its offsets from the mean of all
  runs, drawn as one family of thin lines, and the 1-sigma spread over
  time. Offsets are measured along the orbit: "along-track" is how far
  a run leads or trails the others.
* **Runs:** a table of what each run drew (semi-major axis, drag
  coefficient, mass, ...), where it ended, and its outcomes: the figures
  Results › Overview shows for a single run (run length, orbital period,
  lowest and highest altitude, delta-V, lowest battery charge, passes,
  ...), each only when the run recorded what it comes from. A crashed
  run is listed too, with what it drew, the status "crashed" and no
  outcomes, so you can see which inputs made it fail (runs stopped by
  **Cancel** are not crashed). Click a column to sort, e.g. to see which
  drawn value goes with the largest offset or the lowest altitude;
  **Export table CSV...** saves it. **Run This Case** runs the picked
  run again on its own (below).
* **Statistics:** every outcome of the batch (where each run ended
  against the mean, and its Overview figures) with N (the runs that
  recorded it; a crashed run has none), the minimum, the percentiles
  (P1, P5, P50, P95, P99) and the maximum, each in the unit of its row.
  Pick a row to plot its empirical distribution: the fraction of runs at
  or below each value, a step plot that ends at 1. The percentiles are
  NumPy's default (linear interpolation, Hyndman and Fan's definition 7);
  which ones are shown is the project parameter `monte_carlo.percentiles`
  (1, 5, 50, 95 and 99 % until the owner names others).
* **Sensitivity:** how each drawn value goes with each outcome:
  Spearman's rank correlation over the runs that recorded both (N, per
  pair). +1: the outcome always grows with the value; -1: it always
  falls; near 0: they are unrelated. The strongest come first, whatever
  the sign; "—" where a value does not vary (template 09's mass changes
  no outcome of its drag-free orbit). Pick a row for the scatter plot of
  the runs (the run's number on hover). A correlation is not a cause.
  A project file can choose Pearson's correlation instead
  (`monte_carlo.sensitivity_measure`). Both tabs work their numbers out
  in the background the first time one of them is shown for a batch
  ([Monte Carlo statistics](docs/models/monte-carlo-statistics.md)).
* **Requirements:** each requirement of the scenario judged on the runs
  (below). With none, the tab says where to add them.

**Export report...** (beside **Open results...**) writes the batch
report: Markdown (`.md`) to read, or JSON (`.json`) for a script. It has
the settings (runs asked for and done, processes, the batch seed, any
command-line override), the dispersions, the spread at the end, each
requirement with its estimate, bound and verdict, the outcome statistics
with their percentile method, the sensitivity with its measure, the
crashed runs with what they drew, and the provenance: the scenario's
SHA-256, each data file's SHA-256 and the versions. Its numbers are the
ones the view shows, from the same code. The report is written in the
background and a message says where it is; Reports › Exports lists it.
A batch made by 2.14.2 or earlier did not keep its processes and
dispersions, and its report says so.

A thermal or an operations batch plots the mean of the runs with a band
labelled "mean - 3 standard deviations (not a probability bound)" and
"mean + 3 standard deviations (not a probability bound)": three standard
deviations of the runs on each side of the mean, at each step. It
assumes no distribution, so it says nothing about how likely a value
is; for that, use the Statistics tab, a requirement or the Node limits
tab.

**Checks that the batch is the one you mean.** A dispersion of the dry
mass, the drag coefficient or the SRP coefficient keeps its own numbers:
if you edit the spacecraft afterwards, the batch still draws around the
old value. While Monte Carlo is on, the Problems panel warns when such a
dispersion's bounds do not contain the spacecraft's value, or when its
mean (a normal one) is not that value; double-click the warning to go to
the spacecraft's field. And when a batch is opened (or finishes) while
the scenario open is not the one it was run with, a warning under the
view's title says so, with the scenario's SHA-256 now and at the batch:
the batch's numbers are those of its own scenario.

**Requirements.** Under the dispersions on the **Monte Carlo** page,
**Requirements** lists limits on one outcome of every run, e.g. "the
lowest altitude of sat-1 at least 400 km". **Add requirement** adds one
and opens its form: the name, the spacecraft, the outcome, the limit
(**At least** or **At most**, in the outcome's unit), the **Confidence**
of the bound and, with **Judge against an allowed probability**, the
probability of not meeting it that you accept. The limit and the
confidence start **Not set**: there is no default, you choose them, and
the scenario is not valid until you do (the Problems panel says which
field). After the batch, the **Requirements** tab shows per requirement:

* **Evaluated** (N): the runs judged: those that recorded the outcome,
  and the crashed runs. A run that did not record the outcome is **Not
  evaluated** and not in N.
* **Not met** (k), and **Of which crashed**: a crashed run has no
  outcome and counts as not meeting every requirement.
* **Estimate**: k/N, and **Upper bound**: the exact (Clopper-Pearson)
  upper bound on the probability of not meeting the requirement, at its
  confidence ([Monte Carlo statistics](docs/models/monte-carlo-statistics.md)).
* **Verdict**, with an allowed probability: **met** when the upper bound
  is at or below it, else **not shown**. A tile counts the requirements
  met.

Read the bound, not only the estimate: 20 runs without a failure give
an estimate of 0, but at a confidence of 0.95 they show only that the
probability of failure is below 0.139. More runs lower the bound. The
**Runs** table's **Meets all requirements** says, per run, yes, no or
not evaluated. On the command line, `spacemissionstudio monte-carlo`
prints each outcome's lowest and highest value over the runs, the
requirements table, the outcome statistics and the ten strongest
correlations, and exits with status 5 when a requirement with an
allowed probability is not shown met (3 when a run failed comes first).

**On the command line.** `spacemissionstudio monte-carlo scenario.json
--archive-dir mc_results` runs the batch. Add `--report report.md` (or
`.json`) for the report, and `--csv runs.csv` for the Runs table (the
first spacecraft's, with `runs.csv.provenance.json` beside it).
`--runs 200` and `--processes 8` change the number of runs and of
processes for this batch only: the scenario file is not changed, and the
batch's `archive.provenance.json` records the file's value and the one
used (`monte_carlo_settings`). `spacemissionstudio monte-carlo
--summarize mc_results` runs nothing: it prints an earlier batch as
above and writes its Runs table to `monte_carlo_runs.csv` (or the
`--csv` file), and with `--report` its report; nothing in the folder
changes. It exits with 5 when a requirement is not shown met, as after
the batch, and with 1 for a folder without a batch.

**Run one case again.** Pick one run in the **Runs** table and choose
**Run This Case** (the button under the table, the right-click menu,
`Ctrl+Shift+R`, or **Run** in the command palette). The case runs again
as a normal run, with exactly the values and random seeds it drew in the
batch, so its outcomes are the batch's; it opens in Results with every
series, the events, the Overview and the Dashboard, and Run › History
lists it as "Monte Carlo case 7". A case that crashed in the batch
crashes again with its own error, shown in full in the Log. The open
scenario must be the batch's, unchanged: if it changed since the batch
(a new dispersion, another duration, any edit), the same case number
would be a different case, so the case is not run and the Problems
panel says why, with the scenario's SHA-256 now and at the batch. Open
the batch's own scenario file and try again. The case also needs the
reference data files it used in the batch: if one changed since (a newer
space-weather download, Earth orientation files installed or updated,
another support-data file), the case would fly with other data, so it is
not run, and the Problems panel names the file with its SHA-256 now and
at the batch. Put the batch's files back (for a download, roll it back
in Settings > Reference data), or run the batch again. This check is
made when the case is built, after the window has started it, so the
run shown before is already cleared. A batch made by 2.13.1 or earlier
did not keep its data files, and its cases are not checked for them.
The run's provenance names the batch folder, the case and the batch's
scenario hash. On the command line, `spacemissionstudio monte-carlo
scenario.json --archive-dir mc_results --case 7 --out-dir case7` does
the same and writes what `run --out-dir` writes (status 1 when the
scenario or a data file changed since the batch).

**Open Monte Carlo Results...** (the Run area) shows a batch you ran earlier, from
the folder you saved it in. It reads only the summary the batch wrote
(`batch_results.npz` and `.json`), never Basilisk's own archive files.
From Python, [`examples/monte_carlo_spread.py`](examples/monte_carlo_spread.py)
reads the same summary.

What can vary, each spacecraft on its own (the density scale for the
whole atmosphere):

| Quantity | Varies | Kinds |
|---|---|---|
| `dry_mass_kg` | dry mass [kg] | uniform, normal |
| `attitude_sigma_bn` | starting attitude, as random Euler angles [°] (the file keeps radians) | uniform |
| `orbit_elements` | each orbital element around the spacecraft's starting orbit: semi-major axis [km], eccentricity, inclination, RAAN, argument of periapsis, true anomaly [°] | normal (1-sigma), uniform (half-width) |
| `inertia_kg_m2` | each diagonal element of the inertia [kg·m²], plus an optional small rotation that adds products of inertia | normal |
| `angular_rate_bn_b` | starting body rate, each axis [°/s], on top of the configured rate | normal, uniform |
| `drag_coeff`, `srp_coeff` | the drag or radiation-pressure coefficient | uniform, normal |
| `density_scale` | a scale on the atmospheric density that drag reads (no unit; 1 is the model's own density): one draw per run, for every spacecraft with drag | uniform, normal |

The orbit varies as orbital elements, never as raw position and velocity,
so every run starts on a real orbit; an element left at 0 is not varied.
For a near-circular orbit, put an along-track spread on the true anomaly
only (its argument of periapsis is not well defined). Inertia and body
rate need full attitude simulation. The coefficients need drag or solar
pressure switched on, and a spacecraft without surface facets (facets
carry their own coefficients). The density scale belongs to the
atmosphere, so it names no spacecraft (the form hides the field). It
works with each atmosphere model and with facets, needs at least one
spacecraft with drag, and a scenario has one at most. A scale cannot be
below 0; a normal draw is held at 0 or above.

## 11. Common questions and problems

**Run says Basilisk isn't installed/built.**
SpaceMissionStudio's graphical shell opens fine on its own, but actually
*running* a simulation needs the separate Basilisk engine installed too.
If you used an installer or the install script, this should already be set up;
if not, see [Getting started](docs/getting-started.md). The app
always reports this clearly rather than crashing – if you see a plain
error message naming Basilisk, that's exactly what's going on, not a bug.

**Run says a support-data file is not installed.** Runs never
download anything. The installers bring the standard reference files
(SPICE kernels – leap seconds, planet positions – plus the gravity
fields and magnetic model, around 117 MB); the install script fetches
them once. If they are missing (a development checkout, a cleared
cache), open the **Reference data**
window (**Check Reference Data** (the Run area)) and choose **Download... > Support
data**; it asks before fetching. `spacemissionstudio kernels-status`
does the same from the command line.

**The Results plot area stays blank after a run.** The plots run inside
an embedded web-rendering component. On a very minimal Linux install,
you may need a few extra system libraries –
[Troubleshooting](docs/troubleshooting.md#the-results-plot-stays-blank) has the exact package names.

**A simulation is taking too long, or you started the wrong one.**
**Cancel** in the status bar (`Esc`, or **Cancel Run**) stops it
safely at the next checkpoint (not instantly) and keeps whatever partial results were already produced –
it's always safe to use, never a forced/unsafe kill.

**You want to simulate years, not weeks.** Set the duration (up to about
10 years) in Propagation setup. Past 100 days the run is split into
segments of up to 90 days, chained automatically, and the result is
still one run. Also set **Record every** (e.g. 600 s), or the results
fill memory. For scale: 5 years of LEO station keeping took about 50
minutes and 450 MB. Mission sequences, phasing keeping and Monte Carlo
are limited to 100 days.

**You want to know when the spacecraft comes down.** Open the **End of
Life** page (**Run > End of Life**), pick the spacecraft and press
**Estimate lifetime**. It
gives the re-entry date and whether the 5-year rule (ESA's Zero Debris
approach, the FCC) and the 25-year guideline (IADC) are met. Choose
**End of last run** to start from where a run finished, with the
propellant it left: before you estimate, the page lists what it takes
from the run (the state's time, the mean perigee, apogee and
inclination, the propellant left), each with where it came from in its
tooltip, and says so when the scenario has changed since that run.
**Propellant at the start > Set to** uses your own value instead; the
calculation records it as edited. Tick **Lower perigee to** to plan a deorbit burn
with the orbit thruster; if the propellant is short, it says how low
the perigee gets. **Show calculation** opens how the lifetime was
computed (the orbit, the mass, the ballistic coefficient, the burn and
each rule) in the Calculation panel. **Export JSON...** writes the
estimate, with its options, rules, traces, decay curve and provenance, as
`spacemissionstudio lifetime --out` does. The estimate takes seconds and agrees with full
simulations to about 2%. It uses the scenario's atmosphere and real
space weather: the observed record, then NASA MSFC's prediction, whose
last solar cycle repeats past 2041. **Drag coefficient** defaults to
2.2, ESA AD10's end-of-life value; the templates fly at 3.0, its
operations value.

**You need a delta-V and propellant budget.** Fill in the spacecraft's
**Budget (AD10)** page, run the mission (ideally its whole
length, with Solar activity at Conservative (95th) and Cd 3.0 for an ESA AD10
budget), then press **Compute budget** on the **Propellant** page
(**Budgets > Propellant**). It lists
each contributor per mission phase with its margin, the total, and notes
on anything that departs from the guideline. **Copy as CSV** puts the
table on the clipboard. **Show calculation** opens how the selected
row's delta-V was computed (with no row selected, the propellant total)
in the Calculation panel. Without a run, a LEO station keeper's orbit
control is estimated from the drag on its orbit (full runs spent ~5%
more). The budget's margins and rules (x4 on collision avoidances, 1 %
residual, ...) are AD10's by default; a project changes them in a
configuration file the scenario names, one by one or as a margin policy
(`propellant_budget.margin_policy: ad10_summary_table` for the 10 %
residual and 20 % uncertainty AD10's summary table prints), and
`spacemissionstudio assumptions` lists them (docs/user-manual/project-configuration.md; every
rule with its source in docs/models/propellant-budget.md).

**Launch delays** repeats the budget for launches 1 to 5 years late, as
AD10 asks: a later launch meets a different part of the solar cycle.
Orbit control is scaled by how much more (or less) drag each window has,
and the disposal is worked out again from each end of life. The worst
launch date is in bold; pick any row for its full budget. Allow a
minute or two.

**Altitude trade** asks which orbit fits the tank: it runs the launch
delays at several altitudes (type them in **Altitudes [km]**, or leave
it empty for five around the spacecraft's own, 50 km apart) and shows
each altitude's worst launch date, its propellant and whether that fits
the tank. A Sun-synchronous orbit stays Sun-synchronous at every
altitude. The lowest altitude that fits is in bold; pick a row for its
launch dates. The altitudes run in parallel; allow about ten minutes.
From the command line: `spacemissionstudio budget <scenario>
--altitudes 400,450,500`.

**You're not sure what a field in the Scenario Editor means.** Hover
over it – most fields have a tooltip explaining what it does in plain
language. The validation message at the bottom of the Scenario Editor
also explains, in plain language, exactly what's wrong if something
doesn't validate.

**You want to know SpaceMissionStudio's version** (e.g. to report a problem).
**Settings > About** shows it; in a terminal,
`spacemissionstudio --version` prints it with the Basilisk and Python versions.

**You want to know the licence.** SpaceMissionStudio is licensed under the
EUPL-1.2 from the release after 2.6.0 (earlier releases: ISC); Basilisk keeps its own ISC
licence. **Settings > About > Third-Party Licences...** shows the texts.

## 12. A short glossary

Plain-language explanations of terms you'll run into in the app, for
anyone who hasn't worked with spacecraft before:

* **Epoch** – the real calendar date/time a simulation starts at (e.g.
  `2030-01-01T00:00:00` UTC). Needed because gravity from the Sun/Moon,
  atmospheric density, and a satellite's position relative to the
  ground all depend on exactly *when* you're simulating, not just how
  long.
* **Orbit (classical) elements** – six numbers that describe an orbit's
  size, shape, and orientation in space: semi-major axis (roughly, the
  orbit's average size), eccentricity (how stretched/elliptical it is),
  inclination (tilt relative to the equator), RAAN and argument of
  periapsis (orientation), and an anomaly (where the spacecraft starts
  along that orbit).
* **TLE** – "Two-Line Element set", the compact text format real
  tracked satellites' orbits are published in (e.g. by
  [celestrak.org](https://celestrak.org)) – a second way to describe a
  starting orbit, if you already have one.
* **Operations plan** – the activities each spacecraft does over a
  horizon (images, contacts with ground stations, calibrations), with
  their times, checked against the battery, the memory and the slews.
  **Run › Plan** makes one. An *opportunity* is a time an activity can
  happen: a target *window* (the target is in reach and lit) or a
  station *pass* (the station sees the spacecraft). A *contact* is a
  pass the plan uses to send data down. *Replanning* keeps what has
  already happened and plans the rest again.
* **Attitude** – which way a spacecraft is *pointing* (as opposed to
  where it *is*). "Attitude control" is keeping a spacecraft pointed at
  a target (the ground, the Sun, a planet, ...).
* **FSW (Flight Software) mode** – which built-in attitude-pointing
  behavior a spacecraft uses, e.g. pointing nadir (straight down at the
  ground), at the Sun, or at a ground station.
* **Sensors/actuators** – hardware a spacecraft can carry: sensors
  (star trackers, sun sensors, ...) measure where it's pointing;
  actuators (reaction wheels, thrusters, magnetic torque rods) change
  where it's pointing or correct its orbit.
* **Facet model** – the spacecraft described as flat plates, each with
  its own area, facing direction and centre of pressure. Drag and solar
  pressure push on each plate that faces the flow or the Sun, so both
  depend on the attitude and can twist the spacecraft.
* **Center of mass** – the point the spacecraft's mass balances on.
  A force that does not pass through it turns the spacecraft.
* **Moments of inertia** – how hard the spacecraft is to turn about each
  axis, the rotational counterpart of mass, in kg·m².
* **Orbital lifetime** – how long drag takes to bring an orbit down to
  re-entry (here: the perigee reaching 120 km). Disposal rules cap it
  after the mission ends: 5 years under ESA's Zero Debris approach and
  the FCC, 25 years under the older IADC guideline.
* **Drag coefficient (Cd)** – how strongly the thin upper atmosphere
  drags on a spacecraft for its size. ESA's AD10 guideline uses 3.0 for
  operations (a conservative, higher drag) and 2.2 for end of life.
* **Station-keeping** – firing small thruster burns periodically to
  correct a satellite's orbit as it naturally drifts (from gravity
  irregularities, drag, etc.), so it stays where it's supposed to be.
* **Phasing (along-track separation)** – how far ahead of or behind
  another spacecraft (the "chief") a satellite sits along the SAME
  orbit, measured as a distance along the direction of travel.
  "Phasing-keeping" holds that separation steady over time, the same
  way station-keeping holds altitude steady.
* **Relative orbital elements (ROE)** – six numbers that describe one
  spacecraft's orbit relative to another's: a drift, an along-track
  offset, and two small vectors (eccentricity and inclination) that set
  the radial and cross-track motion around that offset.
* **Passive safety** – a formation whose two spacecraft never meet in
  the radial/cross-track plane, even if the along-track spacing is lost:
  its eccentricity and inclination vectors are parallel.
* **Sun-synchronous orbit** – an orbit whose plane rotates (from
  Earth's own gravity being slightly non-spherical) at exactly the same
  rate the Sun appears to move around the sky over a year – so the
  satellite crosses any given latitude at the same local solar time on
  every pass. The most common choice for Earth-observation satellites,
  since lighting conditions on the ground stay consistent.
* **Spherical-harmonics gravity** – a more detailed model of a
  planet's gravity than "a single point mass at the center" – it
  accounts for the planet's real, slightly lumpy/non-spherical shape
  (Earth bulges at the equator, for instance). Higher "degree" means
  more detail, at the cost of more computation.
* **Third-body perturbation** – the small extra pull on a spacecraft
  from a body OTHER than the one it's orbiting – e.g. the Sun or Moon's
  gravity acting on a satellite orbiting Earth. Usually a small effect
  next to the central body's own gravity, but real over long enough runs.
* **Flexible appendage** – a large, light part of a spacecraft, such
  as a solar-array wing, that bends and swings when the spacecraft turns.
  Its **first mode** is its lowest bending frequency; its **damping
  ratio** says how quickly the swinging dies away by itself.
* **Interface control document (ICD)** – a document that lists every
  message a piece of software reads and writes: its fields, units, who
  produces it and who reads it. Each flight-software export has one.
* **Software in the loop (SIL)** – running the real flight software as
  its own program against the simulated spacecraft, step by step: the
  simulation sends it the sensor readings and flies the spacecraft with
  its commands, to check it before it ever runs on the spacecraft.
* **Ground station** – a fixed point on Earth's surface a spacecraft
  might need to communicate with; SpaceMissionStudio can compute exactly
  when each spacecraft is visible to each ground station.
* **Link margin** – how much stronger the received radio signal is than
  the receiver needs (Eb/N0 above the required value, in dB). At 0 dB or
  more the link closes and data can be sent; below 0 dB it cannot. A
  project can require more (`link.required_margin_db`).
* **Patch antenna** – a flat antenna on a face of the spacecraft, the
  kind most small satellites fly. Its gain is highest straight out of the
  face (its boresight) and falls off toward the sides, so the link to a
  station depends on where the spacecraft points.
* **Delta-V** – how much a spacecraft's velocity changes from a
  maneuver/burn; the standard way to measure "how much fuel does this
  cost", independent of the specific spacecraft.
* **Monte Carlo** – running the same scenario many times with small
  random variations, to see a *range* of outcomes instead of one
  single answer (see Section 10).
* **SPICE kernels** – the reference data files (planet positions, leap
  seconds, etc.) Basilisk needs for real-world time/position math (see
  Section 11).

## 13. Where to go next

* **More templates to learn from:**
  [`spacemissionstudio/scenarios/templates/README.md`](spacemissionstudio/scenarios/templates/README.md)
  describes what each of the forty-seven built-in templates teaches, in
  more depth than the in-app description box.
* **Scripting it from Python:** [The Python API](docs/api.md)
  (`spacemissionstudio.api`) loads, checks and runs a scenario and
  computes lifetimes, budgets and comparisons from a script;
  [`examples/`](examples/README.md) builds a scenario in code, runs
  templates, writes a Mission Sequence, sweeps a parameter and reads a
  Monte Carlo batch's summary.
* **From a terminal:** [Use the command line](docs/user-manual/command-line.md)
  lists every command.
* **Installing it somewhere else, or something not working after
  installation:** [Getting started](docs/getting-started.md) and
  [Troubleshooting](docs/troubleshooting.md).
* **Short "How do I…?" pages:** [How-to guides](docs/user-manual/README.md).
* **The full feature list and technical details:**
  [Capabilities and verification](docs/reference/capabilities.md).
* **How a specific feature or fix came to be, including real bugs found
  and fixed along the way:** [`HISTORY.md`](HISTORY.md).
