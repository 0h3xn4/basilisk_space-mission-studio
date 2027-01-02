# SpaceMissionStudio User Manual

A step-by-step guide to the SpaceMissionStudio app. You do not need to
know how to program, and you do not need to know spacecraft
engineering. The screenshots and the names of the commands come from
the app.

This manual tells how to use the app after you install it. It has
three parts:

| Chapters | What they tell |
|---|---|
| 1 to 11 | The tasks: install the app, make a first run, build a scenario, run it, read and check the results, save your work |
| 12 to 16 | Each page of the scenario and each analysis of the app, in detail |
| 17 and 18 | A glossary, and the other documents |

## Contents

1. [What is SpaceMissionStudio?](#1-what-is-spacemissionstudio)
2. [Install and start the app](#2-install-and-start-the-app)
3. [Your first simulation](#3-your-first-simulation)
4. [Find your way around the window](#4-find-your-way-around-the-window)
5. [Build and edit a scenario](#5-build-and-edit-a-scenario)
6. [Run a simulation](#6-run-a-simulation)
7. [Read the results](#7-read-the-results)
8. [Check a scenario and trace a number](#8-check-a-scenario-and-trace-a-number)
9. [Save, share and reproduce your work](#9-save-share-and-reproduce-your-work)
10. [The 3D view and the map](#10-the-3d-view-and-the-map)
11. [Monte Carlo: running many variations at once](#11-monte-carlo-running-many-variations-at-once)
12. [The scenario pages, one by one](#12-the-scenario-pages-one-by-one)
13. [Formations and navigation](#13-formations-and-navigation)
14. [Communications, data and operations planning](#14-communications-data-and-operations-planning)
15. [The spacecraft model, thermal analysis and budgets](#15-the-spacecraft-model-thermal-analysis-and-budgets)
16. [Flight software and software in the loop](#16-flight-software-and-software-in-the-loop)
17. [A short glossary](#17-a-short-glossary)
18. [Where to go next](#18-where-to-go-next)

## 1. What is SpaceMissionStudio?

SpaceMissionStudio is a desktop application that plans and simulates
space missions. It answers questions such as these:

- Which orbit must this satellite have?
- How much fuel does a satellite need to stay over one point on Earth?
- How does the pointing of this spacecraft change with other sensors?

You make a **scenario**: one or more spacecraft, their initial orbits,
and optional sensors, actuators and ground stations. Then you click
**Run**. The app gives the physics of the mission: trajectories, fuel
use, pointing accuracy, ground-station visibility and more.

Each number comes from [Basilisk](https://avslab.github.io/basilisk/),
an astrodynamics simulation framework. The Autonomous Vehicle Systems
(AVS) Lab of the University of Colorado Boulder makes Basilisk. Engineers
use this type of software for real mission analysis. SpaceMissionStudio
is a graphical front end for Basilisk. You do not write code, and you
do not use Basilisk directly.

You do not have to be an expert in orbital mechanics to get useful
results. The template missions ([chapter 3](#3-your-first-simulation))
are a safe way to learn. Open one, run it, and look at the results.
Then build a scenario of your own.

SpaceMissionStudio is an independent personal project. The documentation
names organisations such as NASA, ESA, the AVS Lab of the University of
Colorado Boulder, CNES and The Qt Company. SpaceMissionStudio is not
affiliated with or endorsed by them. SpaceMissionStudio is free of charge
and comes without warranty (Articles 7 and 8 of the EUPL-1.2). Do an
independent check of its results before you use them for a real mission.

### The parts of a scenario

All the work is about one **scenario**: one `.json` file that
describes the full mission. These are its parts, where you edit each
one, and the templates that show it best:

| Part | What it holds | Where you edit it | Learn it from template |
|---|---|---|---|
| Epoch and simulation mode | When it starts; orbit only, or orbit and attitude | Scenario tree › **General** | 01 (orbit only), 06 (attitude) |
| Environment | The planet, the gravity detail, the Sun and the Moon, the atmosphere, the duration | Scenario tree › **Environment** | 02, 18, 42, 45 |
| Orbit of a spacecraft | Where it starts (orbital elements, position and velocity, a TLE, or a libration-point orbit) | Scenario tree › **Spacecraft** › its name › **Orbit** | 01, 22, 39 |
| Orbit control and propulsion | Station keeping, formation keeping, constant thrust, the tank, the delta-V budget inputs | ... › **Orbit control and propulsion** | 17, 18, 29, 40 |
| Mass and drag | Its mass, inertia, drag and sunlight areas (or flat plates) | ... › **Mass and drag** | 01, 21, 22 |
| Pointing | The pointing mode, the gains, the initial attitude, momentum dumping | ... › **Attitude** | 06, 12, 15, 41 |
| Sensors and actuators | Sensors, wheels, torque rods, thrusters | ... › **Sensors and actuators** | 07, 12, 13, 14, 41, 47 |
| Navigation | Navigation errors, optical and landmark navigation | ... › **Navigation** | 30, 31, 41 |
| Power | The solar panel and battery, flexible solar arrays | ... › **Power** | 07, 19, 27 |
| Radio, instruments, downlink | The RF link, the data handling, comms pointing | ... › **Communications** | 19, 26 |
| 3D model (optional) | Parts, mass properties, equipment, stowed configuration, design checks | ... › **3D model**, or **3D Model** at the top of the **Scenario** area | 28, 32, 43 |
| Budgets | The equipment list and the mass budget, the power budget, the pointing budget, the delta-V and propellant budget | **Spacecraft model**, **Power**, **Attitude** and **Orbit** on the rail | 38 |
| Ground stations | Where on Earth, the lowest usable elevation, the receiver | Scenario tree › **Ground stations** › its name | 19, 22 |
| Mission sequence (optional) | Coast, burn, report, step by step | Scenario tree › **Mission sequence** | 08, 16, 23, 46 |
| Monte Carlo (optional) | Which values vary between runs, and by how much | Scenario tree › **Monte Carlo** | 09, 25, 37, 44 |
| Operations planning (optional) | Targets, activities, requests, the scheduler | Scenario tree › **Operations** and its pages | 35, 36 |

**Run** turns the scenario into results: Basilisk computes the physics.
The results are a plot of every quantity, a timeline of events, mission
reports, a dashboard, CSV export and a 3D view of the run. They are in
the **Results** and **Timeline** areas, and in **Results › Compare**
([chapter 7](#7-read-the-results)). Any template shows them.

### Orbit only or full attitude?

| Mode | What it simulates | Speed |
|---|---|---|
| *Orbit only* | Where each spacecraft goes. This is sufficient for orbits, drag, station keeping, formations and ground passes | Fast |
| *Full attitude* | Also the direction in which each spacecraft points. Sensors, wheels, torque rods, pointing modes, flat-plate shapes and power from a Sun-facing panel become available | Slower: it needs a small time step |

Start with orbit only. Change to full attitude when you need the
pointing.

## 2. Install and start the app

### Install it

If a person already installed SpaceMissionStudio for you, go to
[Start the app](#start-the-app).

| System | Install | Start |
|---|---|---|
| Linux | Double-click the `.deb` file that you got, or the one from the [releases page](https://github.com/0h3xn4/basilisk_space-mission-studio/releases). Or, in a terminal, run `sudo apt install ./spacemissionstudio_<version>_amd64.deb` | Find **SpaceMissionStudio** in your application menu |
| Windows 10/11 | Run `spacemissionstudio-<version>-setup.exe` and follow its pages. It installs for your user only, without administrator rights | Start **SpaceMissionStudio** from the Start Menu |

The installers contain all that the app needs:

- their own Python (3.14);
- the Basilisk simulation engine;
- most of its reference data: planet positions, leap seconds, the
  magnetic field of Earth, and the Earth orientation.

They need no Python on the computer. Some reference data has no licence
that lets us pass it on. These are the gravity fields of Earth and Mars,
the albedo maps, the atmosphere tables, the space weather and the
solar-activity prediction.

On the first start, the card **Fetch or
update reference data?** on **Home** asks to download them, one time
(about 5 MB). After that, the app works offline. Without internet, copy
them from another computer ([Reference data](docs/user-manual/reference-data.md#work-offline)).

**No installer, or do you want to run it from source?**
[Getting started](docs/getting-started.md) gives each way to install
it, with commands to copy. It also tells how to check the installation,
and what to do when it does not work. An installation from source needs Python 3.14.

### Start the app

| Installed with | Start it |
|---|---|
| An installer or the install script | Open **SpaceMissionStudio** from your application menu (the Start Menu on Windows) |
| The source | Open a terminal in the project folder and run `spacemissionstudio gui` (or `python3 -m spacemissionstudio.gui.app`) |

The window opens on **Home**, with no scenario open. On Home, choose
one of these:

- **Continue** (`Enter` on Home, `Ctrl+Shift+O` anywhere): the
  scenario that you opened or saved last. On the first start, **Start
  here** takes its place: it opens the starter template;
- **New blank scenario** (`Ctrl+N`);
- **Open a scenario file...** (`Ctrl+O`);
- a recent scenario (one click, or `Alt+1` to `Alt+9`);
- a template.

To skip Home, set **Settings › Start and files › At start** to **Open the last
scenario again**. The app then opens the scenario that you opened or
saved last when it starts.

While no scenario is open:

- the title says "no scenario open";
- the areas **Scenario**, **Run**, **Results**, **Timeline** and
  **Exports** show "No scenario is open", with **New scenario**,
  **Open...** and **Go to Home**;
- the commands that need a scenario (**Save**, **Run**, the exports)
  are off;
- **Settings** and **Help** work as usual.

The window keeps its size, its position and its panels from the last
session. The app saves the unsaved changes of a scenario every 30 s
while you edit. If the app did not close correctly the last time, Home
shows the card **Recovered work** at the top. It does not stop you:

- **Restore** opens the recovered changes as an unsaved scenario. Save
  them to keep them;
- **Discard** deletes the recovered copy.

If you start other work first, the card stays until you choose.

Home looks like this:

![Home: the navigation rail on the left; Start here, New blank scenario, Open and the recent scenarios; the template cards in groups by category, with the category list and the filter above them; template 22 selected and its description on the right](docs/images/load_scenario_tab.png)

### Fetch or update the reference data

A reference data file can need attention: it is missing or out of
date. The status bar then says "Reference data: n of N need
attention". In that case, at the start the card **Fetch or update
reference data?** at the top of Home asks to fetch the data (support
data, space weather, Earth orientation). When all files are in order,
the card does not show.

1. Tick the data that you want.
2. Press **Fetch now**.
   The download runs while you work, and the status bar shows
   "Reference data: fetching...". **Cancel** starts no further item; the
   file that downloads at that time is finished first. At the end, a
   note at the bottom right gives a summary. The status bar then shows
   the new state of the files.
3. If an item failed, the card stays and lists the failed items first.
   Press **Try again**, or **Dismiss** to hide the card.

**Not now** hides the card, and the app downloads nothing. You can
download later in **Settings › Reference data**.

The **Reference data** window lists each reference data file that the
app uses. To open it, use one of these:

- the reference data entry of the status bar;
- **Settings › Reference data**;
- **Check reference data** (the **Run** area or the **Tools** menu);
- **Tools › Reference Data...**.

The files are the SPICE kernels, the gravity field, the magnetic model,
the albedo maps and the atmosphere tables. Also the space weather, the
Earth orientation, ITU-R P.676-13 Part 1 and the maps of the radiation
belts. For each file, the window shows:

- its kind, as Basilisk files it;
- its status, a word and its icon: **Present**, **Out of date**,
  **Missing**, **Not downloaded**. The window marks the files that are
  missing or out of date;
- the dates that it covers ("–" for data without dates);
- where it came from, and its SHA-256.

This is the only place where the app downloads data:

- **Download...** asks first, and names the source, the files and their
  size. After the download, it tells what changed.
- **Import file...** installs a file that you already have, for
  example from a USB stick. It takes space weather, Earth orientation,
  the 433 Eros ephemeris, ITU-R P.676-13 Part 1 or the trapped electron
  maps.
- **Roll back...** puts back the space weather or the Earth orientation
  that the last download or import replaced.
- **Refresh** reads the files on this computer again. No network.

If **Run** says that a file is missing, see
[When a run cannot start](#when-a-run-cannot-start).

## 3. Your first simulation

### Run your first template

1. **Select a template.** On Home, click the card "01 - Two-body
   circular orbit" in the first group, **Getting started**.
   It is the simplest case: one satellite, one orbit and nothing more.
   Its description shows at the right. It tells what the template shows
   and what to look at.
2. Click **Open template**. Or press `Enter` on the card, or
   double-click it.
   The app shows the **General** page of the mission. You do not have
   to read it now. Its name shows in the "Name" field at the top.
3. Click **Run** in the top bar, or press `Ctrl+R`.
   The mode beside **Run** says what **Run** starts: **Single run**
   here. The status bar shows the progress, the time until now, and the
   current step ("Propagating: day 0.40 of 1").
   When the app can estimate it, it also shows the time that is left.
   **Cancel** (`Esc`) stops the run.
   A short run such as this one ends in seconds.
4. When the run ends, the app shows the **Results** area. Click a plot
   in the catalog at the left, for example the position of a spacecraft.
   To see more plots side by side, tick them. Hold the pointer on a plot
   to read the values at each point.
5. To save the data, click **Export CSV...**.
   The app saves each plotted quantity to a folder of `.csv` files. You
   can open them in a spreadsheet.

This is the full loop: **open a template › run › look at Results.** All
other features of the app use this loop. Try more templates before you
continue. Their descriptions on the cards, and
[`spacemissionstudio/scenarios/templates/README.md`](spacemissionstudio/scenarios/templates/README.md),
tell what each one teaches. The subjects go from simple circular orbits
to constellations, formation flying, attitude control and propellant
use.

**Nothing happened when you clicked Run?** See
[When a run cannot start](#when-a-run-cannot-start). The usual cause is
that Basilisk, the simulation engine, is not installed. The app then
tells you this clearly. It does not fail without a message.

### Home: recent scenarios and templates

The app opens on **Home** because the first step for all users is to
choose a start point. You can go back to your last work, or use a
template as it is, or edit it into a new mission.

At the left of Home is the **Start** column:

- **Continue**, the one blue button. It opens the scenario that you
  opened or saved last. The card shows its folder, its last save and
  what it is (the mode, the spacecraft and the orbit). `Enter` on Home
  does the same. So does `Ctrl+Shift+O` in any area (**File › Continue
  last scenario**).
- **Start here** takes the place of **Continue** on the first start,
  when no scenario is in the list. It shows the starter template **22 -
  Starter: your first LEO satellite** and one instruction: open it,
  then press **Run** (`Ctrl+R`).
- **New blank scenario** does what **New scenario** (`Ctrl+N`) does. It
  makes an empty mission, with a guide on its Scenario page
  ([Building your own scenario, step by step](#building-your-own-scenario-step-by-step)).
- **Open a scenario file...** (`Ctrl+O`).
- your **Recent scenarios**;
- **Learn**, folded: the user manual, how the app computes, the
  keyboard shortcuts and the command palette. **Hide** removes it from
  Home; **Settings › Start and files › Home** shows it again.

In the middle is one card for each template. At the right is the
description of the selected template.

**Recent scenarios** lists the last 10 scenario files that you opened
or saved, newest first, and your pinned scenarios above them. A
template opens as an unsaved scenario. It goes into the list when you
save it (`Ctrl+S` asks where). Its card stays on Home. When there is no
file, the list says so.

- Each entry shows the file name. Under it are the folder and the last
  save ("~/studies/a · saved 12 Dec 2026 14:03"), then what the
  scenario is. So two files with the same name in two folders do
  not look the same. **File › Open Recent** adds the folder to a name
  that is in the list twice.
- One click opens an entry. So do `Enter` and `Alt+1` to `Alt+9` (the
  entries shown, from the top).
- The pin at the right of an entry (it shows under the pointer) keeps
  the entry at the top. A pinned entry does not drop off the list.
  Click the pin again, or use the right-click menu, to unpin it.
- With more than three entries, a filter shows above the list
  (`Ctrl+F` on Home). Each word must be in the name, the folder or what
  the scenario is.
- Hold the pointer on an entry to see its full path.
- A file that was moved or deleted shows **(missing)** with a warning
  icon.
- `Delete` removes the selected entry from the list. The file stays
  where it is.
- **Clear** empties the list, but for the pinned entries.

**The template cards** are in groups by category, in this order:

1. **Getting started**
2. **Orbits and orbit keeping**
3. **Maneuvers and Mission Sequence**
4. **Attitude and control**
5. **Robotic arms, booms and docking**
6. **Power, communications and data**
7. **Spacecraft model, thermal and budgets**
8. **Operations planning**
9. **Uncertainty (Monte Carlo)**
10. **Deep space and navigation**

Each group has a heading, with one line that tells what its templates
show. Each group goes from simple to advanced.

The numbers in the names only identify the templates. They show the
order in which the templates were added, not an order to use them.
The number beside **Templates** is the number of templates. While a
filter hides some, it says "6 of 48".

Each card shows these items, all read from the template file:

- the attitude mode (**Orbit only**, or **Full attitude** with its
  pointing mode) and the number of spacecraft;
- the central body and the orbit: its altitude, the inclination, and
  "Sun-synchronous" when it is. For an orbit that is not circular, the
  card gives the altitudes of the lowest and the highest points;
- the first sentence of the description of the template.

**Filters.** Two filters above the cards make the list shorter. A card
must pass the two filters:

- the category list: **All categories**, or one category;
- the **Filter templates** box: each word that you type must be in the
  card ("monte carlo", "formation", "mars").

When no template passes, Home says so, with **Show all templates**,
which clears the two filters.

**Open a card.** Click a card to select it. The selected card has an
accent edge. Its full description shows at the right, with **Open
template** and **Customize and open...**.

- **Open template** (or a double-click on the card, or `Enter`) opens
  the template as it is.
- **Customize and open...** first asks for the key settings of the
  template in a short wizard. Then it opens the result as a new,
  unsaved scenario ([Change a template with the Customize dialog](#change-a-template-with-the-customize-dialog)).

`Tab` goes to the cards. The arrow keys move between them: `Up` and
`Down` move by one row on the screen, also into the next or the
previous group. `Enter` opens a card. `Tab` does not stop on the
headings.

### Which template next?

Each template shows one idea, so use a small number at a time. Home and
the [template catalog](spacemissionstudio/scenarios/templates/README.md)
put them in categories, each from simple to advanced. Work down a
category, or choose the template that you need:

| Category | Templates, simple to advanced | What you learn |
|---|---|---|
| Getting started | 22, 23, 01, 02 | A realistic satellite with drag and a ground station; a complete small satellite with hardware, a radio link and a Mission Sequence; an ideal orbit; what Earth's shape, the Sun and the Moon do to it |
| Orbits and orbit keeping | 39, 42, 45, 18, 03, 40, 04, 05, 24, 29 | An orbit from a TLE or a state vector; drag from a tabular atmosphere and the lifetime; the Sun at the 95th percentile over a run past 104 days; station keeping against drag (low orbit) and drift (geostationary); continuous low thrust; a Walker constellation; a formation held by two different control laws; a passively safe formation in relative orbital elements |
| Maneuvers and Mission Sequence | 08, 16, 46 | Mission Sequences: an impulsive burn, a Lambert transfer; assignments, a loop, a check and a script block |
| Attitude and control | 06, 07, 57, 41, 56, 58, 15, 10, 11, 17, 12, 13, 52, 14, 47, 21 | Attitude control, ideal and with real hardware; a controller that limits the turn rate; velocity pointing with a magnetometer and navigation errors; pointing modes that change with the battery, for a run with NASA cFS; your own flight software in C; pointing at the Moon; gravity-gradient torque; thrusters for pointing and the propellant they use; unloading wheels with thrusters or torque rods; a microsatellite detumbled by its torque rods after separation; finding the Sun with sun sensors; sensor faults; surface torques from a facet model |
| Robotic arms, booms and docking | 53, 54 | A robotic arm that catches a satellite, moves it and lets it go; a telescopic boom that latches; a guided approach to the gripper; the loads in the joints; a satellite that leaves its carrier and opens its folded solar arrays; a contact study |
| Power, communications and data | 19, 26, 55, 49 | Power and a radio link working together; data from instrument to ground; what a camera payload gives; links through a relay, with Doppler |
| Spacecraft model, thermal and budgets | 28, 43, 32, 38, 27, 51, 20, 33, 34, 48 | A 3D model and the mass properties from its parts; cylinders, spheres and an imported mesh; equipment mounted, with fields of view, a plume and the mass budget checked; an equipment list with the power, mass, pointing and propellant budgets; flexible wings swinging in a turn; wings on Sun-tracking drives, one with two axes and end stops; sensor and wheel-motor temperatures; a thermal model in hot, cold and safe-mode cases; flexible arrays in the thermal model; a detailed 39-node thermal model with begin- and end-of-life cases |
| Operations planning | 35, 36 | A week of planned operations: targets, passes and calibrations scheduled against the battery, the memory and a contact budget, flown and checked in the simulation; three spacecraft sharing two stations |
| Uncertainty (Monte Carlo) | 09, 25, 37, 44 | Monte Carlo batches: mass, orbit insertion, drag; requirements, statistics and sensitivity; attitude, inertia, body rate, SRP and density |
| Deep space and navigation | 50, 30, 31 | A halo orbit around the Sun-Earth L2 point and why it needs station keeping; estimating an orbit around Mars from camera images of the planet; flying around asteroid Eros with its shape's gravity and navigating from its landmarks |

**Do you start a mission of your own?**

1. Open a starter template:
   - **22**: a realistic satellite, orbit only;
   - **23**: a complete small satellite with hardware, a radio link and
     a Mission Sequence.
2. Click **File › Save as...** (`Ctrl+Shift+S`).
3. Change it one step at a time ([chapter 5](#5-build-and-edit-a-scenario)).

### Change a template with the Customize dialog

For example, "22 - Starter: your first LEO satellite" is almost the
mission that you want. But you want a lower orbit or a heavier
satellite, and you do not want to learn all of the **Scenario** area.

1. On Home, select the card of the template.
2. In its description at the right, click **Customize and open...**.
   The **Customize** dialog opens:

![The Customize dialog for template 22: its key settings first, every other setting below, with a section list and a filter on the left](docs/images/customize_wizard.png)

The dialog shows each setting of the template, with its current value:

- **Key settings**, at the top: the settings that are most important;
- below, all other settings, in groups by spacecraft and subject.

The list at the left goes to a section. The filter box finds a setting
by its name ("drag", "duration"). The parts of a detailed 3D model are
not in the dialog. Change them in the
[3D model editor](#a-3d-model-of-the-spacecraft), after you open
the scenario.

3. Change the settings that you want.
4. Click **Open in editor**.
   The result opens in the **Scenario** area, ready to run.

The app never changes the template file on the disk, with this dialog
or with the **Scenario** area. So you can always go back to a clean
copy.

## 4. Find your way around the window

This chapter names each part of the window. The chapters after it tell
how to use each part for a task.

### The navigation rail

The **navigation rail** at the left holds the areas of the app, from
top to bottom:

| Area | What it is for | Shortcut |
|---|---|---|
| **Home** | Start: a new scenario, a scenario file, a recent scenario or a template ([Home: recent scenarios and templates](#home-recent-scenarios-and-templates)) | `Ctrl+1` |
| **Scenario** | Edit the scenario: its tree of pages ([chapter 5](#5-build-and-edit-a-scenario)) | `Ctrl+2` |
| **Run** | Start a run and see the runs of the scenario ([chapter 6](#6-run-a-simulation)) | `Ctrl+3` |
| **Results** | Read the results of a run ([chapter 7](#7-read-the-results)) | `Ctrl+4` |
| **Model** | The spacecraft model: the 3D model, the mass and drag, the equipment list, the mass budget and the design checks ([The Spacecraft model area](#the-spacecraft-model-area)) | `Ctrl+5` |
| **Orbit** | Each spacecraft's orbit, orbit control and propellant, its lifetime and disposal, and the orbit results ([The budgets of a spacecraft](#the-budgets-of-a-spacecraft)) | `Ctrl+Shift+2` |
| **Attitude** | Each spacecraft's attitude: its sections of the spacecraft form, the pointing budget, the control margins, the controller test, the actuator sizing and the attitude results ([The pointing error budget](#the-pointing-error-budget), [Choosing and testing a controller](#choosing-and-testing-a-controller), [Control margins](#control-margins)) | `Ctrl+Shift+3` |
| **Power** | Each spacecraft's power system, power modes and power budget, the energy balance of the run and the power results ([Equipment list and power budget](docs/user-manual/budgets.md)) | `Ctrl+Shift+4` |
| **Comms** | Communications: the radio of each spacecraft, the ground stations, the links, the link budget and the margin of each link in the run ([The Comms area](#the-comms-area)) | `Ctrl+Shift+5` |
| **Thermal** | The thermal model of each spacecraft and the thermal analysis ([Thermal analysis](#thermal-analysis)) | `Ctrl+8` |
| **Software** | The flight software: its modules and pointing modes, its export, tests of your own firmware and the SIL runs ([chapter 16](#16-flight-software-and-software-in-the-loop)) | `Ctrl+9` |
| **Timeline** | The passes, eclipses, burns and mode changes of a run ([The Timeline](#the-timeline)) | `Ctrl+6` |
| **Exports** | Where each export is made | `Ctrl+7` |
| **Settings** | The settings of the app: the look, start and files, runs, plots, layout, keys, reference data and network ([Settings](#settings)) | `Ctrl+,` |
| **Help** | This manual | `F1` |

The last button of the rail shows the areas as icons only, or with
their names.

In this manual, a path such as **Orbit › Delta-V and propellant** is an area of
the rail and its page. When the window is too short for the area
names, the rail shows only the icons. Hold the pointer on an icon to
see its name.

The sections below tell what each area holds.

### The Run area

At the top of the **Run** area are **Run** and **Cancel run**. Then
come **Open Monte Carlo results...** and **Check reference data**.

The run modes are **Single run**, **Monte Carlo**, **Sweep**, **Solve**,
**SIL** and **Debug run**. You choose the mode with the button beside
**Run** in the top bar. The **Run** tab names the mode. Under the buttons
are these tabs:

| Tab | What it holds |
|---|---|
| **Run** | What the next run uses, for the mode that you chose. A single run has **Live plot**, and **Show in 3D View while running** with its pace. A Monte Carlo batch has the archive folder. A SIL run has the spacecraft and the program. Single and SIL runs have the [ground link](#the-ground-link). Each change applies at once |
| **Thermal** | The thermal analysis ([Thermal analysis](#thermal-analysis)) |
| **Plan** | The operations plan ([Operations planning](#operations-planning)) |
| **Pipeline** | The Basilisk modules that the scenario builds, in the order that they run ([The pipeline of a run](#the-pipeline-of-a-run)) |
| **History** | Every run, with its status, mode, start, duration and if it is saved ([The run history](#the-run-history)) |
| **Log** | What the app logged in this session ([The Log](#the-log)) |

### The Results area

The **Results** area shows the results of a run
([chapter 7](#7-read-the-results)). Its tabs:

| Tab | What it holds |
|---|---|
| **Overview** | The headline figures of the run |
| **Plots**, **Dashboard**, **Output** | The plots, the dashboard and the mission output |
| **3D View** | The run in 3D and on a map ([The 3D View](#the-3d-view)) |
| **Sky View** | After the **3D View**, when a spacecraft has a sensor, camera or antenna: the Sun, the Earth and the Moon in the body frame, against the fields of view and exclusion cones ([The Sky View](#the-sky-view)) |
| **Relative Motion** | After the **3D View** and the **Sky View**, when the run has two spacecraft or more: one spacecraft seen from another ([Relative motion and proximity operations](#relative-motion-and-proximity-operations)) |
| **Libration Orbit** | When the run has an orbit around a libration point: the run in the frame that turns with the two bodies |
| **Thermal** | The thermal analysis ([Thermal analysis](#thermal-analysis)) |
| **Compare** | Your saved runs side by side. These are the runs of the open scenario, from this session and from earlier sessions. It shows a summary with the differences, the inputs that are different, the events and the plots on top of each other |
| **Ground Link** | When the run had a [ground link](#the-ground-link): what it sent, each command that came, and the button to repeat the run with them |
| **cFS** | When the run had a [NASA cFS](#nasa-cfs): the messages, commands and events |
| **Sweep**, **Solve** | When you ran one: its points or its runs, and the values found |
| **Monte Carlo** | Last, when the scenario has Monte Carlo on or a batch is open ([chapter 11](#11-monte-carlo-running-many-variations-at-once)) |

### The Spacecraft model area

The **Model** area (`Ctrl+5`) holds the 3D model of each
spacecraft, and the budgets and checks that come from it. Its list has
these pages:

| Page | What it holds |
|---|---|
| **Overview** | A row for each spacecraft: the state of its 3D model, its parts, the mass and the centre of mass that the model gives, and its facets. Two columns say if the values of the spacecraft are the values of its model, and if the stowed spacecraft fits its launcher. **Open 3D model** opens the model of the spacecraft that you pick, on **Parts** |
| **Parts** to **Use** | The 3D model editor, one page for each of its tabs ([A 3D model of the spacecraft](#a-3d-model-of-the-spacecraft)) |
| **Mass and drag** | The **Mass and drag** section of the form of the spacecraft. An edit here is an edit of the scenario |
| **Equipment list** | Tables of the equipment list and, in tabs below it, the power modes, the system modes and the power settings, which you edit |
| **Mass budget** | The mass budget |
| **Design checks** | The checks of the 3D model ([Analyses built on the 3D model](#analyses-built-on-the-3d-model)) |
| **Results** | After a run with model analyses: the surface exposure (atomic oxygen, sun hours) and the brightness from the ground ([Analyses built on the 3D model](#analyses-built-on-the-3d-model)) |

When you pick a spacecraft on one page, the other pages show it too.

### The Comms area

The **Comms** area (`Ctrl+Shift+5`) holds the communications work in
one place. Its list has these pages:

| Page | What it holds |
|---|---|
| **Overview** | The network (ground stations, and links by kind) and a table with a row for each spacecraft: its radio (**Downlink and data**, **Downlink**, **Data, no downlink**, **Links only** or **No radio**), the downlink frequency, rate and transmit power, the data that its instruments make, its storage and its links. **Edit radio and data** opens **Spacecraft radio and data** for the spacecraft that you chose |
| **Ground stations** | The ground stations of the scenario, the same page as **Scenario › Ground stations**. **Add** and **Edit** open the form of the station in the Scenario area |
| **Links** | The links between two terminals, the same page as **Scenario › Links** ([Links between two terminals](#links-between-two-terminals)) |
| **Spacecraft radio and data** | The **Communications** section of the form of the spacecraft: the RF link, the data handling and the comms pointing |
| **Link budget** | The downlink budget at a geometry that you choose ([The link budget at a geometry](#the-link-budget-at-a-geometry)) |
| **Sun outages** | When the Sun stands behind a spacecraft, as a ground station sees it ([Sun outages](#sun-outages)) |
| **Results** | **Plots** (the groups **Link** and **Data**), **Events** (the passes, downlinks, antenna obstructions and Sun outages on a timeline), **Link margins** and **Antenna obstruction** (from the model analyses of the run) |

**Ground stations**, **Links** and **Spacecraft radio and data** are
pages of the Scenario area, shown here. An edit on them is an edit of
the scenario: **Undo** and the **Problems** panel work as in the
Scenario area.

**Link margins** has a row for each RF link of the last run. These are
the downlinks to each ground station and the links of **Links**. Each
row gives:

- the passes and the time in view,
- the lowest and the mean margin while in view,
- the share of that time with the link closed,
- the largest Doppler shift and the data sent.

A lowest margin below the required margin is marked. The run computes
nothing new for it: it reads the series of the run.

A spacecraft with **Data, no downlink** has data handling but no RF
link. Its memory fills and the run sends no data. The table marks it
with a caution icon.

### The Timeline and Exports areas

The **Timeline** shows the passes, eclipses, burns and mode changes of
a run ([The Timeline](#the-timeline)).

**Exports** has the tab **All exports**. The button
**Reproduce a bundle...** at the top runs a reproduction bundle again and
compares it with the bundle
([Reproduce a bundle](#reproduce-a-bundle)).

**All exports** lists each file that the app writes:

- the plot data (CSV) and the plot images (PNG, SVG, **Export all**);
- the reproduction bundle (`spacemissionstudio reproduce` runs it
  again);
- the events and the mission output;
- the Monte Carlo runs table and report;
- the lifetime estimate, the budget and the re-entry estimate;
- the design checks, the model analyses and the thermal analysis;
- the operations plan, products and robustness batch;
- the flight-software project and the SIL report;
- the 3D model, the CCSDS orbit files and the run comparison (JSON).

Each row gives these columns:

| Column | What it gives |
|---|---|
| Format | The format of the file |
| View | The view and the button that make the file |
| Folder | Where the file goes by default |
| Provenance | The provenance written with it: the versions, the run or the SHA-256 of the scenario, and the time, in the file or beside it (the 3D model has none) |
| Last written | When this computer last wrote one, in UTC (hold the pointer on it to see the path) |

To open the view that makes a file, double-click its row. Or select
the row and press `Enter`. A long entry goes onto a second line, so
you can read all of it. The table fits the window. A text that is too
long for its column ends in "…", and the pointer on it shows all of
it.

### Settings

**Settings** holds the settings of the app. To open it, use one of
these:

- **Settings** at the foot of the Start column of **Home**;
- the gear at the bottom of the rail;
- **Edit › Settings...** or `Ctrl+,`;
- the command palette (`Ctrl+K`), which also finds each setting by its
  name or by a word of it.

A setting here belongs to the app on this computer. It changes no scenario
file and no number of a run. The list at the left goes to a section.
**Find a setting** keeps only the sections that have the words you type.
The sections are:

![Settings: the search and the list of the sections at the left; the sections Appearance, Start and files and Runs beside them](docs/images/settings.png)

| Section | What it holds |
|---|---|
| **Appearance** | **Theme**: **System** (light or dark, as your desktop; the default), **Light**, **Dark** or **Dim** (grey surfaces and softer text, for long sessions in a dim room). A new theme applies at once to each open view. The **View** menu has the same choice. **UI scale**: 90, 100, 110, 125, 150, 175 or 200 %, from the next start, unless the `QT_SCALE_FACTOR` environment variable sets one. **Restart now**, shown after a change, closes the app (it asks about unsaved changes first) and starts it again with the new scale. **Reduce motion**: notifications come and go without a fade, and a busy bar that cannot tell how long a task takes is hidden (the words beside it say what runs). Until you set it, it follows your system's animation setting. |
| **Start and files** | **At start**: **Show Home** or **Open the last scenario again**. **Home**: the **Learn** section on or off. **Your files**: the folder where the first **Open**, **Save as** or export after a start looks. Empty: your documents. Later, each dialog starts in the folder used last |
| **Runs** | What happens around a run: see [Settings for runs](#settings-for-runs) |
| **Plots** | The units, the time axis and the exported images: see [Settings for plots](#settings-for-plots) |
| **Layout** | Check boxes: **Panels** (the menu bar, the **Inspector** and **Problems** panels), **Status bar** (all details), **Navigation rail** (icons only). Each does what its **View** menu item and shortcut do. Then **Reset layout** |
| **Keyboard** | Each shortcut, by category, and [your own shortcuts](#your-own-shortcuts). `Ctrl+C` copies the rows that you select |
| **Reference data** | The reference data files |
| **Network** | **Work offline: no downloads**: no download can start. It is locked, with the reason, when your administrator or the `SPACEMISSIONSTUDIO_OFFLINE` environment variable sets it. The hosts that each download can contact. **Open the network log**: each network use, allowed or refused ([Network use and offline mode](docs/reference/network.md)) |
| **Change history** | **Author**: the name that each save records in the change history of the scenario. The command line uses it too. Empty: your user name |
| **Firmware** | **C compiler**: the compiler for firmware in the loop. Type or browse to one, or leave it empty for automatic. **Find compilers** lists the C compilers of the computer and tests each one with a small C file. A compiler that fails tells why. The app builds your firmware with it on **Software › Firmware** |
| **Back up and reset** | Your settings as a file, and back to the defaults: see [Back up and reset](#back-up-and-reset) |
| **About** | The version and the licence. **Disclaimer and sources...** shows what the results are not for, and where the engine, the data and the methods come from. **Third-party licences...** shows the EUPL-1.2 text and the licences of all that the package contains |

#### Settings for runs

| Setting | What it does | Default |
|---|---|---|
| **Before a run**: **Save the scenario's file first** | **Run** saves your changes to the scenario's own file, as `Ctrl+S` does. Thus the file always holds what ran. If the save fails, nothing runs. It does nothing for a template or for a scenario that has no file yet | Off |
| **When it ends, open** | **Its results**, **Its 3D view**, or **Nothing: stay on the page shown**. With the last one you continue to work, and the results are in **Results** when you want them. A Monte Carlo batch, a sweep and a solve have no 3D view, so they open their own view. A run that fails always opens the **Log** | **Its results** |
| **Notify at the end** | While another program is in front: **Mark the app in the taskbar**, or **Mark it and play the system's sound**. The app does this when a run or a batch ends, fails or is cancelled | **No** |
| **Cores to keep free** | The processor cores that a Monte Carlo batch, a sweep, a robust propellant budget and the other batches leave to your other programs: none, 1, 2, 4 or 8. A batch then takes longer. Its numbers stay the same. At least one core always works | None |
| **Saved runs** | How many runs the app keeps (20, 50, 100 or 200), and the most space for them (1 to 50 GB of 1024³ bytes). The line below shows how many there are and how much space they use. Over either limit, the app deletes the oldest runs when it saves the next one, but never a pinned run. **Open the folder** shows the files | 20 runs, 2 GB |
| **Tips** | Shows the tip on how a number was computed once more, after the next run | On until the tip has shown |

The cores that you keep free apply to the batches that you start in the
app. For a batch of the command line, set the environment variable
`SPACEMISSIONSTUDIO_CORES_FREE` to the number of cores.

#### Settings for plots

These settings are for **Results › Plots**:

| Setting | What it does | Default |
|---|---|---|
| **Plot units** | See the table below | **Display units** |
| **Time axis** | The time axis that the plots start with: **Elapsed time**, **Epoch (UTC)** or **Orbit number**. It applies at once too. **X-axis** beside the plots changes it for the run on show | **Elapsed time** |
| **Exported colours** | **As on the screen**: the colours of your theme, without a background. **Always light, for a document**: dark lines and texts on a white page, also when you work in a dark theme | **As on the screen** |
| **Exported size** | **Standard** (1400 x 900 pixels for a PNG), **Wide** (2000 x 900) or **Large** (2400 x 1500). The footer adds to the height. An SVG has the same proportions | **Standard** |
| **Exported plots** | A footer under each exported PNG or SVG plot that names the scenario and its file, the run and when it ran (UTC), the app and Basilisk versions and the start of the scenario's SHA-256 | On |
| **Plot drawing**: **Draw plots without GPU compositing** | For a computer on which the plots stay blank, from the next start ([Troubleshooting](docs/troubleshooting.md#the-results-plot-stays-blank)) | Off |

**Plot units** sets the units of the plots, of the run comparison and
of the time axis of the Thermal plots:

| Choice | Units |
|---|---|
| **Display units (altitudes in km, °, h)** (the default) | Altitudes, semi-major axes and distances in km, angles in degrees, body rates in degrees per second, wheel speeds in RPM, the elapsed time in hours. Position stays in m, velocity and delta-V in m/s |
| **As recorded** | The values and units that the run recorded and that the CSV exports hold: SI (m, rad, rad/s), with the elapsed time in seconds |

The CSV exports are in SI units with each choice.

#### Your own shortcuts

You can give each command one more shortcut. The shortcut of the app
continues to work, so this manual stays correct.

1. Go to **Settings › Keyboard**.
2. In **Command**, type part of the name of the command and select it.
   Or double-click its row in the list.
3. Click **Your shortcut** and press the keys.
4. Click **Set**.

The list then shows both shortcuts, for example `Ctrl+S, F9`. **Remove**
takes yours away. The keys must have `Ctrl` or be a function key. The app
refuses keys that already have a use, and says which.

#### Back up and reset

- **Save to a file...** writes your settings and your own shortcuts to
  a JSON file. The file leaves out what belongs to one computer: the
  folder for your files, the plot drawing, the compiler, the offline
  choice and your name.
- **Load from a file...** takes the settings and the shortcuts of such
  a file in place of yours. A setting that the file does not name goes
  back to its default. The app checks each value, and names what it left
  out.
- **Reset to defaults...** puts **Appearance**, **Start and files**,
  **Runs**, **Plots** and your own shortcuts back as a new installation
  has them. It asks first. Your scenarios and saved runs stay.

#### Version and licence

**Settings › About** shows the version of SpaceMissionStudio, for
example to report a problem. In a terminal, `spacemissionstudio
--version` prints it with the Basilisk and Python versions.

SpaceMissionStudio has the EUPL-1.2 licence from the release after
2.6.0 (earlier releases: ISC). Basilisk keeps its own ISC licence.
**Settings › About › Third-party licences...** shows the texts.

### The top bar

The **top bar** goes across the window, under the menu bar and above
the panels. At its left, it shows these items:

* the name of the scenario;
* if it has unsaved changes: "Unsaved changes", "Unchanged", "Saved"
  or "Not saved yet", with an icon;
* where it came from ("from template 22", or the name of the file);
* when it last ran, how the run ended and how long it took;
* under that, where you are ("Scenario › Spacecraft › sat-1").

When the line is cut, hold the pointer on it to read all of it. At its
right, the top bar has these items:

* the number of problems, while the scenario has problems (a click
  opens **Problems**);
* **Undo** and **Redo**, **Save**;
* **Run** with its mode;
* the search field of the command palette.

**Undo**, **Redo** and **Save** are buttons with a frame. **Run** is
the only blue button. It is grey when no run can start: no scenario
is open, the scenario has an error, or a run is in progress. Hold the
pointer on it to read why.

Each area has its title at the top, with its commands beside it. When
the commands have no room for their names, they show their icons.
Hold the pointer on an icon to read its name. The app gives each run
of a session a number ("Run 2, 12:19"). The top bar, the provenance
line of the plots and the traces of a comparison use these names.

### Notes and the status bar

When a run ends, a note at the bottom right says so: "Run 2 complete
in 6 s: 4 passes, 15 eclipses". A note is in the work area, above the
status bar and beside or above the panels. It moves up so that it
covers no button or field. When you click the note, the click goes to
what is under it.

Some runs cannot start after you ask for them (for example, when
Monte Carlo is off). Some runs fail. In both cases a note and the
status bar tell why. The app then opens the place where you can fix
it: **Problems** at the field, the Monte Carlo page, or the **Log** at
its errors. The message stays in the **Log**. The app uses message
boxes only for questions, for example to replace a file.

The **status bar** at the bottom shows the run in progress:

* what it does ("Propagating: day 0.4 of 1");
* a progress bar;
* the time until now and an estimate of the time that is left;
* **Cancel** (`Esc`).

When no run is in progress, a tag in the status bar tells how the last
run ended. The tag is **No run yet**, **Run 2: done in 6 s**,
**Run 2: done with problems in 6 s**, **Failed** or **Run 2:
cancelled**. While a scenario is open, the status bar shows
the problems ("1 error · 2 warnings", or "No problems"). Click them to
open **Problems**. While no scenario is open, it shows neither the tag
nor the problems.

A message that names a file shows the name of the file. The status
bar shortens a longer message in the middle, so that you can see its
end. Hold the pointer on the bar to see all of it.

The status bar always shows the frames that runs use (EME2000 for
orbits and results, ITRF93 or IAU_EARTH for ground stations, UTC for
dates). These entries show only when they need your attention. **View ›
Status bar: all details** shows them always:

* the Basilisk version ("(not qualified)" when it is not the verified
  2.13.0);
* the reference data ("all OK", or how many files need attention;
  "fetching..." while a fetch runs; click it to open the **Reference
  data** window);
* up to when the Earth orientation data has high accuracy.

### Menus

The **menu bar** at the top holds every command:

| Menu | Items |
|---|---|
| **File** | **New scenario**, **Open...**, **Open Recent** (the recent scenarios of Home), **Continue last scenario** (`Ctrl+Shift+O`), **Save**, **Save as...**, **Change History...**, **Export script...** and **Import script values...** ([Export a scenario as a script](docs/user-manual/scripts.md)), **Export orbits as CCSDS...**, **Export ephemeris as CCSDS OEM...** (of the run shown, as **Results › Plots › Export... › Export all** does), **Export budget report...** (the budgets of every spacecraft as PDF, Markdown or CSV), **Export reproduction bundle...** (of the run shown), **Export run comparison...** (the **Export JSON...** of **Results › Compare**), **Export project...** and **Import project...** (a folder of scenarios as one file, [Project files](docs/user-manual/project-file.md)), **Open ephemeris as run...** ([Show an ephemeris as a run](docs/user-manual/orbit-files.md#show-an-ephemeris-as-a-run)), **Reproduce a bundle...** ([Reproduce a bundle](#reproduce-a-bundle)) and **Quit** |
| **Edit** | **Undo**, **Redo** and **Settings...** (`Ctrl+,`) |
| **View** | The **Inspector**, **Trace** and **Problems** panels, **How was this computed?**, **Explain**, **Own Windows** (a view in a window of its own, below), **3D View** (**Show globe**, **Show map**, **Show globe and map**), **Menu bar**, **Status bar: all details**, **Navigation: icons only**, the four theme choices, **Reset layout** and **Command palette...** |
| **Go** | The areas of the navigation rail, each with its keys, and the **Time Cursor** commands of the **Results** area |
| **Run** | **Run**, **Cancel run**, **Run Mode** (**Single run**, **Monte Carlo**, **Sweep**, **Solve** and **SIL (flight software in the loop)**), **Debug** ([Step and inspect a run](#step-and-inspect-a-run)), **Live plot**, **End of Life**, **Budget**, **Design Checks**, **Thermal**, **Plan**, **Open Monte Carlo results...** and **Run this case** (`Ctrl+Shift+R`, [Run one case again](#run-one-case-again)) |
| **Tools** | **3D Model...**, **Flight Software**, **Firmware**, four submenus (below), **Link budget at a geometry...** ([Data handling and the downlink](#data-handling-and-the-downlink)), **Check a CCSDS file...**, **Reference Data...**, **Check reference data** and **Space-weather file of the run** ([Environment](#environment)) |
| **Help** | **User Manual**, **How SpaceMissionStudio Computes** (the way from a scenario to a number), **PDF documents** (the folder of the PDF editions that the installer put on this computer), **Template files** (the folder of the built-in templates and the sample files they use, such as the camera mesh of template 43), **Keyboard shortcuts**, **Disclaimer and sources...** (what the results are not for, and where the engine, the data and the methods come from), **Third-party licences...** and **About SpaceMissionStudio** (a small window with the version, the Basilisk version, the licence, and buttons for the disclaimer, the third-party licences and this manual) |

![The Help menu open on Home, with Template files highlighted between PDF documents and Keyboard shortcuts](docs/images/help_menu.png)

The submenus of **Tools**:

| Submenu | Items |
|---|---|
| **Firmware Tests** | **New firmware test...**, **Build firmware** and **Run firmware tests** ([Test your own firmware](#testing-your-own-firmware)) |
| **Scenario** | **Add spacecraft**, **New spacecraft from the satellite gallery...**, **Save spacecraft to the satellite gallery...**, **Generate Walker constellation...**, **Generate phasing formation...**, **Generate ROE formation...**, **Add ground station**, **Add operations section**, **Add activity type**, **Add target**, **Add request** and **Add what-if event**. Each command shows its page and does what the button on that page does |
| **Budgets** | **Add equipment item** (`Ctrl+Shift+N`), **Remove equipment item** (`Ctrl+Del`) and **Copy as CSV** (`Ctrl+Shift+C`) |
| **Pointing Budget** | The commands of the pointing budget ([The pointing error budget](#the-pointing-error-budget)) |

A menu item shows its shortcut. It is off when its command is off.
**View › Menu bar** hides the menu bar, and the window remembers this.
All shortcuts and the command palette continue to work. To show the
menu bar again, use **Settings › Layout** or the palette ("menu bar").

### The command palette

The **command palette** holds every command too. To use it:

1. Press `Ctrl+K`, or click the search field in the top bar.
2. Type a part of the name of a command ("save as", "budget", or the
   name of a spacecraft).

The palette also lists these items:

* each page, panel and Settings section ("Go to ›");
* each template;
* each export ("Export ›"). It opens the view that makes the export,
  as a double-click in **Exports › All exports** does;
* the series of the run shown.

[Feature access](docs/reference/feature-access.md) gives the place in
the app of each feature.

The palette finds each command, area, page, spacecraft, ground
station, setting, template or result series. A small number of letters
of its name is sufficient ("events", "sat-1", "05 formation",
"velocity").

- The arrow keys choose an entry, and `Enter` runs it.
- Each row shows its shortcut at the right.
- A command that cannot run now is grey, with the reason under its name
  ("No run is going.").

### Fields and drop-down lists

**Fields show their unit after the number**: "550.0 km", "97.59°",
"1.000 m²". A field without a unit is a plain number (a coefficient,
a fraction). This manual and the messages of the app name a field with
its unit in brackets, "Dry mass [kg]", as the scenario file does. When
you type a number, only the number changes; the unit stays. You can
write a decimal comma ("12,5"). A number with two meanings, such as
"1,500", is refused with a message.

An optional group (Station keeping, Power budget, Monte Carlo and the
other groups) shows only its title while it is off. Tick it to see and
set its fields.

When you do not know what a field means, hold the pointer on it. Most
fields have a tooltip that tells what they do in plain words. When a
value does not validate, the field shows the problem under it in plain
words. The **Problems** panel lists it too.

A **drop-down list** opens below its field. It is 12 rows high at
most, with a scroll bar. A list of 12 entries or more has a **Type to
filter** field at its top. Type while the list is open: only the
entries that contain your text stay. The first entry is selected. The
arrow keys move, `Enter` selects, and `Esc` closes.

### The panels

The window has three panels:

| Panel | What it shows | Keys |
|---|---|---|
| **Inspector**, at the right | The field that you are in: its value, the range that it accepts and its help | `Ctrl+I` |
| **Problems**, at the bottom | What does not validate, what looks wrong, and the warnings of a run ([The Problems panel](#the-problems-panel)) | `Ctrl+J` |
| **Trace**, a tab beside the **Inspector** | How the app computed a number ([The Trace panel](#the-trace-panel)) | `Ctrl+Shift+I` on a number |

A button or a tab shows nothing in the **Inspector**. A new window
narrower than 1440 pixels, or a window on a narrower screen, starts
without the panel. This leaves the room for the page. `Ctrl+I` shows
it.

`Ctrl+I` and `Ctrl+J` show and hide their panel. A panel that they
show gets the keyboard focus. The title bar of each panel has two
buttons:

* **Float** puts the panel in a window of its own. Its button then
  reads **Dock** and puts the panel back.
* **Close** hides the panel.

`Tab` goes to the buttons and `Space` presses them. Hold the pointer
on a button to read what it does. To move a panel, drag it by its
title. To put all panels back as a new window has them, use
**Settings › Layout › Reset layout**.

The app remembers the layout (the panels, the rail, the positions of the dividers) for each
scenario file. When you open the file again, its layout comes back. A
file without a layout keeps the layout on the screen.

### Open a view in its own window

Two large views can open in a window of their own: **Results › 3D
View** and the thermal page (**Thermal › Results**). Put the window
beside the main window or on a second screen. The 2D map of the 3D View
can also open alone ([The 2D map](#the-2d-map)).

1. Show the view.
2. Press `Ctrl+Shift+D`. Or click **Open in own window**, the last
   button of the row above the view.

**View › Own Windows** has the same commands:

- **Open in own window**: the view shown;
- **Open 3D View in own window**;
- **Open Thermal in own window**;
- **Open map in own window**.

The command palette (`Ctrl+K`, type "own window") has them too.

* It is the same view, not a copy. It keeps its run, its camera, its
  playback, its tables and what you typed. A run shown live continues
  in the window.
* In the main window, the tab of the view says "3D View is in its own
  window", with **Bring back** and **Show window**.
* To bring the view back, do one of these steps:
  * press `Ctrl+Shift+D` in its window;
  * click **Bring back**, in the main window or in the row above the
    view;
  * close the window.
* The window remembers its size and position for the next time. If that
  position was on a screen that is not there now, the window opens over
  the main window. On Wayland the desktop puts the window in position.
  Only its size stays.
* The window has the same theme. The main shortcuts work there too:
  `Ctrl+K`, `Ctrl+S`, `Ctrl+R`, `Esc` (**Cancel run**).
* Each view starts in the main window. When no scenario is open, and
  when you quit, each view goes back.

| Keys | Does |
|---|---|
| `Ctrl+Shift+D` | Open the view shown in its own window; in that window, bring it back |
| `Ctrl+K` | The command palette, over the window you are in |

## 5. Build and edit a scenario

### Edit the pages of a scenario

The **Scenario** area holds all the settings of a scenario. You do not
have to know every field to use SpaceMissionStudio. Most users start
from a template ([chapter 3](#3-your-first-simulation)) or its
**Customize** dialog
([Change a template with the Customize dialog](#change-a-template-with-the-customize-dialog)).
They never change most of these fields.

![The scenario tree with template 22 loaded and its Scenario page open](docs/images/scenario_editor_tab.png)

The scenario is a tree at the left of the **Scenario** area. The nodes
are approximately in the order in which you set a new scenario. Select
a node to edit its page.

- A change applies while you type. **Undo** (`Ctrl+Z`) cancels it.
- When a value of a page does not validate, the app marks the field and
  lists it in **Problems**. The scenario cannot run until you fix it.

The pages of each node are in
[chapter 12](#12-the-scenario-pages-one-by-one).

A message names a field as its form does, after its section
(`my-sat: Station keeping: Reboost thrust [N] must be > 0`). The
command line and the **Log** give the same message with the name of the field in the
scenario file (`station_keeping.thrust_n`).

The **Problems** panel lists all problems, and the top bar and the
status bar count them.

A file can have a value outside the range of its field. An example is
a station 12 000 m high, where the field goes to 9000 m. The app keeps
that value. It does not cut it to the range. The field shows the nearest
value that it accepts and is marked, and **Problems** tells which value
the scenario keeps.

An inclination outside 0 to 180 deg also has its own warning
(`orbit.inclination_range`), in **Problems** and in
`spacemissionstudio validate`. The run flies the equivalent orbit. 200
deg is 160 deg with the node and the periapsis turned by 180 deg. -10
deg is 10 deg. So the results show another inclination than the file.

When you change the field, it replaces the value.
The app checks the fields of a spacecraft when you first open its page.

A value that you type outside the range of its field is kept as you
typed it. An example is an inclination of 197.59 deg, where the field
goes to 180 deg. The field shows 197.59, is marked as an error and says
the range, and **Problems** lists it. The scenario cannot run until you
type a value in the range.

Type numbers with a point as the decimal sign (`6928.5`). A comma is
also a decimal sign (`6928,5`), except when it can also be a thousands
separator: `6,928` can be 6928 or 6.928. The app does not read such a
value. The field shows what you typed, keeps its value from before, and
says the two readings. Type `6928` or `6.928`.

You can type a unit after the number. The field converts the value to
its own unit and then shows it in that unit. In a field in metres,
`12 mm` gives 0.012 m and `3 ft` gives 0.9144 m. In a field in degrees,
`1 rad` gives about 57.3°. A field in °C reads `300 K` as 26.85 degrees.

The field reads lengths (`mm`, `cm`, `m`, `km`, `in`, `ft`) and masses
(`g`, `kg`, `lb`). It reads times (`ms`, `s`, `min`, `h`, `days`) and
angles (`deg`, `rad`, `arcmin`, `arcsec`). It also reads temperatures
(`K`, `°C`, `°F`) and the units made of them (`g*cm^2`, `km/s`, `RPM`).

The field does not take a unit of another quantity (`12 kg` in a
length) or a unit that it does not know. It shows what you typed, keeps
its value from before, is marked as an error and says which units it
takes. While you type a unit (`3 f` before `3 ft`), the mark waits until
you leave the field.

### The scenario tree

The **Scenario** area holds the scenario tree at the left, and the
page of the node that you select beside it. The nodes are these:

- **Overview** (Explain: what the scenario does,
  [chapter 8](#explain-what-the-scenario-does));
- **General** and **Environment**;
- **Spacecraft**, with one node for each spacecraft. Each part of its
  page has a node, one for each subject (see [Spacecraft](#spacecraft)).
  A scenario in orbit only has no **Attitude** or **Sensors and
  actuators** node;
- **Ground stations**, with one node for each station;
- **Mission sequence**, **Monte Carlo** and **Assumptions**
  ([chapter 12](#12-the-scenario-pages-one-by-one)).

A node with problems shows their number after its name. The number is
red when one problem is an error, and yellow when all are warnings.
Hold the pointer on the node to see how many of each there are.

At the top of the area:

- **Form · JSON** shows the pages, or the scenario as text
  ([Edit the scenario as text](#edit-the-scenario-as-text-the-json-page));
- **3D Model** opens the 3D model editor for a spacecraft;
- **Change History** shows what each save changed.

### Building your own scenario, step by step

The quickest way to a mission of your own is a starter template (22 or
23) and **Save as...**. To start from an empty scenario, do these steps:

1. Click **File › New scenario** (`Ctrl+N`), or **New blank scenario**
   on **Home**.
   The Scenario page opens with **Build your mission**. It lists the
   steps below, each with its state (*Needed*, *Optional*, *Done*,
   *Ready*) and a button to its page. **There is more** lists the other
   things that the tool can do, each with a button to its place. These
   are Full attitude, the mission sequence, constellations and
   formations, Monte Carlo, the analyses, other central bodies and the
   templates.
2. Give the scenario a **Name**.
3. Set the **Epoch (UTC)**.
   The date sets the positions of the Sun and the Moon and the density
   of the upper atmosphere. It also sets when the stations see the
   spacecraft.

   You can type a time with a UTC offset, for example
   `2030-01-01T08:30:00+02:00`. When you leave the field, it shows the
   same time in UTC: `2030-01-01T06:30:00Z`. The line below the field
   shows what you typed.

   A blank scenario starts in **Simulation mode** *Orbit only*, the
   simplest mode ([Orbit only or full attitude?](#orbit-only-or-full-attitude) explains
   the choice).
4. If the mission needs attitude, sensors, actuators or power, change to
   *Full attitude*. Or press **Switch to Full attitude** in the guide.
5. On **Environment**, for a satellite around Earth, tick **Enable
   spherical-harmonics gravity** with degree 10.
6. Tick **Sun** and **Moon** in **Third-body perturbers**.
7. Start with a **Duration [days]** of 1. Keep the atmosphere on the
   bundled, real space-weather data.
8. On **Spacecraft**, click **Add** for a small satellite, or **Choose a
   satellite...** for the gallery of all satellites of the examples
   ([The satellite gallery](docs/user-manual/satellite-gallery.md)).
   The spacecraft gets its own node in the tree. In *Orbit only* mode,
   a satellite keeps its mass, inertia and drag areas, and leaves out its
   hardware. The gallery can switch the mode for you. The page of a
   spacecraft from the gallery tells how many of its values it still has. Hold the pointer on the note to
   see the changed values.
9. On its **Orbit** page, set the semi-major axis.
   It is the radius of Earth (6378 km) plus the altitude: 6928 km for
   550 km.
10. For an Earth-observation orbit, press **Compute Sun-sync
    inclination for this altitude**.
11. Press **Compute RAAN for LTAN...**. 10:30 is the usual local time.
    The local time is mean solar time, as LTAN is usually given. The
    RAAN that it sets is in EME2000.
12. If you have the TLE of a real satellite, choose the TLE orbit type
    and paste it.
13. Set the **Dry mass**.
14. Tick **Enable atmospheric drag** and set its area. Also tick
    **Enable solar radiation pressure**.
15. On **Ground stations**, click **Add**. Then set its name, latitude,
    longitude and lowest usable elevation (10° is usual).
16. Look at the top bar.
    When **Run** is available, the scenario is valid (a warning does not
    stop a run). If not, the **Problems** panel names the field to fix.
    Click the problem count in the top bar, or press `Ctrl+J`. The field
    is red, with the message under it, and its node in the tree shows a
    count. Double-click the problem to go to the field.
17. Look at **Overview**, the first node of the tree.
    Before a run, it already shows the orbit type, the ground passes and
    what the environment includes.
18. Click **File › Save as...** (`Ctrl+Shift+S`).
19. Click **Run** (`Ctrl+R`).
20. Add to the scenario one step at a time, and run after each step:
    - change to *Full attitude* and select a pointing mode on
      **Attitude**;
    - add sensors and actuators;
    - add station keeping on **Orbit control and propulsion**;
    - add a Mission Sequence.

    When a result changes, you know which step changed it. Template 23
    is the result of this process.

### Computed and overridden values

**Computed values.** The app marks a value that a button computes, under
its field: "Computed: Sun-synchronous inclination at ...". Hold the
pointer on the mark to see its source.

- When you edit the value, the note reads "Edited (computed 97.59°)",
  with **Give a reason...**.
- The reason that you give marks the value as overridden. The scenario
  and the provenance of each run keep it.
- A line under the note tells what the change does
  ([Computed and overridden values](docs/models/value-marks.md)). An
  example is 98° instead of a computed 97.87° at 7000 km:

  > Not Sun-synchronous: the node moves +0.0157 deg/day against the Sun,
  > so its local time moves +0.06 min/day ...

The computed elements of a Walker constellation, and an inclination that
a template wizard computes again, have the same marks. **Scenario ›
Overview** lists the values used instead of computed ones. When a run
used one, the end of its provenance line in **Results** says so.

### Find an orbit by what it has to do

**Orbit › Orbit design** lists the Earth orbits that do what you ask:

- the ground track repeats;
- the local time stays the same (Sun-synchronous);
- the perigee stays over the same latitude (frozen);
- the spacecraft dwells over one hemisphere (Molniya, Tundra);
- the spacecraft stays over one longitude (geostationary).

1. Open **Orbit › Orbit design** and choose the **Orbit**.
2. Set the fields. The list follows a moment after you stop typing.
3. Click a row. The map shows its ground track. Of a cycle longer than three
   days it shows the first day.
4. Set the **Local time of the ascending node** or the longitude, choose
   the **Spacecraft** and click **Use for spacecraft**.

![The page Orbit design: the Sun-synchronous orbits that repeat their ground track in one to five days, and the ground track of the first on the map](docs/images/orbit_design.png)

The orbit becomes the initial orbit of the spacecraft, at the scenario's
epoch. **Undo** takes it back. The Sun, the Moon and drag move a real
orbit away from its design, and orbit control holds it. The method is in
[Orbit design](docs/models/orbit-design.md). `spacemissionstudio
orbit-design` does the same on the command line.

### Edit the scenario as text: the JSON page

**Form · JSON**, at the top of the area, shows the scenario as it is
saved, as text that you can edit. The text replaces the tree.

- An edit in the text applies to the pages 0.5 s after you stop typing.
  The app checks it as when you open a file.
- An edit on a page shows in the text.
- The app does not apply text that is not JSON (for example, a missing
  comma). It marks the line, and the banner tells where and what is
  wrong. The count shows on **JSON**.
- While the text is not valid, the scenario cannot run and you cannot
  save it. Fix the text, discard it, or open another scenario.
- When you go back to **Form**, the app applies an edit that waits. It
  refuses while the text is not valid. Fix the text, or press
  **Discard** to put the text of the scenario back.

Some rare parameters of a device or of the attitude control have no field
on a page, for example the harmonics of a reaction wheel. This page is the
place to set them. When the file has such a parameter, the page of the
spacecraft names it under the fields, and an edit there does not change it.

The colour of the text shows what each part is: keys, text values,
numbers, `true`, `false` and `null`. The text has line numbers. The line
of the cursor is shaded, and the bracket that matches the bracket at the
cursor is bold.

The text also marks each problem of the **Problems** list, at the value
or key that it is about:

- a red wavy line under an error, an amber line under a warning;
- a dot of the same colour beside the line number.

Hold the pointer on the mark to read its message. Or put the cursor on
it: the message then shows under the text ("At the cursor: ...").
`F8` goes to the next problem and `Shift+F8` to the previous one. A
problem about the full scenario, with no single place, shows only in
**Problems**. `Enter` keeps the indentation of the line, with two
spaces more after `{` or `[`.

![Template 22 on the JSON page with "dry_mass_kg" misspelt: the key underlined in red with a dot beside line 33, and under the text "At the cursor: 'dry_mas_kg' is not a field of SpacecraftConfig; did you mean 'dry_mass_kg'? (Ctrl+. offers fixes)"](docs/images/json_page.png)

The JSON page also suggests what you can type. In a key or a text
value, or anywhere with `Ctrl+Space`, a list shows what fits there:

- the fields that the object can still have. Each one goes in with its
  default, selected so that you can type over it;
- the choices of a field that takes one of a small number of values
  (the `type` of an orbit, the `kind` of a sensor);
- the names that a field refers to (a ground station, a spacecraft, a
  part of the 3D model);
- `true` or `false`.

`Enter` or `Tab` puts in the selected entry, and `Esc` closes the list.
The tooltip of each entry describes the field. When the cursor is on a
key, the line under the text describes its field. It gives the type, the
default and the meaning, with the unit. To read all of it, hold the pointer on
the key or press `Ctrl+Shift+Space`.

The commands of a code editor work there too, also in the right-click
menu:

| Key | What it does |
|---|---|
| `F2` | Renames the spacecraft, ground station or 3D model part whose name is at the cursor, at each place where the scenario names it. The name at the cursor can be its own `name`, or a field that names it, such as the `chief_spacecraft` of a follower or the `part` of a mount. It does what a rename on the form does. The text then gets the layout of a saved file. One `Ctrl+Z` in the text cancels it |
| `F12` | Goes to the place where the name at the cursor is defined |
| `Ctrl+.` | Lists quick fixes for the key or value at the cursor. A key that the object does not have (red: "did you mean ...?") can change to the field that it is near to, or go. A value that is not one of its choices, or a name that the scenario does not have, can change to one that is |
| `Shift+Alt+F` | Gives the text its layout again (two spaces, one value on each line) |

In the `params` of a device, the list gives the parameters that its form
has for its `kind`. For example, a wheel has `u_max`, `Js` and its
`rw_type` models. In a mission step, the list gives its `kind`s. In the
`params` of the step, it gives what that kind of step reads. For
example, a maneuver reads `spacecraft`, `delta_v_m_s` and `frame`. The
app marks in amber a step parameter that its kind does not read: the run
ignores it.

### Undo and redo

**Undo** (`Ctrl+Z`) and **Redo** (`Ctrl+Shift+Z`, or `Ctrl+Y` on
Windows) go through your scenario edits. There is one step for each edit,
after you pause in your typing.

- While the cursor is in a text field, `Ctrl+Z` first cancels the typing
  of that field. The **Undo** of the top bar always cancels the last
  scenario edit.
- **Undo** and **Redo** name the edit that they change back ("Undo
  dry_mass_kg (sat-1)"). Their tooltip has the old and the new value.
  The status bar tells what the app cancelled.
- **New scenario**, **Open...** and a template start a new history.

## 6. Run a simulation

### Start a run

Click **Run** in the top bar, or press `Ctrl+R`. The mode beside **Run**
says what **Run** starts:

| Mode | What it runs |
|---|---|
| **Single** | One run of the scenario |
| **Monte Carlo** | A batch of runs with random changes ([chapter 11](#11-monte-carlo-running-many-variations-at-once)) |
| **SIL** | The scenario with the flight software of one spacecraft in a separate program ([Running the flight software in the loop](#running-the-flight-software-in-the-loop)) |
| **Debug run** | One run that stops at its start, so you can step it and read its messages ([Step and inspect a run](#step-and-inspect-a-run)) |

The **Run** area has the same commands, and a tab with what the next
run uses ([The Run area](#the-run-area)). The status bar shows the
progress of a run ([Notes and the status bar](#notes-and-the-status-bar)).
When the run ends, the app shows its results
([chapter 7](#7-read-the-results)).

### Cancel a run

**A simulation takes too long, or you started the wrong one.** Click
**Cancel** in the status bar (`Esc`, or **Cancel run**). The run stops
safely at the next checkpoint, not immediately. The app keeps the
partial results that the run already made. It is always safe to use,
and it never kills the process.

### Step and inspect a run

**You want to see what the run does at one time.** Choose **Debug run**
beside **Run**, then click **Run**. The run stops at its start. The
**Run** area shows the controls and the **Inspect** panel:

| Control | Key | What it does |
|---|---|---|
| **Continue** | `F5` | Runs until a breakpoint, a pause or the end |
| **Pause** | `F6` | Stops the run at the end of its next task step |
| **Step** | `F10` | Runs one task step, then stops again |
| **Run to** | (none) | Runs to a mission time, the next event or the next Mission Sequence command |

While the run is paused, the **Inspect** panel reads it:

- **Messages:** the output messages and the payload of the one you
  click. **Watch** keeps a number of the payload at each step and
  plots it on **Watches**.
- **States:** the position, velocity, attitude and body rate of each
  spacecraft.
- **Breakpoints:** stop at a time, on an event or on a condition. An
  event is a pass, an eclipse, a burn or an attitude mode change. A
  condition is a watched field that rises above, falls below or crosses
  a value. The app keeps the breakpoints for each scenario file.

**Set value** (on **Messages**) and **Set state** (on **States**)
change the paused run. The run's provenance keeps each value set, and
**Trace inputs at this time** refuses such a run.

In a debug run, the orbit keeping, phasing, GEO station keeping and data
handling controllers log their decisions. **Why this value?** on one of
their plots names the last decision. A run that is not a debug run
reads, logs and changes nothing of this. The how-to is
[Step and inspect a run](docs/user-manual/step-and-inspect.md).

### Simulate years, not weeks

1. On the **Environment** page, set **Duration [days]** (up to
   approximately 10 years).
   Past 100 days, the app splits the run into segments of up to 90 days
   and joins them. The result is still one run.
2. Also set **Record every [s]** (for example 600 s). If not, the
   results fill the memory.

For scale: 4.7 years in a low Earth orbit took 17 min and 420 MB. This
was template 18 with a duration of 5 years and a record every 600 s, on a
cloud computer on 2027-01-02. Mission sequences, phasing keeping and Monte Carlo have a limit
of 100 days.

### The run history

**History** (in the **Run** area) lists the runs of the open scenario,
newest first. Its columns:

- the status: **Done**, **Cancelled**, **Failed**, or for a Monte Carlo
  batch with failed runs **Done, some failed**, each with its icon;
- the run and the scenario;
- the mode: **Single**, **SIL** or **Monte Carlo**. A run of an earlier
  session has no recorded mode;
- the start (UTC) and the duration;
- if it is saved: **Saving...** while the app writes it, then **Saved**.

The app does not keep failed runs and Monte Carlo batches with the
saved runs. The list shows them for the session in which they ran.

- **Provenance** shows what made the selected run: the versions, the
  integrator, the step, the data files. **Show everything recorded**
  shows the full record.
- A double-click draws the run dashed beside the run shown in
  **Results**.
- **Copy** (or `Ctrl+C`) copies the rows as tab-separated text.
- **Delete run...** (on **Compare**) deletes the selected run from the
  disk. It cannot delete the run shown.

The app saves a run, and deletes the oldest, in the background: the
window does not wait for the disk when a run ends. The status line and
the **Log** name a run whose files the app cannot read back. If the app
cannot write the folder, it keeps the run for this session only, and a
notice says so.

### The Log

The **Log** tab of the **Run** area shows what the app logged in this
session. It shows the start and the end of each run, its warnings, and
where the app saved it.

- The text is in a fixed-width font.
- You can filter it by level and by text, and **Copy** copies it.
- A failed run opens the **Log** at its warnings and errors.
- At the start of each run, one line gives the build summary: the
  numbers of modules, tasks, spacecraft, flight software modules and
  connections ([The pipeline of a run](#the-pipeline-of-a-run)).
- The progress of a run is in the status bar, not in the **Log**.
- The log file (**Open log file**) keeps all lines.

### The pipeline of a run

**Pipeline** (in the **Run** area) lists the Basilisk modules that the
scenario builds, in the order that they run. The command palette has
it as **Go to › Run › Pipeline**.

- **Before a run**, the page builds the scenario without a run, in the
  background, while the page shows. This takes a few seconds.
  **Cancel** stops it. After each change, the page builds again.
- **After a run**, the page shows the modules of that run.
- A line under the bar says which of the two the page shows.

The page does not change the run. `spacemissionstudio pipeline` prints
the same list, and `run --out-dir` writes it as `pipeline.json`
([Read the pipeline](#read-the-pipeline)).

### When the scenario changed after a run

If you change the scenario after a run, a yellow banner shows above
every view of the run. These are **Results** (with **Overview** and the
**3D View**), the **Timeline**, **Exports** and the thermal page. The
banner says that the results are from an earlier version of the
scenario. The top bar adds "older than the scenario" to the run.

The banner has **Re-run**. It goes away if you undo back to the
scenario that ran. While the scenario has a problem, the banner says
so, and **Re-run** waits until you fix it. While a run goes, the banner
does not show: the views fill from the run that goes, and **Run**
starts nothing until it ends.

A view of the run in its own window has the banner at its top too. These
are the **3D View**, the 2D map and the thermal page
([Open a view in its own window](#open-a-view-in-its-own-window)). The
banner shows there whatever the main window shows. The banner of the
next section does the same.

### A run that is done with problems

Some findings make the results of a run invalid or partial. A
spacecraft re-entered: the run stopped there, or its results after that
time are not physical. Or a spacecraft hit a small body. Such a run is
**done with problems**, not **done**:

- the status chip, the top bar and **Run › History** say "Done with
  problems", with an icon and an orange colour;
- an orange banner above every view of the run names the finding, and
  **Show problems** opens the **Problems** panel. In a view's own
  window, it also brings the main window to the front;
- **Results › Overview** always has the **Run length** card. When the
  run stopped before the end of its duration, the card says "Stopped at
  0.00 of 24.00 h", for example.

Before a run starts, **Run** asks **Run anyway?** when an initial state
cannot be flown: a perigee below the surface, a position inside the
Earth, or a velocity that escapes. This is often a unit slip, for
example an altitude typed as the semi-major axis. Click **No** to fix
it first.

### The warnings of a run

A line under the buttons names what made the result: the versions, the
integrator and the step, the run time. The warnings of the run are rows
of the **Problems** panel, with the run as their object. Examples:

- a re-entry;
- no more propellant;
- the forecast space weather that the run read;
- a two-body run whose energy or angular momentum drifts by more than
  1e-6 (`dynamics.conservation_tolerance`; 1 % with euler or rk2). Try
  a smaller dynamics step or a higher-order integrator.

Hold the pointer on a row to see the rule of the warning. The rule tells
what it found against its limit, why it is important, and the fix. Double-click the
row to go back to the plots of the run.

### When a run cannot start

**Run says that Basilisk is not installed or built.**
The window of SpaceMissionStudio opens without Basilisk. But to run a
simulation, the app needs the Basilisk engine. An installer or the
install script installs it. If you did not use them, see
[Getting started](docs/getting-started.md).

The app always tells you this clearly, and does not crash. An error
message that names Basilisk tells you this problem. It is not a bug.

**Run says that a support-data file is not installed.** Runs never
download data. The installers contain the standard reference files,
about 116 MB. These are the SPICE kernels (leap seconds, planet
positions), the gravity fields, the magnetic model and the albedo maps. The install script
downloads them once. If they are missing (a development checkout, a
cleared cache), do these steps:

1. Open the **Reference data** window: **Check reference data** (in the
   **Run** area or the **Tools** menu).
2. Choose **Download... › Support data**.
   The window asks before it downloads.

`spacemissionstudio kernels-status` does the same from the command line.

## 7. Read the results

### Open the results of a run

After a run, the **Results** area opens on **Plots**. A Mission
Sequence with a `report` step opens **Output**. A run shown live stays
in the **3D View**, and a SIL run opens **Software › SIL runs**. At the left is a
catalog of the plots of the run, with a readout under it. The plots are
in a grid beside the catalog.

Before the first run, the run views (**Plots**, **3D View**, the map,
**Timeline**, **Compare**, **Dashboard**) show a **Run** button.
**Output** shows **Go to Mission Sequence**: a Report step fills it.
**Dashboard** also shows **Open Template 19**.

### The Overview of a run

**Overview**, the first view of **Results**, shows the headline figures
of the run as cards of one size, each with its unit. It shows only the
figures that the run recorded:

- the run length;
- the orbital period and the altitude (the lowest and the highest when
  they are different), above the equatorial radius of the central body;
- the delta-V and the propellant used;
- the change of the mean semi-major axis;
- the lowest link margin and the lowest battery charge;
- the passes and the contact time;
- the eclipses and the eclipse time;
- the data downlinked.

The summary of **Compare** has the same figures, but not the period and
the altitude.

A card is red, with an icon and its reason, only where the scenario sets
the limit:

- a link margin below the required margin. This is 0 dB, unless the
  project configuration sets `link.required_margin_db`. The margin
  already includes the required Eb/N0;
- a battery that became empty, or that fell to the depth-of-discharge
  limit of a project (`results.battery_critical_fraction`).

The app judges a run by the values that it ran with.
[Reading a run's results](docs/models/reading-results.md) tells how the
app reads each figure.

Click a card, or put the focus on it and press `Enter`. The
**Trace** panel then shows how the app computed its figure. It
shows the series that it read, the time, and the parameters and
constants that it used.

### Provenance

**Provenance**, beside the name of the run, shows what made the run: the
versions, the integrator and the step, the data files. Its **Show
everything recorded** opens the full record in a window, with nothing
left out:

- the SHA-256 of each data file and the hashes of the scenario;
- the random seed of each model;
- the time scales, the frames and the transformations, and the frame of
  each series;
- the configuration.

Type in its filter to find a value (`sha256`, `rng`, `J2000`). **Copy as
JSON** copies the record as `provenance.json` holds it.

### Plots

* **The catalog** lists each plot in levels:
  1. the subject (Orbit, Attitude, Power, Link, Data, Thermal,
     Propellant, Sensors, Monte Carlo);
  2. the spacecraft, when the run has more than one;
  3. a group of related plots (Osculating elements, Mean elements
     (first-order J2), Station keeping, Disturbances, Array shading,
     Sun, Moon and planets);
  4. the plot. Its name is what the levels above it do not say ("RAAN"
     under Mean elements).

  Each level shows how many plots it holds. A click opens a group. A
  group also opens when one of its plots shows.

  **Search plots** filters
  by title, code name or level, and opens the levels that hold a match.
  `Enter` shows the first match. Hold the pointer on an entry to see its
  code name (for example `sat-1.position_N`). The code name is also the
  name of its CSV file.

  Click a name to show that plot in the selected cell. Tick it to add it
  to the grid, and clear the tick to remove it. With ground stations,
  the Link group also has **Ground Station Access Timeline**: the passes
  of each station over each spacecraft in one chart.
* **Layout** sets how many plots the grid shows, from 1 x 1 to 3 x 2
  (six at most). When you tick more plots than the grid holds, the app
  selects a larger layout. When you clear a tick, the grid becomes
  smaller again. So the plots always fill the area. One plot takes all
  of it, and two share it. The third of three plots in a 2 x 2 grid
  fills the bottom row.

  The app keeps the layout and the plots shown for each
  scenario, and shows them after the next run.
* **The row of controls** above the plots (**Layout**, **X-axis**,
  **Frame**, **Events**, **Export...**, **Compare with**) is one row in a wide
  window. It goes onto a second row only when the pane is narrow.
* **Click a plot** to select it (a blue frame). **Export... › Save
  PNG...** and **Save SVG...** save the selected plot. A click also sets
  the time cursor.

  An exported image has a footer that names its run. A copy in a slide
  still shows where it came from. **Settings › Plots › Exported
  plots** turns the footer off. There you also set the size of the
  image and light colours for a document. When you changed the scenario after the
  run, the footer starts with "STALE", and the provenance of what you
  export says `"scenario_matches_editor": false`.

  When you zoom or pan one plot, the others do the same: their
  time axes are linked. The access timeline is not linked. It is always
  in elapsed hours.
* **Lines and axes:** the line of a reaction wheel has the name of the
  wheel in the scenario ("rw-1"). Its CSV column stays `wheel_0`. A
  series that almost does not change gets an axis that is at least a
  millionth of its value wide. So the tick labels stay short
  ("97.03001"). The values do not change.
* **Angles that wrap at 360°** (RAAN, argument of periapsis, true
  anomaly) are saved and exported in 0° to 360°. The axis title gives
  the range that a plot shows:

  | Axis title ends with | The line |
  |---|---|
  | (0 to 360) | breaks where the angle passes 360°, so no vertical jump is drawn |
  | (unwrapped, read modulo 360) | a RAAN or argument of periapsis that drifts slowly through 360° is one line that goes on past 360° (or below 0°); subtract 360° to compare it with a field |

  The hover and the readout still give the value in 0° to 360°. The
  true anomaly is never unwrapped. An angle that jumps by a quarter
  turn or more between two samples is not unwrapped either.
* **The readout** lists the value of each shown series, with its unit.
  It gives the value at the time under the pointer while the pointer is
  on a plot, or else at the time cursor. The app interpolates values
  between two samples. A mode, a state or an angle that wraps at 360°
  shows the last sample.
* **Suggested** gives shortcuts to the series that the description of
  the scenario names under "What to look at". For template 19, these
  are the access window, the pointing error, the battery and the link
  margin. A new run opens on the first of them. For your own scenarios,
  write series names in that part of the **Description**, and they show
  here too.
* **X-axis** sets the axis of each plot:

  | Choice | What it is |
  |---|---|
  | **Elapsed time** | The time since t0, with "t0 = ... UTC" under each title. It is the clock of the simulation, TDB seconds since t0. It stays within a small number of milliseconds of UTC, apart from a leap second. The `time_s` of the CSV is the same clock |
  | **Epoch (UTC)** | The calendar date, in UTC, with the two differences included |
  | **Orbit number** | The revolutions of one spacecraft, counted from the ascending node. Orbit 0 is the orbit in progress at the epoch. An equatorial orbit counts from the inertial X axis |

* **Frame** sets the frame of each plot of a position, a velocity or
  an impulsive burn (delta-V, position and velocity at the burn). The
  run records these in EME2000. The choice changes only the plots, the
  readout and the CSV files that **Export all** writes for these plots.
  **Export CSV...**, the reports and the reproduction bundle stay in
  EME2000.

  | Choice | What it is |
  |---|---|
  | **As recorded** | EME2000 (inertial), as the run records it |
  | **Earth-fixed (ECEF)** | The Earth-fixed frame of the run: ITRF93 when the IERS files cover the run, else IAU_EARTH. A velocity is relative to the turning Earth, so a geostationary satellite stands still. Only for runs around the Earth, with an epoch |
  | **Orbit frame (RTN)** | Radial (R), along-track (T) and normal (N) components on the orbit of the spacecraft at that time (the Hill frame). A velocity is the inertial velocity in these components. A station or a planet has no orbit frame and stays as recorded |

  The title and the readout say the frame. **Why this value?** is not
  available for a plot in another frame: the app computes its values for
  the plot and records no trace for them. A plot that the frame does not
  apply to stays as recorded.
* **Events** draws eclipses, passes, burns, thruster firings, mode
  changes and downlinks behind the plots of each spacecraft. They are
  grey bands, and a mode change is a dashed line, so that no band has
  the colour of a line. Each button sets its kind on or off. The app
  does not draw a kind with more than 400 events on one plot, and a note
  says so.

The plot is interactive. Hold the pointer on it to see the values. Use
the scroll wheel to zoom, and drag to pan.

### Export the results

Every file of the tab is in the menu of its **Export...** button.

* **Export CSV...** saves each series (not only the shown ones) to
  `.csv` files in SI units, for a spreadsheet or another tool.

  Each file starts with lines that begin with `#`. They give the series
  and its unit, the time scale and the frame (EME2000). `time_s` is TDB
  seconds since t0, with t0 in UTC. A program that reads the files must
  skip these lines.

  **Export all** saves into one folder:

  * each shown plot as a PNG or SVG image, numbered in grid order;
  * the series of each plot as CSV;
  * the `provenance.json` of the run.

  Its menu has two more items:

  * **CCSDS ephemeris (OEM)...** writes the trajectory of each
    spacecraft as a CCSDS orbit file for another tool
    ([Exchange orbits with other tools](docs/user-manual/orbit-files.md)).
  * **Reproduction bundle...** saves the shown run as a folder, with the
    files that it refers to. The folder holds what a command-line run
    writes: each series, the provenance, the scenario as run, events,
    traces, the pipeline and a sequence's command summary.
    `spacemissionstudio reproduce <folder>` runs it
    again on each computer and tells what is different
    ([Use the command line](docs/user-manual/command-line.md#reproduce-a-result)).

### Compare runs

* **Compare with** is available when there is an earlier run. It draws
  the same series from that run, dashed, in the same colours. **Input
  differences...** lists each scenario input that is different between
  the two runs, for example `spacecraft[sat-1].orbit.semi_major_axis_km`.
  Point at a run in the list to see which file it ran from.

**Compare** (a view of **Results**, after **Output**) puts two or more
runs side by side.

- The app saves each run when it ends, in `~/.spacemissionstudio/runs`.
- When you open a scenario, the list also shows its runs of earlier
  sessions ("Run 7, 13 Oct 17:30"). These are the saved runs of that
  file. **New scenario** starts with none.
- The app writes a scenario ID into the file when you first save it.
  Each run records the ID and the file. A copy made with **Save As** is
  a study of its own, with a new ID. Two studies made from one template
  do not show each other's runs. A run saved by version 2.25.0 or
  earlier shows with a scenario of the same name.
- Each run in the list shows its file.
- **Save As** from a template or a new scenario names the scenario
  after its file. It does so only if you kept the name. **Undo** takes
  it back.
- When you open another scenario, the list shows the runs of that
  scenario. The other runs stay saved. The run numbers continue from the
  last run.
- The app keeps the newest 20 runs, at most 2 GB together. **Settings ›
  Runs › Saved runs** sets more or less. The oldest
  go first, and the app tells you which (a message and the **Log**). To
  keep a run, select it in **Run › History** and click **Pin**. A pinned
  run is never deleted to make room and does not count toward the limit.

Tick the runs to compare. `Space` ticks the selected run. After a run,
the app ticks it and the run before it. The oldest ticked run is the
**base**, and the app compares each other run with it:

| Tab | What it shows |
|---|---|
| **Summary** | The run length, the delta-V, the propellant used, the change of the mean semi-major axis (averaged over the first and the last orbit), the lowest link margin, the lowest battery charge, the passes and contact time, the eclipses and eclipse time, and the data downlinked. Each figure has its unit, for each run, with a **Δ** column for each run. A figure shows only when the run recorded it. The orbital lifetime is not a run result: see the End of Life analysis |
| **Inputs** | Each input that is different from the base, by its name on the form and its unit, old to new; "(same)" where a run matches the base. Point at an input to see its place in the scenario file |
| **Environment** | What else is different from the base: the SpaceMissionStudio and Basilisk versions, the other libraries, each reference data file with a different SHA-256, the configuration file and its values, and the plugins |
| **Events** | Each kind of event ("pass over berlin-gs", "eclipse (umbra)") counted, with its total time, and the difference |
| **Trajectory** | How far apart each spacecraft is: radial, along-track, cross-track and the distance, and the same for the velocity. For each, the largest value, the RMS and the value at the end |
| **Plots** | One series of each ticked run on one plot, the base solid and the others dashed. The first entries of the list are the trajectory differences over time |

On **Trajectory**, the axes are those of the orbit in the base run. Runs
that start at different epochs are compared at the same dates.
**Show plot** draws the difference of the row over time, and
**Save CSV...** writes it. On the command line:
`spacemissionstudio compare A B --trajectory`, with `--csv DIR` for the
files.

**Add ephemeris...** (under the list of runs) compares the run shown with
a trajectory of another tool or of real data. The file is a CCSDS OEM. It
becomes the base, and **Trajectory** opens. The file holds only states, so
the other tabs say little about it.

The app does not save an ephemeris file with the runs: **Delete run...** takes it off the list, and the file stays. On the
command line, give the file in place of a run's number:
`spacemissionstudio compare reference.oem 3 --trajectory`.

When the run shown and one other run are ticked, **Results** draws that
other run dashed. When you choose a run under **Compare with**, the app
ticks the pair here.

**Export JSON...** (also **File › Export run comparison...**) saves the
comparison of two ticked runs to a JSON file.

- The older run is `a`.
- The file has the input differences, each figure with `b - a`, the
  events and the provenance of the two runs.
- It is the file that `spacemissionstudio compare A B --out` writes.
- With one or three runs ticked, the button is off, and its tooltip
  tells why.

### The Output view

**Output** (a view of **Results**, after the **Dashboard**) shows what
each `report` command of a Mission Sequence run recorded
([Mission sequence](#mission-sequence)). It has one row for each
quantity and one column for each report, in the units of the plots.

- With exactly two reports (for example "Before burn" and "After
  burn"), a **Change** column shows the difference.
- Type in **Filter** to show only a report or a quantity.
- **Export CSV...** always writes each report in SI units.

Without a Mission Sequence, this view is empty.

### The Sky View

**Sky View** (a view of **Results**, after the **3D View**) shows the
sky around the spacecraft in its own body frame. Use it to choose where
a star tracker, a sun sensor or a camera goes. The tab is there after a
run with attitude. The spacecraft must have a sensor, camera or antenna
with a direction.

- **The map** is an equal-area map of all directions around the
  spacecraft, seen from inside, as a sky chart. The lines are 30° apart,
  and the six body axes are marked. **Centre** chooses the body axis in
  the middle. At first it is the axis nearest the first item with
  exclusion angles.
- **The paths** of the Sun, the centre of the Earth (or the central
  body) and the Moon over the run. Each path is faint at the start of
  the run and full at its end. The path of the Sun is dotted while the
  spacecraft is in the shadow of the Earth.
- **At the time shown**, a marker shows each body and a disc shows the
  Earth. The time shown is the time cursor, or the end of the run
  without one. Click a path to move the time cursor to that moment.
- **Each item** has a cross on its boresight with its name. Its field
  of view is filled, with a solid line. Its exclusion cones are dashed
  for the Sun, dotted for the Earth and dash-dot for the Moon.
  **Exclusion cones** chooses which cones the map draws.

A body blinds an item while the body's disc reaches into the item's
exclusion cone. The Earth's disc includes the item's atmosphere margin.
The Sun does not blind in the shadow. This is the rule of the sensor
blinding analysis
([Analyses built on the 3D model](#analyses-built-on-the-3d-model)).

The table under the map has one row for each item:

- its field of view and exclusion angles;
- the share of the run that each body blinds it;
- the share of the run with the lit Sun in its field of view;
- whether it is blinded at the time shown.

The view computes nothing that the run keeps. A run records the Sun and
the Moon only for a model analysis or a thermal analysis. Without them,
the view computes their directions (ERFA, within arcseconds), and a
note says so.

### Tables of results

The tables of **Results** (**Output**, the Monte Carlo runs, the summary,
inputs and events of **Compare**) and of the budgets work in the
same way:

- `Ctrl+C` copies the selected rows, or each row shown, as tab-separated
  text with the headings. You can paste it into a spreadsheet.
- Right-click a heading to show or hide its column.
- Numbers are right-aligned, with the unit of each column in its
  heading.

### The Timeline

The **Timeline** area lists what occurred during the run:

- ground-station passes, with the highest elevation of each;
- eclipses (umbra or penumbra);
- station-keeping, GEO and phasing burns, with the delta-V of each;
- thruster firings;
- mode changes (Sun or ground-station pointing, phasing drift);
- targets in view of a camera ([Targets on the map](#targets-on-the-map)),
  and the planned activities when there is a plan
  ([Operations planning](#operations-planning)).

It draws them as a timeline, with one row for each spacecraft and kind.
Under it is a table that you can sort by each column. Each heading gives
the time system or the unit ("Start (UTC)", "Duration [min]"). Each
measured value has its own column ("Max elevation [°]", "Lowest sunlight
[%]", "Delta-V [m/s]", "Data [Gbit]"). A column shows only when an event
has a value for it.

| To do this | Do this |
|---|---|
| Hide a kind | Clear its tick |
| Show fewer events in the timeline and the table | Type in the search box (`Ctrl+F`; each word must match), or choose a ground station |
| See the details of an event | Hold the pointer on a bar or a row |
| Zoom | The mouse wheel, or `+` and `-` |
| Move the timeline | `Shift`+wheel, the arrow keys, or drag with the right mouse button |
| Show the full run again | **Fit** (or `0`) |
| Copy the selected rows with the headings | `Ctrl+C`. The text has tabs, so it pastes into a spreadsheet as columns |
| Export the events shown | **Export CSV...**: in seconds and UTC, with one column for each measured value, and a `.provenance.json` file beside them |

The axis of the timeline is in UTC ("08:00Z", the date at midnight) when
the run has an epoch. Ten thousand events (a year of passes) filter and
sort without a delay.

**Show calculation** opens how the app found the event of the selected
row, in the **Trace** panel. It shows these items:

- the series and the rule that says that the event is on
  (`has_access != 0`, `illumination_factor < 1`, ...);
- the samples at the start and the end, and the samples on each side.
  So you see how precisely the app knows its times;
- with **Open**, how the app read its delta-V, data, elevation or lowest
  sunlight.

When the run could not make a kind of event, the app names the kind with
the reason. An example: no eclipses when the Sun is not one of the
third-body perturbers.

### The time cursor

**The time cursor** is the same in each view of a run. To set it, click
a plot in **Results**, or click or drag on the **Timeline**. Then:

- a red line marks it on the plot and the timeline;
- the **Timeline** tells which events are in progress;
- the **Dashboard** shows the values at that moment, not at the end of
  the run;
- the **Output** marks the last report before it. Click the column
  heading of a report to go there.
- the **Sky View** shows the Sun, the Earth and the Moon at that moment.
  Click a path on its map to move the cursor there.

A table row of the **Timeline** moves the cursor to the start of that
event (click it, or go to it with the arrow keys). In **Results**, these
keys move the cursor:

| Keys | Command (**Go › Time Cursor**) |
|---|---|
| `Alt+Right`, `Alt+Left` | **Next sample**, **Previous sample** |
| `Alt+Shift+Right`, `Alt+Shift+Left` | **Ten samples on**, **Ten samples back** |
| `Alt+PgDown`, `Alt+PgUp` | **Next event**, **Previous event** |
| `Alt+Home`, `Alt+End` | **Start of the run**, **End of the run** |

The status bar shows the time of the cursor. **Clear time cursor** at
the top of **Results** and the **Timeline** clears it (`Alt+Backspace`,
or `Esc` in the **Timeline**). It is on only while a cursor is set. A
saved PNG or SVG includes the line if it shows.

### Read the pipeline

**Run › Pipeline** shows the modules of the scenario as a table or as
a graph ([The pipeline of a run](#the-pipeline-of-a-run)).

- **Table:** one row for each module, with its spacecraft, class, tag,
  task, rate and priority. Click a header to sort. **Filter** keeps the
  modules that match its text.
- **Graph:** one lane for each spacecraft and task, with arrows for the
  messages between modules. `Ctrl` and the mouse wheel zoom, and
  `Ctrl+0` shows the whole graph. Above 300 modules, the graph shows
  one spacecraft at a time; the table lists every module.
- **The module inspector:** click a module. It shows the facts of the
  module, its messages and **Open model page**. **Parameters as built**
  lists each setting with its value, unit and source. The source is a
  scenario field, a parameter, an engine default, a Basilisk default or
  an override.
- **Overrides:** the inspector's **Override...**, **Drive from a
  file...** and **Replace with a plugin...** replace a value, a message
  or the module, with a reason. Each override is marked in the table,
  the graph and the inspector. The how-to
  [Override a value, a message or a module](docs/user-manual/overrides.md)
  gives each step.

A Monte Carlo case and a run over 100 days keep no build journal, so
their modules have no parameters as built. The how-to
[See the pipeline](docs/user-manual/see-the-pipeline.md) gives each
step.

### The plot area stays blank

**The plot area of Results stays blank after a run.** This concerns an
installation from source. It draws the plots in an embedded web page,
and a very small Linux installation can need some more system libraries.
The installers draw the plots without a web page.
[Troubleshooting](docs/troubleshooting.md#the-results-plot-stays-blank)
gives the names of the packages.

## 8. Check a scenario and trace a number

### The Problems panel

The **Problems** panel at the bottom (`Ctrl+J`) is a table. It lists
what does not validate, what looks wrong, and the warnings of the run
shown in **Results**. It is the only place that shows the full text
of a warning: the top bar and the status bar only count them. Its
columns:

| Column | What it shows |
|---|---|
| **Severity** | An icon and the word |
| **ID** | The field that the problem is about |
| **Object** | The scenario, the propagation setup, a spacecraft or ground station, the mission sequence, or the run that gave a run warning |
| **Message** | The problem |

Errors come first. A warning has one of three levels, in this order:

| Level | What it means |
|---|---|
| **Results affected** | The results of the run are invalid or partial, or a run from this initial state will be (see [A run that is done with problems](#a-run-that-is-done-with-problems)) |
| **Warning** | Something to check |
| **Note** | A known approximation that every run of its kind has: no Earth orientation data from the IERS, predicted Earth orientation, a forecast or prediction of the space weather. Reference data (in the status bar) downloads the IERS files |

The counts in the status bar and the top bar leave the notes out. The
warnings stay in the list while there is an
error. Click the heading of a column to sort by it. `Ctrl+C` copies
the selected rows.

To go to the place where you fix a problem, double-click its row. Or
select the row and press `Enter`. The app then shows one of these:

* the field on its page of the **Scenario** area. This is the
  **General** or **Environment** page, the page of a spacecraft or
  ground station, or the mission sequence step;
* the 3D model editor of a spacecraft.

The problem shows at the top and under the field.

A new window starts without the panel. An edit that makes the
scenario invalid opens it, and so does a run that cannot start. A
warning, or a problem of a file that you opened, only adds to the
count in the status bar and the top bar. Click the count to open the
panel.

Hold the pointer on a warning to see the rule behind it:

* what the rule is;
* what it found against its limit;
* why it is important;
* how to fix it and how to override it, with the parameter that sets
  the limit.

An error that goes past a limit of the scenario file shows its rule in
the same way. Examples are a run longer than 10 years, more than 1000
spacecraft, or a name longer than 64 characters
([The scenario file's limits](docs/models/scenario-limits.md)).

### Explain: what the scenario does

**Explain**, a live summary of what the scenario does, is the
**Overview** node of the scenario tree. Its name in the tree gives the
number of items to check.

**Explain** (the **Overview** node of the scenario tree) is different
from the other views. It does not need a run, and it follows your edits.
The app computes it in the background a quarter of a second after you
stop typing, so your typing never waits.

It is a short summary of what the current scenario does:

- tiles with values (the number of spacecraft, the duration, the
  gravity model and others);
- coloured badges for the features that are on (station keeping,
  Sun-synchronous, drag and others);
- a comparison table, side by side, when the scenario has two or more
  spacecraft;
- **Simulation**, at the end: the integrator, its step and tolerances,
  the recording interval and the random seed; the tasks and the modules
  of each spacecraft; and a **Not modelled** list (the gravity terms,
  forces and torques that the scenario switches off). The tasks and
  modules come from the last run of this scenario, the same record as
  `pipeline.json` and the command `spacemissionstudio pipeline`. Before
  a run, a note says where to find them.

When a badge uses a term that you do not know (Sun-synchronous,
spherical-harmonics gravity), see the glossary in
[chapter 17](#17-a-short-glossary). The **Description** on the
**General** page is text that a person wrote. Explain comes from the
current fields of the scenario each time, so it is always correct. Use
it to check that a scenario that you made does what you intended.

Explain also checks the scenario before you run it:

* **To check** shows at the top when the epoch or the duration has the
  start value of a new scenario (2030-01-01 00:00 UTC, 1 day).
  Nobody chose these values. Eclipses, the beta angle, the space weather
  and the lifetime depend on the date, so set the values of your
  mission.
* **Ground stations** lists the predicted passes of each station in
  this run. An example is "berlin-gs: 5 passes, first at 10 min 30 s
  for 7 min 30 s (peak 67 deg)". The prediction uses the initial orbit of each spacecraft,
  with the J2 drift of Earth when the gravity model includes it. So it
  does not include maneuvers and drag.
* **Check before running** shows at the top when an item cannot work as
  set. Its name in the tree then reads "Overview (1 to check)".
  Examples:

  * a station that is never in view during the run, or whose first pass
    comes late;
  * a Sun-pointing spacecraft without a sun sensor on its Sun-facing
    side;
  * station keeping with drag off, whose deadband can never trip.

  These are only warnings, and the run still works. Hold the pointer on
  one to see its rule, as in the **Problems** panel
  ([Pre-run checks](docs/models/pre-run-checks.md)).

### The Trace panel

The **Trace** panel, a tab beside the **Inspector**, shows how
the app computed a number. These open it:

* **Show calculation** on the **Propellant** and **End of Life**
  pages;
* **Show calculation** beside the link budget on the **Dashboard**;
* **How was this computed?** in the context menu of a number on the
  **Propellant** and **End of Life** pages and the **Dashboard**, and
  of a row of the **Timeline**. A figure of the link budget or of the
  **Power** card opens its own calculation. The pointing error and the
  slant range open the recorded sample that they show;
* a card of the **Overview** of the run;
* the **Comms › Link budget** page;
* **View › How was this computed?** (`Ctrl+Shift+I`) on the number
  that has the focus, or **How was this computed?** in its context
  menu (the cards of the **Overview**). When the pointer is on a card,
  or the card has the focus, a small calculator icon shows in its
  corner. Click the icon to open the panel;
* **Why this value?** in the context menu of a row of the readout of
  **Results › Plots**. It explains the value of that series at the
  time of the readout;
* **Why this value?** in the context menu of a plot. First click a
  point of the plot to set the time cursor. The panel explains the
  value of the series of that plot at the time cursor;
* the calculator button, **How was this series made?**, in the row of
  small buttons at the top right of a plot. These buttons show when
  the pointer is on the plot. The panel shows how the series was made.

The panel shows these parts, from the top:

| Part | What it shows |
|---|---|
| **The header** | The quantity with its value and unit. Under it, the kind of number, the model in effect and the function of the app that computed it. The kind is an analysis figure, an input value, a series or a sample of a series |
| **The equation** | Its entry in the app's catalogue, the equation with its values, the general form and the standard that the equation comes from. **Open model page** opens the section of the models reference that explains the equation, in a Help window |
| **Inputs** and **Intermediates** | One row for each value, with its name and symbol, its value and its unit. Under each row is the source of the value (below) |
| **Data files** | The reference data files that the number used |
| **How the series was made** | For a value of a series: the Basilisk module and message, or the function of the app; the task and the recording interval; the scenario fields that configure the module |
| Notes | The notes of the calculation |

The source of a value is one of these:

| Source | What it is |
|---|---|
| `scenario:` | A scenario field |
| `parameter:` | A named parameter, at the value in effect |
| `constant:` | A physical constant |
| `last run:` | A series of the last run |
| `computed:` | A value that the app computed on the way |

An input that is another computed number has an **Open** button at
the end of its row, to its own calculation. **Back**, at the top of
the panel, goes back. **Copy** puts the calculation on the clipboard
as text, as the `--explain` option of the command line prints it. A
new window starts without the panel. In a window narrower than
1440 px, the first use also shows the **Inspector** beside it.

The **Go to** button at the end of a row opens what its source
names:

| Source | What **Go to** opens |
|---|---|
| A scenario field | Its page in the **Scenario** area, with the cursor in the field. A field of a spacecraft is of the spacecraft that the number is about |
| A parameter | Its row on **Scenario › Assumptions** |
| A constant | The table of physical constants in Help |
| A series | Its plot, with the time cursor on the sample |
| A data file | The **Reference data** window, with the row of the file selected |

**Copy JSON** puts the trace record on the clipboard. For a value of a
series, the record also tells how the series was made. **Export...**
saves the same record as a `.json` file.

For a whole run, **Exports › All exports › Calculation report...** writes
two files into a folder that you choose: `calculation_report.md` and
`calculation_report.html`. They hold each figure of the run with its
calculation, and how each series was made. The HTML file opens in any
browser, offline. On the command line, `spacemissionstudio run
--out-dir DIR --explain` writes the same two files into `DIR`. Each
run folder, saved run and **Export all** also holds `trace.json`, the
same facts for a program to read.

### Trace a number

Every number of a run can tell how it was computed. Select it and press
`Ctrl+Shift+I`, click its calculator icon, or right-click it and choose
**How was this computed?**. On a plot, click a point, then right-click
and choose **Why this value?**. The **Trace** panel shows the equation,
each input with its unit and source, and how the series was made. The
**Inspector** shows the same in short.

A sample of a Basilisk series can go one step deeper. **Trace inputs
at this time**, under the series' lineage, runs the scenario again up
to that sample. It then shows each message that fed the module, field
by field. A Monte Carlo statistic lists the value of each run. **Go
to** on a run picks it on the **Runs** tab, ready for **Run this case**.
The tiles of **Scenario › Overview** have their traces too.

For a field of the scenario, the **Inspector** shows its unit, default,
allowed values, help and where its value came from. Its **Used by**
table names the module attributes that the field sets
([See the pipeline](docs/user-manual/see-the-pipeline.md#see-which-modules-use-a-field)).
**Exports › All exports › Calculation report...** writes the traces of the
whole run as a Markdown file and an HTML file. The how-to
[Trace a number](docs/user-manual/trace-a-number.md) gives each step,
and **Help › How SpaceMissionStudio Computes** the way from a scenario
to a number.

## 9. Save, share and reproduce your work

### Save and open a scenario

| Command | What it does |
|---|---|
| **Save** (`Ctrl+S`, or the **Save** button of the top bar) | Writes the current scenario to a `.json` file that you choose |
| **Save as...** (`Ctrl+Shift+S`) | Writes it to a new file or place |
| **Open...** (`Ctrl+O`) | Opens a scenario file |
| **New scenario** (`Ctrl+N`) | Closes the scenario and starts a new, empty one |
| **Export project...** | Writes all the scenarios of a folder, with the files they name, to one `.smsproj` file |
| **Import project...** | Reads a `.smsproj` file into a folder, after it checks each file |
| **Export script...** | Writes the scenario as a Python script, its values in a marked block ([Scenario scripts](docs/user-manual/scripts.md)) |
| **Import script values...** | Brings the values of an exported script back: the differences first, then one edit that Undo takes back |

The analysis pages have a **Copy as script** button. It copies a Python
script that gives the page's numbers again from the scenario's values
and the page's options, with the Python API
([Scenario scripts](docs/user-manual/scripts.md#copy-an-analysis-as-a-script)).
**Results › Compare** and **Results › Monte Carlo** have it too: their
scripts run the runs or the batch again.

When you start from a template or its **Customize** dialog, **Save**
asks where to keep your copy. The dialog starts in your home folder,
with the file name of the template. The app never writes to the
templates: it refuses a save into their folder. So you can always start
again from a clean copy.

### Save into another folder

A scenario can name files relative to its folder: a 3D model's mesh
(`.obj`) and the project configuration file. When **Save as...** writes
the scenario into another folder, the app copies these files with it.
Each copy goes to the same relative path in the new folder. The same
occurs for a template, and for a **Customize** result. So the saved
scenario finds its files.

- The status bar tells how many files the app copied. Its tooltip lists
  them.
- A file that is already in the new folder with the same contents is
  not copied again.
- If the new folder holds a different file of the same name, the app
  asks first. Click **Replace**, **Keep the files there** or **Cancel**.
  **Cancel** saves nothing.
- The app does not copy a file that it cannot find, or a path that goes
  out of the scenario's folder (`..`). It saves the scenario and shows a
  warning that names each such file.
- An absolute path stays as it is.
- A template's mesh is in the app's `meshes` folder. Its copy goes to
  `meshes/` in your folder, and the saved scenario names it there.
- The space-weather and MSFC files are relative to the working folder,
  not to the scenario. The app does not copy them.

The command line does the same when `--out` writes the scenario into
another folder (`ccsds-import`, `idm-import` and the `generate-...`
commands). It does not ask: a different file of the same name stops the
command, and it saves nothing.

### Send or receive a project

**File › Export project...** puts all the scenarios of a folder in one
project file (`.smsproj`). The file also holds the change histories,
each file that a scenario names, and a manifest with the SHA-256 of each
file. Select **Include the last run of each scenario** to add the runs.
It is off by default. The reference data is not in the file.

**File › Import project...** reads a project file into a folder that you
choose. The app checks the whole file first and writes nothing if a
check fails. Then the window **Project imported** lists the scenarios.
Under **Needs a look** it lists the notes: older scenarios, plugins,
different reference data, missing files and script blocks. The import
runs nothing.

Both run in the background with the progress strip; `Esc` cancels an
export. The command line does the same with `spacemissionstudio project
export` and `project import`
([Send or receive a project](docs/user-manual/project-file.md)).

### The change history

Each save also records what it changed in a file beside the scenario,
`mission.history.jsonl`. It records the old and the new value, when, who,
and the reason of an override. The scenario file itself does not change
([The change history](docs/user-manual/change-history.md)).

- **Change History** (at the top of the **Scenario** area), **File ›
  Change History...** or the command palette shows it. It lists the
  newest first, with a filter by spacecraft or field.
- `spacemissionstudio history mission.json` prints it.

### Reproduce a bundle

**Exports › Reproduce a bundle...** (also **File › Reproduce a bundle...**)
runs a reproduction bundle again on this computer and compares the
results, as `spacemissionstudio reproduce` does:

1. Choose the folder of the bundle.
   The app checks the bundle: `bundle.json`, the SHA-256 of each copied
   file and of the scenario. It stops here for a folder that is not a
   bundle, or for a changed file. The **Log** tells why.
2. If the scenario of the bundle has script blocks, a dialog shows their
   code. It asks if they can run (the `--allow-scripts` of the command
   line). **No** stops here.
3. The scenario runs again, with the progress at the bottom of the
   window.
   **Cancel run** (`Esc`) stops it at the next step. The app keeps
   nothing.

**Results › Compare** then opens. The run of the bundle (the base) and
the new run are ticked. The report above the tables has the lines that
the command line prints:

* **REPRODUCED** or **NOT REPRODUCED**, with the number of series and the
  tolerance (1e-6 of the scale of each series);
* the largest difference, or each series that is different;
* **USED:** each copy of the bundle that the run used;
* **DIFFERS:** what is not the same as on the computer that made the
  bundle: versions, platform, data files.

The new run stays in **Run › History** (mode **Reproduction**). The run
of the bundle stays in its folder: you cannot delete it from
**Compare**.

## 10. The 3D view and the map

### The 3D view

**Results › 3D View** shows the last run in 3D, in the app. You install
nothing, and the app sends nothing to other computers. It shows the run
after it ends, or while it runs ([While it runs](#while-it-runs)). It
draws the items below.

![The 3D View of a run of template 35: the camera Follow above the satellite, over Egypt, with the ground that the satellite's own camera sees and the target in it](docs/images/mission_view.png)

* the Earth (NASA's Blue Marble), turning and lit by the Sun, with the
  thin blue edge of its atmosphere, under the star map of NASA. Also the
  glow of the Sun, and the Moon (in runs around Earth). The Earth gets
  sharper as you zoom in, down to 0.6 km for each pixel at the equator.
  The picture shows July 2004, without clouds. The blue of the sea shows
  how deep it is. An install from source has 10 km for each pixel;
* another central body as itself, turning about its own axis and lit by
  the Sun. Mars, Mercury, Venus, the Moon and Jupiter have their maps,
  and the asteroid Eros has its own shape. The map of Venus is a radar
  map of the ground below its clouds, in added colours. The clouds of
  Jupiter move, so the place of a cloud in the view means nothing. In an
  install from source, these bodies are plain spheres;
* each spacecraft: its [3D model](docs/user-manual/3d-model.md) (or else
  a 1 m cube), turned by the attitude of the run. In a run that tracks
  the Sun, it goes dark in an eclipse, as the eclipse model of the run
  has it. It never goes black, so that you still see it. (In an
  install from source it stays lit.) Also:

  * its path over the run, and its trail (the last tenth of the run);
  * its body axes (x red, y green, z blue);
  * arrows to the Sun, to nadir and along its velocity;
  * the fields of view of its instruments and the plumes of its
    thrusters. The wide fields of view of its Sun sensors are off at
    first: **Show › Sun sensor fields of view** shows them;
  * its solar arrays turned by their drives, also while the run goes
    on ([Sun-tracking arrays](#sun-tracking-arrays));
  * its arms and booms, moved by their joints
    ([Arms and booms](docs/models/arms-and-booms.md#in-the-3d-view));
* the ground stations: a glyph with the name of the station. The glyph
  is a triangle on a mast, with an outline so that it shows on clouds
  and ice. Also:

  * a line to each spacecraft that it sees above its minimum elevation;
  * a ring on the surface for each spacecraft. The ring is the edge of
    what the station sees at the current altitude of that spacecraft. It
    is brighter and green while the spacecraft is in view;
* the ground track of each spacecraft (geocentric latitude), on by
  default. It is lighter than the orbit and in another colour. It is
  solid where the spacecraft has flown, and dashed where it has yet to
  fly;
* the ground that each camera sees now, and the ground that it has
  covered so far ([What the cameras see](#what-the-cameras-see));
* labels, and a panel with the time (ISO 8601 UTC), the time since the
  start and the playback speed;
* the orbit and the attitude of one spacecraft in numbers, at the top
  left ([Orbit and attitude values](#orbit-and-attitude-values)).

**Play** (`Space`) plays the run, at the speed beside it. The speed is
the simulated time for each second. The app selects it so that a run
plays in approximately 30 s. The slider selects a time. The slider and
the shared time cursor ([The time cursor](#the-time-cursor)) move
together.

**View** chooses the camera (`[` and `]` go through the list):

| View | Camera |
|---|---|
| **Whole orbit** | Around the central body. The spacecraft are larger than they are, so that you can see them. The line under the controls tells by how much. Its tooltip has the notes of the view (a spacecraft without attitude in the run, a 3D model that the app could not build) |
| **Follow** a spacecraft | Around it, at its true size |
| **Earth-fixed** | Around the Earth, turning with it |
| **From** a spacecraft | Along a body axis, or from one of its instruments, with the field of view of that instrument |

| To do this | Do this |
|---|---|
| Turn the view | Drag |
| Zoom | Scroll |
| Pan | Right-drag |
| Reset the view | Double-click, or `Home` |

**Show** sets each part on or off, and the app remembers it for the
next time. It also has **Reduced quality**: smaller textures, no edge of
the atmosphere, and one pixel for each screen pixel. The view smooths
edges only when it opens in full quality. The view selects reduced
quality itself when a frame takes longer than 50 ms, as on a computer
without a graphics card.

On a computer without a graphics card (a software renderer such as
SwiftShader or llvmpipe), the view starts in reduced quality. A choice
in **Show** stays, and the view does not change it.

#### What the cameras see

A camera that is mounted on a spacecraft shows on the ground, on the
globe and on the [2D map](#the-2d-map). This helps to see which places a
camera covers, and when:

* **the outline** is the edge of what the camera sees at the time shown.
  On the globe, a faint cone goes from the spacecraft down to it. The
  outline follows the recorded attitude: when the spacecraft turns, the
  outline moves. When the camera sees past the horizon, the outline
  closes along the horizon;
* **the strip** is the ground that the camera has covered from the start
  of the run to the time shown. Ground that it covered twice looks the
  same as ground that it covered once.

Both have the colour of the ground track of the spacecraft. They also
grow while a run is in progress. The **Show** menu has a switch for each:
**What the cameras see on the ground**, and **Ground the cameras have
covered**. The map has the same two switches.

**To add a camera:** open **3D model**, then **Equipment**. Add an item
of the kind **camera** and give it a position, a boresight and a field of
view. The field of view is the full angle of the cone. Templates 35, 36
and 43 have such a camera.

**A payload** of [Scenario › Payloads](#payloads) shows in the same way: a
camera, a radar, an altimeter or a broadband antenna. It has the form of
its own field of view, and takes the place of the mounted camera whose
look direction it uses. The view draws a line of pixels or a laser spot at
least 0.2° wide. Receivers are not drawn, because they reach to the
horizon. Template 55 has several payloads.

**When there is nothing to see:**

* the spacecraft has no camera with a boresight and a field of view, and
  no payload that looks at the ground;
* the run has no attitude. The view then draws the spacecraft facing the
  Earth, but this is not where the camera points;
* the camera looks away from the ground, for example during a slew;
* the view does not know how the central body turns below the spacecraft.

**How it is worked out.** The app cuts each direction on the edge of the
field of view with the ellipsoid of the Earth (WGS-84). It uses the
attitude of the run and the Earth-fixed frame of the run. The scaling of
the ellipsoid to a sphere is that of the algorithm SIGHT in D. A. Vallado,
*Fundamentals of Astrodynamics and Applications*. Know these limits:

* the ground is smooth, without mountains. Light goes in straight lines,
  without refraction;
* the camera is at the centre of the spacecraft. The ground is hundreds of
  kilometres away, so the metres in between do not show;
* the edge of the cone is a polygon of 48 points. Its error is at most
  about 0.2 % of its radius;
* between two frames of the view, the spacecraft follows its orbit and
  turns steadily. The app does not join frames that are more than 45°
  apart, along the orbit or in attitude. The strip then has gaps;
* clouds, daylight and the quality of a picture play no part.

The outline and the strip are for planning and for reading, not for
operations. For access times and revisit in numbers, use
[Coverage and revisit](#coverage-and-revisit).

#### Targets on the map

The globe and the [2D map](#the-2d-map) show the targets of
**Scenario › Operations › Targets**. A ring marks each target:

| Mark | Meaning at the time shown |
|---|---|
| A small, empty ring | No camera has seen the target yet |
| A large, green ring with a cross and the name | A camera sees the target now |
| A ring with a dot in it | A camera has seen the target before |

An area also shows its edge. Hold the pointer on a target on the map to
read its name and its state. The **Timeline** lists each time that a
camera had a target in view (**Targets in view**). There you can compare
these times with the planned activities. **Show › Targets (Scenario ›
Operations)** sets the targets on or off, on the globe and on the map.

These times come from the attitude that the run recorded: they tell what
the camera really saw. They are not a plan. The targets are those of the
scenario as it is now. After you change a target, the app looks at the
run again. You do not have to run the scenario again.

**To find picture times for a place and to add it as a target:**

1. Click the place on the map. A panel opens with the place and a name.
   You can also click **Add target** on the bar of the map and type the
   place.
2. Change the limits if necessary: the farthest angle off nadir and the
   lowest elevation of the Sun at the place. They start with the values
   of the last target of the scenario. Without a target, they start at
   30° and 15°, as in templates 35 and 36.
3. Read **Picture times in this run**. Each row is one possibility. It
   shows the best time, the angle off nadir and the elevation of the Sun.
   The next one after the time shown is bold and has the word "next".
   Click a row to go to its time.
4. Click **Add target**. The target goes into **Scenario › Operations**.
   `Ctrl+Z` takes it out again.

When the scenario has no operations section, the app adds one. The new
section has an activity for the picture, which takes 20 s. It points the
camera of the spacecraft, or looks straight down without a camera. The
message at the bottom right tells this, and which values you must still
type. Change these values on **Scenario › Operations**.

Click a target on the map to see its picture times. **Edit target** opens
its page.

**How it is worked out, and the limits:**

* **in view**: some part of the target is in the field of view and above
  the horizon. The app looks at steps of 0.1° over the ground or less.
  For a circular test orbit, the length of a view was right to 2 s;
* **a picture time** is a time at which the spacecraft can take the
  picture if it turns to the target. It is the window that **Run › Plan**
  also uses, each 10 s. It does not look at the time to turn, the
  battery, the memory or other activities. The plan does;
* clouds, mountains and refraction play no part. The limits of
  [What the cameras see](#what-the-cameras-see) apply here too;
* the views need the attitude of the run, the picture times only its
  orbit. Both are for planning, not for operations.

#### Orbit and attitude values

The view shows a card with the numbers of one spacecraft, for the frame
on the screen. They change as the run plays, and while a run goes on
([While it runs](#while-it-runs)). The card has the sections **Orbit**,
**Attitude** and **Systems**. A section without data in the run is left
out.

* To open or close a section, click it. An open section shows all its
  values with all digits.
* To open or close all sections, press `Shift+V` or use **Show › Every
  value**.
* To hide or show the card, press `V`. **Show › Orbit values**, **Show ›
  Attitude values** and **Show › System values** set each section.

The app keeps what you opened. If the view is too low for all sections,
the next one is beside the first. A section that has no room when open
shows its few values.

**The first values.** The closed card shows six values at most. The app
chooses them from what the scenario contains, so a scenario that you
build from scratch gets them in the same way:

| The scenario has | The card shows first |
|---|---|
| Any orbit | Altitude, and speed or inclination while there is room |
| An eccentric orbit, or burns | Speed, periapsis altitude and apoapsis altitude. With burns, also the delta-V used |
| A geostationary orbit | Longitude and inclination |
| A formation, a docking or a link between spacecraft | Distance to the other spacecraft and range rate |
| An orbit around a libration point | Distance from the point |
| Attitude control | Pointing error, and the attitude mode if it can change |
| An attitude without control, or a detumble | Total body rate, then yaw, pitch and roll |
| Ground stations, a power system or a data system | Ground contact, battery and stored data |
| Navigation by camera | Navigation error |

**All values.** An open section has these, if the run has the data:

| Section | Values |
|---|---|
| **Orbit** | Altitude [km] above the ellipsoid of the Earth, or above the equatorial radius of another body. Speed [km/s] in the inertial frame. Sunlight [%], the part of the Sun that no body hides. Semi-major axis [km], eccentricity, inclination, right ascension of the ascending node (RAAN), argument of periapsis and true anomaly [deg]. Periapsis and apoapsis altitude [km] above the equatorial radius |
| **Attitude** | The pointing error [deg]. The Euler angles [deg] in the sequence 3-2-1: yaw about z, then pitch about y, then roll about x. The [quaternion](docs/glossary.md#q): the vector part q1, q2, q3, then the scalar part q4, which is never negative. The body rate [deg/s] of the spacecraft relative to EME2000, along its body axes x, y and z, and its total |
| **Systems** | The ground stations that have the spacecraft above their lowest elevation. The attitude mode. The battery [%] of its capacity and its energy [W h]. Stored data [Gbit]. Delta-V used [m/s], of impulses and of controllers. Propellant left [kg]. The speed of the fastest reaction wheel [rpm]. The navigation error [m or km] and the attitude knowledge error [deg] |

* **The pointing error** is the angle between the attitude and the one
  that the flight software holds. It is the recorded error where the run
  has one. Else the view calculates it for the orbit frame, the velocity
  frame, an inertial attitude, the Sun, the central body and a ground
  station. Other pointing modes have no such row.
* **The error of Target pointing** is the angle between the **Pointing
  axis** and the true direction to the target. Each run with this mode
  records it as `<name>.target_pointing.pointing_error_deg`. You can plot
  it on **Results › Plots**.
* **While a run goes on**, the card also has the body rate, the battery,
  the stored data, the delta-V used and the propellant left. It has the
  pointing error if the view can calculate it. The attitude mode, the
  wheels and the navigation errors appear once the run has finished. The
  open section says so when the scenario has them.
* **Whose values.** The card names the spacecraft. It is the one that the
  view follows. In the other views, **Show › Values of** selects it.
* **The frame of the orbit.** The open section names the central body and
  the frame. This is EME2000, or the equator of the body at the epoch when
  the scenario gives its elements in that frame.
* **What the attitude is measured from.** **Show › Attitude relative to**
  has four choices. The app keeps yours.

| Reference | Axes |
|---|---|
| **What suits the scenario** | RTN when the attitude follows the orbit, else EME2000. The card names it. This is the choice at first |
| **EME2000 (inertial)** | The inertial axes of the run, as in the plots |
| **RTN (orbit frame)** | x radial outwards, y along the track, z along the orbit normal |
| **LVLH (nadir)** | x along the track, y against the orbit normal, z to the centre of the body |

* **The body rate** stays relative to EME2000 with each of these
  references. It is the `body_rate_omega_BN_B` of the results.
* **Copy.** **Show › Copy values** puts the values of the frame on the
  clipboard, for a spreadsheet. The text has all values with all digits,
  also those of a closed section. It also names the scenario.
* **A dash** (—) is a value without a meaning. Examples are the
  semi-major axis of a parabola, and the elements when the run did not
  record the GM of its central body.
* **Special orbits.** A circular orbit has no periapsis, so the argument
  of periapsis is 0. An equatorial orbit has no node, so the RAAN is 0.
  The next angle then takes up the difference, as in the plots.
* **Pitch of ±90°.** Yaw and roll then turn about the same axis. The
  view sets roll to 0 and gives the whole turn as yaw. Use the
  quaternion there.

**The quaternion.** The app shows each quaternion as Markley and
Crassidis write it. The vector part comes first and the scalar part
last:

`q = (q1, q2, q3, q4) = (e sin(φ/2), cos(φ/2))`

Here e is the axis and φ is the angle of the turn from the reference to
the body. The attitude matrix `A(q)` takes the components of a vector
from the reference axes to the body axes. With `v = (q1, q2, q3)`:

`A(q) = (q4² − |v|²) I + 2 v vᵀ − 2 q4 [v×]`

This is the matrix [BN] of Basilisk. Only the order of the four numbers
is different: Basilisk puts the scalar part first, as q0. The plots of a
star tracker have the order q1 to q4 too.

Files keep the order that they had. The results and the CSV files of a
star tracker have the columns q0, q1, q2, q3, with the scalar part q0
first. The app shows this q0 as q4. The CCSDS AEM file has
`Q1 Q2 Q3 QC`, with the scalar part last. SpaceMissionStudio 2.36.0
showed the scalar part first, as q0.

Each frame of a run that ended is at a recorded time, so its values are
those of the results at that time. The elements are osculating: they
belong to the state at one moment, and perturbations change them along
each orbit. The formulas are in H. Schaub and J. L. Junkins, *Analytical
Mechanics of Space Systems* (AIAA). The convention of the quaternion is
that of F. L. Markley and J. L. Crassidis, *Fundamentals of Spacecraft
Attitude Determination and Control*, Springer, 2014. It is also in F. L.
Markley, *Attitude Representations for Kalman Filtering*, AAS 01-309,
2001, equations 1, 3 and 9. The numbers come from the method
of S. W. Shepperd, *Quaternion from Rotation Matrix*, Journal of Guidance
and Control 1(3), 1978.

The card is for reading, not for operations. Use the results of the
run for a design decision. An install from source without the C++
libraries does not have the card.

**Sources of the 3D view.** The credits and the terms in full are in
`THIRD_PARTY_NOTICES`.

| Part of the view | Source |
|---|---|
| The Earth | "Blue Marble: Next Generation", July 2004, NASA Earth Observatory (R. Stockli, E. Vermote, N. Saleous, R. Simmon and D. Herring). Relief: SRTM, GTOPO30, RAMP II. Sea floor: GEBCO |
| The stars | "Deep Star Maps 2020", NASA Goddard Space Flight Center Scientific Visualization Studio |
| Mars and Venus | Mosaics of the Viking and Magellan missions, USGS Astrogeology Science Center |
| Mercury | MESSENGER mosaic, MESSENGER Team, Arizona State University; USGS Astrogeology |
| The Moon as the central body | LRO LROC WAC mosaic, LROC Team, Arizona State University; USGS Astrogeology |
| Jupiter | Cassini's map PIA07782, NASA/JPL/Space Science Institute |
| The shape of Eros | R. W. Gaskell, *Gaskell Eros Shape Model V1.0*, NEAR-A-MSI-5-EROSSHAPE-V1.0, NASA Planetary Data System, 2008 |
| How the bodies turn | NAIF's kernel `pck00010`: B. A. Archinal et al., *Report of the IAU Working Group on Cartographic Coordinates and Rotational Elements: 2009*, 2011, [doi:10.1007/s10569-010-9320-4](https://doi.org/10.1007/s10569-010-9320-4) |
| The planets, and the direction to the Sun from them | E. M. Standish, *Keplerian Elements for Approximate Positions of the Major Planets*, JPL Solar System Dynamics |

The view is for display only. The directions to the Sun, the maps and
the colours are approximate, so do not measure from the picture. Use the
results of the run. The app changed the maps: it made them smaller, filled
gaps, and gave Venus its colours. None of the organisations above endorses
the app.

### The 2D map

**Globe**, **Map** and **Both** show the globe, a flat map of the run,
or the two side by side. The app keeps the choice. To choose, use one of
these:

- the control beside the speed;
- the keys `G`, `M` and `B` in the view;
- **View › 3D View**;
- the command palette.

The map is NASA's Blue Marble in an equirectangular projection
(longitude -180° to 180° across, latitude 90° to -90° down). It draws:

* the ground track of each spacecraft, in the same colour as on the
  globe. It is solid where the spacecraft has flown, and dashed where it
  has yet to fly. It is cut cleanly at the date line. A dot in the colour
  of the orbit shows where the spacecraft is at the time shown. The
  legend shows both colours for each spacecraft;
* the glyph and name of each ground station, and a line to each
  spacecraft that it sees;
* the visibility circle of each station for each spacecraft. The circle
  is where that spacecraft, at its current altitude, is at the minimum
  elevation of the station. The Earth central angle is
  `acos(R / (R + h) cos e) - e` (Wertz and Larson, *Space Mission
  Analysis and Design*, section 5.2). The circle is green and thicker
  while the spacecraft is in view;
* the outline of what each camera sees at the time shown, and the ground
  that it has covered so far ([What the cameras see](#what-the-cameras-see));
* the targets of the scenario ([Targets on the map](#targets-on-the-map));
* the night side, shaded, and a 30° grid with its labels.

Latitudes are geocentric, as on the globe. They are different from
geodetic latitudes by approximately 0.19° at most. The **Show** menu of
the map sets each of these parts on or off, and also the tracks and the
labels. The app keeps the choice.

Click a place to see when a spacecraft can take a picture of it. You can
then make it a target ([Targets on the map](#targets-on-the-map)).

The map follows **Play**,
the slider and the time cursor. The app draws it live while a run is in
progress. A worker thread draws it, so the window does not stop.

**Open in own window** on the bar of the map puts the map in a window of
its own. **View › Own Windows › Open map in own window** does the same. Put the
window beside the globe or on another screen. It has its own **Play**
(`Space`), the time and **Go live** (`End`). Bring it back as each view
([Open a view in its own window](#open-a-view-in-its-own-window)). It
then shows beside the globe.

### While it runs

On the **Run** page of the **Run** area, tick **Show in 3D View while
running**. The app remembers the choice. Each single run then opens
**Results › 3D View** and shows the run while the app computes it:

- the spacecraft, and their paths and ground tracks that grow;
- the Earth that turns, and the Sun that moves with the simulated time;
- a **LIVE** badge in the panel.

The 2D map is live too. This works for normal runs, Mission Sequences
and runs longer than 100 days (which run in segments). It does not work
in SIL mode.

* **Pace:** **As fast as possible** (the default), or **1×**, **10×**,
  **100×** or **1000× real time**. The run waits so that it goes no
  faster than that pace, for you to watch it. A run that is slower than
  its pace goes at its own speed. You can change the pace during the
  run.
* The view follows the newest state. **Pause** (`Space`), the slider or
  the time cursor keep it where it is while the run continues. **Go
  live** (`End`) goes back to the newest state. **Play** continues from
  where it is until it is at the newest state.
* The run sends the state of its spacecraft approximately 200 times in
  each orbit (more often with a pace). It sends it 20,000 times in a run
  at most (100,000 with a pace).
* When the run ends, or when you cancel it, its result replaces what the
  view drew live. It is in the same view, at the end of the run (or at
  the time that you looked at). **Cancel** (`Esc`) stops at once a run
  that waits for its pace.
* To watch does not change the run. Its results are the same, number for
  number, with the view or without it.

Without an attitude in the run, the view draws a spacecraft aligned
with the inertial axes, and the note says so. If the 3D model has solar
arrays on drives, the view draws the spacecraft as such a satellite
usually flies. The satellite faces the central body, and the arrays
turn to the Sun (templates 03 and 49). This is only a drawing: the run
calculates no attitude and no array angle. For your own model, give each
array two joints, `<array> drive` and `<array> hinge`.

The turn of the Earth, the
Sun and the Moon come from standard formulas. They are sufficiently
accurate to see where things are, but not to measure them. The plots
and exports hold the numbers of the run.

## 11. Monte Carlo: running many variations at once

### Run a batch

The mass, the attitude and the other values of a real spacecraft are
never known perfectly. **Monte Carlo** mode runs your scenario many
times with small, random changes. It reports the spread of the results,
not one single result. This is an advanced feature: most users do not
need it for a first mission.

To run a batch, do these steps:

1. On the **Monte Carlo** page of the scenario tree, tick **Enabled**.
2. Set the number of runs (up to 100 000).
3. Set **Processes**, the number of runs at the same time. Each run has
   its own process, and the app uses one process for each CPU at most.
4. Add one or more **dispersions**: the quantity that varies, and by how
   much.
   **Add** adds a dispersion. The form of the selected one is under the
   list.
5. Set the run mode beside **Run** to **Monte Carlo**.
6. Press **Run**.

While Monte Carlo is off, the **Run** page says so, with **Enable Monte
Carlo**. This button turns it on and opens the **Monte Carlo** page.

Templates 09 and 25 are batches that are ready to run. Template 37 adds
a batch seed, two requirements, the statistics and the sensitivity
(30 runs, approximately one minute in one process).

### Batch seed and sampling

**Batch seed.**

| Batch seed | Draws |
|---|---|
| **Not set** | Each run draws what the seeding of Basilisk gives it: the number of the run times 10. Two batches of the same scenario then draw exactly the same values |
| A number (0 to 2147483647) | An independent batch. The draws of each run come from the seed and the number of the run. Another seed gives other draws. The same seed gives the same batch again, with one process or many |

The summary of the batch and its provenance (`archive.provenance.json`,
`monte_carlo_seed`) record the seed. The line under the title of the
**Monte Carlo** view names it.

**Sampling.**

| Sampling | Values |
|---|---|
| **Random** | Each run draws each value at random, as Basilisk does |
| **Latin hypercube** | The runs share the range of each one-number uniform or normal dispersion: one run in each equal part. A small batch then covers each range evenly. The dry mass, the coefficients, the density scale and the propellant load use it. The other dispersions stay random |

The batch seed also sets the Latin hypercube. Cases cannot be added to
a Latin hypercube batch (`--add-cases`): its parts are for its own
number of runs. The provenance records the sampling
(`monte_carlo_settings`).

### Where the runs go

A Monte Carlo run saves each run in the archive folder on the **Run**
page of the **Run** area. Set the folder with **Browse...**. The app
remembers it for each scenario. If you leave it empty, **Run** asks for
one.

- The progress in the status bar counts the cases done.
- **Cancel** (or `Esc`) stops the batch and keeps the finished runs. The
  **Monte Carlo** view then shows them.
- When you close the window during a batch, the app asks: **Cancel and
  close** or **Keep running**.

### The Monte Carlo view

At the end, the app opens the **Monte Carlo** view of **Results** on the
batch. The view is there when the scenario has Monte Carlo on, or when a
batch is open:

![The Monte Carlo view for template 25: tiles with the spread at the end, and the plot of the spread over the time of the run](docs/images/monte_carlo_tab.png)

* **Tiles:** how many runs succeeded and how many failed. The tooltip of
  the tile and the **Status** column of the **Runs** table tell which
  ones failed. The tiles also give how far apart the runs ended
  (1-sigma), along the orbit, radially and across it, and the range of
  final altitudes. The 1-sigma is the population standard deviation of
  the runs, unless the project configuration chooses the sample one
  (`monte_carlo.spread_statistic`). The line under the title names it
  ([Monte Carlo statistics](docs/models/monte-carlo-statistics.md)).
* **Plots:** the altitude of each run and its offsets from the mean of
  all runs, as one family of thin lines. Also the 1-sigma spread over
  time. The app measures the offsets along the orbit: "along-track" is
  how far a run is ahead of or behind the others.
* **Runs:** a table of what each run drew (semi-major axis, drag
  coefficient, mass and others), where it ended, and its outcomes.
  * The outcomes are the figures that **Results › Overview** shows for
    a single run. Examples are the run length, the orbital period, the
    lowest and highest altitude, the delta-V and the passes. Each one shows only when the run recorded its data.
  * The table also lists a crashed run, with what it drew, the status
    "crashed" and no outcomes. So you can see which inputs made it
    fail. A run that **Cancel** stopped is not crashed.
  * Click a column to sort. For example, see which drawn value goes with
    the largest offset or the lowest altitude.
  * **Export table CSV...** saves the table.
  * **Run this case** runs the selected run again alone (below).
* **Statistics:** each outcome of the batch (where each run ended
  against the mean, and its Overview figures). Each row has N (the runs
  that recorded it; a crashed run has none), the minimum, the
  percentiles (P1, P5, P50, P95, P99) and the maximum, in the unit of
  the row.
  * Select a row to plot its empirical distribution. It is the fraction
    of runs at or below each value, a step plot that ends at 1.
  * The percentiles are the default of NumPy (linear interpolation,
    definition 7 of Hyndman and Fan).
  * The project parameter `monte_carlo.percentiles` sets which ones
    show: 1, 5, 50, 95 and 99 % until the owner names others.
* **Sensitivity:** how each drawn value goes with each outcome. It is
  the rank correlation of Spearman over the runs that recorded the two
  (N, for each pair).
  * +1: the outcome always increases with the value. -1: it always
    decreases. Near 0: they are not related.
  * The strongest come first, with each sign. "—" shows where a value
    does not vary (the mass of template 09 changes no outcome of its
    orbit without drag).
  * Select a row for the scatter plot of the runs. Hold the pointer on
    a point to see the number of the run.
  * A correlation is not a cause.
  * A project file can choose the correlation of Pearson
    (`monte_carlo.sensitivity_measure`).

  The app computes the numbers of **Statistics** and **Sensitivity** in
  the background, the first time that one of them shows for a batch
  ([Monte Carlo statistics](docs/models/monte-carlo-statistics.md)).
* **Requirements:** the app judges each requirement of the scenario on
  the runs (below). Without requirements, the tab tells where to add
  them.

### The report of a batch

**Export report...** (beside **Open results...**) writes the report of
the batch: Markdown (`.md`) to read, or JSON (`.json`) for a script. It
has these items:

- the settings: the runs asked for and done, the processes, the batch
  seed, and a command-line override;
- the dispersions and the spread at the end;
- each requirement with its estimate, bound and verdict;
- the outcome statistics with their percentile method, and the
  sensitivity with its measure;
- the crashed runs with what they drew;
- the provenance: the SHA-256 of the scenario, the SHA-256 of each data
  file, and the versions.

Its numbers are the numbers that the view shows, from the same code.
The app writes the report in the background, and a message tells where
it is. **Exports › All exports** lists it. A batch made by 2.14.2 or earlier
did not keep its processes and dispersions, and its report says so.

### Bands and envelopes

A thermal or an operations batch plots the mean of the runs with a band.
The band is three standard deviations of the runs on each side of the
mean, at each step. Its labels are "mean - 3 standard deviations (not a
probability bound)" and "mean + 3 standard deviations (not a probability
bound)". The band uses no distribution, so it tells nothing about the
probability of a value. For a probability, use the **Statistics** tab, a
requirement or the **Node limits** tab.

The **envelope** plot of a node or a profile gives the percentiles of
the runs at each step. An orbit batch has envelopes too. They are of
the altitude (**altitude envelope**) and of the offsets from the mean
of the runs (for example **along track offset envelope**). The plots of each run show at most 100 runs;
an envelope always uses all of them.

These are the percentiles of the **Statistics**
tab: P1, P5, P50, P95 and P99 by default. P5 at a time is the value
that 5 % of the runs were at or below then. The envelope tells what
these runs did, not what another run will do.

### Check that the batch is the one you mean

- A dispersion of the dry mass, the drag coefficient or the SRP
  coefficient keeps its own numbers. If you edit the spacecraft after
  you add it, the batch still draws around the old value. While Monte
  Carlo is on, the **Problems** panel gives a warning in two cases:

  * the bounds of such a dispersion do not contain the value of the
    spacecraft;
  * its mean (for a normal dispersion) is not that value.

  Double-click the warning to go to the field of the spacecraft.
- You can open a batch (or a batch can end) while the open scenario is
  not the one that it ran with. A warning under the title of the view
  then says so, with the SHA-256 of the scenario now and at the batch.
  The numbers of the batch are those of its own scenario.

### Requirements

Under the dispersions on the **Monte Carlo** page,
**Requirements** lists limits on one outcome of each run. An example is
"the lowest altitude of sat-1 at least 400 km".

1. Click **Add requirement**.
   The app adds a requirement and opens its form.
2. Set the name, the spacecraft and the outcome.
3. Set the limit: **At least** or **At most**, in the unit of the
   outcome.
4. Set the **Confidence** of the bound.
5. If you want, tick **Judge against an allowed probability** and give
   the probability of failure that you accept.

The limit and the confidence start as **Not set**. They have no default:
you choose them. The scenario is not valid until you do, and the
**Problems** panel tells which field. After the batch, the
**Requirements** tab shows these values for each requirement:

* **Evaluated** (N): the runs that the app judged. These are the runs
  that recorded the outcome, and the crashed runs. A run that did not
  record the outcome is **Not evaluated** and is not in N.
* **Not met** (k), and **Of which crashed**: a crashed run has no
  outcome. It counts as a failure of each requirement.
* **Estimate**: k/N. **Upper bound**: the exact (Clopper-Pearson) upper
  bound on the probability of failure, at its confidence
  ([Monte Carlo statistics](docs/models/monte-carlo-statistics.md)).
* **Verdict**, with an allowed probability: **met** when the upper bound
  is at or below it, or else **not shown**. A tile counts the
  requirements met.

Read the bound, not only the estimate. An example: 20 runs without a
failure give an estimate of 0. But at a confidence of 0.95, they show
only that the probability of failure is below 0.139. More runs make the
bound lower. **Meets all requirements** in the **Runs** table says, for
each run, yes, no or not evaluated.

Select a requirement in the **Requirements** tab. A plot shows its
estimate and upper bound after each case, and its allowed probability.

**Add cases...** (beside **Export report...**) adds cases to an orbit batch of
the open scenario, as `--add-cases` does. It first offers the number of
runs that the requirements still need, if no more runs fail. **Cancel**
stops it, and the batch stays as it was.

### Custom outcomes

Under the dispersions, **Custom outcomes** lists
outcomes of your own. Each one reduces a recorded series of a spacecraft
(for example `rw_speeds`) to one number per run. Click **Add outcome**.
Then set the name, the spacecraft, the series and the reduction. Set
the column if the series has several. The **Series** list gives the
series that a run records for that spacecraft; you can also type a
name.

The reductions are the
minimum, the maximum, the mean, the final value (each of one column)
and the largest length of the vector (all columns). The Runs table
shows each outcome by its name. A requirement's **Outcome** list shows
it as "(custom outcome)". See `docs/user-manual/monte-carlo.md`.

### Monte Carlo on the command line

On the command line, `spacemissionstudio monte-carlo` prints these
items:

- the lowest and highest value of each outcome over the runs;
- the requirements table;
- the outcome statistics;
- the ten strongest correlations.

It exits with status 5 when a requirement with an allowed probability is
not shown met. Status 3, a failed run, comes first.

You can receive a batch folder from a colleague and use it with
`--case`, `--summarize` and `--add-cases`. These read only the summary
(`batch_results.npz` and `.json`) and the `run<N>.json` files, never the
`.data` files. The `.data` files are pickle files, which can run code
when a program loads them. Do not open the `.data` files of another
person's batch in other tools, such as Basilisk's or pandas.

| Command | What it does |
|---|---|
| `spacemissionstudio monte-carlo scenario.json --archive-dir mc_results` | Runs the batch |
| Add `--report report.md` (or `.json`) | Writes the report |
| Add `--csv runs.csv` | Writes the Runs table of the first spacecraft, with `runs.csv.provenance.json` beside it |
| Add `--runs 200` and `--processes 8` | Changes the number of runs and of processes for this batch only. The scenario file does not change. The `archive.provenance.json` of the batch records the value of the file and the value used (`monte_carlo_settings`) |
| Add `--sil sat-1=<program>` | Flies each case with that program in the loop ([chapter 16](#running-the-flight-software-in-the-loop)). Give it again for each other spacecraft. `--sil-step-timeout` sets how long a step can wait for the answer |
| Add `--add-cases 50` | Adds 50 cases to the batch in `--archive-dir`. The batch must be of the same scenario, unchanged. Each new case draws what a bigger batch draws for it, so the result is the batch that one run of all the cases gives. The batch's summary (`batch_results.npz` and `.json`) must hold its cases. The added cases' message files go beside the batch's, as `<name>.added-<first case>.data`. `archive.provenance.json` lists each addition (`added_cases`) with those files. Not with `--runs`, `--case` or `--overwrite` |
| `spacemissionstudio monte-carlo --summarize mc_results` | Runs nothing. It prints an earlier batch as above, and writes its Runs table to `monte_carlo_runs.csv` (or the `--csv` file). With `--report`, it writes its report. Nothing in the folder changes. It exits with 5 when a requirement is not shown met, as after the batch, and with 1 for a folder without a batch |

### Run one case again

1. Select one run in the **Runs** table.
2. Choose **Run this case**: the button under the table, the
   right-click menu, `Ctrl+Shift+R`, or **Run** in the command palette.
   The case runs again as a normal run. It uses exactly the values and
   random seeds that it drew in the batch. So its outcomes are the
   outcomes of the batch. It opens in **Results** with each series, the
   events, the **Overview** and the **Dashboard**. **Run › History**
   lists it as "Monte Carlo case 7".

A case that crashed in the batch crashes again with its own error. The
**Log** shows the full error.

The app does not run the case in these conditions:

| Condition | Why | What to do |
|---|---|---|
| The open scenario changed since the batch (a new dispersion, another duration, each edit) | The same case number is then a different case. The **Problems** panel tells why, with the SHA-256 of the scenario now and at the batch | Open the scenario file of the batch, and try again |
| A reference data file that the case used changed since the batch (a newer space-weather download, Earth orientation files installed or updated, another support-data file) | The case then flies with other data. The **Problems** panel names the file, with its SHA-256 now and at the batch | Put the files of the batch back (for a download, roll it back in **Settings › Reference data**), or run the batch again |

The app does this check when it builds the case, after the window has
started it. So the run shown before is already cleared. A batch made by
2.13.1 or earlier did not keep its data files, and the app does not check
its cases for them.

The provenance of the run names the batch folder, the case and the
scenario hash of the batch. On the command line,
`spacemissionstudio monte-carlo scenario.json --archive-dir mc_results --case 7 --out-dir case7`
does the same. It writes what `run --out-dir` writes. Its status is 1
when the scenario or a data file changed since the batch.

### Open earlier results

**Open Monte Carlo results...** (in the **Run** area and in the **Run**
menu) shows a batch that you ran earlier, from the
folder where you saved it. It reads only the summary that the batch
wrote (`batch_results.npz` and `.json`), never the archive files of
Basilisk. From Python,
[`examples/monte_carlo_spread.py`](examples/monte_carlo_spread.py) reads
the same summary.

### What can vary

What can vary, for each spacecraft alone (the density scale is for the
full atmosphere, and an attribute is a module's):

| Quantity | Varies | Kinds |
|---|---|---|
| `dry_mass_kg` | dry mass [kg] | uniform, normal |
| `attitude_sigma_bn` | starting attitude, as random Euler angles [°] (the file keeps radians) | uniform |
| `orbit_elements` | each orbital element around the spacecraft's starting orbit: semi-major axis [km], eccentricity, inclination, RAAN, argument of periapsis, true anomaly [°] | normal (1-sigma), uniform (half-width) |
| `inertia_kg_m2` | each diagonal element of the inertia [kg·m²], plus an optional small rotation that adds products of inertia | normal |
| `angular_rate_bn_b` | starting body rate, each axis [°/s], on top of the configured rate | normal, uniform |
| `drag_coeff`, `srp_coeff` | the drag or radiation-pressure coefficient | uniform, normal |
| `density_scale` | a scale on the atmospheric density that drag reads (no unit; 1 is the model's own density): one draw per run, for every spacecraft with drag | uniform, normal |
| `burn_magnitude_error` | the size of each burn of the spacecraft in the Mission Sequence (`maneuver`, `lambert_transfer`), as % of the commanded delta-V, added to it: drawn again for each burn | normal, uniform |
| `burn_direction_error` | the direction of each burn of the spacecraft: a turn about each of the two axes across the commanded direction, 1-sigma [°]: drawn again for each burn | normal (1-sigma) |
| `thruster_force_error` | the maximum thrust of each thruster of the spacecraft, as % added to it: each thruster draws its own, once per run | normal, uniform |
| `thruster_misalignment` | the direction of each thruster of the spacecraft: a turn about each of the two axes across it, 1-sigma [°]: each thruster draws its own, once per run | normal (1-sigma) |
| `wheel_coulomb_friction` | the Coulomb friction torque of each reaction wheel of the spacecraft [N·m], in place of its configured `fCoulomb`: each wheel draws its own, once per run | normal, uniform |
| `wheel_torque_bias` | a constant torque [N·m] added to each reaction wheel's commanded torque: each wheel draws its own, once per run | normal, uniform |
| `propellant_mass_kg` | the propellant in the spacecraft's fuel tank at the start [kg], from 0 to the tank's capacity | uniform, normal |
| `center_of_mass_b_m` | the hub's centre of mass, each axis [m], on top of the configured one | normal, uniform |
| `attribute` | one attribute of a module of the built simulation, as Run › Pipeline names it (`sat-1_mrpFeedback.K`), in Basilisk's unit, in place of the value as built | uniform, normal |

The rules:

- The orbit varies as orbital elements, never as raw position and
  velocity. So each run starts on a real orbit. The app does not vary an
  element at 0.
- For an almost circular orbit, put an along-track spread on the true
  anomaly only. Its argument of periapsis has no clear definition.
- The inertia and the body rate need full attitude simulation.
- The coefficients need drag or solar pressure on, and a spacecraft
  without surface facets. Facets have their own coefficients.
- The density scale belongs to the atmosphere, so it names no
  spacecraft (the form hides the field). It works with each atmosphere
  model and with facets. It needs at least one spacecraft with drag. A
  scenario has one density scale at most.
- A scale cannot be below 0. A normal draw stays at 0 or above.
- A burn error needs an enabled `maneuver` or `lambert_transfer` of its
  spacecraft in the Mission Sequence. A spacecraft has one error of each
  kind at most. A magnitude error cannot be below -100 % (no burn); a
  normal draw stays at -100 % or above. A Lambert transfer is solved
  from the true state, then flown with the error.
- A thruster error needs thrusters that fly: thruster actuators with a
  flight software mode, and momentum dumping when the spacecraft also
  has reaction wheels. The flight software keeps the nominal values, as
  it would on a real spacecraft. A force error changes the force and the
  propellant flow together. A thruster with `thrBlowDownCoeff` cannot
  take a force error. The Runs table shows "sat-1 thruster thr-1 force
  error [%]" and "sat-1 thruster thr-1 misalignment [deg]".
- A wheel error needs reaction wheels that fly (reaction wheel
  actuators with a flight software mode). A friction cannot be below 0;
  a bias can. The wheels still apply their own torque limit to the
  biased command. The Runs table shows "sat-1 wheel rw-1 Coulomb
  friction [N*m]" and "sat-1 wheel rw-1 torque bias [N*m]".
- The propellant load needs a fuel tank whose thrusters fly. It stays
  from 0 to the tank's capacity; a normal draw without bounds is held
  there. The station-keeping and constant-thrust propellant does not
  vary. A new one starts at the tank's own load.
- The centre of mass needs full attitude simulation. The flight software
  does not use it, so it does not change.
- The Runs table shows the error of each executed burn. The burns have
  numbers in the order of the run: "sat-1 burn 1 magnitude error [%]",
  "sat-1 burn 1 direction error [deg]". A run that fails before a burn
  has no value for it.
- An attribute names no spacecraft: its **Attribute** field holds the
  target. The attribute must hold one number with a fraction, not an
  element of a list. A scenario draws each attribute once at most, and
  never one that an override sets. The Runs table names the draw by its
  target
  ([Override a value, a message or a module](docs/user-manual/overrides.md)).
- The form's **Writes** row lists the Basilisk paths that the dispersion
  sets in each run, as each run's `runN.json` names them. When the batch
  cannot draw the dispersion, the row gives the reason.

### Parameter sweeps

A sweep flies the scenario once for each point of a grid of values that
you choose. It shows each outcome and requirement against those values.
Monte Carlo draws its values; a sweep takes the values you give, so each
point answers "what if this value were X". The how-to page
[Sweep a value over a range](docs/user-manual/sweep.md) has an example.

To set one up, open **Scenario › Sweep** and tick **Sweep this
scenario**. **Add** gives a variable, and its form opens under the list.
Pick the **Value** and what it belongs to. Then give **Values** as a list
("400, 500, 600") or **Evenly spaced values** from **From** to **To**.
The line under the list counts the points.

To run it, pick **Sweep** in the run mode beside **Run**, and press
**Run**. The folder is on **Run › Run**; when it is empty, Run asks for
one. The progress strip counts the points, and **Cancel** keeps the
points that finished. **Results › Sweep** then opens on the sweep:

- the table has a row per point, with its values, its outcomes, each
  requirement, and its status;
- the chart draws an **Outcome** against one variable (**Across**). With
  two variables or more, **Up** picks a second, and the chart is a heat
  map. A point that meets every requirement is filled, or framed in the
  heat map. A requirement's limit is a dashed line;
- **Fly this point** flies the point picked again as an ordinary run, so
  its plots and views open as for any run;
- **Export CSV...** writes the table, with its provenance beside it;
- **Open sweep...** reads a sweep folder.

The same runs from the command line: `spacemissionstudio sweep`. The
section in the scenario file holds:

- `variables`: each a `value` from the table below, its `target`, and
  either `values` or `start`, `stop` and `count`;
- `design`: `grid` (every combination) or `paired` (the n-th value of
  each variable together);
- `thread_count`: the points that fly at the same time, at most one per
  CPU;
- `point_limit` (400): a sweep with more points is refused, with the
  count it would make.

Each point is a copy of the scenario with its values written in. The
scenario's own checks run on it. A point whose values the scenario
cannot take is `invalid`, with the reason: for example an altitude below
the surface. A point that fails in flight is `failed`. Both stay in the
table, so the grid keeps its shape.

The outcomes and requirements are those of the **Monte Carlo** section.
A point is one run, so a requirement is met or not met on it; its
confidence does not apply.

| Value | What it changes | Unit | Target | Range |
|---|---|---|---|---|
| `orbit.altitude_km` | Altitude (semi-major axis less the body's radius) | km | A spacecraft | 0 to 1e+07 |
| `orbit.semi_major_axis_km` | Semi-major axis | km | A spacecraft | 1 to 1e+09 |
| `orbit.eccentricity` | Eccentricity | - | A spacecraft | 0 to 0.999 |
| `orbit.inclination_deg` | Inclination | deg | A spacecraft | 0 to 180 |
| `orbit.raan_deg` | RAAN | deg | A spacecraft | -360 to 360 |
| `orbit.arg_periapsis_deg` | Argument of periapsis | deg | A spacecraft | -360 to 360 |
| `orbit.anomaly_deg` | Anomaly (true or mean, as the orbit gives it) | deg | A spacecraft | -360 to 360 |
| `spacecraft.dry_mass_kg` | Dry mass | kg | A spacecraft | 0.001 to 1e+06 |
| `spacecraft.propellant_kg` | Propellant in the fuel tank | kg | A spacecraft | 0 to 1e+06 |
| `spacecraft.drag_coeff` | Drag coefficient | - | A spacecraft | 0.1 to 10 |
| `spacecraft.drag_area_m2` | Drag area | m^2 | A spacecraft | 0.0001 to 10000 |
| `spacecraft.srp_coeff` | SRP coefficient | - | A spacecraft | 0 to 2 |
| `spacecraft.srp_area_m2` | SRP area | m^2 | A spacecraft | 0.0001 to 10000 |
| `power.battery_capacity_wh` | Battery capacity | Wh | A spacecraft | 0.001 to 1e+07 |
| `power.panel_area_m2` | Solar panel area | m^2 | A spacecraft | 0.0001 to 10000 |
| `rf_link.tx_power_w` | Transmit power | W | A spacecraft | 1e-06 to 100000 |
| `rf_link.tx_antenna_gain_dbi` | Transmit antenna gain | dBi | A spacecraft | -50 to 80 |
| `ground_station.min_elevation_deg` | Minimum elevation | deg | A ground station | 0 to 90 |
| `maneuver.delta_v_x_m_s` | Burn delta-V, first component (in its frame) | m/s | A command label | -100000 to 100000 |
| `maneuver.delta_v_y_m_s` | Burn delta-V, second component (in its frame) | m/s | A command label | -100000 to 100000 |
| `maneuver.delta_v_z_m_s` | Burn delta-V, third component (in its frame) | m/s | A command label | -100000 to 100000 |
| `maneuver.burn_time_s` | Burn time of a finite burn | s | A command label | 0.001 to 1e+08 |
| `lambert_transfer.time_of_flight_s` | Lambert time of flight | s | A command label | 1 to 1e+09 |
| `propagate.duration_days` | Propagate duration | day | A command label | 1e-06 to 10000 |
| `run.epoch_shift_days` | Epoch shift from the scenario's epoch | day | None | -36500 to 36500 |
| `run.duration_days` | Run duration | day | None | 1e-06 to 36500 |
| `run.dynamics_step_s` | Dynamics step | s | None | 0.001 to 86400 |
| `environment.density_scale` | Scale on the atmospheric density | - | None | 0 to 100 |

`orbit.altitude_km` writes the semi-major axis as the central body's
equatorial radius plus the altitude. The orbit values need an orbit
given by its classical elements. A sweep of the drag or SRP area needs a
spacecraft without facets, as facets give the area. The density scale
needs a spacecraft with drag.

The sweep is kept in `sweep.json` in the folder of `--out`: the scenario
as flown, the sweep, the provenance and one row per point. It holds no
series. `spacemissionstudio sweep --summarize DIR --point N` flies a
point again as a normal run; it gives the same outcomes, as a run is the
same for the same scenario. Cancel (`Ctrl+C`) keeps the finished points.

### Solving for values (targeting)

A solve finds values that meet goals: for example the two burns of a
transfer that reach a radius and then a circular orbit. A goal names a
labelled Mission Sequence command, a spacecraft and a quantity, with its
target and tolerance. It is judged on the spacecraft's state right after
that command. The how-to page
[Solve for burns and other values](docs/user-manual/solve.md) has an
example.

To set one up, open **Scenario › Solve** and tick **Solve for values**.
Under **Variables**, **Add** gives the first burn's first component; its
form opens under the list. Tick **Perturbation**, **Minimum**,
**Maximum** or **Largest step** to set one. Under **Goals**, **Add**
gives a goal after the last labelled command. Pick its command,
spacecraft and quantity, and give its target and tolerance.

To run it, pick **Solve** in the run mode beside **Run**, and press
**Run**. **Results › Solve** opens and lists each run as it ends. When
the solve ends it shows:

- the variables: where each started, what was found, and the change;
- the goals: target, achieved, tolerance, and whether each is met;
- every run in the order flown, with its largest miss in tolerances;
- **Apply solved values**, offered when every goal is met. It writes the
  values into the scenario as one edit, which **Undo** takes back;
- **Export JSON...**, which writes the solve record.

**Cancel** stops the solve; the tables then show the best run so far.

The scenario's `solve` section holds:

- `variables`: each a `value` from the list below and its `target`.
  Optional, in the value's unit: a `perturbation` (the change that
  measures its effect), a `minimum`, a `maximum` and a `max_step` (its
  largest step);
- `goals`: each a `command` label, a `spacecraft`, a `quantity` from the
  second table, a `target` and a `tolerance` in the quantity's unit;
- `max_iterations` (25): the steps it takes at most;
- `thread_count`: the runs that fly at the same time when it measures.

Every try flies the whole scenario as a run, from its start. The solver
measures how each goal moves with each variable: one run per variable.
Then it takes a Newton step on the misses, each scaled by its tolerance.
After a step it updates that measure without new runs (Broyden's rule),
so a step usually costs one run. A step that does not lower the largest
miss is halved, up to three times. The solve ends when every goal is
within its tolerance, when no step helps, or after `max_iterations`.

The same runs from the command line: `spacemissionstudio solve` prints
each run and then the values found. Nothing changes in the scenario:
`--apply FILE` writes the scenario with the solved values, and only when
every goal is met.

The values are those of the sweep that move a spacecraft. They are the
orbit values and the burn components. Also the Lambert time of flight, a
propagate duration, the dry mass, the propellant, the drag and SRP
values, and the epoch shift.

| Quantity | Meaning | Unit |
|---|---|---|
| `radius_km` | Distance from the central body | km |
| `altitude_km` | Distance less the body's equatorial radius | km |
| `speed_km_s` | Speed | km/s |
| `position_x_km`, `position_y_km`, `position_z_km` | Position, inertial axes of the run | km |
| `semi_major_axis_km` | Semi-major axis | km |
| `eccentricity` | Eccentricity | - |
| `inclination_deg` | Inclination | deg |
| `raan_deg` | RAAN | deg |
| `arg_periapsis_deg` | Argument of periapsis | deg |
| `true_anomaly_deg` | True anomaly | deg |
| `periapsis_altitude_km` | Periapsis altitude | km |
| `apoapsis_altitude_km` | Apoapsis altitude | km |

The elements are osculating two-body elements about the central body,
with the gravitational parameter of the run. An angle misses its target
the short way round: 359 deg is 2 deg from 1 deg. A propagate that stops
on an event stops on the step after it. So a goal at that command sees
the state up to one dynamics step late. A smaller step makes it closer.

## 12. The scenario pages, one by one

This chapter describes each node of the scenario tree, in the order of
the tree. Most users start from a template and never change most of
these fields. Read it when you want a more specific mission, or to know
what a page does. The **Monte Carlo** node is in
[chapter 11](#11-monte-carlo-running-many-variations-at-once).

### General

The **General** page holds the name of the mission and these fields:

* **Simulation mode**: "Full attitude" if you need sensors, actuators
  or pointing control, or "Orbit only" if you need only the
  trajectories. A blank scenario starts in "Orbit only".
* **Epoch**: the calendar date and time at which the simulation
  starts, in UTC.
* **Build your mission**: a guide. It gives the steps to a first run,
  and the other things that the tool can do.
* **Description**: free text.

### Environment

The **Environment** page holds these settings:

- the planet that you orbit and the detail of its gravity model;
- the gravity of other bodies (Sun, Moon and others);
- the numerical integrator and the duration of the simulation;
- the settings of the atmospheric drag and the space weather.

**Gravity.** Each central body but the Sun and Eros has a field of
spherical harmonics. The highest degree is 180 for Earth and the Moon, 80
for Mars, 100 for Mercury, 70 for Venus and 10 for Jupiter. Jupiter's
field has the zonal terms only.

**Magnetic field.** Magnetometers and torque rods work around Earth (the
World Magnetic Model), Mercury and Jupiter (a dipole at the centre of the
planet). The app refuses them around the other bodies: they have no field
model.

**Ephemeris** sets where the run reads the Sun, the Moon and the
planets. **DE430** comes with the app; **DE440** is JPL's newer fit
(114 MiB). Both cover 1550 to 2650. While DE440 is not installed, a
note under the field says so and **Download DE440...** opens
**Reference data**, which asks before it downloads. The run records the
file and its hash in its provenance.

**Shadowing bodies** chooses the bodies that shadow a spacecraft from
the Sun: the central body, or each tracked body. The choice goes into
the project configuration file, as on **Scenario › Assumptions**.
Without such a file, the field shows the default and stays off.

**Atmosphere model**: NRLMSISE-00 with real space weather, the simple
exponential model, **Tabular**, **Jacchia-Roberts** (GMAT's model, with
the same space weather as NRLMSISE-00) or **Constant**. **Tabular** uses one of the
published profiles that Basilisk contains (**Atmosphere table**).
There is no drag above the top of the profile:

| Profile | Top |
|---|---|
| US Standard Atmosphere 1976 | 86 km |
| Earth-GRAM 2016 | 200 km |
| NRLMSISE-00 | 499.5 km |

**Your own table** (the last **Atmosphere table**) reads the file in
**Table file**. It is a CSV or text file with one row per altitude.
Each row gives the altitude [km], the density [kg/m^3] and, if you
like, the temperature [K]. The altitudes must rise from row to row, and
a header line and lines that start with `#` are skipped. As with the
published profiles, there is no drag outside the table.

A relative path is read from the folder of the scenario file. The run
records the file's hash in its provenance.

**Constant** gives one density, **Constant density** [kg/m^3], at every
altitude and time, for example 1e-12 near 400 km. Use it to check a
result by hand or to teach: drag then has no altitude or solar
dependence. A lifetime estimate with it only shows the scale.

See [Environment data](docs/models/environment-and-data.md).
Template 42 flies the tabular model and compares it with the others.

**The space-weather file the run reads**, under the space-weather
fields, shows the file before you run:

* the file and its days: the days of the run and 10 days on each side;
* the data file that it comes from, and the days of that file;
* the MSFC prediction, when the run needs it;
* the notes on the data, for example a forecast and its percentile.

It is the file that `spacemissionstudio spaceweather-resolve` names.
The app finds it again when you change the source, a file, the solar
activity, the duration or the epoch. When a run cannot read its space
weather, the sheet tells why. **Tools › Space-weather file of the
run** opens it.

With a Mission Sequence, its steps set the length of the run. A note
under **Duration** then gives this length ("58 min + 2 event or
condition stops"). **Overview** shows the same.

**Integrator and step.** The integrators:

* rkf78 adapts its steps in each dynamics step to a relative error of
  1e-10. The run's provenance records this value. A project
  configuration can change it (`dynamics.integrator_relative_tolerance`).
* rkf45 adapts its steps to a relative error of 1e-12
  (`dynamics.rkf45_relative_tolerance`).
* Prince-Dormand 8(7) (dp87, orbit-only runs) also adapts its steps,
  to a relative error of 1e-12
  (`dynamics.prince_dormand_relative_tolerance`). It is the integrator
  for long runs, of months to ten years (see below).
* Euler and RK2 use fixed steps. They are much less accurate for an
  orbit (see below).

**Runs with thrusters use rkf45.** When you choose rkf78 and a spacecraft
has thrusters that its flight software fires, the app runs with rkf45
instead. Such thrusters fire in pulses, often much shorter than a dynamics
step. rkf78 does not see these pulses and gives them the wrong strength.

**Run › Log**, **Explain** and the provenance of the run name the
integrator that ran. Your scenario keeps its setting. For RK2 with
thrusters, **Problems** shows a warning.

**Relative tolerance** and **Absolute tolerance**, under
**Integrator**, show the tolerances of the integrator in effect. They
are parameters of the project configuration. When the scenario names a
configuration file (**Scenario › Assumptions**), type a value here and
the app writes it into that file, as **Assumptions** does. Without a
file the fields show the defaults and stay off. Euler and RK2 have no
tolerance.

**Force model.** The **Force model** part of the page lists each force
of the run. First come the gravity of the central body and of the third
bodies, for all spacecraft. Then, for each spacecraft, come drag, solar
radiation pressure, the Earth's albedo and infrared pressure and, with
attitude, the gravity-gradient torque.
Each row gives the model as you set it (for example "GGM03S, degree and
order 8" or "NRLMSISE-00, cannonball, Cd 2.2, 1 m²"). **Go to** opens
the field that sets it.

**Not modelled** lists the forces that the scenario switches off. Then
it lists what no run of the app models. These are general relativity,
tides, thermal re-radiation, outgassing and thermospheric winds.
**Explain** shows the same lists in its Simulation section.

With rkf78 (the default), keep the dynamics step at 60 s or less. Above
60 s the orbit loses accuracy, and **Problems** says so. A test ran one
day in a 7000 km orbit. The orbit was 1 cm wrong at 60 s, 5 m at 300 s
and 8 m at 1800 s. rkf45 was 5 cm wrong at 60 s and 2 cm at 10 s.

The limit is 600 s when every spacecraft flies a Sun-Earth
libration-point orbit (`checks.long_step_libration_s`). Ten days on an
L2 halo orbit were 11 m wrong at 600 s. Earth-Moon libration-point
orbits keep the 60 s limit: the Moon moves too far in a long step.

**Long runs: dp87.** For an orbit-only run of months or years, choose
dp87 and a dynamics step of 300 s. **Problems** warns only above 600 s
(`checks.long_step_prince_dormand_s`). With dp87, rkf78 and rkf45 the
app takes the eclipse and the air density at the middle of each step. Thus
a long step does not move the orbit in one direction.

A test ran thirty days in a 700 km Sun-synchronous orbit with degree-8
gravity, drag, solar radiation pressure, the Sun and the Moon. Against
dp87 at 10 s, dp87 was 380 m wrong at 300 s and 1.4 km at 600 s. rkf78
was 8.6 m wrong at 60 s. Ten years of that orbit took 13.5 min with dp87
at 300 s and 9 min at 600 s. rkf78 at 60 s took 29 min. So for the most
accurate long run, use rkf78 at 60 s; for the fastest, dp87 at 300 s.

dp87 is for orbit-only runs only: in a run with attitude, the attitude
control needs short steps.

RK2 and Euler need a far shorter step. In the same test, RK2 was 130 km
wrong at 10 s (the default step). It was 1 km wrong at 1 s and 0.9 m at
0.03 s. Euler was thousands of kilometres wrong even at 0.1 s. The check
of the orbital energy after the run does not find the error of RK2.

So **Problems** warns about RK2 above 0.03 s
(`checks.long_step_rk2_s`) and about Euler at every step. The same note
shows under **Integrator**. Use rkf78 for an orbit.

**Record every [s]** records on dynamics steps only. The app rounds
any other interval up to whole steps: 45 s at a 30 s step records every
60 s. **Problems** and a note under the field
say so. The provenance of the run gives both values
(`record_interval_s` and `effective_record_interval_s`).

**Order** (under **Degree/order**, "Same as degree" by default) stops
the gravity field at an order below its degree. Order 0 keeps the
zonal terms only (J2, J3, ...), which depend on latitude alone. Explain
and the force table name it, for example "GGM03S, degree 10, order 0".

**Environment every [s]** and **Flight software every [s]** (both
"Every step" by default) let two groups of models run less often than
the dynamics. The environment is the eclipse, the atmosphere, the space
weather, the wind, the magnetic field and the albedo. The flight
software is the guidance, the attitude controller, the wheel and
thruster commands, momentum management and the Sun estimator. Each rate
must be a whole number of dynamics steps; a note under the fields says
so while you type.

Between its runs a group keeps its last values. An eclipse edge or a
change of density shows up to one rate later. The actuators keep the
last command, as on a real flight computer. The sensors, the actuators,
the orbit controllers and the gravity stay at the dynamics step.

The plots of the group (sunlight, density, albedo, commanded torques
and dipoles) have one sample per run of the group. The flight-software
export and SIL use the flight software's rate. The control margins
analysis takes it as the sample time. A test ran ten minutes of
template 23 at a 1 s step, the environment every 6 s and the flight
software every 3 s. It took two thirds of the time, and the orbit moved
less than 1 mm.

**The epoch and the ephemeris.** The positions of the Sun, the Moon and
the planets come from the planetary ephemeris, DE430 or DE440. A run with any of
them as third bodies must stay from 1550-01-01 to 2650-01-24. Outside
these dates the app does not load the scenario: SPICE would stop the
whole app. A Mission Sequence that runs past the Duration stops with an
error at the same date. A run with the central body alone can have any
epoch.

**Random seed** (default 0): the noise of each sensor, the navigation
error and the random faults each use their own seed. The app derives
that seed from this one and from the name of the device. So no two
devices get the same noise. The same seed gives the same run. Change
it for another realisation of the noise. The provenance of the run
lists each seed.

### Spacecraft

The **Spacecraft** node holds the list of the spacecraft in the
mission, and under it one node for each spacecraft. Each part of the page of a spacecraft
has a node:

* **Orbit**: the orbit's initial condition;
* **Orbit control and propulsion**: station keeping, formation and
  constellation keeping, constant thrust, the fuel tank and the delta-V
  budget inputs ([The delta-V and propellant budget](#the-delta-v-and-propellant-budget));
* **Mass and drag**: the mass, the centre of mass, the inertia, drag,
  solar pressure and the surface facets;
* **Attitude** and **Sensors and actuators**: the pointing mode, the
  gains, the initial attitude and rate, momentum dumping, and the
  devices;
* **Navigation**: navigation errors, optical and landmark navigation;
* **Power**: the power system, the flexible solar arrays and the
  equipment summary;
* **Communications**: the RF link, data handling and comms pointing;
* **3D model** and **Thermal model**.

In the list:

* **Edit** (or a double-click) goes to the node of the spacecraft.
* **Add** adds a spacecraft with the default values and opens its
  node. **Remove** or **Undo** cancel it.
* **Choose a satellite...** opens a gallery with a picture of every
  satellite of the examples and your own ones. It adds the one that you
  choose, with all it has on board. **Choose another satellite...** on
  the **3D model** page of a spacecraft swaps it for another one
  ([The satellite gallery](docs/user-manual/satellite-gallery.md)).
* **Save to gallery...** puts the selected spacecraft into that gallery.
  You can then use it in each new scenario
  ([Save your own satellite](docs/user-manual/satellite-gallery.md#save-your-own-satellite)).
* **Generate Walker constellation...** and **Generate phasing
  formation...** make a set of satellites in one step. A Walker
  constellation can hold its spacing (**Hold each plane's spacing**).

**Devices.** On **Sensors and actuators**, select a device in a list to edit it in
the form under the list. **Add** adds a device of the first kind, with
the values of its template. When you change its **Kind**, the form
shows the parameters of that kind.

An edit applies while you type, when it is valid. The app does not
apply an edit that is not valid (for example, a name that is already
used), and the form tells why.

**The orbit.** An orbit can have one of four forms:

* classical orbital elements (semi-major axis, eccentricity,
  inclination and the others);
* Cartesian position and velocity;
* a TLE, the format in which the orbits of tracked satellites are
  published;
* a libration-point orbit near L1 to L5 of the Sun-Earth or Earth-Moon
  system: a halo, planar Lyapunov, Lissajous or short-period orbit (see
  below).

**The frame of the elements.** The classical elements and the
Cartesian state are in EME2000 (SPICE J2000): Earth's mean equator and
equinox of J2000, centred on the central body. The Cartesian state is
always in EME2000.

Around another body than the Earth, **Element plane** chooses what the
inclination, the RAAN and the argument of periapsis are measured from:

* **Earth's equator (EME2000)**, the default. Mars' pole is 37° from
  Earth's. An orbit around Mars with an inclination of 90° and a RAAN
  of 0° is then 66° from Mars' equator, not polar.
* **The body's equator at the epoch.** Its pole is the body's IAU
  rotation pole at the scenario epoch (`pck00010`). The RAAN is counted
  from where the body's equator crosses Earth's. An inclination of 90°
  is then polar to the body.

When you switch the plane, the app converts the elements, so the orbit
stays where it was; the line under the box says so. The run's
`orbit_elements` series use the same plane as the inputs, and its
provenance names the frame (E for the body's equator). A Monte Carlo
spread of the elements and a constellation or formation built from the
orbit use that plane too. Template 31 keeps EME2000 elements turned to
Eros' pole by hand (RAAN 11.35°).

Use the form of the data that you have. When you change the form, the
app asks first:

* **Convert and switch** keeps the same orbit. It shows the values
  before and after. Basilisk's own `orbitalMotion` converts them at
  the scenario epoch.
* **Use the page's values** takes the values that the other page has.

This form never makes a TLE or a libration-point orbit from the other
forms. It does not convert a libration-point orbit either:
a run's position and velocity at t = 0 give its start state. A TLE holds
SGP4 mean elements fitted to a part of an orbit.

To get a TLE, run the scenario
and open **Orbit › TLE from a run** ([A TLE from a run](#a-tle-from-a-run)).
Template 39 flies one orbit of each form. **Import CCSDS OPM/OMM...** sets the orbit from an orbit file
that another tool or an operator wrote
([Exchange orbits with other tools](docs/user-manual/orbit-files.md)).

**Libration-point orbits.** Choose **Libration point** on the orbit
form. Then set:

* **System:** Sun-Earth or Earth-Moon. The Sun-Earth system uses the
  Earth-Moon barycentre as its smaller body.
* **Point:** L1 lies between the two bodies, L2 beyond the smaller
  body and L3 beyond the larger body. L4 is 60° ahead of the smaller
  body on its orbit, L5 60° behind it. The Sun-Earth L1 and L2 are about 1.5
  million km from the Earth. The Earth-Moon L1 and L2 are about
  58,000 km and 64,000 km from the Moon.
* **Orbit family:** **Halo** (a three-dimensional orbit, as SOHO, Gaia
  and JWST fly; L1 and L2), **Planar Lyapunov** (an orbit in the plane
  of the two bodies' orbit; L1, L2 and L3), **Lissajous** (a
  three-dimensional orbit that never quite repeats, as WMAP and Planck
  flew; L1 and L2) or **Short-period planar** (L4 and L5). A point
  offers only the families it has.
* **Halo branch:** **Northern** puts the largest out-of-plane distance
  above that plane, **Southern** below it.
* **Amplitude [km]:** for a halo or a Lissajous orbit, its largest
  distance from the point out of that plane. For a Lyapunov orbit, its
  largest distance from the point along the line through the two
  bodies. For a short-period orbit, its largest distance from the point.
* **In-plane amplitude [km]** (Lissajous only): its largest distance
  from the point in that plane, across the line through the bodies.
* **Start phase [deg]:** where the run starts on the orbit, as a part of
  one period. 0° is where the orbit crosses the plane through the two
  bodies at right angles, on the side away from the smaller body. Around
  L4 and L5, 0° is where the orbit is farthest from the point. For a
  Lissajous orbit, it is the phase of the in-plane motion.
* **Out-of-plane phase [deg]** (Lissajous only): the phase of the
  motion out of the plane. 0° starts at the largest distance above it.

The app finds the periodic orbit in the circular restricted three-body
problem with published methods. Richardson's third-order solution
(1980) is the first guess, then Howell's differential correction
(1984) makes it periodic. Around L4 and L5, the linear solution is the
first guess. A Lissajous orbit starts from the linear solution, and a
multiple-shooting correction makes four revolutions of it continuous
(Howell and Pernicka, 1988). L3 has no halo orbits near it, and the
long-period orbits around L4 and L5 take centuries, so the app does not
offer them.

The app then puts the orbit on the real Sun's and Moon's positions
(DE430) at the scenario epoch. The run propagates it with real gravity. The run needs the Earth as central body and the Sun (Sun-Earth)
or the Moon (Earth-Moon) in **Third bodies**; add both for the most
realistic run. The amplitude is at the two bodies' mean distance, and
the start state scales with their real distance at the epoch.

These orbits are unstable. Without station keeping a spacecraft leaves
its orbit, typically within one revolution. That is about half a year
for the Sun-Earth points, and about two weeks for the Earth-Moon points.
Orbits around the Sun-Earth L4 and L5 are stable. Around the Earth-Moon
L4 and L5, the Sun's pull moves the spacecraft far from the small orbit
that it starts on.

**Libration station keeping** (on **Orbit control and propulsion**)
holds an orbit around L1, L2 or L3. At each planned time it makes the
smallest burn after which the next crossing of the x-z plane is square.
That crossing comes at least one e-folding time ahead: the time in which
an error grows by a factor of e. The app predicts the crossing with the
real Earth, Moon and Sun from the ephemeris, so the burns only remove
the error that grows. This method is the x-axis crossing control of
Howell and Pernicka (1993).

| Field | Meaning |
|---|---|
| Thrust, Thruster Isp | The thruster that flies each burn |
| Propellant available | The tank; the run stops the burns when it is empty |
| Smallest burn | A planned burn smaller than this is skipped |
| Burn interval | Time between planned burns; **Automatic** is half the e-folding time |

The run needs the Sun and the Moon in **Third bodies**. Its results add
`<name>.libration_station_keeping.delta_v`, `.propellant_remaining` and
`.burn_on`. Over one year, a 300,000 km Sun-Earth L2 halo used about
4.4 m/s with hydrazine. A 15,000 km Earth-Moon L2 halo used about 14 m/s
in 90 days; 6 m/s of it was the first burn. The prediction leaves out
solar pressure and the Earth's oblateness, and the next burn corrects
them.

The results add `<name>.libration.position_R` and
`<name>.libration.distance`. The first is the position from the point
on the rotating axes. Its x runs from the larger body to the smaller,
and z along their orbit's angular momentum. A note gives the periodic orbit's
period. A warning gives the time when the spacecraft went farther than
1.5 times the orbit's largest distance from the point.

**Results › Libration Orbit** shows the run in the frame that turns with
the two bodies, with the three-body orbit that it started on. It shows
in 3D or on one of the planes x-y, x-z and y-z. Beside it are the
orbit's period and size, and the run's closest and farthest distance
from the point. The time cursor marks the spacecraft's place.

**Flat plates.** On the **Mass and drag** page, **Surface facets** describes the
spacecraft as flat plates. **Box + solar array...** adds a bus and an
array. Drag and solar pressure then follow the attitude. A plate that
is not on the centre adds a torque that the wheels must absorb
(template 21).

### Flexible solar arrays

**Flexible solar arrays** (on the **Power** page of the
spacecraft) lists deployed arrays that bend. Each array is a flat panel
on a hinge with a spring and a damper (Basilisk's
`hingedRigidBodyStateEffector`). When the spacecraft turns, the panel
swings, and its motion pushes back on the attitude.

| Column | Meaning |
|---|---|
| Mass, Span, Width | The panel; span is its length out from the hinge |
| Hinge at | Where the hinge sits, in the body frame |
| Extends toward | The way the panel points out from the hinge |
| Cell-side normal | The cell side, perpendicular to "Extends toward" |
| First mode, Damping ratio | The panel's first bending frequency with the spacecraft held still, and its damping as a fraction of critical |
| Initial deflection, Initial rate | The hinge angle and rate at the start; positive turns the tip toward the cell side |
| Generates power | Whether the panel's cells feed the power budget |
| Drive | **fixed** (the default) or **Sun tracking**: see "Sun-tracking arrays" below |
| Drive max rate | The fastest the drive turns, in deg/s (0.5 by default) |
| Drive initial angle | The drive's angle at the start, about "Extends toward" (right hand); a fixed array is held turned by it |
| Min stop, Max stop | In deg, within 180: a Sun-tracking drive turns only between them; both empty for none |
| Elevation limit | Two axes only: the farthest the drive tips the array about its hinge line, in deg (60 by default) |
| Initial elevation | Two axes only: the tip at the start, in deg |
| Drive power | What the drive draws from the battery while it tracks the Sun, in W |

* **Dry mass includes the arrays.** The hub gets the remaining mass.
  Set the inertia of the spacecraft to that of the hub alone. The
  attitude control uses the inertia of the hub plus that of the arrays
  without deflection.
* **First mode and damping** come from the test or the analysis of the
  array. When the panel is on the flexible spacecraft, it vibrates
  faster than its first mode, because the hub moves too. In template 27,
  a 0.2 Hz wing vibrates at 0.26 Hz.
* **Power.** With a power budget, each panel that generates power has
  its own solar cells, at the deflected attitude of the panel. The panel
  of the power budget stays as cells on the body.
* **Integrator.** Flexible arrays need the rkf45 or rkf78 integrator. A
  fixed-step integrator became unstable in trial runs. Explain
  (**Overview**) gives a warning when the recording interval is too long
  to show the motion. This is more than half a period of the fastest
  first mode.
* Long runs carry the angle and rate of each panel from segment to
  segment.

The run records `<sc>.solar_array.<array>.deflection` and
`.deflection_rate`, and `.power` for a panel that generates power.
Template 27 shows all of it.

#### Sun-tracking arrays

Set **Drive** to **Sun tracking** to put a solar array drive at the root
of the array. The drive turns the array about "Extends toward", so that
its cell side faces the Sun as well as one axis allows. The array still
bends on its hinge. The drive:

* turns the short way, and never faster than **Drive max rate**. It
  turns without end stops (a slip ring);
* uses the true direction of the Sun, also in eclipse, whatever the
  attitude control does;
* stops while the Sun is within 0.5 deg of its axis, where no angle is
  better than another;
* pushes back on the spacecraft as it turns.

One axis cannot always face the Sun. The smallest angle from the cells
to the Sun is 90 deg less the angle between the Sun and the axis. To get
the most power, turn the spacecraft so that the axis is across the Sun
line. An example is an axis along the orbit normal at a low beta angle.

A **fixed** drive with a **Drive initial angle** holds the array turned
by that angle, for example to set a canted array. With **fixed** and 0
(the defaults), the array is as before, and the file does not change.

For an array with a drive, the run also records
`<sc>.solar_array.<array>.drive_angle`, from -180 to 180 deg. For a
Sun-tracking array, it records `.sun_angle`, the angle between the cell
side and the Sun. Both are in the **Attitude** plots. The power, and the thermal model's faces of
the array, follow the turned panel. Long runs carry the drive angle from
segment to segment.

**In the 3D view.** **Results › 3D View** turns the array's parts of the
3D model with the drive, about the deploy direction through the hinge.
A two-axis drive also tips them. It does so in the results and in a
live run.

The view finds the parts by their place. A part belongs to the array when
it lies in the array's panel, from the hinge to the tip and over its
width. A joint that names the array sets the parts itself. Use one when
the array has a part outside that place. Click its **Solar array**
button to take the hinge from the array
([3D model](docs/user-manual/3d-model.md)).

A two-axis drive can have two joints that name the array. The joint along
the drive's axis carries the shaft, the boom and the wing. The joint
along the hinge line carries the wing alone. The view then turns the boom
with the first axis and does not tip it. Template 51 has these joints on
both wings, with the drives, the yoke and the boom as parts of the model.

The model must show the array at drive angle 0, with its cells along
the cell normal. The view does not show the flexing of the panel. If the
model has no part where the array is, a note says so and the model stays
as built.

**End stops.** A drive with end stops turns only between them. Of the
angles that face the Sun best, it heads for the one between the stops;
when none is between them, it goes to the stop nearer that angle and
waits there. It never turns across the gap outside the stops, so it may
go the long way round. Without end stops it turns without end (a slip
ring).

**Two axes.** Set **Drive** to **Sun tracking (two axes)** to add a
second axis at the root of the array. It tips the array about its hinge
line. The cells can then face the Sun even when the Sun is far from
across the first axis. The tip stays within **Elevation limit** and
turns no faster than **Drive max rate**. The panel flexes about the
tip: the run records the tip as `<sc>.solar_array.<array>.drive_elevation`,
and `.deflection` is then the flexing about the tip.

**Drive power.** With a power budget, a Sun-tracking drive with a
**Drive power** draws that power from the battery all the run long.

Template 51 shows a one-axis drive and a two-axis drive with end stops
side by side.

Sun-tracking arrays need `sun` in the third bodies of the gravity, and
files that use a drive need SpaceMissionStudio 2.30.0 or later (schema
version 11). End stops, two axes and drive power need schema version
26.

Not modelled: more than one mode for each panel, twist, and panels that
deploy during the run. Nor are hard stops that the panel can strike, or
a drive power that changes as it steps.

### Attitude timeline

One pointing mode holds for the whole run. To change the pointing during
the run, use the attitude timeline: a list of pointing entries, each
started at a time or by an event.

1. Open the **Attitude** page of the spacecraft.
2. Set **FSW mode** to **Attitude timeline**. The table gets a first
   entry: -X at nadir, +Z toward the orbit normal, from 0 s. This is the
   attitude of orbit-frame pointing.
3. Click **Add entry** for each other pointing, and set its values in the
   form under the table.

Each entry has these settings:

| Setting | What it does |
|---|---|
| Starts | **At a time** (once, at **Time** after the start of the run), or each time an event occurs: **Eclipse entry**, **Eclipse exit**, **Pass start**, **Pass end** (of the **Station**), **Periapsis**, **Apoapsis** |
| Primary axis, Primary target | The body axis points exactly at this target |
| Secondary axis, Secondary target | The spacecraft turns about the primary axis until this axis is as near as possible to its target |

A target can be the Sun, nadir (the centre of the central body), the
velocity or the orbit normal. It can also be a ground station, a tracked
celestial body, another spacecraft, or a fixed direction in J2000.

- The entry that started last is in force. When two entries start in the
  same step, the lower one in the table wins.
- One entry must start at 0 s.
- The two axes of an entry must be at least 1 degree apart.
- Two targets can be parallel, for example the Sun behind nadir. Then the
  secondary direction of the step before is kept, and the step is counted
  in `<sc>.attitude_timeline.degenerate`.
- Eclipse events and Sun targets need the Sun in the tracked bodies. A
  pass event can come one step after the pass starts.
- The timeline sets the target attitude only. The control gains and the
  actuators make the slew, as in the other modes.

The run records `<sc>.attitude_timeline.entry`: 1 is the first entry of
the table, 0 is none. It also records `.primary_error_deg` and
`.secondary_error_deg`, how far each axis is from its target attitude. The **Events** tab shows
each span of an entry as a mode event, "attitude entry 2" for example.

The idea of a pointing timeline with two-vector targets comes from NASA's
42 simulator. The app uses its own code, not the code of 42.

### Navigation error

By default, the flight software gets the true state. To see how it
works with navigation that is not perfect, do these steps:

1. Open the **Navigation** page of the spacecraft.
2. Tick **Navigation error**.
   The navigation model of Basilisk (`simpleNav`) then adds an error to
   what the flight software gets.

| Row | Perturbs |
|---|---|
| Attitude, Body rate | The attitude and rate the controller works from |
| Sun heading | The Sun direction (Sun-safe pointing) |
| Position, Velocity | The orbit position and velocity |

Each error, on each axis, is a random walk. At each flight-software step,
it changes by a random value (**Step per update**, one standard
deviation). **Bound** is its limit.

- A row with a step needs a bound. A row at zero has no error.
- **Random seed** makes runs repeatable: the same seed gives the same
  errors.

With errors on, the attitude, body-rate and Sun-heading plots still show
the true values. New plots under "Navigation Error" show the difference
between what the flight software got and the truth. Each plot is one
magnitude: attitude, rate and Sun heading in degrees, position in m,
velocity in m/s.

A run longer than one segment starts the errors at zero again in each
segment, with a new seed. Basilisk keeps the error state in its
navigation module and clears it when a segment starts, so the app cannot
carry it over. The errors grow again in approximately
0.41 x (bound / step)^2 steps of the slowest channel (measured with the
module of Basilisk). Explain (**Overview**) gives this time for your run.

- In a Monte Carlo batch, Basilisk gives each run its own random seed.
  The batch does not use the seed of the scenario, so the runs see
  different errors.
- Software in the loop gives the program the same navigation, with the
  same noise, as the modules of the simulation.
- Template 41 flies velocity pointing with navigation errors. It shows
  how far they turn the spacecraft.

### Ground stations

The **Ground stations** node holds optional stations on the ground. The app finds
when each spacecraft can see and talk to them: the contact windows,
the margin of the signal link and other values. Each station is a node
with its own page. **Add** adds a station and opens its page.

### Mission sequence

The **Mission sequence** node holds an optional list of commands in
order, for example a coast, a burn or a snapshot. Use it for a mission that is
more than "propagate for N days". Each step reads as a sentence
("Propagate until sat-1's next pass over berlin-gs starts"), with the
icon of its kind.

* Select a step to edit it in the form beside the list (or under it,
  in a narrow window). A change applies while you type.
* **Add step** adds a step after the selected step. **Add inside**
  adds one in an `if` or a `while`.
* Drag a step to move it, also into an `if` or a `while`. Or use
  **Move up** and **Move down** (`Alt+Up`, `Alt+Down`).
* Clear the tick of a step to keep it out of the run, as if it were not
  there. The app still checks it for problems. A sequence with all
  steps cleared runs for the set duration, as a scenario without a
  sequence does.
* A step with a problem is red, with the problem above its form.

A propagate step can stop after a duration, at an epoch, or at an
event. An event is an apsis, a node, a true anomaly, an altitude, a
distance or a latitude. It can also be the start or end of a pass or an
eclipse.
A `pass_start` that starts during a pass waits for the next pass. The
list is in [Plan a mission in steps](docs/user-manual/mission-sequence.md).
Explain (**Overview**) lists the first pass of each station and its
duration.

The steps set the length of the run. But the app loads the space
weather for drag only for the **Duration** and 10 days after it. It
also checks the Earth orientation files for the run. A sequence that
goes further stops with a message that tells where, instead of using
held values. Set the **Duration** to cover the full sequence.

A `lambert_transfer` burn, and a `maneuver` with **Burn** at
**impulsive**, change the velocity at once. They use no propellant, and
the mass does not change. A `maneuver` with **Burn** at **finite** pushes
with the thrust and specific impulse that you give. It takes time and
propellant, and the run reports its gravity loss
([Finite burns and stop events](docs/models/finite-burns.md)).

For the propellant of a whole mission, use the page **Orbit › Delta-V and propellant**
([The delta-V and propellant budget](#the-delta-v-and-propellant-budget)). Or use a fuel tank
with station keeping or constant thrust (continuous low thrust in the
orbit frame; template 40).

### Operations

The **Operations** node shows only while the scenario has an operations section
([Operations planning](#operations-planning)). It holds the planning
horizon and the geometry. Its pages are the activity types, the
targets, the requests, the station planning and the spacecraft
planning. Then the scheduler, the what-if events and the verification
tolerances.

### Assumptions

The **Assumptions** page holds the rules and margins that the analyses
use, each with its value in effect, its unit and its source. It also holds the
project configuration file that the scenario names:

* **Choose...** selects a file that exists.
* **New...** writes a file that lists each parameter, as comments.
* **Remove** removes the file from the scenario.

Select a parameter to see what it controls and the values that it can
have. Then click **Set** to give a value, or **Reset to default**. The
app checks the value and writes it into the file on its own line, so
the comments of the file stay. Changed values are in bold. **Changed
values only** lists only those. See
[Change a parameter](docs/user-manual/project-configuration.md).

The installed plugins (the parameters, checks and models of your
organization) show under the file field. Plugins that the app cannot
load show there too. See
[Add your own models and rules](docs/user-manual/plugins.md).

## 13. Formations and navigation

### Formation control laws

**Phasing keeping** holds a follower at its distance ahead of the
chief. It is on the **Orbit control and propulsion** page of the
follower. **Control law** sets one of three laws. All three use the
station-keeping thruster and tank of the follower, and no law fires in
eclipse.

| Law | How it works | Good for |
|---|---|---|
| Drift orbit (default) | When the separation leaves its tolerance, a burn lowers or raises the orbit a small amount. The follower drifts back, and a second burn stops it | Long missions; the fewest firings |
| Mean orbital elements | Basilisk's `meanOEFeedback`: continuous feedback on all six mean orbital elements | A separation held to tens of metres, at a much higher delta-V. Only Earth with J2 (gravity degree 2 or more) |
| Hill-frame PD | Basilisk's `hillFrameRelativeControl`: holds a fixed point near the chief | Close formations, approximately 1 km, for short phases |

Measured on template 05 (550 km, 405 kg, 0.05 N thruster; 90 days with
degree-10 gravity, Sun, Moon and drag):

| Law | Result |
|---|---|
| Drift orbit | Kept the follower within 5 km of 50 km (2.3 km RMS) for 0.014 m/s |
| Mean orbital elements | Kept it within 65 m (26 m RMS) for 3.3 m/s, approximately 230 times as much. From 5 km off, it closes the gap in one day for 2.6 m/s |
| Hill-frame PD | Holds 1 km for approximately 0.9 m/s a day. It acts against all natural relative motion, J2 included |

Hill-frame PD cannot hold the 50 km of template 05. Its straight-line
feedforward needs 6.5e-4 m/s² there, five times what the thruster
gives. When it asks for more than the thruster can give, it diverges.
Explain (**Overview**) gives a warning before you run.

The two Basilisk laws were not designed for a thrust limit:

- The app cuts their requests to the thrust of the thruster.
- It does not fire a request smaller than half of a minimum impulse bit.
- The Basilisk gains are in the same group.
- The tolerances of the drift orbit apply to the drift orbit only.
- With a Basilisk law, the station keeping of the follower never fires.
  The law follows the reboosts of the chief itself.

### Formations in relative orbital elements

An **ROE formation (relative orbital elements)** holds a follower in a
formation around a chief. It is on the **Orbit control and
propulsion** page of the follower. The formation is six numbers in metres:
the semi-major axis of the chief times each quasi-nonsingular relative
orbital element (D'Amico).

| Numbers | Element | What it does |
|---|---|---|
| **a·δa** | Relative semi-major axis | The follower drifts along-track while it is not zero |
| **a·δλ** | Relative mean longitude | Where along the track the centre of motion of the follower is, + ahead |
| **a·δex, a·δey** | Eccentricity vector | An ellipse around that centre: this half-size radially, and two times it along-track |
| **a·δix, a·δiy** | Inclination vector | The cross-track motion |

When the two vectors are parallel, the orbits never cross in the
radial/cross-track plane. So a loss of the along-track spacing cannot
bring the two spacecraft together: the formation is *passively safe*.
The app shows the closest radial/cross-track approach in these places:

- under the targets table;
- in the generator;
- in Explain (**Overview**), which also draws the vectors.

**Targets** is a schedule. Each row holds from its start day to the next
row, so a follower can approach and then move to a helix. **Generate ROE
formation...** under the **Spacecraft** list adds a follower that is
already on its formation (Basilisk's mean-to-osculating J2 mapping). It
uses a passively safe shape or the six numbers.

Two control laws fire the station-keeping thruster of the follower,
never in eclipse. The station keeping of the follower itself then never
fires.

| Law | How it works |
|---|---|
| Impulsive burns (planned with the J2 model), default | When the mean ROE leave their tolerances: along-track burns for a·δa and the eccentricity vector, a cross-track burn for the inclination vector, and a drift for the along-track offset. Planned with the J2 state transition matrix (Koenig, Guffanti and D'Amico 2017), fired only in sunlight. |
| Continuous (Basilisk meanOEFeedback) | Basilisk's mean-element feedback, aimed at the elements the target gives. A tighter hold for more delta-V. |

Measured on template 29: two 150 kg satellites at 550 km with 0.05 N
thrusters. The follower goes from 2 km behind to a 300 m helix on day 1.

| Law | Result |
|---|---|
| Impulsive | On target 1.5 days after the change, for 0.56 m/s. Then it holds within 13 m along-track for 0.026 m/s in 1.5 days |
| Continuous | On target in 0.4 days, and within 3 m from day 2, for 1.85 m/s in 4 days |

The limits:

- The chief must be almost circular (eccentricity up to 0.01) and
  inclined, around Earth with J2.
- One run is 100 days at most.
- A follower cannot also have phasing keeping.

**Differential drag.** The two spacecraft can feel different drag. The
impulsive law then measures how fast their relative semi-major axis
decreases (**Compensate differential drag**, on by default). It sets
the axis so that the along-track offset swings evenly about its target
between corrections. An example: the follower of template 05 with three
times the drag area of the chief, held for 3 days.

| Compensate differential drag | Along-track | Burns | Delta-V |
|---|---|---|---|
| On | Within 20.1 m | 30 | 0.037 m/s |
| Off | Within 27 m | 57 | 0.044 m/s |

See [Fly a formation with relative orbital elements](docs/user-manual/roe-formation.md).

### Relative motion and proximity operations

**Results › Relative Motion** shows one spacecraft (the *deputy*) as
seen from another (the *chief*). The tab is there after a run with two
spacecraft or more. It needs no setting in the scenario. The app works
out the relative states from the positions and velocities of the run.
It adds nothing to the run's results.

The frame turns with the chief. It is the chief's Hill frame: **R-bar**
radial, out from the central body; **V-bar** along-track, the way the
chief flies; **H-bar** along the orbit normal. The velocity is as seen
in the turning frame. For a close deputy on a near-circular orbit these
are the Clohessy-Wiltshire coordinates.

| Control | What it does |
|---|---|
| **Chief**, **Deputy**, **Swap** | The pair. The page opens on a formation follower and its chief, else on the first two spacecraft |
| **View** | **Chief-centred 3D**: the deputy's path around the chief, with the keep-out sphere. **V-bar / R-bar**: the orbit plane, along-track to the right, radial up. **V-bar / H-bar**: seen from above. **Range** over time |
| **Keep-out radius** | The sphere around the chief that the deputy must stay out of. A view setting, kept with the app's settings, not in the scenario |
| **Save CSV...** | The relative position, velocity, range and range rate, with the run's provenance beside the file |
| **Approach ellipsoid** | A wider zone around the chief, with its own semi-axis on each axis. It starts at 1 x 2 x 1 km (radial, along-track, cross-track), the space station's size. A view setting |
| **Approach corridor** | A cone about one axis of the chief, with its half-angle. Inside the keep-out sphere the deputy should stay in it. A view setting |
| **Rendezvous plan** | Two burns that take the deputy to a target point near the chief and stop it there, in the transfer time. It plans only: nothing goes into the scenario |

The sheet on the left gives the closest approach and its time (UTC),
the greatest range and the range at the end. It also gives the span on
each axis, and how often and how long the deputy was inside the
keep-out sphere. The
time cursor of the plots and the Timeline moves the deputy's marker.

With the approach ellipsoid on, the sheet counts its entries and the
time inside it. With the corridor on, it counts each stretch inside the
keep-out sphere but outside the cone. The views draw the ellipsoid
dotted and the corridor's edges. A corridor along R-bar is not drawn in
the V-bar / H-bar view, where its axis points out of the page.

The rendezvous plan starts at the time cursor, or at the start of the
run without one. It uses the Clohessy-Wiltshire equations: a circular
chief and a close deputy. The sheet gives each burn in size and in the
chief's frame (radial, along-track, cross-track), and their sum. The
views draw the planned arc dashed. A transfer of a whole number of
orbits has no answer, and the notes say so.

The Timeline lists a **close approach** while two spacecraft are nearer
than 1 km, once for each pair. Each one gives the least range in it.
Change the distance with the parameter `results.proximity_event_range_m`.

Measured on template 29 (impulsive law, 4 days): the closest approach
is 281 m. The greatest range is 4.50 km, while the follower moves to
its helix. The helix is 658 m radially by 597 m cross-track. With the 200 m
keep-out sphere, the follower never enters it.

### Optical navigation

**Optical navigation (camera on the central body)** gives a spacecraft
a camera that sees the disk of the central body. It is on the
**Navigation** page of the spacecraft.

1. The app reduces each image to the position of the centre of the disk
   and its size. It computes them from the true geometry, with pixel
   noise. It does not render an image.
2. Basilisk's `pixelLineConverter` turns them into a position relative
   to the body. The size of the disk gives the range.
3. Basilisk's `relativeODuKF`, a Kalman filter with two-body dynamics,
   estimates the position and the velocity.

The limits:

- The central body must be Earth, the Mars barycentre or the Jupiter
  barycentre, with the Sun in the run.
- The app does not use images from beyond the **Largest phase angle**
  (90° by default, the night side).
- In an orbit-only run, the camera points at the body perfectly. With
  attitude, point it with **locationPointing** on the central body,
  along the boresight of the camera.

The results are under `{spacecraft}.optical_navigation.`:

- the error of the filter and its 3-sigma bounds;
- the error of one image;
- the disk on the detector;
- if the app used each image.

Measured on template 30: an orbit of 18 000 km x 0.2 around Mars, a 40°
512 px camera, 0.5 px noise.

- One image alone is good to 56 km (median).
- The filter starts 68 km off. It is within 2 km by day 1 and 1.6 km
  (median) after day 1. It goes up to 12 km immediately after each
  night-side part of the orbit.

See [Navigate from camera images of a planet](docs/user-manual/optical-navigation.md).

### Small bodies and landmark navigation

**433 Eros** can be the central body (the **Environment** page,
**Gravity**). It needs two files from **Reference data** (**Download...**,
**Small bodies**):

- its ephemeris, a JPL Horizons solution from NAIF (1900 to 2100);
- the NEAR shape model of Gaskell.

**Gravity from the shape model** gives the gravity of Eros from the
shape at constant density (Basilisk's `polyhedralGravityModel`), not
from a point mass. Near an elongated body, the difference is tens of
percent.

- Eros turns once every 5.27 h.
- The results include the position in its frame (`{spacecraft}.position_P`).
- The app reports a position in the shape as an impact.
- A run around Eros is one simulation of 100 days at most.

**Landmark navigation** places landmarks on the shape. It is on the
**Navigation** page of the spacecraft.

- Basilisk's `pinholeCamera` reports the full pixel of each landmark
  that it sees: lit, facing the camera, and on the detector.
- The Kalman filter of the app estimates the position and the velocity
  from them. It predicts with the gravity of the shape.
- It needs the gravity of the shape and the Sun in the run.
- The results are under `{spacecraft}.landmark_navigation.`.

Measured on template 31: a 35 km orbit over the poles of Eros, 100
landmarks, a 30° 1024 px camera. The filter starts 100 m off. It is
within 0.35 m (median) after the first image, and goes up to 4.8 m
immediately after the night-side parts of the orbit. See
[Fly around an asteroid and navigate from its landmarks](docs/user-manual/small-body-navigation.md).

## 14. Communications, data and operations planning

### Data handling and the downlink

**Data handling** gives a spacecraft instruments, an onboard memory and
a transmitter, all Basilisk modules (`simpleInstrument`,
`partitionedStorageUnit`, `spaceToGroundTransmitter`). It is on the
**Communications** page of the spacecraft.

* Each instrument writes at a constant rate into its own part of the
  memory. For an instrument that does not run all the time, give its
  orbit-average rate. Housekeeping telemetry is an instrument too.
* A full memory accepts no more data. The data that does not fit is
  lost, and the run counts it.
* With the **Downlink RF link budget** on, the transmitter sends at the
  data rate of the link to each ground station whose link closes. A link
  closes when the station is in view and the Eb/N0 margin is 0 dB or
  more. The parameter `link.required_margin_db` sets this margin, and a
  project can make it larger. The transmitter empties the fullest part
  of the memory first.
* Instruments and the transmitter can take power from the power budget.
* The link budget has no atmospheric loss, unless a project chooses
  ITU-R P.676-13 (`link.atmospheric_loss: itu_r_p676` in its
  configuration file). The loss is then the oxygen and water-vapour
  attenuation at the elevation of each step, for the surface conditions
  of the station (`link.surface_*`). The **Dashboard** then shows an
  **Atmospheric gases** row. See
  [RF link, data handling and power](docs/models/link-data-and-power.md#the-atmospheric-gases-atmospheric_loss).

After a run, the **Dashboard** shows the link budget at the time
cursor, or at the end of the run without a cursor. It shows it while the
station is in view and **Comms pointing** has turned the spacecraft to
the station.

- **Show calculation** beside it opens how the app computed the margin.
  The range and the pointing error come from the run.
- **What if...** beside it opens **Comms › Link budget** at the range,
  elevation and pointing error of the cursor.
- The **Show calculation** of the **Power** card opens how the app read
  its figures. These are the battery series and the sample at the
  cursor, and the state of charge from the capacity of the battery.

The run records these series:

| For | Series |
|---|---|
| Each spacecraft | `<sc>.data_handling.stored` (the total and each instrument), `.downlink_rate`, `.data_generated`, `.data_downlinked`, `.data_lost` |
| Each station | `<gs>.access_to_<sc>.link_margin_db`, `.antenna_off_boresight`, `.link_closed` |

The **Timeline** lists each downlink and the quantity of data that it
sent. `spacemissionstudio run` prints the totals. Template 26 shows all
of it.

Not modelled:

- rates that change over an orbit;
- more than one transmitter, or adaptive coding;
- rain, cloud and polarisation losses in the link budget. Give them as
  an attenuation table
  ([Power, link and data](docs/user-manual/power-link-and-data.md#use-an-ebn0-table-and-an-attenuation-table)),
  or add them to the implementation loss;
- the pointing of the ground antenna, which the app takes as perfect.

### The link budget at a geometry

The **Comms › Link budget** page gives the budget at a geometry that
you choose, without a run. **Tools › Link budget at a geometry...**
opens it too.

Its fields are the spacecraft, the ground station, the
**Range**, the **Elevation** and the **Pointing error**. For an orbit
given as classical elements, **Slant range of the orbit at the
elevation** replaces the range. The page shows each figure with its
unit, and if the link closes. **Show calculation** opens
how the app computed each figure. The numbers are the same as those of
`spacemissionstudio link-budget`.

**Atmospheric gases** chooses the
model of the loss in the atmosphere (none, or ITU-R P.676). The choice
goes into the project configuration file, as on **Scenario ›
Assumptions**.

**Comms › Eb/N0 and attenuation** holds the Eb/N0 values and the path
losses that the downlink can use instead of its own number
([Power, link and data](docs/user-manual/power-link-and-data.md#use-an-ebn0-table-and-an-attenuation-table)).

### Sun outages

When the Sun stands behind the spacecraft, the ground antenna receives
the radio noise of the Sun too, and the downlink can be lost.
**Comms › Sun outages** lists when. **Look at** has two choices:

- **The run shown:** the spacecraft of the run. The outages also go on
  the **Timeline**, with the box **model analyses**.
- **A geostationary satellite:** a satellite over the **Longitude**, from
  a day and for as many days as you give. A year has two seasons, near
  the equinoxes.

An outage counts from a loss of C/N, or below an angle between the
spacecraft and the Sun. The loss comes from the **RX antenna gain** and
the **System noise temperature** of the station. Each row gives the
start, the length, the moment of the smallest angle, the elevation, the
rise of the noise temperature and the loss.

**Save CSV...** writes the rows. On the command line: `spacemissionstudio sun-outages`. The method
and its limits are in [Sun outages](docs/models/sun-outages.md).

### Antenna pattern

**Antenna pattern** (in the same group as the link budget) tells how the
gain of the antenna decreases away from its boresight. The margin then
uses the gain toward the station at each step, from the simulated
attitude:

| Pattern | Gain toward the station | Use it for |
|---|---|---|
| Fixed gain | The TX antenna gain, always | An antenna that tracks the station (comms pointing), or a first estimate |
| Patch (cos^n) | The peak gain times cos^n of the angle off boresight, n from the peak gain; behind the ground plane, the front-to-back ratio below the peak | A patch antenna on a body face, before you have its datasheet |
| Gain table | The datasheet's gain against angle, interpolated in dB | A real antenna |

The cos^n model takes the gain as the directivity. The gain of a real
patch is less than its directivity. So for the same gain, its beam is
narrower than the beam of the model (120° wide at half power for
6 dBi). A datasheet table is better. The app does not use the
antenna model of Basilisk (`simpleAntenna`). It needs a directivity
above 9 dB, and a patch does not have one.

### Links between two terminals

A **link** joins two terminals. It can join two spacecraft (a
crosslink), a spacecraft and a ground station (a downlink), or a ground
station and a spacecraft (an uplink). Add links on the **Links** page of the
**Scenario** area, under **Ground stations**. A link has its own radio:
frequency, power, both antenna gains, noise temperature, data rate and
losses. It does not use the spacecraft's RF link budget.

After the run, the app computes these series for each link from the
recorded positions and velocities:

| Series | Unit | What it is |
|---|---|---|
| `link.<name>.range` | m | The distance the signal travels |
| `link.<name>.range_rate` | m/s | How fast the range grows |
| `link.<name>.light_time` | s | The one-way travel time of the signal |
| `link.<name>.doppler` | Hz | The received frequency minus the transmitted frequency |
| `link.<name>.doppler_rate` | Hz/s | How fast the Doppler shift changes |
| `link.<name>.in_view` | - | 1 while the two ends see each other |
| `link.<name>.margin` | dB | The Eb/N0 margin while in view |
| `link.<name>.link_closed` | - | 1 while in view with enough margin |
| `link.<name>.data_volume` | bit | The data sent so far while the link closes |

* **Light time** takes the transmitter where it was when it sent the
  signal. Untick it to use both ends at the same time.
* A ground end is in view during the passes of its station, above its
  elevation mask.
* Between two spacecraft, the central body blocks the ray. **Grazing
  altitude** makes the ray clear the surface by that height, for example
  100 km of atmosphere.
* **Occulting bodies** block the ray too. Choose them from the third
  bodies of the propagation setup, for example the Moon.
* A link closes when it is in view and its margin is at least
  `link.required_margin_db`.

The third column of the form holds two options:

* **Antenna fixed to the body**, at a spacecraft end: its boresight in
  the body frame and its half-power beamwidth. The gain then falls with
  the angle between the boresight and the other end, by 12 (angle /
  beamwidth)² dB, at most `link.max_pointing_loss_db`. The run's
  attitude gives the angle, so an orbit-only run can't use it. The
  series `link.<name>.pointing_loss` gives the loss of both ends.
* **Forwards**: the link sends only the data that its transmitter
  received over another link and has not sent yet. That link's receiver
  must be this link's transmitter. The series `link.<name>.stored` gives
  the data waiting on the relay, and the data volume counts only what
  was sent.

The Timeline lists a **link contact** each time a link closes, with the
data sent in it.

The **Plots** catalog shows each link's series under `Link <name>`.
Template 49 shows a relay in geostationary orbit, a formation crosslink
and an uplink. See
[RF link, data handling and power](docs/models/link-data-and-power.md#links-between-two-terminals)
for the equations.

Not modelled:

- antenna patterns beyond the main lobe (the loss stops at its cap);
- relativistic Doppler terms (about 1 Hz at S band in low Earth orbit);
- a limit on what a relay can store.

### Operations planning

A scenario can have an operations section. It holds:

* a planning horizon and the source of the geometry;
* the activity types: acquisitions, contacts, calibrations, momentum
  management, maneuvers and user activities;
* the targets to image (points or polygons) with their priorities and
  limits;
* the requests for the other activities;
* the masks, capacity and setup of the ground stations;
* the limits of each spacecraft: the lowest planned state of charge,
  the activities in each orbit and day, and the contact time in each
  day. Also the exclusion windows, the agility and the contingency
  rules;
* the settings of the scheduler, the what-if events and the tolerances
  of the verification.

The **Scenario** area shows the section as the node **Operations**, with
a page for each part.

- A list page has a table with **Add**, **Duplicate** and **Remove**,
  and the form of the row that you select.
- An edit applies when you stop typing. **Edit › Undo** cancels it.
- **Import...** on the **Targets** page reads targets from a CSV or
  GeoJSON file.
- A scenario without the section gets one from **Add Operations
  Section**, on **Run › Plan** or in **Tools › Scenario**. The empty
  **Run › Plan** page also has **Open Template 35**.
- **Remove operations section**, on the **Operations** page, removes the
  section. **Undo** puts it back.
- The **JSON** page shows the same section as text.

**Plan**, on **Run › Plan**, finds the target windows, the passes and
the eclipses, and makes the schedule of the horizon. With **Geometry
from the last run**, it uses the geometry of the last run. It obeys these limits:

- the slews, from a model of the attitude controller;
- the battery and the memory;
- the limits of the section;
- the stations that spacecraft share.

It lists each request that it could not place, with the reason.

- The plan shows as a chart for each spacecraft and station, with the
  state of charge and the memory.
- Its status at the time cursor shows the activity in progress, the
  next activity, the mode, the resources and the progress.
- Its activities are on the **Timeline**, and its problems in the
  **Problems** panel.

When you change the scenario after a plan, a bar above the plan says
that it was made for an earlier version of the scenario. **Save plan...**
and **Export...** are off until you press **Plan** on the bar. When you
undo back to the scenario of the plan, the bar goes.

A lock, an unlock, a move or a delete on this page does not make the
plan old: the plan shows it already. A plan opened from a file has no
bar.

You can lock, move (in its window) or delete an activity. The commands:

| Command | What it does |
|---|---|
| **Fly and verify** | Flies the plan in the simulation and compares the flight with the plan |
| **Export...** | Writes the pass schedule (CSV, iCalendar), the activity timeline, a time-tagged command schedule, pointing predictions, CCSDS OEM and AEM, and a report |
| **Lose this pass**, **Replan** | Plan again from a time |
| **Run robustness** | Runs a seeded batch of lost passes, link margins, slew times and initial charge (**Replan each draw** as an option). **Save batch...** saves it |
| **Save plan...**, **Open plan...** | Saves a plan, or opens a saved plan |
| **Compare with...** | Puts two plans side by side |

A plan is a planning product. It is never a command load.

Templates 35 and 36 show it. See
[Operations planning](docs/user-manual/operations.md), and the method in
[the operations model](docs/models/operations.md). On the command line:
`plan` (`plan schedule`, `verify`, `export`, `replan`, `robustness`,
`compare`).

### Payloads

A payload is the instrument that a mission is flown for. The **Payloads**
page of the **Scenario** area tells what it gives, before you run
anything. There are these kinds:

- **Camera (sunlight):** a line scanner or a frame camera, with one band or
  more.
- **Thermal infrared camera:** it sees the heat of the ground and of fires,
  by day and night. Its detector is cooled or uncooled.
- **Imaging radar (SAR):** it makes images with its own radio pulses, also
  at night and through clouds.
- **Signal receiver:** it listens to ships (AIS), aircraft (ADS-B) or
  devices on the ground (IoT). **Add** has an entry for each of the three.
- **Weather profiles from GNSS (radio occultation):** it hears navigation
  satellites rise and set, and measures the air in between.
- **Altimeter:** it measures the height of the sea with radar, or that of
  ice and land with a laser. **Add** has an entry for each.
- **Camera for other satellites and debris:** it watches them in sunlight,
  against the dark sky.
- **Broadband antenna with several beams:** it sends data to many users on
  the ground.

![Scenario › Payloads with template 55: the list of eight payloads, and the form of the camera under it](docs/images/payloads.png)

A payload changes nothing in a run by itself. It uses no power, memory or
mass of the spacecraft until you pass its values on.

1. Select **Add** and the kind. The new payload has values that you can
   start from. A payload keeps its kind.
2. Under **Carried by**, tick the spacecraft that carry it. With none
   ticked, all spacecraft carry it.
3. Type the look direction, or choose a camera or an antenna of the 3D
   model under **Mounted equipment**. **Flight direction** says which body
   axis lies along the flight. The line of pixels or the strip is across it.
4. Type the values of the instrument. A camera has one row for each band.
   **Stages** is the number of lines that add up the light of one place
   (TDI).
5. Read **What it gives**. It follows each edit.

**In its design case** has the ground resolution, the width of the strip,
the area, the data and the mean power. The payload looks down from the
**Altitude**, turned to the side by **Angle off nadir**. A note tells when
something does not fit.

- **For a camera**, the table has a row for each band. A note tells when a
  pixel gets too much light, or when the image moves too far.
- **For an infrared camera**, **NEdT** is the smallest temperature
  difference that it sees. **Cooler power** is what the cooler draws all
  the time, so count it at work and in standby.
- **For a radar**, **Noise-equivalent backscatter** says how dark the
  ground can be before it is lost in the noise. The two **ambiguities** say
  how strong false images are. Lower numbers are better. A note tells when
  the echoes arrive while the radar sends.
- **For a receiver**, **Messages read** is the part that no other message
  hits. **Noticed in a pass** is the part of the transmitters from which one
  message or more arrives. Seas with many ships go into the table **Regions
  with more transmitters**.
- **For weather profiles**, **Profiles in a day** counts each rising and
  setting that the antennas can hear. The table has a row for each
  navigation system.
- **For an altimeter**, **Turns of the repeat** is the number of days after
  which the ground track is the same again. **Distance between tracks** and
  **Change of the altitude** follow from it.
- **For a camera for other satellites**, **Faintest target** is a magnitude:
  a larger number is fainter. **Smallest target** is the size that belongs
  to it. Give your own targets in the table **Targets along a run**.
- **For a broadband antenna**, **Capacity** is the data of all beams
  together. **Colours** is the number of parts into which the band is cut,
  so that neighbouring beams do not disturb each other. The drawing shows
  the beams on the ground. Give your places in the table **Places along a
  run**.

A radar must look to the side by more than half its beam. Its **Spotlight**
mode follows one scene at a time, for a finer image.

**Along the last run** shows the same payload with the position and the
attitude of the run. It draws where the payload looks, the distance, the
width of the strip and the elevation of the Sun. For a receiver, it draws
the transmitters in reach, and a table has a row for each region. For
weather profiles, a map has a dot for each profile. For an altimeter, the
map has the ground track. For a camera for other satellites, a table tells
which targets it detected.

For a broadband antenna, a table tells how long each place has a link, and a
map shows the places.

**Orbit › Coverage** tells how often the payload sees each place on the
Earth ([Coverage and revisit](#coverage-and-revisit)).

**Can work** is the part of the time in which
it sees the ground, in enough sunlight when it needs it. You can change the payload after
the run. Another edit of the scenario needs a new run. **Save CSV...**
writes each value at each time.

**Pass on to the run** gives the values of the payload to a spacecraft, so
that the next run counts with them. Tick what you want and select **Pass
on**:

- **Data and power:** an instrument in the memory of the spacecraft, with
  its power on the battery. It gets the mean of an orbit.
- **Heat:** a heat source in the node of the thermal model that you choose.
  For a radar, it is the power less the radiated part.
- **Detector:** the pixel, the focal length and the field of view for the
  operations plan.

**Undo** takes it back. When you edit the payload later, the row shows the
two values, and a warning in **Problems** says that they differ. Select
**Pass on** again. The rules are in [Payloads](docs/models/payloads.md).

The numbers are those of an ideal instrument, so a real one is worse. The
method, its check against real instruments and its limits are in these
pages:

- [Payload: camera for reflected sunlight](docs/models/payload-camera.md)
- [Payload: thermal infrared camera](docs/models/payload-infrared.md)
- [Payload: imaging radar (SAR)](docs/models/payload-radar.md)
- [Payload: signal receiver](docs/models/payload-receiver.md)
- [Payload: weather profiles from GNSS](docs/models/payload-occultation.md)
- [Payload: radar or laser altimeter](docs/models/payload-altimeter.md)
- [Payload: camera for other satellites and debris](docs/models/payload-surveillance.md)
- [Payload: broadband antenna with several beams](docs/models/payload-broadband.md)

The command `payloads` gives the same numbers without the window. Template
55 shows it.

## 15. The spacecraft model, thermal analysis and budgets

### A 3D model of the spacecraft

To open the 3D model editor, use one of these:

- **3D Model** at the top of the **Scenario** area;
- **Tools › 3D Model...**, or `Ctrl+K` and "3d model";
- **Open 3D model editor...** on the **3D model** page of a spacecraft;
- a model problem in **Problems**, or the "3D model" badge in
  **Explain**.

With more than one spacecraft, the app first asks which one.

In the editor, you build the spacecraft from boxes, prisms (an
octagonal bus), cylinders, cones, spheres and panels. Or you import an
`.obj` from a CAD or modelling tool. Then you give each part its mass.

You can undo every edit in the editor. `Ctrl+Z` takes it back, and
`Ctrl+Y` (or `Ctrl+Shift+Z`) makes it again. The Undo and Redo buttons
above the parts do the same. **Delete** (or the `Delete` key in the
parts list) removes a part at once; `Ctrl+Z` brings it back. `Ctrl+D`
duplicates the selected part and `Ctrl+N` opens the **Add** menu.

**Export mesh...** writes the model as an `.obj`, `.glb` or `.gltf` file, or
as glTF for STK. On the **3D
model** page, **Apply the model** writes the mass properties and the
facets of the model into the spacecraft. **Remove the model** keeps the
values that it gave, and you can edit them again.

You can also import the full spacecraft from an IDM-CIC model (IDM-CIC
is © CNES) with its masses (**Import IDM-CIC model...**). Later versions of the model import without
loss of your edits. The import can also do these tasks
([Import from IDM-CIC](docs/user-manual/idm-cic.md)):

- add the sensors and actuators that the model names, along the axes
  that its shapes show;
- place its thrusters from their plume cones, for the design checks;
- set the power budget from its power modes and solar arrays;
- read the values that your team keeps as properties;
- put the origin of the body frame at the centre of gravity.

The model then sets the dry mass, the centre of mass, the inertia and
the surface facets of the spacecraft. It also sets its look in the 3D
views. You
can also type the mass properties, or import them from a file.

| Tab or form | What it edits |
|---|---|
| **Equipment** | Mounts items and the devices of the spacecraft on the model. The view draws them with their field-of-view and plume cones |
| **Stowed** | Gives parts their folded pose for launch, and shows either configuration |
| **Materials**, **Budget and launcher** | The other data of the model |
| The part form | The material, the maturity and the properties of each face |

Step by step: [Build a 3D model](docs/user-manual/3d-model.md). Template
28 is a worked example.

![The 3D model editor: the parts on the left, the selected part's settings in the middle, the model in 3D on the right and its mass properties below](docs/images/model_editor.png)

### Analyses built on the 3D model

The 3D model of a spacecraft can hold these items:

- its equipment: the sensors, actuators and antenna that the scenario
  already has, with a `mount`, and items of its own in `equipment`;
- a stowed configuration (`stowed`);
- materials, maturity categories and a launcher envelope.

With them, the app gives these analyses:

| Where | What it does |
|---|---|
| **Spacecraft model › Design checks** | Checks without a run: the parts in each field of view, the torque arms and authority of the thrusters, plume impingement (geometry only), the mass budget with AIAA S-120-2006 growth allowances, and the stowed spacecraft against the launcher envelope. Its findings also show in the **Problems** panel |
| The **3D model** page of the spacecraft, group **Model analyses** | Chooses what a run computes: the disturbance torques (drag and sunlight as Basilisk computes them, gravity gradient, residual dipole) with the momentum and the wheel and magnetorquer sizing; sensor blinding by the Sun, Earth and Moon; antenna obstruction during passes; array shading and its power; atomic oxygen and sun hours on each face; the brightness seen from the ground. After the run, they are on the **Results** pages of the **Attitude**, **Power**, **Comms** and **Model** areas, and on the **Timeline** |
| **Orbit › Lifetime and disposal › Re-entry casualty (preliminary)** | Estimates which parts survive re-entry, and the casualty risk, with the **Population density** that you give or the default. **Save...** writes the estimate. It is a preliminary estimate, not a replacement for DAS, DRAMA or SESAM |

Each number comes with its method and source
(`docs/models/model-analyses.md`, `docs/models/reentry.md`). Ray-cast
results come with their sampling error. Template 32 shows all of them.
On the command line: `check-design`, `model-analyses` and `reentry`.

### Thermal analysis

The **Thermal** area on the navigation rail (`Ctrl+8`) holds all of the
thermal work of the scenario. Its list at the left is in the order of
the work:

| Page | What it holds |
|---|---|
| **Overview** | A row for each spacecraft: the state of its thermal model, its nodes, conductors, radiative links, heaters and cases. **Edit thermal model** opens the model of the spacecraft that you pick, under **Model** |
| **Model** | The thermal model editor: **Nodes**, **Faces**, **Couplings** and **Heat loads**. **Spacecraft** at the top picks the spacecraft |
| **Cases** | The same editor: **Cases and Monte Carlo**, and **Margins and solver** |
| **Solve** | The thermal page with **Solve**, on the last run |
| **Results** | The results of the solve, from **Temperatures** to **Notes** |
| **Studies** | The sweep, the sensitivity and the thermal Monte Carlo |

A strip above the pages tells you where the work is. It shows
**Model**, **Run**, **Solve** and **Results**, each with a status icon
and words. An example is "Solve: 4 cases, the model changed since".
Click a step to open its page.

The button at the right of the strip does the next step. It can be
**Run and solve**, **Solve**, **Solve again (model changed)** or **Show
results**. **Run and solve** runs the scenario, then solves on that run.

A spacecraft with a 3D model can have a thermal model. **Model** and
**Cases** show the thermal model editor of the spacecraft. The
Scenario area shows the same editor, on the **Thermal model** page of
the spacecraft (**Scenario › Spacecraft ›** the name **› Thermal
model**). An edit in one shows in the other, and **Undo** undoes it.

In the command palette, **Edit thermal model of** the spacecraft
opens it under **Model**. In **Orbit only** mode the page says that
thermal needs the attitude, with **Switch to Full attitude**. The editor
holds:

- one node for each part, made from the model with its masses,
  materials and contacts (**Generate from the 3D model**). Its dialog
  shows a preview of the mesh. There you choose the element size, the
  element type (quadrilaterals or triangles), the parts, their nodes and
  the contacts. A node is meshed into elements with a temperature each,
  or lumped (blank **Element [m]**). With **Keep these choices for the
  next Generate** (on by default), the dialog opens with your choices
  the next time;
- the optics of each face, MLI and radiators;
- conductors and heat pipes;
- the heat that each unit dissipates, and thermostatic heaters;
- the limits of each node.

Its tables are on seven tabs:

| Tab | What it holds |
|---|---|
| **Nodes** | The nodes |
| **Mesh** | The mesh in 3D, each node's element type, size and shell, and the faces with their own element size |
| **Faces** | The faces |
| **Couplings** | Conductors, heat pipes, radiative links |
| **Heat loads** | Dissipation, heaters |
| **Cases** | The cases, with the thermal Monte Carlo |
| **Solver** | The environment and the solver |

The headings are short, with the unit:

| Heading | Meaning |
|---|---|
| **C [J/K]** | The capacitance |
| **cp** | The specific heat |
| **G** | A conductance |
| **L** | The length |
| **A** | The cross-section |
| **Ac**, **hc** | The contact area and coefficient |
| **cp(T)**, **k(T)** | The tables by temperature |
| **Element [m]**, **Shell t**, **Shell k** | A meshed node's element size, wall thickness and wall conductivity |
| **Element type** | A meshed node's element shape: quad or triangle |

Hold the pointer on a heading to see its full name. A table that is too
wide for the window scrolls sideways. Examples are the conductors or the
nodes, with the **Inspector** open at 1280 px.

The **Mesh** tab shows the mesh that the solver uses. The 3D view shows
each node in its own colour. Click the elements of a node to select it:
the other nodes fade.

The table under the view has a row for each node. Edit its **Element
type**, **Element [m]**, **Shell t** and **Shell k** there or on the
**Nodes** tab. Both tabs show the same cells. The table also shows what
the cut gives.

**Elements** is the element count. **Smallest [m]** and **Largest [m]**
are the longest edge of the smallest and the largest element. **Worst
aspect** is the longest edge over the shortest edge, so a square is 1.
Each edit cuts the model again after a moment.

- **Triangles** cut each element in two. They also cut the faces of a
  sphere and of an imported mesh to the element size. With quadrilaterals
  an imported mesh gets one element per face. A node in triangles gets
  slightly different temperatures.
- **Face sizes**: select a node, then **Add face size**. The face gets
  half the node's element size. Change the face or the size in its row.
  Use this to refine the mesh where the temperatures matter, for example
  on a radiator or at a mounting face.

- **Imported** keeps an imported mesh's own triangles as the elements,
  for example a finite element mesh from Nastran. Each quadrilateral of
  the file is two triangles. Only an imported mesh can use it.

The element type, the face sizes and the kept Generate choices make the
file use thermal section version 6. SpaceMissionStudio 2.29 and earlier
cannot open such a file. A model that uses none of them saves as before.

Hover over an element in the 3D view to see its number, such as "bus
#12". To give some elements a temperature of their own, split the node:

1. Select the meshed node in the 3D view or the table.
2. Under **Element moves**, click **Add element move**. A new node with
   the same mesh, limits and material gets element #1.
3. Type the numbers to move in **Elements**, such as `1-4, 9`. The view
   shows them as "bus 2 (bus #3)".

The moved elements keep their share of the heat capacity. A move
remembers the cut it was picked on. If the node is cut otherwise later,
Solve refuses the move, because the numbers now name other elements.
Check the numbers in the view, then click **Take the current cut**. The
element moves and the element type **Imported** make the file use
thermal section version 11.

The model can also use two small thermal models of the run:

- A dissipation with the source `wheel:<name>` puts the heat of that
  reaction wheel's motor into the node, as it changes during the run.
  The wheel needs a motor-thermal model (the `motor_thermal_*` settings
  of the wheel, as in template 20).
- **Heat loads › Thermal sensors** ties a thermal sensor of the
  spacecraft to a node. **Summary** then shows, for each case, the
  node's temperature beside the sensor's own reading in the run, over
  the last orbit, and the difference.

These make the file use thermal section version 7. SpaceMissionStudio
2.31.0 and earlier cannot open such a file.

A dissipation's **Profile** changes its power over time. The power is
multiplied by a factor:

- **table**: factors by time from the run's start, such as
  `0:1, 1800:0` with **Repeat [s]** for a cycle;
- **eclipse**: `sunlight=1, eclipse=0` switches a unit off in eclipse;
- **modes**: a factor per pointing mode of the flown plan, such as
  `target=2, other=1`;
- **contacts**: `contact=1, other=0` for a transmitter that works only
  over a ground station.

A heater's control columns change how it switches. **Thermostat node**
puts the thermostat on another node. **Backup [°C]** adds a second
thermostat in series that opens above its off value. **Failure** holds
the main thermostat stuck closed or stuck open, for a failure case.
**Duty [-]** gives the share of the power that a switched supply
delivers. **By mode [°C]** sets other set points per pointing mode, such
as `target=10/15`.

Each case notes the heaters' orbit-average power beside the run's power
budget. When they take more than its surplus, the case has a finding.
A profile or a control makes the file use thermal section version 8.
SpaceMissionStudio 2.31.0 and earlier cannot open such a file.

On the **Cases** tab, **Parameters** names values that set several
fields at once. A parameter `radiator_eps` with **Sets**
`faces[radiator:+x].emissivity, faces[radiator:-x].emissivity` gives
both faces one emissivity. A case, a sweep or a goal seek changes it as
`parameters[radiator_eps].value`. On the **Faces** tab, **Area ×**
scales a face's radiating area, for a radiator larger or smaller than
the 3D model. Parameters and an area scale make the file use thermal
section version 9.

**Material library...** edits a file of the project's own materials,
which several scenarios can share. A material can have end-of-life
optics with the mission age at which they are reached. **Use in this
spacecraft** copies the file's materials into the 3D model, and a run
reads only these copies. **Mission age** on the **Solver** tab, or a
case's override `environment.age_years`, moves each such material
toward its end-of-life optics. A mission age makes the file use thermal
section version 10.

Each table has an Add button that names its row, for example
**Add node** or **Add heat pipe**. A new row is valid at once. It has a
free name, the first nodes and a small value for each number. For
example, a node has 1000 J/K and a heater has 0 W. Change the values
that you need. If the row needs a node that is not there, the status line
tells you what to add first.

After a run, **Thermal › Solve** solves the model in a nominal, a hot and
a cold case (NASA/TM-2001-211221), or in the cases that you define. It
uses the orbit, the attitude and the eclipses of the run. It applies
sunlight, the albedo of the planet (Basilisk's `albedo` module) and its
infrared on each face.
**Run › Thermal** and **Results › Thermal** show the same page as
**Thermal › Solve**, **Results** and **Studies**.

A new run does not discard a solve. The app keeps the solve of each run
and spacecraft until you close it or open another scenario. **Kept
solves** at the right of the strip lists them, for example "Run 3 ·
microsat-1 · 4 cases · solved 18:40:12Z". Pick one to show it again
with its run, without a new solve.

A solve on a saved run is also stored in the run's folder. In a later
session, **Kept solves** lists it as "Run 3, 12:19 · microsat-1 · stored
with the run". Pick it to read it back and show it with its run, in
seconds. The status line says when it was solved. It says "Out of date"
when another version of the app solved it, or when it was solved on
another scenario than the run's. Press **Solve** for current
temperatures.

It shows each of these on its own tab:

- the temperatures of each node, with their limits;
- the heat flows;
- the summary;
- the duty and sized power of the heaters (tick **Size the heaters**),
  and the heat that the radiators reject.

The tab **3D model** shows the temperatures as a banded contour. Each
element of a meshed node takes its own band's colour. The view has a
legend, the element edges, a caption, a fixed range with `<` and `>`
bands, two palettes and **Export picture…**.

**Show on 3D View** colours the spacecraft in **Results › 3D View** by
the temperatures of a case.

**Solve** solves the thermal model as the editor has it now. After a
run, you can change coatings, conductors, heaters and cases and press
**Solve** again. You do not need a re-run: the run does not use the
thermal model. The status line then says "with the thermal model as
edited after the run".

Did something else change after the run, such as the orbit, the
attitude or the 3D model? Then **Solve** is off, and its tooltip says
to re-run first. Did you edit the thermal model after the result on
screen? Then the status line says so. With nothing solved, the page has
**Edit thermal model** and **Run** buttons.

The limit violations go to the **Timeline**. The findings and checks go
to the **Problems** panel. These include the faces that other parts can
shade, which the model does not include.

The plots fill their tab and follow the theme. You can read and zoom them:

- Point at a plot: a line at the pointer and a box give the value of
  each line at that time. With the plot selected, the arrow keys move
  the line and `Ctrl+C` copies the values.
- Drag across a plot to zoom into that time span. Both plots show it.
  **Zoom out**, `Esc` or a double-click shows all of the time again.
- Click a name in the legend to hide its line, and again to show it.
- On the **Temperatures** plot of all nodes, click a line to show that
  node with its ranges and heat flows.
- **Eclipses** shades the times in the planet's shadow. **Time axis**
  **Orbits** counts orbits instead of hours.

The exported plots do not change. The summary gives each node a status: an icon and
words such as **Below operating**. The **Notes** tab has the solution
checks of each case in a table. A chip counts the findings, and **Show
in Problems** opens the panel. Each result exports with its provenance,
from the one **Save...** menu of the page.

**Save... › Thermal network for other tools...** writes the network
of the case shown for another thermal tool. You get CSV files for the
nodes, the conductors and the loads, an ESATAN-style deck and a
SINDA-style deck. The decks are a starting point: check them in that
tool.

In the editor, **Import nodes and couplings...** reads nodes and
conductors back from CSV files in the same columns.

On the same run, without a new Basilisk run, you can do these analyses:

- a sweep of any parameter;
- a ranking of the parameters by their effect (a one-at-a-time
  sensitivity);
- a seeded thermal Monte Carlo, which opens in the **Monte Carlo** view;
- a goal seek: **Goal** finds the value of the sweep's parameter at
  which a node's highest, lowest or mean temperature reaches a target.
  Give the two values to try; the target must lie between their
  temperatures.
- a correlation with measured temperatures: **Measured temperatures...**
  reads a CSV file from a test or from flight. **Compare** gives each
  column's difference from the case, and **Fit** proposes the value of
  the parameter chosen above that brings the case closest.

In the **Monte Carlo** view, the **Node limits** tab gives this for
each node with an operating or survival range:

- the number of runs whose temperature leaves the range at any time
  step;
- the rate k/N;
- the exact upper bound on that rate, when the thermal Monte Carlo has
  a **Confidence** (**Cases** page; no default). It is the same bound as
  for a requirement.

A run whose draw the model refuses counts as outside each range. The
**Runs** table lists it with the status "failed".

More features:

- The 3D model can have the colours of the temperatures.
- **Results › 3D View** can give the spacecraft the colours of the
  temperatures of a case while it plays the run.
- Flexible solar arrays are nodes whose faces turn with their hinge.
- The specific heat of a node, or the conductivity of a conductor, can
  follow a table of temperature.

Templates 33 and 34 show it. See
[Thermal analysis](docs/user-manual/thermal.md), and the method in
`docs/models/thermal.md`. On the command line: `thermal`.

### The budgets of a spacecraft

Each budget of a spacecraft is in the area of its subject, and needs no
run ([Equipment list and power budget](docs/user-manual/budgets.md)).
With more than one spacecraft, choose one at the top of the page.

| Budget | Where it is |
|---|---|
| Equipment list and mass budget | **Spacecraft model › Equipment list** and **Mass budget** ([The Spacecraft model area](#the-spacecraft-model-area)) |
| Power budget | **Power › Power budget**, for each system mode |
| Pointing error budget | **Attitude › Pointing budget** ([The pointing error budget](#the-pointing-error-budget)) |
| Delta-V and propellant | **Orbit › Delta-V and propellant** ([The delta-V and propellant budget](#the-delta-v-and-propellant-budget)) |

**File › Export budget report...** writes the mass, power, pointing and
link budgets of every spacecraft to one PDF, Markdown or CSV file. The
run can draw the power budget's system modes as its load: choose it on
**Power › Power modes**
([Use the system modes in a run](docs/user-manual/budgets.md#use-the-system-modes-in-a-run)).

Version 2.31.0 and earlier had a **Budgets** area for them. Its pages
moved into these areas.

### The pointing error budget

**Attitude › Pointing budget** holds the pointing error budget of a
spacecraft. The budget tells how
far the spacecraft can point from its target and with what probability:

- from where it must point (performance);
- from where it believes that it points (knowledge).

The **Overview** of the **Attitude** area (`Ctrl+Shift+3`) shows each
spacecraft's guidance mode, actuators, sensors and pointing budget status. **Open pointing budget**
opens the budget of the spacecraft that you pick. **Edit attitude
control** opens its **Attitude** page in the area. **Control
margins** shows what the attitude gains give and the gain and delay
margins of the loop ([Control margins](#control-margins)). **Controller
test** flies a turn with one controller or several
([Choosing and testing a controller](#choosing-and-testing-a-controller)).

The pages **Attitude**, **Sensors and actuators** and **Navigation** are
the pages of the spacecraft form of the same names. An edit there is an
edit of the scenario. In **Orbit only** mode, the first two pages offer
**Switch to Full attitude**. **Actuator sizing** shows the disturbance
torques of the last run and the momentum that they build up. It also
sizes the wheels and torque rods for them. **Results** shows the attitude and
sensor plots, the mode changes, and the sensor blinding of the run.

It needs no run. The ideas are the public ideas of the ECSS control
performance standard (ECSS-E-ST-60-10C), in the words of this app. Each
number has a source or reads **TBD**. The app guesses no number.

- **Add pointing budget** starts a budget. If the spacecraft has no
  budgets section, the new section holds only the pointing budget.
- **Tools › Pointing Budget** and the command palette ("pointing") have
  each command of this page. **Add pointing requirement** has
  `Ctrl+Shift+E`. **Add pointing contributor** has `Ctrl+Shift+T`. From
  another area, a command opens this page first.
- **Add Scenario Sensors** adds the star trackers, gyroscopes and sun
  sensors of the spacecraft as knowledge contributors. It adds their
  noise, and where it comes from: the catalog product that the name of
  the sensor names, or else the scenario. The noise of a gyroscope is a
  rate. Its angle is the angle that the rate noise builds up over the
  **Time between attitude fixes [s]**: the rate noise times
  sqrt(time × 1 s). The source of the contributor shows the rule. While
  the time is empty or TBD, the angle of a gyroscope reads **TBD**.
- **Add Wheel Jitter** adds a contributor for each reaction wheel with
  an imbalance, for example "rw-1 imbalance jitter". It is a periodic,
  sinusoidal performance contributor. Its spread about each axis is the
  swing that the imbalance gives the hub, above the attitude loop.
- Its period is 60 / the wheel speed in rpm. The speed is the bias speed
  of the magnetic momentum management, or else the start speed. Without
  a speed, the period reads **TBD**.
- The imbalance is the **Static imbalance** [kg·m] and the **Dynamic
  imbalance** [kg·m²] of the wheel, in its actuator form. Without them,
  the app uses the values of the Basilisk wheel model. The method is in
  [Wheel imbalance jitter](docs/models/wheel-jitter.md).
  `spacemissionstudio wheel-jitter` prints the same numbers. With
  `--run`, it also measures them in a short Basilisk run.
- With flexible solar arrays and a known speed, the swing includes the
  arrays' first modes. Near a mode it can be many times larger, and a
  note says how much.
- Harmonics of a wheel (params `U_harmonics`, a list of
  `[ratio, U_s, U_d]`) each add a contributor of their own, for example
  "rw-1 imbalance jitter at 2x speed". They have no field: set them on
  the JSON page, in the `params` of the wheel.
- A wheel's **Rotor radial mode** and **Rotor rocking mode** raise the
  jitter near them. Each needs its damping, and the rocking mode also the
  **Rotor inertia ratio**. They act only when the speed is known, and a
  note says by how much. See "Rotor modes" in
  [Wheel imbalance jitter](docs/models/wheel-jitter.md).
- **Time between attitude fixes [s]** and its **Source** are under the
  title. Empty is TBD. **Add Scenario Sensors** reads the time when it
  adds a gyroscope. A contributor in the list keeps its value.
- **Line of sight along** is the body axis of the line of sight. A
  half-cone requirement adds the errors about the two axes across it.

**Requirements** has one row for each limit:

| Column | What it holds |
|---|---|
| **Index** | The error that the requirement looks at: *absolute* (at each instant), *mean* (over the window), *relative* (about the mean of the window), *drift* and *reproducibility* (the change of the mean of the window between two windows) |
| **Axis** | A body axis, or the *line of sight* (a half-cone) |
| **Limit [arcsec]**, **Probability** | The limit and its probability (for example 0.9973), with their sources. A new requirement has no probability: it reads **TBD** until you give one |
| **Window [s]**, **Stability [s]** | The observation period, and the shorter window of a relative index |
| **Interpretation**, **Modes** | Temporal, ensemble or mixed, and the modes. The requirement records them |

**Contributors** has one row for each source of error:

| Column | What it holds |
|---|---|
| **Kind** | Performance, knowledge or both |
| **Behaviour** | Bias, random, periodic, drift or transient |
| **Distribution** | The distribution |
| **Spread**, **Mean** | About each axis, in arcsec: a 1-sigma, a half-width or an amplitude, and the mean |
| **Period [s]** | The period of a periodic contributor |
| **Source** | The source of all its values |
| **Group** | Contributors with the same group are correlated |
| **Enters** | The indices that the behaviour enters |

**Result per requirement** gives the mean, the standard deviation, the
value at the probability of the requirement, the limit and the margin,
all in arcsec. It also gives a **Status** (an icon and a word): *met*,
*not met*, *TBD* or *no contributor*. Select a row to see the
contributors that enter it, with their share, and why a value is
**TBD**.

The rules for each index and axis:

- The means add.
- The deviations of independent contributors add as a root sum of
  squares. The deviations of a group add linearly.
- A periodic contributor enters a window by the share of its amplitude
  that the window sees.

The rules and their reasons are in `docs/developer/pointing-error-budget-design.md`
and `docs/DECISIONS.md` (PE-1 to PE-20). **Copy as CSV** copies the
result with the provenance of the scenario. On the command line:
`spacemissionstudio budgets scenario.json --pointing` (`--csv` for CSV).
From Python: `api.pointing_budget(scenario)`.

**Measured from Run N**, under the result, compares the budget with the
last run. For each requirement it gives the value of the budget and the
error that the run measured, with its margin and status. The run must
record the attitude error: a Mission Plan and comms pointing record it.
Another run gives **not measured**.

- **Absolute**: the error that the probability of the samples do not
  exceed.
- **Mean**: the same, over the means of consecutive windows of the
  observation period.
- **Relative**: the same, over the distance of each sample from the mean
  of its window.
- Knowledge, drift and reproducibility are **not measured**.

The run records the angle of the whole error, so the absolute and mean
values are upper bounds. The relative value is not a bound. The tooltip
of a status gives its notes. On the command line: add `--run N` for
saved run N. The rules are in `docs/models/reading-results.md` and
`docs/DECISIONS.md` (PE-27 to PE-37).

**Measured over the Monte Carlo batch**, below, does the same over the
runs of the batch that **Results › Monte Carlo** shows. A batch keeps the
attitude error of each run when the scenario has a pointing budget. Each
requirement's interpretation decides how the runs combine:

- **Temporal**: each run's own value at the probability. The table shows
  the worst run and how many runs do not meet the limit. It also gives
  an upper bound on that share (Clopper-Pearson).
- **Ensemble**: at each time, the value at the probability over the
  runs. The table shows the largest over time.
- **Mixed**: every sample of every run together.

A crashed run counts as not meeting the requirement. On the command
line: add `--batch DIR` for the batch in folder DIR. The rules are in
`docs/models/reading-results.md` and `docs/DECISIONS.md` (PE-38 to
PE-43).

### The delta-V and propellant budget

**Orbit › Delta-V and propellant** gives the delta-V and propellant budget of a
spacecraft, as the ESA guideline AD10 asks:

1. Complete the delta-V and propellant budget inputs on the **Orbit
   control and propulsion** page of the spacecraft.
2. Run the mission, if possible for its full length.
   An ESA AD10 budget needs Cd 3.0 and the **Solar activity**
   **Conservative: 95th percentile (AD10 operations)**.
3. On the page **Orbit › Delta-V and propellant**, press **Compute
   budget**.
   It lists each contributor for each mission phase with its margin, the
   total, and notes on what does not agree with the guideline.

More commands and facts:

- **Copy as CSV** puts the table on the clipboard.
- **Show calculation** opens how the app computed the delta-V of the
  selected row in the **Trace** panel. With no row selected, it
  shows the propellant total.
- Without a run, the app estimates the orbit control of a LEO station
  keeper from the drag on its orbit. Full runs used approximately 5 %
  more.
- The margins and rules of the budget (x4 on collision avoidances, 1 %
  residual and others) are those of AD10 by default. A project changes
  them in a configuration file that the scenario names. It can change
  them one by one, or as a margin policy. An example:
  `propellant_budget.margin_policy: ad10_summary_table` gives the 10 %
  residual and the 20 % uncertainty of the summary table of AD10.
  **Margin policy** on the page chooses it too, and writes it into that
  file.
- `spacemissionstudio assumptions` lists them
  ([Change a parameter](docs/user-manual/project-configuration.md)).
  [The propellant budget](docs/models/propellant-budget.md) gives each
  rule with its source.

**Launch delays** does the budget again for launches 1 to 5 years late,
as AD10 asks. A later launch meets a different part of the solar cycle.

- The app scales the orbit control by the change of drag in each window.
- It computes the disposal again from each end of life.
- The worst launch date is bold. Select a row for its full budget.
- It takes one or two minutes.

**Altitude trade** tells which orbit fits the tank. It does the launch
delays at more than one altitude. Type them in **Altitudes [km]**. Or
leave the field empty: the app then uses five altitudes, 50 km apart,
around the altitude of the spacecraft. For each altitude, it shows the worst launch
date, its propellant, and if that fits the tank.

- A Sun-synchronous orbit stays Sun-synchronous at each altitude.
- The lowest altitude that fits is bold. Select a row for its launch
  dates.
- The altitudes run in parallel. It takes approximately ten minutes.

From the command line: `spacemissionstudio budget <scenario>
--altitudes 400,450,500`.

### The orbital lifetime

The **End of Life** page tells when the spacecraft comes down:

1. Open the **End of Life** page (**Orbit › Lifetime and disposal**).
2. Choose the spacecraft.
3. Press **Estimate lifetime**.
   The page gives the re-entry date. It also tells if the orbit meets
   the 5-year rule and the 25-year guideline.
   The 5-year rule is that of the Zero Debris approach of ESA and of the
   FCC. The 25-year guideline is that of the IADC.

The options:

- **End of last run** starts from where a run ended, with the
  propellant that it left. Before you estimate, the page lists what it
  takes from the run. These are the time of the state, the mean perigee,
  apogee and inclination, and the propellant left. The tooltip of each item
  tells where it came from. The page says so when the scenario changed
  since that run.
- **Propellant at the start › Set to** uses your own value. The
  calculation records it as edited.
- Tick **Lower perigee to** to plan a deorbit burn with the orbit
  thruster. If there is not sufficient propellant, the page tells how
  low the perigee goes.
- **Drag coefficient** is 2.2 by default, the end-of-life value of ESA
  AD10. The templates fly at 3.0, its operations value.

When you change the scenario after an estimate, the page does not show
the estimate as current. A bar above it says that it was computed for an
earlier version of the scenario, the two rules show **not current**, and
**Export JSON...** is off. Press **Estimate lifetime** on the bar to
compute it again. When you undo back to the scenario of the estimate,
the bar goes. The re-entry casualty estimate below, **Design checks** and
the propellant budget do the same.

**Show calculation** opens how the app computed the lifetime in the
**Trace** panel. It gives the orbit, the mass, the ballistic
coefficient, the burn and each rule. **Export JSON...** writes the estimate, with its
options, rules, traces, decay curve and provenance, as
`spacemissionstudio lifetime --out` does.

The estimate takes seconds. It agrees with full simulations to
approximately 2 %. It uses the atmosphere of the scenario and real space
weather: the observed record, then the prediction of NASA MSFC. After
2041, the last solar cycle of the prediction repeats.

### Lifetime against altitude

The group **Lifetime against altitude** on the **End of Life** page
gives the lifetime at several altitudes in one step:

1. Type the **Altitudes [km]**, separated by commas (for example
   `400, 450, 500, 550`). An empty field gives five altitudes around
   that of the spacecraft, 50 km apart.
2. Keep **Keep Sun-synchronous** ticked to set the inclination again at
   each altitude, so that the orbit stays Sun-synchronous. It is ticked
   when the orbit is Sun-synchronous now.
3. Press **Sweep altitudes**.
   Each altitude takes a few seconds. The button shows **Cancel** while
   the sweep runs.

The table gives the inclination, the re-entry date, the lifetime and the
two rules at each altitude. The plot shows the lifetime against the
altitude, with the 5-year rule as a dashed line. An altitude that does
not come down within the look ahead is an open point. The sweep uses the
**Solar activity**, **Drag coefficient** and **Look ahead** of the page.
Each altitude starts from the start of the scenario, without a deorbit
burn.

The altitude is the semi-major axis less the equatorial
radius of the Earth. Pick a row and press `Ctrl+Shift+I` to see how its
lifetime was computed. When you change the scenario, the sweep shows as
not current, as the estimate does. `examples/altitude_lifetime_sweep.py`
does the same sweep in Python.

### Coverage and revisit

**Orbit › Coverage** shows how often the spacecraft of the last run see
each place on the Earth, and how long the place waits in between. It is
for runs around the Earth only.

1. Choose the **Spacecraft**: one, or all of them.
2. Choose the **Field of view**. It can be everything above the
   elevation, a cone straight down, a payload, or a part of the 3D model.
3. For a camera that needs daylight, tick **Sun at least**. A payload for
   sunlight has this limit already.
4. For a part of the Earth, give the **Latitude** and the **Longitude**.
5. In **Show**, choose what the colours of the map mean.

To see what an instrument of your own covers, add it on **Scenario ›
[Payloads](#payloads)** first, and run the scenario. It is then in the
list as, for example, **camera (payload)**. It looks where the attitude of
the run points it, with the sunlight, the elevation and the range that it
needs. A strip that is narrower than a cell shows as single places. Choose
smaller **Cells** to see it.

Pause over the map to read one place. The table gives the numbers by
latitude, and the sheet beside the map gives those of the whole region.
**Save CSV...** writes a row for each place.

The gaps depend on the length of the run. Run for some days, or for a
whole cycle of a repeating orbit. On the command line:
`spacemissionstudio coverage`. The method and its checks are in
[Coverage and revisit](docs/models/coverage.md).

### A TLE from a run

Ground station software and pass predictors often read a TLE only.
**Orbit › TLE from a run** makes one that stays close to the last run. It
is for runs around the Earth only.

1. Choose the **Spacecraft**.
2. In **Fit from** and **to**, give the part of the run to fit, in days.
   After a burn, start behind it.
3. Choose where the TLE has its **Epoch**. The end of the part suits a
   prediction.
4. Click **Copy** or **Save TLE...**.

The table gives how far the TLE is from the run, in the part fitted and
after it. SGP4 is a simple theory: expect some kilometres after some
days. On the command line: `spacemissionstudio make-tle`. The method and
its accuracy are in [A TLE from a run](docs/models/tle-from-a-run.md).

### How well the orbit can be known

A run gives the orbit exactly. A real mission knows its orbit from
measurements. **Orbit › Orbit knowledge** shows how well, for the last
run. It is for runs around the Earth only.

1. Choose the **Spacecraft** and the station that tracks it.
2. Tick what is measured, and give the noise of one measurement.
3. Tick **Stop after** to end the tracking. The rest of the run is a
   prediction.
4. Give what is known at the start, and how good the orbit model is.

The chart and the table give three standard deviations of the position.
**Save CSV...** writes one standard deviation at each step.

The numbers are an estimate of what is possible, from noise and geometry.
They are not an orbit determination. On the command line:
`spacemissionstudio orbit-knowledge`. The method, its sources and its
limits are in [Orbit knowledge](docs/models/orbit-knowledge.md).

### The radiation belts

**Orbit › Radiation belts** shows how many trapped protons and electrons
the spacecraft meets along the last run. It uses the maps AP8 and AE8 of
NASA. It is for runs around the Earth only.

1. Run the mission for at least one day. An orbit meets all the
   longitudes in about a day. A note tells you when the run is shorter.
2. Open **Orbit › Radiation belts**. The app reads the maps along the
   orbit. This takes some seconds.
3. Choose the **Particle**, and the energy at **Above**.

The tab **Flux** has three parts:

- **The map** shows the flux of all the particles above the energy, at
  the mean altitude of the run, with the ground track. In a low orbit it
  shows the South Atlantic Anomaly.
- **The chart** shows the same flux along the orbit. Click in it to set
  the time cursor. The map then marks the position at that time.
- **The table** has a row for each energy. It gives the mean and the peak
  flux, the time with flux, and the fluence of the run and of a year.

The choices at the top:

- **Solar activity** is **Worst case** by default: the map with more flux
  for each particle. You can also choose the solar minimum or maximum.
- **Magnetic field** is **The maps' own** by default. It gives the right
  flux in low orbits, but the South Atlantic Anomaly is where it was in
  1960 or 1970. **The run's date** shows the anomaly where it is now, with
  too much flux in low orbits.

**Electrons need a download.** The licence of the electron maps does not
let the app contain them. Click **Get electron maps...**. The app shows
the source, the size and the licence, and asks. Without these maps, the
page works for protons and says that the electrons are missing.

The maps are averages, good to about a factor of 2. They have no storms
and no solar particles.

The tab **Dose** gives the dose of these particles behind an aluminium
shield:

- **Dose in** is the material that takes up the dose. The default is
  silicon, for electronics.
- **Shield shape** is **Centre of a solid sphere** by default. It gives
  the most dose: the particles come from all directions through the same
  thickness. With the two slabs, they come from one side only.
- **Aluminium** is the thickness of the shield, from 0.05 to 100 mm. You
  can also click in the chart to set it.
- **Mission** is the number of years. The dose of each year is the same.

The values at the top are for the selected thickness. The chart and the
table show the dose behind each thickness. The dose of the protons, the
electrons and the X-rays are apart. The X-rays come from the electrons
that stop in the shield.

![The tab Dose of the radiation belts for template 22: the dose of the protons behind 2 mm of aluminium in a year, the chart of the dose against the thickness and the table; the electrons are missing until their maps are downloaded](docs/images/radiation_dose.png)

**The dose is of the trapped particles only.** Solar particle events and
cosmic rays are not in it. In high and polar orbits they can add a large
part. **Without the electron maps there is no total dose**, because the
electrons are most of the dose behind a thin shield in many orbits. The
notes under the table say what the estimate leaves out.

**Save...** and **Save dose...** write the record with the choices, the
maps, the results and the provenance. On the command line, `spacemissionstudio
radiation-belts` and `spacemissionstudio radiation-dose` do the same. The
methods are in [Trapped radiation belts](docs/models/trapped-radiation.md) and
[Radiation dose behind a shield](docs/models/radiation-dose.md).

## 16. Flight software and software in the loop

### Exporting the flight software

The **Software** area on the navigation rail (`Ctrl+9`) holds the
flight software. Its list at the left has five pages:

| Page | What it holds |
|---|---|
| **Projects** | A card for each spacecraft: the export of its flight software and its state |
| **Firmware** | The scenario's firmware projects: their files, builds, test cases and reports |
| **SIL runs** | The SIL runs of this session, newest first, and the comparison of the run that you pick |
| **SIL criteria** | What the SIL runs are judged on, their faults and the commands to the program |
| **Modules and modes** | The modules that you add to a spacecraft's flight software, and its further pointing modes |

The **Projects** page writes
the attitude flight software of a spacecraft as a standalone C project.
In a terminal, `spacemissionstudio export-fsw` does the same. The project
has the Basilisk C modules that the simulation runs, with each parameter
that the scenario gives them. You can build it without Python or
Basilisk.

1. Prepare and check the spacecraft as usual (pointing mode, gains,
   actuators).
2. On **Software › Projects**, press **Export...** on its card.
3. Choose an empty folder.
4. Press **Build** on its card (`Ctrl+B`).
   The app builds `fsw_host` and `fsw_adapter_host` with the compiler of
   **Settings › Firmware**. The card then names the programs, the
   compiler and the time. It lists each warning or error with its file
   and line. **Run** in SIL mode then finds `fsw_host` by
   itself. Or build and test the project in a terminal:

   ```sh
   cmake -S <folder> -B <folder>/build
   cmake --build <folder>/build
   ctest --test-dir <folder>/build
   ```

**Build in the app.** The build reads a copy of the folder, so a file
that you save during the build does not change it. It compiles each
`.c` file of `basilisk/`, `generated/` and `adapter/`, and puts the
programs in the data folder of the app, not in the export. A second
**Build** with the same files and compiler uses the same programs again.
**Cancel Build** stops the build.

Each build writes a record, `build.json`, with the compiler, each
command line, the warnings and a SHA-256 of each file and program. The
**Run** page takes the program from that record. A file that you add to
`adapter/` is built too. For a library of your own, use CMake.

The export records a short run of the scenario (200 flight-software
steps) and writes these files:

| In the folder | What it is |
|---|---|
| `basilisk/` | The Basilisk 2.13.0 sources of the modules, unchanged, with Basilisk's ISC licence |
| `generated/fsw_config.c` | Every module parameter and fixed configuration message, each with the scenario field and GUI control it comes from |
| `generated/fsw_scheduler.c` | `fsw_init`, `fsw_reset` and `fsw_step`: the modules in the simulation's order, at its step |
| `host/fsw_host.c` | `fsw_host info` lists the ports; `fsw_host replay` runs a recorded input trace; `fsw_host sil` runs it in the loop |
| `adapter/` | A template in C that puts flight software of your own behind the same ports (`ADAPTER_GUIDE.md`) |
| `python/` | The same in Python: `fsw_starter.py` is the file to edit, and it needs no build |
| `cpp/` | The same in C++: `fsw_starter.cpp` is the file to edit |
| `SIL_CONTRACT.md` | How the tool and a flight-software program talk in the loop |
| `tests/` | One unit test per module and a replay of the recorded run |
| `ICD.md` | Every input, output, telemetry and configuration message: fields, units, producer, consumers, rate |
| `icd.json` | The same interfaces as data, for scripts |
| `icd.xtce.xml` | Each input, output and telemetry message as a CCSDS packet in XTCE 1.2, for ground software such as Yamcs |
| `TRACEABILITY.md` | GUI parameter, scenario field, symbol and line in `fsw_config.c`, Basilisk source file |
| `manifest.json` | The configuration hash, the Basilisk revision, a SHA-256 of every file |

`ctest` checks each module alone against what it computed at the first
step of the recorded run. It checks the full flight software against
each step. On Linux with GCC and Clang, the exports of all templates
give the same results as the simulation.

**Staying in step.** The scenario remembers each export. Save the
scenario to keep this record: until you save, the card says "Not saved".
The card then shows a badge:

| Badge | Meaning |
|---|---|
| Up to date | The export matches the scenario's flight-software settings |
| Stale | A setting changed since; the card names which (gains, pointing, actuators, inertia, sun sensors, the dynamics step) |
| Changed on disk | A file in the folder differs from the export |
| Folder missing | The folder or its `manifest.json` is gone |

The orbit, the duration, other spacecraft and star trackers do not make
an export stale: the flight software does not use them.
`spacemissionstudio fsw-status <scenario>` reports the same.

**What can be exported.** The attitude modules:

- inertial, Hill, velocity, Sun-safe and location pointing;
- tracking error and MRP feedback;
- reaction wheel, thruster and torque-rod command mapping;
- momentum dumping and magnetic momentum management;
- sun-heading estimation from sun sensors.

The app refuses these, with the reason: comms pointing (its mode switch
is Python), the detumble (Python too), and a spacecraft without attitude
flight software. Station
keeping, phasing, formation control and the data-handling gate run in
Python in the tool. The ICD lists them as not exported.

### Choosing modules and pointing modes

**Software › Modules and modes** adds modules of Basilisk's flight
software to a spacecraft, and further pointing modes. The spacecraft needs
an **FSW mode** first. A spacecraft without modules or modes flies as
before.

To add modules:

1. Pick the spacecraft at the top.
2. In **Modules, in the order they run**, select **Add module**.
3. Pick the module, and type its values as `K1=0.04, omega_max=0.01`. The
   text under the table lists the values, with their units.
4. Select **Apply**.

A module reads the newest message that it needs from the modules before
it. If a module has no such message, Apply says which module to add. For
example, `mrpSteering` needs `rateServoFullNonlinear` after it.

To choose only the controller, use the **Controller** group on the
**Attitude** page: it has a field for each value
([Choosing and testing a controller](#choosing-and-testing-a-controller)).
Both pages edit the same modules.

To change the pointing mode during the run:

1. In **Further pointing modes**, add a mode. Give it a name, a pointing
   mode and its settings, such as `sHatBdyCmd=1 0 0`.
2. In **Changes of mode**, add a change. Pick the two modes, the signal,
   the limit and the time that the signal must stay past it.
3. Select **Apply**.

![Software › Modules and modes for template 07: a steering law with its rate servo, a safe mode that points at the Sun, and the change to it when the body rate stays above 2 deg/s for 30 s](docs/images/modules_and_modes.png)

The spacecraft's own mode is called `nominal`, and `any` is every mode.
The order of the changes counts: the run makes the first one that applies.
The **Timeline** shows each time that a further mode is in force.

The C export and SIL take the modules. They do not take further pointing
modes, because the app switches these in Python. The method and each
module's values are in
[A spacecraft's own modules and pointing modes](docs/models/flight-software-and-navigation.md#a-spacecrafts-own-modules-and-pointing-modes).

### Detumbling after separation

A spacecraft can start the run tumbling, as after separation from the
launcher. The **Detumble** group in the spacecraft's **Attitude** section
takes out that rate with the torque rods first. Then the reaction wheels
and the pointing mode take over.

- **End below rate** is the body rate at which the detumble ends.
- **Hold time** is how long the rate must stay below it.
- **Gain** is the gain of the B-dot law. At its lowest value, the field
  shows **Published gain**: the run computes it from the orbit and the
  inertia.

While the detumble runs, the wheels get no torque. The spacecraft needs
torque rods, reaction wheels and a pointing **FSW mode**. The central body
must be Earth, Mercury or Jupiter.

**Results** shows `<name>.detumble.active`, the body rate and the dipole.
If the rate never stays below the limit, the run gives a warning. The C
export and SIL do not take a spacecraft with a detumble, because the app
runs it in Python. The law, the gain and its limits are in
[B-dot detumble](docs/models/detumble.md).

### Arms and booms

A spacecraft can carry segments that turn or slide during the run. Each
move acts back on the body. Use the tables under **Arms and booms** on
the spacecraft's **Mass and drag** page. There is one table for hinged
segments and one for sliding segments.

1. Select **Add** for each segment, from the body outward.
2. In **Attached to**, type the name of the segment that carries it. Leave
   it empty for a segment on the body.
3. Give its mass, its joint and its center of mass. All positions are in
   the body frame, with every joint at zero.
4. In **Inertia**, type `Ixx, Iyy, Izz`, or all nine numbers row by row.
5. In **Moves**, type when each move starts and where it goes. For
   example, `10: 30; 120: 0` goes to 30 deg at 10 s and back at 120 s.

The mass of the segments is a part of the dry mass. **Motor** says how
stiffly a joint follows its plan. A stiff motor needs a short dynamics
step. The checks name the step that works.

To make a folded solar array that opens, use a chain of hinged segments:

1. In **Start**, type the folded angle of each joint. In **Moves**, type
   when it opens and the open angle, for example `60: 0`.
2. In **Moved by**, select `spring` for a spring hinge or `motor` for a
   motor. A spring joint is locked until its move.
3. In **Latch**, type the frequency of the joint once it is open. With 0
   it does not latch.
4. In **Solar cells**, type the area, and in **Cells face** their
   direction when the array is open. They need a power system on the
   **Power** page.

**Results** shows the angle or the extension of each joint, its rate and
the torque or force of its motor. It also shows when a joint is released
and latches, and the power of its solar cells. The 3D views do not move the segments
yet. The method and its limits are in
[Arms and booms](docs/models/arms-and-booms.md).

### Docking and separation

Two spacecraft can be joined at their ports. They then move as one body.
They can start the run joined, or join when they meet. They can separate
during the run. Add a docking on the **Docking** page of the **Scenario**
area, under **Links**.

1. Select **Add**, and select the two spacecraft. Spacecraft 1 keeps its
   own orbit and attitude.
2. Type the position of the port of each spacecraft, in its body frame.
   Then type the direction out of the port (**axis**) and a direction
   across it (**up**). Joined, the two axes point at each other and the
   two up directions agree.
3. Keep **Joined at the start of the run** ticked to put spacecraft 2 on
   the port. Its own orbit and attitude then do not count. Clear it to
   let the ports join during the run. **Capture distance** and **Capture
   angle** say how near they must be.
4. To separate the two, tick **Separate during the run**. Type the time
   from the start of the run, and the speed that the push gives.

An arm can catch, hold and move a spacecraft. Give spacecraft 1 an arm on
its page **Arms and booms** first. Then set **Port 1 is on** to the segment
that has the port. Type the port in the body frame as it is with every
joint at zero, as you typed the segments. The arm lets go without a push.
When the motors are weak for what they carry, the **Problems** panel says so.

To let spacecraft 2 fly to the port by itself, tick **Guided approach**:

1. Clear **Joined at the start of the run**, and give spacecraft 2 a
   flight software mode.
2. Type the **Approach start**. Let spacecraft 1 come to rest in
   its attitude first.
3. Type the **Standoff**, where spacecraft 2 waits in front of
   the port, and the speeds.
4. Type the **Largest force** that the spacecraft has.

Spacecraft 2 then turns its port to the other one, flies to the standoff
point, waits and closes in. When the ports join, its force ends and its
attitude control lets go. The force is ideal: it acts in every direction,
and no thrusters or tank stand behind it. The **Plots** catalog shows the
distance from the path, the force, the velocity change and the propellant.

**Port frequency** says how stiffly the port holds the pair. A stiff port
needs a short dynamics step. The checks name the step that works. Set one
of the two spacecraft to no attitude control, because two controls on one
body work against each other. With a guided approach, both keep theirs.

A docking needs a run with attitude, the integrator `rkf45` or `rkf78`,
and no mission sequence. The **Plots** catalog shows when the ports are
joined, the gap between them, and the force and the torque that they
carry. A run does not simulate contact: spacecraft that miss the port go
through each other. The method and its limits are in
[Docking and separation](docs/models/docking-and-separation.md).

### The ground link

The ground link sends the telemetry of a run to a ground tool while the run
goes on, for example to Yamcs. The ground tool can send commands to the run.
The link uses standards: CCSDS space packets over TCP or UDP, and an XTCE 1.2
file that describes them.

| Where | What it holds |
|---|---|
| **Run › Run**, **Ground link** | The link of the next runs: transport, port, commands, how long the run waits, and the files for the ground tool. It is off each time the app starts |
| **Run › Run**, **Ground link of this run** | While the run goes on: the state of the link, each packet with its values, and each command with its result |
| **Results › Ground Link** | After the run: the same tables, and **Repeat with these commands** |
| **Scenario › Ground link** | How often each packet goes out, and what the numbers of your flight software program's commands mean |

- The results are the same with the link and without it, until a command
  changes them. The run records each command. A run that repeats them gives
  the same results, bit for bit.
- The link uses this computer only (`127.0.0.1`).
- Monte Carlo batches, sweeps, solves and debug runs have no ground link.

[See a run in a ground tool](docs/user-manual/ground-link.md) has the steps.
[The ground link](docs/models/ground-link.md) describes the packets, the
commands and the limits.

### NASA cFS

A run can put the flight software of a spacecraft on the Software Bus of a
NASA cFS (core Flight System). You build and start the cFS on this computer.
Its apps get the messages of the flight software, and they can command it.

| Where | What it holds |
|---|---|
| **Run › Run**, **NASA cFS** | The link of the next runs: the ports of cFS, a test of the connection, and the files for the cFS. It is off each time the app starts |
| **Run › Run**, **cFS in this run** | While the run goes on: the state, each message with its values, each command with its result, the events of cFS, and **Send a command...** |
| **Results › cFS** | After the run: the same tables, the folder with its messages, and **Repeat without cFS** |
| **Scenario › NASA cFS** | How often each message goes, with which message ID, and how your cFS counts its time |

- **A run with cFS takes as long as its simulated time.** Use a short
  scenario, for example the template 56.
- The results are the same with cFS and without it, until a command changes
  them.
- **Repeat without cFS** runs again with the recorded messages, and gives the
  same results.
- **The cFS of the sample mission has no password and listens on each network
  of the computer.** Close its port in the firewall.
- The app has no code of cFS. cFS runs on Linux. On Windows it needs WSL, and
  we did not test that. No person has tried the guide below yet.

[Connect a run to NASA cFS](docs/user-manual/cfs.md) has the steps.
[cFS on the Software Bus](docs/models/cfs.md) describes the messages, the
commands, the time and the limits.

### Contact studies

A contact study shows how two spacecraft touch at the ports of a docking,
or how one spacecraft touches flat ground. It gives the force, the
rebound and whether the ports join. Studies are on the **Contact** page of
the **Scenario** area, under **Docking**.

A study is not a full run. Each spacecraft is one rigid body with its dry
mass. It has no reaction wheels, thrusters, magnetic rods, propellant,
moving arms or panels, flight software, drag or orbit. Each part of the
3D model is filled to its convex hull. A study changes nothing in the run.

1. Select **Add**. With a docking in the scenario, the study is about its
   ports. Else it is about the first spacecraft over ground. Change that
   with **Touches**.
2. Type the start: the distance, the offset, the speeds, the tilt and the
   rate. The tooltip of each field says from where it counts.
3. Type the **Stiffness** and the **Restitution** of the contact. Take
   them from a test or an analysis of the port. The largest force follows
   from the stiffness.
4. If only some parts can touch, type their names in **Parts of 1** and
   **Parts of 2**.
5. Select **Run study**. It takes some seconds. **Cancel** stops it.

The page shows the first touch, the largest force, the impulse and the
state at the end. The drawing shows one quantity over the time. Select
**First touch** to see the touch itself, which often lasts only some
milliseconds. **Save CSV...** writes every step. The command `contact`
runs a study without the window.

When the start or another part of the scenario changes, the numbers show
as "not current" until you run the study again. The method and its limits
are in [Contact studies](docs/models/contact.md).

### Running the flight software in the loop

A **Run** in **SIL** mode runs the scenario with the flight software of
one spacecraft in a separate program: software in the loop (SIL). On the
command line, `spacemissionstudio sil` does the same.

- At each step, the tool sends the program the inputs of the spacecraft
  and waits for its commands. It gives them to the wheels, thrusters or
  torque rods in the same step.
- **Results › 3D View** shows the run as usual.
- The modules of the spacecraft continue to run on the same inputs as
  the reference. So the app can compare each command with what they
  computed.

To run in the loop, do these steps:

1. Export the flight software and build it (above).
   The program is `<folder>/build/fsw_host`. For flight software of your
   own, use one of the three starters below.
2. Choose **SIL** in the run mode beside **Run** in the top bar.
   The **Run** page lists the spacecraft whose flight software the app
   can export. With none, it tells you that **Software › Projects**
   tells why.
3. If more than one spacecraft is in the list, choose one.
4. Keep the `fsw_host` of the export that the page finds, or choose
   another program.
   The page shows the SHA-256 of the program. It finds a new build
   when the `build` folder changes, and each time you open the page.
   **Kind** tells which program it is: the export's own `fsw_host`, one
   of its starters, or a program of your own.
5. Tick that you trust the program. It runs with the rights of your
   user.
6. Press **Run**.
   Until you choose and confirm the program, **Run** does not start.
   It tells why: not built yet, not a program, or not ticked.
   **Software › SIL runs** shows the same reason as "SIL run not
   started".
7. The run then goes as each other run: the progress in the status bar,
   the live plots, **Cancel**. At the end, **Software › SIL runs**
   shows the comparison. A line tells if the program came from the
   export of the spacecraft.

**Flight software of your own.** The export has a starter in three
languages. Each has the same ports, and each runs as generated, without
a command. `ADAPTER_GUIDE.md` in the export tells how to use them.

| Language | The file you edit | The program to choose |
|---|---|---|
| C | `adapter/fsw_adapter.c` | `fsw_adapter_host`. **Build** on the card builds it. |
| Python | `python/fsw_starter.py` | The same file. The app runs it with its own Python, which has NumPy. |
| C++ | `cpp/fsw_starter.cpp` | `fsw_cpp_host`. Build it with CMake and `-DFSW_BUILD_CPP=ON`. |

Copy the file you edit to a folder of your own before you export again:
a new export replaces it. A Python starter needs `sms_sil.py` and
`fsw_ports.py` of the export beside it. The SHA-256 on the **Run** page
is of the file you choose, not of the Python files it imports.

**A complete flight software in C.** The app can write one for your
spacecraft, for you to read and change. It has an attitude filter, a
detumble, a safe mode and Earth pointing. It needs a star tracker, an IMU
and three wheels. A program that you build in the app, this one
too, can also read the sensors of the spacecraft. An exported starter
cannot.

1. Open template **58** and save it, or use a scenario of your own with
   **New Firmware Test...** (below).
2. In **Software › Firmware**, on the tab **Source**, click **Create
   Starter Files**, then **Complete Flight Software in C**.
3. Click **Build**, then **Fly in SIL Mode...** and **Run**.

The code is an example for simulation, not qualified flight software.
[Write your flight software in C](docs/user-manual/flight-software-in-c.md)
has each step, for the template and for a new scenario.

![Software › SIL runs for template 58: the three criteria passed, and on the tab Residuals the mode of the C code over the run](docs/images/flight_software_in_c_run.png)

**Remembered choices.** When a SIL run starts, the app keeps its
program, link, step deadline, step timeout, **Stop above** and
**Start through**. It
keeps them for that scenario and spacecraft, in the settings of the app,
not in the scenario file. The next time, the form starts from them. You
tick the trust box again each time.

**Follow a run.** While a SIL run goes, **Software › SIL runs**
follows it. It shows the step, the simulated time and the largest
residual so far, with its signal and the time. Its plots show the
residuals and the commands so far, at the sample times of the report.

**Stop above** on the form ends the run at the first residual larger
than that value. Keep **Never (run to the end)** to run every step. A
stopped run fails like a crash: the reason names the signal, the step
and its inputs. The comparison and **Save report...** keep the steps run
before the stop. The app keeps **Stop above** with the other choices.

**SIL runs** lists each SIL run of this session: when it ended, the
spacecraft, the outcome and the steps. Pick a row to see the
comparison of that run again. **Prepare a SIL run** chooses **SIL**
beside **Run** and opens **Run › Run**.

**After a rebuild.** **Run** reads the program again. If it changed
after you ticked the box, the page says "Rebuilt". It shows the time of
the new file and its new SHA-256, and clears the box. Tick it again for
the new build, then press **Run**.

| In the comparison | What it is |
|---|---|
| Steps, Dropped steps | Steps run; steps whose answer missed the deadline |
| Max \|residual\| | The largest difference between the program's and the modules' values (external - reference), over every signal and step, with that signal's unit; the signal's name is on the line under it: the signals' units differ |
| Round trip p99, Jitter (p99 - p50) | The time from sending a step to its answer on this computer: 99th percentile, and p99 minus the median |
| Flight-software step | The program's own time per step, as it reports it |
| Signals | Every output and telemetry value: largest and RMS residual, when, the reference's size, steps not written, and its **Unit**, as Basilisk's message header writes it ("-" where it gives none). A signal that the app knows has a name in words ("Commanded torque, body x"); its message name (`mrpFeedback_cmdTorqueOutMsg.torqueRequestBody[0]`) is in its tooltip. **Ctrl+C** copies the selected rows with both names |
| Residuals | The residuals over time, one plot per message, in the plot group **Flight software** |
| Timing | The host round trip and the program's own step time: mean, p50, p99, maximum and jitter (p99 - p50), in microseconds, with a histogram of the round trips. These are times on this computer, not on the flight computer. A maximum far above the p99 is mostly the host that paused. The saved report keeps `jitter_s` as the standard deviation |
| Program output | What the program printed |

**Save report...** writes the full report (JSON) and the sampled
residuals (CSV). From the command line:

```sh
spacemissionstudio sil scenario.json --spacecraft sat-1 --binary <folder>/build/fsw_host \
    --report sil.json --max-error 1e-9
```

With `--max-error`, the exit status is 5 when a residual is larger, or
when the program never wrote a command. Use it as a check in CI. When
the program wrote no command at all, the summary says "no output written
by the flight software", not a residual of 0.

**Judge the run against your requirements.** A scenario can hold
requirement criteria for a spacecraft's SIL runs, in the `sil` list of
its `firmware` section. **Software › SIL criteria** edits them: pick the
spacecraft, add criteria and faults, then click **Apply**. Each
criterion is a metric of a signal, a comparison and a limit. An example: "after 300 s, the pointing error
stays at most 0.5 deg":

```json
"firmware": {"version": 1, "sil": [{"spacecraft": "sat-1", "requirement": "ATT-REQ-3",
  "criteria": [{"metric": "max", "signal": "pointing_error_deg", "comparator": "<=",
                "limit": 0.5, "unit": "deg", "window": [300, 3600]}]}]}
```

| Signal | What it is |
|---|---|
| `pointing_error_deg` | The attitude error angle, from the guidance message of the run flown |
| `rate_error_deg_s` | The size of the body rate error |
| `wheel_speed_rad_s` | The largest wheel speed |
| `wheel_speed_fraction` | The largest wheel speed as a fraction of that wheel's limit: 1 is saturated |
| `wheel_momentum_Nms` | The size of the wheels' total angular momentum |
| `control_torque_Nm` | The size of the commanded torque |

The metrics are those of the firmware test cases that need no command:
`rise_time`, `overshoot`, `settling_time`, `max_abs`, `min`, `max`,
`mean`, `change`, `longest_near_zero` and `sign_changes_rate`. The
window is in seconds from the scenario's start. A verdict table then
stands above the residuals on the comparison page. The `sil` summary
lists the same verdicts, and the report keeps them under `criteria`.
When a criterion fails or has no value, `sil` exits with status 5.

**Test the program against faults.** The same entry can hold `faults`:
faults at the boundary between the simulation and the program, each on
a schedule. No plant model is needed.

```json
"faults": [{"kind": "bias", "signal": "simpleNav_attOutMsg.omega_BN_B[0]", "value": 0.001,
            "start_s": 30},
           {"kind": "dropped_step", "start_s": 100, "end_s": 110}]
```

| Kind | What the program gets |
|---|---|
| `frozen` | The input keeps its value at the fault's start |
| `dropped` | The input port arrives as not written |
| `bias` | `value` added to the field |
| `noise` | Gaussian noise with a 1-sigma of `value`; `seed` makes it repeat |
| `delay` | The input as it was `steps` program steps before |
| `dropped_step` | No step at all: the plant keeps the last commands |
| `stuck_command` | The program answers, but the plant gets the command it had at the fault's start |

`signal` names a port, a field (`port.field`) or one element
(`port.field[0]`); a stuck command names an output port. The fault acts
from `start_s` to `end_s` (to the end without one). The built-in modules
still get the true inputs, so the residuals show what each fault
changed. A run with faults says so in its warnings. The report lists
each fault with the steps it acted under `faults`.

**Command the program during the run.** The same entry can hold
`commands`, such as a mode change in the middle of a manoeuvre.
**Software › SIL criteria** edits them, in the table **Commands to the
program**. In the file:

```json
"commands": [{"time_s": 600, "name": "set_mode", "arguments": [2]},
             {"time_s": 900, "name": "set_gain", "arguments": [0.4, 12]}]
```

The program gets each command right before its first step at or after
`time_s`. It must declare the commands it takes: a call in C or C++, a
class attribute in Python. The section "Commands and events" of the
export's `ADAPTER_GUIDE.md` shows each. A run with an unknown command,
or with the wrong number of arguments, stops before its first step.

The program can refuse a command and give the reason, which does not
stop the run. The program can also report events, such as a mode change
or a limit passed.

After the run, the comparison's tab **Commands and events** lists both
in the order of time. The `sil` summary prints them, and the report
keeps them under `commands` and `events`. **Replay Offline** sends the
commands of the recorded run again.

An export's own program takes no commands. Its run leaves them out and
says so in a warning.

**Write your own checks in Python.** A test file holds functions named
`test_<name>(sil)`. `sil --tests FILE` runs the scenario once and calls
each function with the run. The run's checks read its signals by name:
the criteria signals above, each result column as
`result:<series>.<column>` and each residual as `residual:<signal>`.

```python
def test_the_error_settles(sil):
    t = sil.await_signal("pointing_error_deg", "<=", 0.5, within_s=600)
    sil.assert_signal("pointing_error_deg", "<=", 0.5, after_s=t)

def test_the_wheels_stay_below_their_limit(sil):
    sil.assert_signal("wheel_speed_fraction", "<", 0.9)
```

`assert_signal` checks every sample of a window (`mode="always"`), one
sample (`"eventually"`) or the last (`"final"`). `await_signal` gives
the first time a condition holds. `await_event("mode_changed",
within_s=700)` gives the first time the program reported an event, and
`assert_no_event(severity="error")` checks that it reported none. A
failed check names the time and the value. Running a test file runs its code, so run only files you trust.

In the app, choose the file under Checks on the SIL form, then tick
that you trust it. After the run, the comparison lists each check's
verdict under the criteria. The form remembers the file but not the
tick.

`--junit PATH` writes the criteria, `--max-error` and each test as
JUnit XML, which CI systems show as test results. `--summary-md PATH`
writes the same as a Markdown table. `fil test` takes both options too.
With pytest, add `pytest_plugins = ["spacemissionstudio.sil.pytest_plugin"]`
to a `conftest.py`. The fixture `sil_run(scenario, spacecraft, binary,
until_s)` then gives the same run object.

**Watch your own values.** Call `fsw_debug("name", value)` in the
flight software to watch a value of your own, such as a filter state.
The harness prints it with the step's time. The comparison's Residuals
tab then plots each name as `Debug value <name>`.

The summary
lists the names, and the `--report` JSON keeps the values under
`debug`. The answers and residuals do not change. Names keep letters,
digits, `_` and `.`, and other characters become `_`.

When a run fails, `sil` still writes the `--report` and
`--residuals-csv` files, for the steps run before the failure. The
report then has `"completed": false`, and its first warning gives the
reason. The error names a crash by its signal or exception, such as
"segmentation fault (SIGSEGV, signal 11)" or "access violation
(0xC0000005)". It gives the time and the step ("at t = 30 s, step 31").
It lists the inputs of that step and the file with the program's whole
output.

**Fly several spacecraft with programs.** One run can hold the program
of more than one spacecraft. Each spacecraft has its own program, and its
own link to the simulation. All programs step together.

1. On **Run › Run**, choose the first spacecraft and its program as
   above.
2. At **Also fly**, tick each other spacecraft.
3. Choose its program. The list starts from its export or its last
   program.
4. Tick that you trust it. Each program has its own box.
5. Press **Run**.

**Software › SIL runs** then lists one run for each spacecraft, with its
own comparison and criteria. The link, the step deadline and the step
timeout are the same for all. When one program fails, the whole run
fails, and the reason names the spacecraft. On the command line:

```sh
spacemissionstudio sil scenario.json --spacecraft sat-1 --binary a/fsw_host \
    --also sat-2=b/fsw_host --report sil.json
```

**Fly each case of a Monte Carlo batch with your program.** This shows if
your program holds over the spread of masses, orbits and errors.

1. Prepare the batch ([chapter 11](#11-monte-carlo-running-many-variations-at-once)).
2. Beside **Run**, choose **SIL**. Choose the program and tick that you
   trust it.
3. Beside **Run**, choose **Monte Carlo**.
4. Tick **Fly every case with your flight software in the loop**.
5. Press **Run**.

Each case starts the program again, and ends it. The batch changes the
simulated world only: the program keeps the settings you built it with.
The outcomes of the **Monte Carlo** view then have these values too, for
each spacecraft with a program:

| Outcome | What it is |
|---|---|
| `sil_largest_residual` | The largest difference between the program's and the modules' values |
| `sil_dropped_steps` | The steps whose answer missed the deadline |
| `sil_<metric>_<signal>` | The value of each requirement criterion of the scenario's `firmware.sil` entry |
| `sil_failed_criteria` | How many criteria failed in this case; 0 is a pass |

A case whose program fails is a failed case, and the batch goes on. The
file `run<N>.flight-software.txt` in the archive folder says why, with
the last output of the program. **Run this case** flies the case again
with the program that the SIL form has now.

A batch flies as fast as the programs answer, so debug mode, a wrapper
and a pace are off. A batch does not record its steps: **Replay
Offline** needs **Run this case**. Faults and commands of the scenario
act in each case. A scenario with a Mission Sequence cannot fly this
way. From the command line:

```sh
spacemissionstudio monte-carlo scenario.json --archive-dir mc \
    --sil sat-1=<folder>/build/fsw_host
spacemissionstudio monte-carlo scenario.json --archive-dir mc --case 7 \
    --sil sat-1=<folder>/build/fsw_host --out-dir case7
```

The batch exits with status 5 when a criterion failed in a case.

**Pace the run.** A SIL run goes as fast as the program answers. With
`--pace 1` (Pace on the form), each step waits for its time on this
computer's clock, so the run takes as long as the flight. `--pace 2`
runs twice as fast. A program that cannot keep up falls behind but
skips no step. The summary and the report (`pacing`) say how many steps
were late and by how much.

**Watch the run in ground software.** The run can send its messages live
to a telemetry tool on this computer, such as Yamcs or COSMOS.
They go out as CCSDS space packets over UDP, one packet for each input,
output and telemetry message. `icd.xtce.xml` of the export describes the
packets, so the tool needs no other definition.

1. Load `icd.xtce.xml` in the telemetry tool, and let it listen on a UDP
   port, such as 10015.
2. On **Run › Run**, set **Telemetry to UDP port** to the same port.
3. Set how often to send: **every 1 s** is one set of packets for each
   simulated second.
4. Set **Pace** to 1 to watch the run at its real speed.
5. Press **Run**.

The packets go to this computer only (127.0.0.1), and nothing comes back.
Without a tool that listens, the packets are lost and the run stays the
same. The outputs in the packets are those of your program, not of the
modules. In a run with several programs, each other spacecraft has the
next port: 10016 for the second. The summary and the report
(`telemetry_link`) say how many packets the run sent. On the command
line: `--telemetry-port 10015 --telemetry-interval 1`.

The packets are tested with a reader that knows the XTCE file only. They
are not tested with the telemetry tools themselves.
[The ground link](#the-ground-link) sends more, takes commands, and is tested
with Yamcs and AIT-Core.

**Debug the program.** `--debug` removes the handshake and step time
limits and the deadline, so the program can stop at a breakpoint for as
long as you need. It prints the process ID and a command to attach a
debugger (`gdb -p <pid>` on Linux, `lldb -p <pid>` on macOS, one of the
two on Windows). In a terminal, it waits for
Enter before the run starts. `--wrapper "gdb --args"` (or `"lldb --"`,
`"valgrind"`) starts the program through that command, in your terminal.
Debug mode cannot use `--deadline-ms`, and its timing is not
representative.

**Replay offline.** The app records each SIL run, also a failed one. It
keeps the newest 10 runs in `~/.spacemissionstudio/sil-runs`. A run
folder holds `inputs.trace`, `outputs.trace`, `reference.trace`,
`report.json` and `fsw.log`. The trace files use the format of the
export's own replay traces.

The tab **Program output** of the comparison names the folder. Press
**Replay Offline** to run the recorded steps again, without the
simulation. The program then compares its answers with those of the
run. The panel tells you if they are the same. **Copy Replay Command**
copies the command, to run it in a terminal or under a debugger:

```sh
gdb --args <folder>/build/fsw_host replay inputs.trace replayed.trace --expect outputs.trace
```

Replay with `--expect reference.trace` to compare with the modules of
the simulation. A program that changed after the run is not replayed.
From the command line, `sil --trace-dir DIR` records a run in `DIR`.

**Options.**

| Option | What it does |
|---|---|
| **Step deadline** (off by default) | A late answer counts as a dropped step, and the previous commands stay |
| **Step timeout** (10 s) | The run stops when the program does not answer |
| **Stop above** (never) | The run stops at the first residual larger than this value; the comparison keeps the steps before it |
| **Telemetry to UDP port** (off) | The run sends its messages as CCSDS packets to ground software on this computer |
| **Debug mode** (off) | No time limits, so the program can stop at a breakpoint. The progress strip gives its process ID and the command to attach a debugger |
| **Start through** (debug mode only) | A command to start the program with, such as `xterm -e gdb --args` (a debugger in its own window) or `valgrind` |

When a run fails, the comparison shows the step that it stopped at. The
tab **Last inputs** lists what the program received at that step. The
tab **Program output** says where its whole output is kept.

On Linux, the link is a Unix-domain socket that only you can open. On
Windows, it is TCP on 127.0.0.1.

**It stops, with the reason,** in these cases:

- the program uses another contract version, or runs at another step;
- the program has other ports or payload layouts than the spacecraft
  (the app names each difference);
- the program exits, closes the link or reports an error;
- the timeout comes.

An export older than the settings of the scenario still runs, with a
"stale export" warning. Its residuals then show what the changed
settings do.

**Results.** On Linux, the exported `fsw_host` in the loop gives the
same results as the normal run, bit for bit, with zero residuals. The
attitude templates of the test were 06, 12 and 13. On the test computer,
one step took 0.17 to 0.19 ms on average, there and back. SIL does not
run the Mission Sequence: the scenario runs its set duration.

The limits:

- The navigation inputs are what the `simpleNav` of the simulation
  gives. This is the true state, or the true state with the navigation
  error of the spacecraft ([Navigation error](#navigation-error)).
- There is one rate group. Its rate is the dynamics step, or **Flight
  software every [s]** when you set it ([Environment](#environment)).
- The payloads are in the byte order of the host.

### Choosing and testing a controller

The pointing mode says where the spacecraft points. The controller says
how it gets there: it turns the attitude error into a torque. The
**Controller** group on the spacecraft's **Attitude** page offers these:

| Controller | Use it |
|---|---|
| **MRP feedback (standard)** | For most spacecraft. Its gains are below the group |
| **MRP feedback without an integral term** | For a comparison with a simple law |
| **Steering law (MRP) with a rate servo** | When the turn rate has a limit, for example for a star tracker |
| **Steering law (shortest turn) with a rate servo** | The same, along the shortest turn to the target |
| **Your own design** | For gains, filters and matrices of your own ([Designing your own controller](#designing-your-own-controller)) |

You can also write the law yourself, in C ([Writing your own control law
in C](#writing-your-own-control-law-in-c)).

To choose one:

1. Give the spacecraft an **FSW mode**. The modes for spin and for
   momentum bias have a controller of their own.
2. Pick the **Controller**. The group shows its values. A value without a
   tick has its default; a gain then follows the inertia.
3. Tick a value to type your own. The table under the values shows the
   natural frequency, the damping, the settling time and the overshoot.
4. Optionally, tick **Low-pass filter on the torque** and give its cut-off
   frequency. A filter takes out sensor noise and slows the loop.

To test it:

1. Go to **Attitude › Controller test** (`Ctrl+Shift+3`).
2. Give the **Turn**: how far from its target the spacecraft starts. The
   error is settled when it stays below **Settled within**.
3. Tick the controllers to compare yours with.
4. Click **Run the test**. **Cancel** stops after the run under way.

![Attitude › Controller test for template 57: the attitude error of the steering law and of the standard controller over time, and a row for each with its settling time, overshoot, final error, largest torque, rate and wheel speed](docs/images/controller_test.png)

Each controller flies a run of its own, with the actuators, the sensors
and the disturbances of the scenario. The chart shows the attitude error
over time. The table has the settling time, the overshoot, the final error
and the largest torque, body rate and wheel speed. "Not settled" means
that the error was above the limit in the last tenth of the run.

**Use this controller** puts the controller of the row that you pick into
the spacecraft, with its default values. **Undo** takes it back. **Save...**
writes the record. The command `controller-test` does the same. Template
**57** has a steering law
([the method and its limits](docs/models/flight-software-and-navigation.md#the-controller-test)).

### Designing your own controller

You can design the law yourself, without code. The app runs it in the
simulation as compiled C, and the flight software export has the same C
file. The installers bring what it needs. An install from source must
build it first (`cpp/README.md`).

1. On the **Attitude** page, pick **Your own design** as the
   **Controller**. It starts with gains that act as the controller did
   before.
2. Pick the **Law**:
   - **Gains for each axis**: an angle gain, a rate gain and an integral
     gain about x, y and z. **Calculate the gains** works them out from a
     frequency, a damping and an integral time.
   - **Gain matrix**: 3 rows of 6 numbers, or of 9 with the integrals.
     This is what an LQR design gives. Paste it from MATLAB, Python or a
     spreadsheet.
   - **State space**: the matrices A, B, C and D of a controller with
     states, for example an H-infinity design.
3. Optionally, click **Add filter**. The kinds are a low-pass filter of
   first or second order, a notch and a lead-lag. A notch takes out the
   frequency of a flexible part.
4. Optionally, set the **Limits**: the largest torque, a deadband, and a
   known outside torque that the law takes out.

![The Controller group with Your own design: gains for each axis, a low-pass filter, the limits, and the crossover, the margins, the settling time and the overshoot about each axis](docs/images/controller_design.png)

**What your design gives** shows the margins, the settling time and the
overshoot at once, while you type. A warning shows when the loop is not
stable or a margin is small. It also shows when a filter is too fast for
the flight software's step.

The torque is minus the gains times the errors, in the body frame. The
errors are the rotation vector from the target to the body, in rad, and
the rate error, in rad/s. So a stable design has positive gains.

Then test it. **Controller test** flies a turn with it, and compares it
with the other controllers. **Control margins** draws its frequency
response. If the torque becomes something that is not a number, the run
stops and says so
([the law and its limits](docs/models/flight-software-and-navigation.md#a-controller-of-your-own)).

### Writing your own control law in C

You can write any law you like as one C file. The app keeps the pointing
mode, the sensors and the commands to the wheels or thrusters. You need a
C compiler: **Settings › Firmware** shows the one that the app found.

1. Save the scenario. Go to **Attitude › Controller test** and click
   **Control law in C...**.
2. Click **Create Starter Files**, then **Next** until the review. Read it
   and click **Create**. The folder `control_law` beside your scenario now
   has `control_law.c`, `control_law.h` and a read-me file.
3. On **Controller test**, the new law has a tick under **Your programs**.
   Click **Run the test**. The first test should look like your own
   controller, because the starter has its gains.
4. Change `control_law.c` in your editor and save it. Click **Run the
   test** again. The app builds the file each time.

![Attitude › Controller test with a control law in C: its attitude error over time beside the spacecraft's own controller and a steering law, and a row for each with the measured values](docs/images/controller_test_own_law.png)

You write two functions. `control_law_init` gets the step, the inertia
and the wheels. `control_law_step` gets the attitude error, the rates, the
wheel speeds and the time, and gives the torque on the body in N·m. The
file `control_law.h` explains each value with its unit.

A mistake shows in the table of the test. A file that does not build
gives the line and the reason. A torque that is not a number stops the
run.

To fly the whole mission, open **Software › Firmware** and click
**Build**. Then click **Fly in SIL Mode...**, tick your agreement and
click **Run**. The normal **Run** still uses the controller of the
**Attitude** page. The pointing mode and its settings go into the program
when you build it, so build again after you change them.

Your code runs in its own process on your computer, with your rights.
Build only code that you trust. The starter file is yours to use without
conditions and without any warranty
([how it fits in](docs/models/flight-software-and-navigation.md#a-control-law-in-c)).

### Control margins

K and P do not say how fast or how damped the attitude loop is. The
**Attitude** page of the spacecraft shows what the gains give
about each body axis, under **Control gains**. It shows the natural
frequency, the damping ratio, the settling time and the overshoot. A
warning shows when the loop is too fast for the integration time step,
or barely damped.

#### Gains from bandwidth and damping

You can also go the other way. Give the bandwidth and the damping that
you want. The app then works out K and P from the inertia of the
spacecraft. Do these steps:

1. Open the **Attitude** page of the spacecraft.
2. Turn on **Gains from bandwidth and damping**. The fields start at what
   the gains in force give, so nothing changes yet.
3. Type the **Bandwidth** (the natural frequency of the loop, in Hz) and
   the **Damping ratio**. 1 settles without overshoot; 0.7 overshoots by
   about 5 % and settles sooner.
4. Pick the moment of inertia to design on in **Design on**. K and P are
   the same about every axis. The default is the **Largest moment of
   inertia**. Then every axis gets at least your bandwidth and damping.
   The axes with a smaller moment are faster and better damped.

K and P below then follow the design and cannot be typed. They follow
the inertia too: when you change a moment of inertia on the page, K and
P change with it. The scenario keeps the design and K and P. The run
applies K and P, so a design changes no result by itself. The gains are
K = 4 I w_n² and P = 2 ζ I w_n, with w_n the bandwidth in rad/s.

The gains can stop matching the design, for example when the 3D model
changes the inertia. Then the page keeps the stored gains and shows a
warning with **Apply design**. The checks while you edit show
the same warning (rule `attitude.design_stale`). Turn the design off to
type K and P again; the file then keeps no design. **Attitude › Control
margins** shows the design under **Gains designed for**.

To find the gain margin and the delay margin of the loop, do these steps:

1. Go to **Attitude › Control margins** (`Ctrl+Shift+3`).
2. Pick the spacecraft. The read-out and the predicted margins show at
   once.
3. Optionally, change the range of the gains to try (**Gains from** and
   **to**).
4. Click **Run the test**. **Cancel** stops after the run under way.

The test runs the scenario again many times, shortened. It puts a gain
and then a delay between the controller and the actuators. It raises
each one until the attitude error no longer dies away.

The page shows the measured margins, the predicted delay margin and each
run. **Save...** writes the record. When you change the scenario, the
margins read "not current". The command `control-margins` does the same
([Flight software and navigation](docs/models/flight-software-and-navigation.md#control-margins-gain-and-delay)).

The page also draws the **Calculated frequency response of the open
loop**: the gain and the phase about each body axis, over the frequency.
It is there for each controller. A line that crosses 0 dB well before its
phase reaches -180° has a good margin.

To see what an uncertain inertia does to the margins, give the
percentage in **Inertia uncertain by** and click **Calculate the
spread**. The app calculates the loop for 100 inertias within that range
and shows the smallest margins. It makes no runs.

![Attitude › Control margins: the gain and the phase of the open loop about each body axis over the frequency, and the smallest margins over 100 inertias](docs/images/control_margins.png)

The disturbance torques also size the actuators, in **Attitude ›
Actuator sizing**. The secular torque and the cyclic
momentum give the wheel momentum that you need, with the margin that
you set. They also give the time between dumps and the dipole that the
torque rods need
([Analyses built on the 3D model](docs/models/model-analyses.md#actuator-sizing)).

### Testing your own firmware

**Software › Firmware** tests the C code of a device against a model of
that device (firmware in the loop). The devices are:

- the reaction wheels, the torque rods and the thruster valves;
- the Sun sensors, the magnetometer, the IMU and the star tracker;
- the battery charger, the heaters and the data store.

For example, the code of a wheel reads the wheel's command and sensors
each step and sets its motor drive. The app runs it in its own process, next to the
simulation, and judges it with test cases.

1. Open **Software › Firmware** (`Ctrl+9`, then **Firmware**).
2. Click **New Firmware Test...**.
3. Choose what to test: one wheel, all wheels, the attitude flight
   software, or only its control law.
4. Choose your folder, or click **Create Starter Files**.
   The starter files build as they are. A file that is there is kept.
   For the attitude flight software they can be empty, or
   [complete](#running-the-flight-software-in-the-loop).
5. Name your entry functions, then click **Next**.
6. Read the review and the trust text, then click **Create**.
   The project shows in the list, and the scenario is unsaved.
7. Click **Build** (`Ctrl+B`).
   The **Build** tab shows the compiler, the flags and each warning.
8. Click **Run Tests** (`Ctrl+Shift+B`).
   The **Tests** tab fills as each case ends.
9. Read the **Report** tab, then click **Export Evidence...**.
   The first build with zig takes about 40 s, as zig builds its C
   library once. Later builds and the 15 standard cases take seconds.

To build with your own Makefile or CMake project, write its commands in
**Own build commands** on the **Setup** tab.

A project without cases runs the standard bench cases of its device. For
a wheel, these are RW-01 to RW-11 and the fault cases RW-13 to RW-16.
They put one wheel on a hub that cannot turn, and send commands from a
profile. Case RW-12 instead flies the scenario with your firmware on the
wheels. It passes when the pointing error at the end is at most 1.1
times that of the scenario's own run. The firmware needs a command
timeout longer than the scenario's step, or it stops the wheel between
commands.

A case with spread plant values runs many times. Each criterion then
shows its pass rate, its worst run and percentiles. The app also checks
that your code repeats bit for bit and keeps no state across a reset.

Your code runs on your computer with your rights. The app limits its
memory and processor time and gives it a clean environment. It does not
stop the code from reading or writing your files: build only code that
you trust. In a terminal, `spacemissionstudio fil build`, `fil test` and
`fil report` do the same. `sil --wheel-firmware PROJECT` flies your own
attitude flight software together with your wheel firmware.

The steps, the interface and the cases are in [Test your own
firmware](docs/user-manual/firmware-in-the-loop.md).

## 17. A short glossary

Explanations in plain words of the terms of the app, for readers who
have not worked with spacecraft:

| Term | Meaning |
|---|---|
| **Epoch** | The calendar date and time at which a simulation starts (for example `2030-01-01T00:00:00` UTC). The gravity of the Sun and the Moon, the atmospheric density and the position of a satellite relative to the ground all depend on *when* you simulate, not only on the duration |
| **Orbit (classical) elements** | Six numbers that describe the size, shape and orientation of an orbit: the semi-major axis (approximately the average size of the orbit), the eccentricity (how elliptical it is), the inclination (the angle to Earth's mean equator of J2000, EME2000, whatever the central body), the RAAN and the argument of periapsis (the orientation), and an anomaly (where the spacecraft starts on the orbit) |
| **TLE** | "Two-Line Element set": the short text format in which the orbits of tracked satellites are published (for example by [celestrak.org](https://celestrak.org)). It is a second way to give an initial orbit, if you have one |
| **Operations plan** | The activities of each spacecraft over a horizon (images, contacts with ground stations, calibrations), with their times, checked against the battery, the memory and the slews. **Run › Plan** makes one. An *opportunity* is a time when an activity can occur: a target *window* (the target is in reach and lit) or a station *pass* (the station sees the spacecraft). A *contact* is a pass that the plan uses to send data down. *Replanning* keeps what already occurred and plans the remaining time again |
| **Attitude** | The direction in which a spacecraft *points*, not where it *is*. "Attitude control" keeps a spacecraft pointed at a target (the ground, the Sun, a planet or other targets) |
| **FSW (Flight Software) mode** | The built-in pointing behaviour that a spacecraft uses, for example nadir pointing (straight down at the ground), Sun pointing, or pointing at a ground station |
| **Sensors/actuators** | Hardware that a spacecraft can have. Sensors (star trackers, sun sensors and others) measure where it points. Actuators (reaction wheels, thrusters, magnetic torque rods) change where it points or correct its orbit |
| **Facet model** | The spacecraft described as flat plates, each with its own area, facing direction and centre of pressure. Drag and solar pressure push on each plate that faces the flow or the Sun. So the two depend on the attitude and can turn the spacecraft |
| **Center of mass** | The point on which the mass of the spacecraft balances. A force that does not go through it turns the spacecraft |
| **Moments of inertia** | How difficult it is to turn the spacecraft about each axis: the rotational equivalent of mass, in kg·m² |
| **Orbital lifetime** | The time that drag takes to bring an orbit down to re-entry (here: the perigee at 120 km). Disposal rules limit it after the end of the mission: 5 years under the Zero Debris approach of ESA and the FCC, 25 years under the older IADC guideline |
| **Drag coefficient (Cd)** | How much the thin upper atmosphere pulls on a spacecraft for its size. The AD10 guideline of ESA uses 3.0 for operations (a conservative, higher drag) and 2.2 for end of life |
| **Station-keeping** | Small thruster burns at intervals that correct the orbit of a satellite as it drifts (from gravity irregularities, drag and other forces), so that it stays where it must be |
| **Phasing (along-track separation)** | How far ahead of or behind another spacecraft (the "chief") a satellite is on the SAME orbit, as a distance along the direction of travel. "Phasing-keeping" holds that separation, as station-keeping holds the altitude |
| **Relative orbital elements (ROE)** | Six numbers that describe the orbit of one spacecraft relative to that of another: a drift, an along-track offset, and two small vectors (eccentricity and inclination) that set the radial and cross-track motion around that offset |
| **Passive safety** | A formation whose two spacecraft never meet in the radial/cross-track plane, also if the along-track spacing is lost: its eccentricity and inclination vectors are parallel |
| **Sun-synchronous orbit** | An orbit whose plane turns (because the gravity of Earth is not fully spherical) at the same rate as the Sun moves across the sky in a year. So the satellite crosses a latitude at the same local solar time on each pass. It is the usual choice for Earth-observation satellites, because the light on the ground stays the same |
| **Spherical-harmonics gravity** | A more detailed model of the gravity of a planet than "one point mass at the centre". It includes the real shape of the planet, which is not fully spherical (Earth is larger at the equator). A higher "degree" gives more detail, but needs more computation |
| **Third-body perturbation** | The small extra pull on a spacecraft from a body that is NOT the one it orbits, for example the gravity of the Sun or the Moon on a satellite around Earth. It is usually small compared with the gravity of the central body, but it is real over sufficiently long runs |
| **Flexible appendage** | A large, light part of a spacecraft, such as a solar-array wing, that bends and swings when the spacecraft turns. Its **first mode** is its lowest bending frequency. Its **damping ratio** tells how quickly the motion stops by itself |
| **Interface control document (ICD)** | A document that lists each message that a piece of software reads and writes: its fields, its units, the software that makes it and the software that reads it. Each flight-software export has one |
| **Software in the loop (SIL)** | The real flight software runs as its own program against the simulated spacecraft, step by step. The simulation sends it the sensor readings and flies the spacecraft with its commands. This checks the software before it runs on the spacecraft |
| **Ground station** | A fixed point on the surface of Earth with which a spacecraft can communicate. SpaceMissionStudio computes when each spacecraft is visible to each ground station |
| **Link margin** | How much stronger the received radio signal is than the receiver needs (Eb/N0 above the required value, in dB). At 0 dB or more, the link closes and data can go. Below 0 dB, it cannot. A project can require more (`link.required_margin_db`) |
| **Patch antenna** | A flat antenna on a face of the spacecraft, the type that most small satellites fly. Its gain is highest straight out of the face (its boresight) and decreases toward the sides. So the link to a station depends on where the spacecraft points |
| **Delta-V** | How much the velocity of a spacecraft changes in a maneuver or burn. It is the standard measure of the fuel that a maneuver needs, independent of the spacecraft |
| **Monte Carlo** | The same scenario runs many times with small random changes, to show a *range* of results, not one single answer ([chapter 11](#11-monte-carlo-running-many-variations-at-once)) |
| **SPICE kernels** | The reference data files (planet positions, leap seconds and other data) that Basilisk needs for time and position calculations with real dates ([When a run cannot start](#when-a-run-cannot-start)) |

## 18. Where to go next

The documents below are in the source repository of SpaceMissionStudio,
on its GitHub page
(<https://github.com/0h3xn4/basilisk_space-mission-studio>). The
installers also put this manual and most of the other documents on the
computer as PDF files. In **Help › User Manual**, a link to another
document works in this way:

- a page of a PDF edition opens that PDF in your PDF viewer. The note
  under the page names the document, the chapter and the section;
- a model page of the app opens in the Help window;
- a page that is in no PDF edition shows its address on GitHub. The app
  does not open it, because it works offline.

| To do this | Read |
|---|---|
| Learn from more templates | [`spacemissionstudio/scenarios/templates/README.md`](spacemissionstudio/scenarios/templates/README.md) tells what each of the 58 templates teaches |
| Use the app from Python | [The Python API](docs/api.md) (`spacemissionstudio.api`) loads, checks and runs a scenario, and computes lifetimes, budgets and comparisons from a script. [`examples/`](examples/README.md) builds a scenario in code, runs templates, writes a Mission Sequence, sweeps a parameter and reads the summary of a Monte Carlo batch |
| Use a terminal | [Use the command line](docs/user-manual/command-line.md) lists each command |
| Install it on another computer, or fix an installation that does not work | [Getting started](docs/getting-started.md) and [Troubleshooting](docs/troubleshooting.md) |
| Do one task ("How do I…?") | [How-to guides](docs/user-manual/README.md) |
| Read or print a document as a PDF | **Help › PDF documents** opens the folder of the PDF editions the installer put on this computer (Linux: `/usr/share/doc/spacemissionstudio/pdf/`; Windows: the `docs` folder of the installation, also Start Menu › SpaceMissionStudio Documents (PDF)). The command is off in a source checkout; the [PDF editions](docs/pdf/README.md) are in `docs/pdf/` there |
| See the full list of features, their verification status and the technical details | [Capabilities and verification](docs/reference/capabilities.md) |
| Read how a feature or a fix came to be, with the real bugs found and fixed | [`HISTORY.md`](HISTORY.md) |
| Find any document | [Documentation index](docs/README.md) |
