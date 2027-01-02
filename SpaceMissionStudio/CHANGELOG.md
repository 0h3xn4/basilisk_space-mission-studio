# Changelog

What changed in SpaceMissionStudio, release by release, newest first.
Each entry is a short summary; [`HISTORY.md`](HISTORY.md) has the full
story behind every change (why, how it was found, how it was tested).

The version follows [semantic versioning](https://semver.org): a major
version breaks something you rely on, a minor one adds features, a patch
fixes bugs.

## Unreleased

The entries of the next release are files in [`changes/changelog/`](changes/changelog/), one per change ([`changes/README.md`](changes/README.md)). The release puts them here.

## 2.41.0 (2027-01-02)

SpaceMissionStudio 2.41.0 corrects six calculations, writes a flight software
in C for you to change and fly, and has many more settings.

**Six corrections change results.** A comparison with GMAT, Orekit, Tudat
and other programs found these faults:

| What | Before | Now |
|---|---|---|
| An orbit around Jupiter | Too much gravity. In a low orbit, 1480 km from the right place after a day | The gravity of the planet alone, without its moons |
| An orbit around Mercury, Mars or Venus | 4.6, 0.8 and 0.03 km from the right place after a day | The gravity constant of each planet from JPL |
| A Lambert transfer with whole turns on the way | The first of two possible burns, 3.78 km/s in the tested case | The smaller one, 1.05 km/s |
| The US Standard Atmosphere 1976: a run or a lifetime that uses this table, and each re-entry estimate | Air too thin by 1 % at 20 km and 15 % at 80 km | The right heights |
| The Sun for the eclipses of an imported orbit, and for a thermal case at a beta angle | 0.37° from its right place | In the right axes |
| The planner's windows of a target | Up to half a step too short at each end | The exact times |

Jupiter and the Lambert transfer are the two known faults of 2.40.0. **Every
other run gives the same results as before.** Of the 57 templates
of 2.40.0, one run changes (30). Two lists of windows (35 and 36) and five
re-entry estimates (32, 33, 34, 38 and 48) change too. `docs/changes.md` has each value.

**Compared with other programs.** A new page, "Validation against other
programs", shows 110 comparisons with 24 outside programs and sources. It also
names what nobody has compared yet.

**Your own flight software in C.** The app writes a complete, readable
attitude flight software for your spacecraft. You change it, build it and fly
it in the simulation. Template 58 shows it.

**Settings.** Choose the folder for your files and what happens when a run
ends. Choose how plots are exported, and make shortcuts of your own. No setting changes
a result.

A scenario saved with 2.41.0 opens in 2.38.0, 2.39.0 and 2.40.0 too: all use
schema version 49. 2.37.0 and earlier cannot open it.

The app comes without warranty. It is not intended for flight or
operational use without independent verification. A comparison is no
certificate, and the makers of the other programs did not check or approve
SpaceMissionStudio. **Help › Disclaimer and sources...** has the full text, and
names the engine, the data and the methods that come from others.

### Added

- **A page shows how the app compares with other programs.**
  "Validation against other programs" (`docs/validation.md`) has 110
  comparisons with GMAT, Orekit, Tudat, CalculiX, ngspice and other outside
  programs. It gives each difference with its limit, the program with its
  makers and licence, and the faults that were found. Of the 997 settings of
  a scenario that can change a result, 518 took part in a comparison. The page
  names the other 479, which have only the project's own tests. The makers of
  the other programs did not check or approve SpaceMissionStudio.
- **Your own flight software in C, ready to read, change and fly.** The
  app writes a complete attitude flight software for your spacecraft: an
  attitude filter for the star tracker and the gyro, a detumble with the
  torque rods, a safe mode that points the solar cells at the Sun, Earth
  pointing on command, and the way back to the safe mode when the star
  tracker fails. It is plain C in 17 files, filled with the values of your
  spacecraft. It is an example for simulation, not qualified flight
  software. It needs a star tracker, an IMU and three reaction wheels.
  The page "Write your flight software in C" of the user manual's
  how-to guides has the steps.
- **Template 58, Your own flight software in C.** A satellite tumbles
  after the separation. The C code stops it, turns it to the Sun and, on
  command, points it at the Earth to 0.02 deg. It loses its star tracker
  for 15 min and recovers. Three pass or fail criteria judge the run.
- **A program that you build in the app can read the sensors of its
  spacecraft:** the star trackers, the IMUs, the Sun sensors, the
  magnetometers and the position of the navigation. An exported project
  and programs from before stay as they are.
- **Create Starter Files on Software › Firmware, tab Source:** writes the
  C files of a project whose folder is empty, such as that of a template.
  A file that is there is kept.
- **Settings that change how the app works** (PREF-1 to
  PREF-8). Settings has a list of its sections, **Find a setting**, and a
  button on Home. The command palette finds each setting by name. New:
  - **Start and files:** the folder for your files, where the first Open,
    Save as or export looks.
  - **Runs:** save the scenario's file before each run; open the results,
    the 3D view or nothing when a run ends; mark the app in the taskbar,
    with a sound, when a run ends while you work in another program; keep
    processor cores free during batches; keep more or fewer saved runs
    (20 to 200 runs, 1 to 50 GB).
  - **Plots:** the time axis that the plots start with; exported plots in
    light colours on a white page, whatever the theme; three sizes of
    exported plots.
  - **Keyboard:** a shortcut of your own for any command. The shortcuts
    of the app keep working.
  - **Back up and reset:** your settings to and from a file, and back
    to the defaults.

  Each default is what the app did before. No setting here changes a
  scenario file or a number of a run.

### Changed

- **Settings:** At start and Home's Learn moved from Layout to Start and
  files. Plot units, Exported plots and Draw plots without GPU compositing
  moved from Appearance to Plots. The tip on traces moved to Runs.
- CI: the Linux test step names and stops a test worker that runs out
  of memory or hangs. So GitHub keeps the log (CI-17).

### Fixed

- **Orbits around Jupiter, Mercury, Mars and Venus use the planet's own
  gravity constant** (findings EV-3 and EV-4), from JPL's DE440. Jupiter had
  the mass of its moons too, and a low orbit was 1480 km from its place after
  a day. Of the examples, only template 30 changes, by at most 0.19 km in two
  days.
- **A Lambert transfer with whole turns on the way takes the smaller of its
  two possible burns** (EV-2). Before, it took the first one.
- **The heights of the US Standard Atmosphere 1976 are right** (EV-10). Its
  table lists geopotential altitudes, and the app read them as heights. The
  air was too thin by 1 % at 20 km and 15 % at 80 km. The re-entry estimates
  of five examples move by at most 0.21 km in height, and no casualty area
  changes.
- **The Sun stands in the right axes for the eclipses of an imported orbit,
  and for a thermal case at a beta angle** (EV-7). It was 0.37° away.
- **The planner's windows of a target start and end at the exact time**
  (EV-8). They were up to half a step too short at each end. The plans of the
  examples do not change.
- **The design page finds the gain limit of each control loop** (EV-6). For
  some loops it said that there is none.
- **A scenario with SIL criteria, commands or faults could not be
  exported or built** when they were later than the first seconds of the
  run. The same stopped its controller test, its control margins and other
  studies that fly a shorter copy of it. They now leave out what is past
  the end of the copy.
- **New Firmware Test... waited for ever** when reference data was
  missing while it read the spacecraft's ports. It now gives the reason.
- **The line above the tabs of Software › Firmware** still named the last
  step of a build after the build had ended. It now says that the program
  is built, with the number of warnings.
- **The fields of a form could start at different places** when the page
  was built while it was hidden. The label column is now applied at once.

### Documentation

- **Every document compared with the app of today.** The user manual, the
  how-to guides, the reference pages, the developer pages, the legal pages
  and the ECSS documents name the areas, menus and buttons as the app does
  now. The list of file formats has the project file, glTF, STL, STEP,
  Nastran, the TLE of a run, the ground link and NASA cFS. The printed
  examples are those of this version.
- **The sources** also name the tools that build the app's own C++ parts,
  and the programs of the comparison with their makers and licences.
- **Start here** and the FAQ lead to
  "Validation against other programs" (`docs/validation.md`) and to the
  disclaimer.

### Who should update

- **Everyone with an orbit around Jupiter, Mercury, Mars or Venus:** run it
  again. The position changes, for Jupiter by far.
- **Everyone who flies a Lambert transfer with whole turns:** run it again.
  It can need much less fuel now.
- **Everyone with a re-entry estimate, or a run or lifetime with the table US
  Standard Atmosphere 1976:** make it again.
- **Everyone who uses the eclipses of an imported orbit, a thermal case at a
  beta angle, or the planner's windows of targets:** calculate them again. The
  changes are small.
- **Everyone who has exported scripts for these cases:** export them again. A
  script of an earlier version belongs to that version, which it names at its
  top.
- **Everyone who writes flight software:** open template 58.
- **Everyone else:** your results stay the same.
- **Everyone who shares scenario files:** nothing changes for you if the
  others have 2.38.0, 2.39.0 or 2.40.0. The scenario file stays at schema
  version 49.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.41.0_amd64.deb` replaces 2.40.0. On Windows, the
  setup program does the same. Check each file against `SHA256SUMS-linux`
  or `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **A comparison is no certificate.** It shows that two programs agree in the
  cases that were run. 479 settings have only the project's own tests, and
  ESA's DRAMA, ESATAN-TMS and NASA's DAS were not at hand.
  `docs/validation.md` names each gap.
- **The flight software in C that the app writes is an example** for a
  simulation. It is not qualified flight software. To build it, you need a C
  compiler, which the app does not contain.
- **Eclipses take the Earth as a sphere.** In a low orbit, an eclipse starts
  up to 6 s too early and ends up to 6 s too late.
- **The NRLMSISE-00 atmosphere takes the magnetic index of the day.** It
  does not take that of the last hours. In a strong storm, the density can
  differ by 8 % at 400 km and by 33 % at 800 km.
- **No person looked at this version on a Windows desktop.** Automatic
  tests ran the app on Windows. The pictures of the review come from Linux.
- **The quick Sun-synchronous helper leaves out the motion of the Earth's
  axis since 2000.** In 2030 that moves the local time by up to half an hour
  a year. Orbit › Orbit design includes it.
- **cFS on Windows is not tested.** cFS has no version for Windows. It needs
  WSL there, and we did not test that. On Windows, only a test program in
  place of cFS was connected to a run.
- **No person has tried the cFS guide yet.** Automatic tests ran its steps on
  Linux with the real cFS. Tell us which step is not clear.
- **The link to cFS is for one computer and one spacecraft.** It has no
  password. A run with cFS takes as long as its simulated time. Runs longer
  than one hour with the real cFS are not tested. The link is for
  simulation. It is not flight software.
- **A controller test does not qualify a controller for flight.** It flies
  your scenario from one attitude. The margins of your own design come from
  a linear model of the loop.
- **An install from source needs a build for your own design of a
  controller.** The installers have it. `cpp/README.md` says how to build it.
- **The satellites of the gallery are generic designs** of this app. They
  are not copies of real satellites. After a swap of the body only, set the
  attitude gains again.
- **The ground link stays on one computer too.** It uses only the address
  127.0.0.1, because it has no password and no encryption. It is for a
  simulation, not for a real spacecraft. AIT-Core gets the telemetry, but
  cannot send commands. The app contains no ground tool: get it from its
  makers.
- **Nobody who is new to Yamcs has tried its how-to yet.** Tests on Linux
  ran its commands with the real Yamcs. Its steps for Windows were tried on
  Windows Server, not on Windows 10 or 11.
- **A payload is beside the run.** Its data, power and heat count in a run
  only after you select **Pass on**. The numbers are first estimates. The
  page of each kind lists what it leaves out.
- **The view of a camera on the ground has no clouds and no terrain.** It
  starts at the centre of the spacecraft.
- **An install from source has no C++ parts.** It has no ground link and no
  link to cFS, and its Earth keeps 10 km for each pixel. It shows the web
  pages and uses the Python calculations, as before. They need more time,
  and the results differ by rounding only.
- **Arms, booms and docking are first models.** The segments are rigid.
  Drag, solar pressure and shadows do not see them. Spacecraft that miss
  the port go through each other in a run; a contact study shows the
  touch, beside the run. The control gains do not change when two
  spacecraft join. The model pages list every limit.
- **A guided approach has an ideal force and exact navigation.** It uses no
  thrusters and no propellant of a tank, and it has no abort.
- **Some values of the card come after the run:** the attitude mode, the
  wheels and the navigation errors. In an installation from source, the body
  rate, the battery, the stored data, the delta-V and the propellant come
  after the run too. The card has no temperatures.
- **The power bus, the heaters and the data store of a firmware test keep
  their models in Python.** Only their exchange with the firmware is in C++.
  They depend on the time of the simulation only.
- **The 3D views need OpenGL 3.3** in the installed app. Without it, for
  example in some virtual machines, the view says so in place of the
  picture.
- **NumPy's developers call its build with GCC on Windows experimental.**
  The project runs NumPy's own tests on each build, and compares every
  template of the installed app with its recorded results.
- **The Windows app cannot read STEP files.** Import STL, OBJ or glTF. On
  Linux, STEP import needs the optional reader, which the installers do not
  carry.
- **The command of magnetic torque rods can differ a little between
  computers.** In a few steps, Basilisk's solver does not converge, and the
  last digits decide the result (decision CI-12).
- **The orbit tools are first estimates.** Orbit knowledge comes from
  noise and geometry, not from an orbit determination. Coverage has no
  clouds and no terrain. Each page names what it leaves out.
- **A SIL run does not run the Mission Sequence.** A flight software export
  and SIL refuse a spacecraft with a detumble or a guided approach.
- **Firmware in the loop runs on your computer, not on your board.** It
  shows errors in the code's logic. It does not show the timing, the
  registers or the drivers of the target processor.
- **A run has no relativity and no tides.**
  `docs/reference/limitations.md` estimates what that leaves out.
- **Meshed thermal models still take the longest** of all analyses.
- **A Monte Carlo batch has no signature.** The app cannot tell if
  someone changed the numbers in the summary of a batch that you
  received.
- **The coarse sun sensors and the thermal sensor read the eclipse a
  little behind their own time.** The delay is half a step with rkf78 and
  dp87, and a whole step with the other integrators. Their output differs only in
  the one step at a shadow entry or exit (decisions SIM6-1, AR-8).

## 2.40.0 (2027-01-01)

SpaceMissionStudio 2.40.0 is faster and easier to read, and it removes the
faults that a test of the whole app found.

**Results change a little in every scenario.** Basilisk 2.13.0 now does two
corrections that the app did before. In the 57 templates, a position moves
by at most 0.16 m in the first 6 hours. Over 120 days, template 50 moves by
2.5 km of 967,600 km. Long time steps are much more exact: a day at 1800 s
is 7.5 m from Kepler's solution, before 8.6 km.

**A Monte Carlo batch draws other cases for the same seed.** The statistics
are the same, but case 1 is not the case 1 of 2.39.0. Do not compare single
cases between the two versions.

**Linux with a decimal comma.** On a desktop in German, French or another
language that writes "0,5", no scenario ran in the app. Now they run.

**Speed.** A run does not read its results again and again. The robotic arm
of template 53 needs 6 s, before 84 s. Home shows after about 1.2 s.

**Look.** Each template card on Home has a picture of its satellite. Forms,
tables and small screens are easier to read.

**Two known faults stay in this version.** Orbits around Jupiter are wrong by
about 1480 km a day, and a Lambert transfer with whole turns can need too much
fuel. "Known limits" has both. Orbits around the Earth are not affected by the
first one.

**Two things to do after the update.** Export your scripts again: a script
of an earlier version belongs to that version. Take an override of a module
`midStepOrientation_...` or `geodeticProxy_...` out of a scenario, because
these two modules are gone.

A scenario saved with 2.40.0 opens in 2.39.0 and 2.38.0 too: all use schema
version 49. 2.37.0 and earlier cannot open it.

The app comes without warranty. It is not intended for flight or
operational use without independent verification. **Help › Disclaimer and
sources...** has the full text, and names the engine, the data and the
methods that come from others. The two corrections are the work of the
Basilisk developers (AVS Laboratory, University of Colorado Boulder, and
the Basilisk contributors).

### Added

- **A picture of the satellite on each template card of Home.** The 57
  templates are easier to tell apart. The pictures are those of the satellite
  gallery.
- **New warnings before a run that cannot work:**
  - Sun pointing, or a coarse sun sensor, without the Sun among the third
    bodies;
  - actuators without an attitude mode;
  - attitude gains K and P that are too strong for the step of the flight
    software.

### Changed

- **Results change a little in every scenario** (decisions B213-12 and
  B213-13). Basilisk 2.13.0 turns the planet inside a time step and
  calculates the geodetic altitude for the atmosphere. The app's own
  corrections for both are gone. `docs/changes.md` has the list of each
  template.
  - **Position:** at most 0.16 m in the first 6 hours (template 04). Over
    the whole run of template 02 it is 7 mm after 3 days, and for template 18
    it is 2.1 m after 14 days. Template 45 moves by 12 m after 110 days, and
    template 50 by 2.5 km of 967,600 km after 120 days.
  - **Monte Carlo:** some dispersed values are other random numbers for the
    same seed, with the same statistics. Template 09 draws a dry mass of
    463.8 kg for its first case, before 452.7 kg. In template 37, 2 of 30
    cases lose more than 19 m of semi-major axis, before 1. In template 44
    the spread of two cases is 1.03 m, before 0.78 m.
  - **Pointing:** less than 0.0001°. A wheel speed changes by at most
    0.0064 rad/s.
- **Long time steps are more exact.** A two-body day at 1800 s with the
  rkf78 integrator is 7.5 m from Kepler's solution, before 8.6 km. At
  300 s it is 4.8 m, before 11 m.
- **An orbit-only run does not use the centre of mass** (decision E2E-D9).
  Such a run has no attitude. With a centre of mass beside the body's origin,
  the forces turned the spacecraft faster and faster, until the run stopped.
  No template changes.
- **Runs end sooner** (decision FAST-1). A run read all its results again
  after each of its 60 parts, and that was up to 95 % of its time. Now it
  reads them at the end, and with the Live plot on for at most about a fifth
  of the time. The robotic arm (template 53) needs 6 s, before 84 s, and the
  Sun pointing example (template 19) 4 s, before 53 s. All 57 templates
  together need about a third of the time.
- **The app starts faster.** Home shows after about 1.2 s, before 1.6 s. A
  scenario opens in about four fifths of the time, and Undo needs about half.
- **The end of a run holds the window half as long.** The orbital elements
  are calculated in C++, with the same numbers as before. CSV files are
  written about ten times faster, with the same bytes.
- **Dialogs give their memory back when they close.** The template wizard
  kept about 9 MB for each use, and the satellite gallery 5 MB.
- **The Customize window of a template is shorter and clearer.** It has a
  page for each part of the mission, such as station keeping, links or the
  thermal model. The parts, groups and faces of a detailed 3D model are no
  longer in it: use the 3D model editor for them. Each field has the right
  unit.
- **Forms are easier to read.** The title of a section stands near its own
  fields, and a label stands level with its field. A section that is off takes
  one line.
- **At 1280 x 720 pixels, all areas are in the navigation rail without scrolling,**
  and the play slider of the 3D View keeps its width.
- **The labels of Results › Sky View never cover each other**, and each has a
  dark plate under it.
- **The sections of the Run page, the choices above the plots and the
  buttons of the 3D model editor** have clear gaps and the same frames.
- **File dialogs start in the folder used last**: that of the open
  scenario, or of the last file you chose. The installed Windows app started
  them in its own program folder.
- **Save as proposes a file name**, made from the scenario's name.
- **A run without reference data shows what to do.** If you chose "Not now"
  at the first start, **Run** now opens Home with the download, not the Log.
- **The Sun-synchronous inclination helper says what it leaves out.** Orbit ›
  Orbit design includes the motion of the Earth's axis since 2000.
- **`thermal --sweep` and `--sensitivity` without `--case`** take the case
  "nominal", or the model's first case when none has that name.

### Removed

- **Two internal modules of a run**, `midStepOrientation_<body>` and
  `geodeticProxy_<spacecraft>`. An override of their seed or their settings
  has to be taken out of a scenario.
- **The guard against Basilisk's request to github.com at the start.**
  Basilisk 2.13.0 no longer makes it (decision B213-14). The tests still
  check that nothing is contacted.

### Fixed

- **Scenarios run on a Linux desktop with a decimal comma** (German,
  French and others). Before, each run in the app failed there, with a
  message about the space weather or the date (decision E2E-D8).
- **A new name reaches everything.** A spacecraft or a ground station that
  you rename on its page now has its new name in every section. Examples are
  the Mission Sequence, the Monte Carlo batch, formations and pointing
  targets. Before, these kept the old name and the scenario could not
  run until you corrected each one (decision E2E-D7).
- **A part renamed in the 3D model editor** is renamed in the thermal
  model's nodes and faces and in the contact studies too.
- **Recovered work is not lost** when two copies of the app run. It also
  stays when you open another file before you choose Restore or Discard
  (decision E2E-D5).
- **The CCSDS OEM of a long run is written and opened in seconds.** The
  check of the file read its whole text again for each state. The 60,000
  states of template 35 took 18 minutes, and now take under one second.
- **Table cells accept a decimal comma** ("12,5"), as the number fields do.
  A text with two meanings, such as "1,500", is refused with a message.
- **Results › Output names the Sun, the Moon and the planets.** Before, the
  Sun and the Earth had the same label. A value that a run does not have is a
  dash, not "nan".
- **A run that fails because its state became non-physical** says what to
  change, attitude gains included.
- **CelesTrak's text file (`SW-All.txt`) can be imported** as well as the
  CSV file. A space-weather file that cannot be read is named; before, the
  app said that no data was installed.
- **A port that the system refuses is not called "in use"** in the messages
  of the links to cFS and to a ground tool. Windows keeps some ports for
  itself, and Linux those below 1024. The message now says so, and what to
  do (decision E2E-D10).
- **`compare` and `make-tle` say which input they take** when they get a
  folder or a scenario file.
- **The percentile plots of a Monte Carlo batch have names**, not code
  names. A spread below 10 m on a tile is in metres, before "0.000774 km".
- **Undo names an item as you wrote it** ("gs-1", not "Gs-1"), and the plot
  list shows "Access timeline", not "@access_timeline". The path in the top
  bar shows the new name of a renamed spacecraft at once.
- **Texts and numbers that were cut off:**
  - the last line of a text in the guide "Build your mission" and on other
    scenario pages;
  - long numbers in the equipment list, the pointing budget and the TLE page;
  - a date in the Timeline's table;
  - a long message in the status bar.
- **Small faults of the look:**
  - a click on a section in the Customize window did not scroll to it;
  - the list of event kinds on the Timeline made the page scroll sideways;
  - the icon of "Open the starter mission" was white on white;
  - an empty list of spacecraft looked like a broken field;
  - the sort arrow of a table covered the end of a number's heading;
  - the buttons of a debug run looked like plain text;
  - the search and clear icons of a field stood too low.
- Power › Power system named an area that no longer exists. It names Model ›
  Equipment list.
- **The install guide for a source checkout lists all system libraries.**

### Who should update

- **Everyone with a Linux desktop in a language that writes a decimal
  comma:** no scenario ran in the app of an earlier version.
- **Everyone who renames a spacecraft or a ground station:** the new name
  now reaches each place that uses it.
- **Everyone who uses long time steps:** the results are more exact.
- **Everyone who keeps the results of a Monte Carlo batch:** run the batch
  again before you compare. The same seed draws other cases than in 2.39.0.
  A saved batch stays as it is and still opens.
- **Everyone who has exported scripts:** export them again. A script of an
  earlier version belongs to that version, which it names at its top.
- **Everyone who overrides the settings of a module:** take out an override
  of `midStepOrientation_<body>` or `geodeticProxy_<spacecraft>`.
- **Everyone who shares scenario files:** nothing changes for you if the
  others have 2.38.0 or 2.39.0. The scenario file stays at schema
  version 49.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.40.0_amd64.deb` replaces 2.39.0. On Windows, the
  setup program does the same. Check each file against `SHA256SUMS-linux`
  or `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **Known fault: the gravity of Jupiter is 0.02 % too strong.** With Jupiter
  as the central body, a run uses the gravity constant of the whole Jupiter
  system, not that of the planet. In an orbit at 3500 km, the position is
  about 1480 km off after one day. Mercury (4.6 km in one day at 400 km) and
  Mars (0.8 km) have much smaller differences. Orbits around the Earth are not
  affected.
- **Known fault: a Lambert transfer with whole turns can need too much
  fuel.** With a **Number of revolutions** above 0, two transfers reach the
  target. The app always flies the first one, and does not say so. In the
  tested case it needs 3.78 km/s, and the other one 1.05 km/s. With 0
  revolutions this does not occur.
- **No person looked at this version on a Windows desktop.** Automatic
  tests ran the app on Windows. The pictures of the review come from Linux.
- **The quick Sun-synchronous helper leaves out the motion of the Earth's
  axis since 2000.** In 2030 that moves the local time by up to half an hour
  a year. Orbit › Orbit design includes it.
- **cFS on Windows is not tested.** cFS has no version for Windows. It needs
  WSL there, and we did not test that. On Windows, only a test program in
  place of cFS was connected to a run.
- **No person has tried the cFS guide yet.** Automatic tests ran its steps on
  Linux with the real cFS. Tell us which step is not clear.
- **The link to cFS is for one computer and one spacecraft.** It has no
  password. A run with cFS takes as long as its simulated time. Runs longer
  than one hour with the real cFS are not tested. The link is for
  simulation. It is not flight software.
- **A controller test does not qualify a controller for flight.** It flies
  your scenario from one attitude. The margins of your own design come from
  a linear model of the loop.
- **An install from source needs a build for your own design of a
  controller.** The installers have it. `cpp/README.md` says how to build it.
- **The satellites of the gallery are generic designs** of this app. They
  are not copies of real satellites. After a swap of the body only, set the
  attitude gains again.
- **The ground link stays on one computer too.** It uses only the address
  127.0.0.1, because it has no password and no encryption. It is for a
  simulation, not for a real spacecraft. AIT-Core gets the telemetry, but
  cannot send commands. The app contains no ground tool: get it from its
  makers.
- **Nobody who is new to Yamcs has tried its how-to yet.** Tests on Linux
  ran its commands with the real Yamcs. Its steps for Windows were tried on
  Windows Server, not on Windows 10 or 11.
- **A payload is beside the run.** Its data, power and heat count in a run
  only after you select **Pass on**. The numbers are first estimates. The
  page of each kind lists what it leaves out.
- **The view of a camera on the ground has no clouds and no terrain.** It
  starts at the centre of the spacecraft.
- **An install from source has no C++ parts.** It has no ground link and no
  link to cFS, and its Earth keeps 10 km for each pixel. It shows the web
  pages and uses the Python calculations, as before. They need more time,
  and the results differ by rounding only.
- **Arms, booms and docking are first models.** The segments are rigid.
  Drag, solar pressure and shadows do not see them. Spacecraft that miss
  the port go through each other in a run; a contact study shows the
  touch, beside the run. The control gains do not change when two
  spacecraft join. The model pages list every limit.
- **A guided approach has an ideal force and exact navigation.** It uses no
  thrusters and no propellant of a tank, and it has no abort.
- **Some values of the card come after the run:** the attitude mode, the
  wheels and the navigation errors. In an installation from source, the body
  rate, the battery, the stored data, the delta-V and the propellant come
  after the run too. The card has no temperatures.
- **The power bus, the heaters and the data store of a firmware test keep
  their models in Python.** Only their exchange with the firmware is in C++.
  They depend on the time of the simulation only.
- **The 3D views need OpenGL 3.3** in the installed app. Without it, for
  example in some virtual machines, the view says so in place of the
  picture.
- **NumPy's developers call its build with GCC on Windows experimental.**
  The project runs NumPy's own tests on each build, and compares every
  template of the installed app with its recorded results.
- **The Windows app cannot read STEP files.** Import STL, OBJ or glTF. On
  Linux, STEP import needs the optional reader, which the installers do not
  carry.
- **The command of magnetic torque rods can differ a little between
  computers.** In a few steps, Basilisk's solver does not converge, and the
  last digits decide the result (decision CI-12).
- **The orbit tools are first estimates.** Orbit knowledge comes from
  noise and geometry, not from an orbit determination. Coverage has no
  clouds and no terrain. Each page names what it leaves out.
- **A SIL run does not run the Mission Sequence.** A flight software export
  and SIL refuse a spacecraft with a detumble or a guided approach.
- **Firmware in the loop runs on your computer, not on your board.** It
  shows errors in the code's logic. It does not show the timing, the
  registers or the drivers of the target processor.
- **A run has no relativity and no tides.**
  `docs/reference/limitations.md` estimates what that leaves out.
- **Meshed thermal models still take the longest** of all analyses.
- **A Monte Carlo batch has no signature.** The app cannot tell if
  someone changed the numbers in the summary of a batch that you
  received.
- **The coarse sun sensors and the thermal sensor read the eclipse a
  little behind their own time.** The delay is half a step with rkf78 and
  dp87, and a whole step with the other integrators. Their output differs only in
  the one step at a shadow entry or exit (decisions SIM6-1, AR-8).

## 2.39.0 (2026-12-31)

SpaceMissionStudio 2.39.0 shows the values that matter for your mission in
the 3D view, also while a run goes on.

**3D view.** One calm card shows at most six values, chosen from what your
scenario contains. A formation shows the distance to the partner, and a
satellite with a pointing mode shows its pointing error. A click opens all
values with all digits. The body rate, the battery, the stored data, the
delta-V and the propellant now change during the run.

**Pointing error.** A run with **Target pointing** records how far the axis
is from the true direction to the body or the ground station.

**NASA cFS.** A command can no longer go out before cFS is connected.

**Speed.** The live 3D view and the tests of device firmware keep their pace
in C++ now. A step of the wheel bench takes 0.04 ms, before 0.42 ms.

**No simulation result changes.** Template 15 gets one new series, the
pointing error. In a closed loop with firmware, the pointing error can differ
in its last digit. `docs/changes.md` has both.

A scenario saved with 2.39.0 opens in 2.38.0 too: both use schema version 49.
2.37.0 and earlier cannot open it.

**Not tested: cFS on Windows.** cFS needs WSL there, and we did not test
that. No person has tried the cFS guide or the ground link guide yet. Only
automatic tests ran their steps.

The app comes without warranty. It is not intended for flight or
operational use without independent verification. **Help › Disclaimer and
sources...** has the full text, and names the engine, the data and the
methods that come from others. SpaceMissionStudio does not contain cFS. You
get it from NASA, with its own licence. NASA does not endorse this app.

### Added

- **The card of values in the 3D view shows first what the scenario is
  about.** It chooses six values at most from what the scenario contains. A
  formation shows the distance to the partner, and an orbit raise shows the
  periapsis, the apoapsis and the delta-V used. A satellite with a pointing
  mode shows its pointing error. A new scenario gets this in the same way as
  a template.
- **The card shows more during a run:** the body rate, the battery, the
  stored data, the delta-V used and the propellant left. Before, they appeared
  once the run had finished.
- **A section Systems on the card** has the ground contact, the battery, the
  stored data, the delta-V, the propellant, the wheels and the navigation
  error. **Show › System values** turns it on or off.
- The section **Orbit** now also has the sunlight, the periapsis and apoapsis
  altitude, the longitude of a geostationary spacecraft, and the distance to
  a partner.
- **A run with Target pointing records its pointing error.** It is the angle
  between the **Pointing axis** and the true direction to the body or the
  ground station. You find it on **Results › Plots** as
  `<name>.target_pointing.pointing_error_deg`, and on the card. All other
  results stay the same, and older runs still open.

### Changed

- **The orbit and attitude values in the 3D view are calmer to read.** The
  view had about 20 values open at once. Now a click on **Orbit** adds the
  osculating elements, and a click on **Attitude** adds the quaternion and the
  body rate. `Shift+V` or **Show › Every value** opens all sections. The app
  keeps what you opened. An open section shows all digits, as before. **Show ›
  Copy values** always copies all values with all digits.
- **Show › Attitude relative to** has a new first choice, **What suits the
  scenario**. It is the orbit frame (RTN) when the attitude follows the orbit,
  else EME2000. An RTN or LVLH choice of yours stays.
- **The live 3D view keeps its pace in C++.** A run at real time, or at 10,
  100 or 1,000 times real time, is now steadier while the window is busy. No
  step runs Python for the view. The samples and the results are the same.
- **A test of device firmware is quicker, and its timing is that of the
  firmware.** The loops of the benches and of the closed loop are in C++. A
  step of the wheel bench takes 0.04 ms, before 0.42 ms. The round trip in the
  report now has little of the app's own time in it. The results are the same.
  Only the pointing error of a closed loop can differ in its last digit.
- **The documents and the pictures show the app as it is now.** The User
  Manual names every menu item, also **Export script...**, **Export
  project...** and **Firmware Tests**. The page of the command line has the
  commands `export-script`, `import-script` and `ephemeris`.
- **The guides tell the installers and an installation from source apart.**
  The installers draw the plots and the 3D views in C++. An empty plot or a
  message about WebGL is only for an installation from source.
- **Four guides have a first picture:** Trace a number, See the pipeline and
  See a run in a ground tool. The fourth is Payloads in the User Manual.
- **The glossary explains the terms of the payloads,** for example ground
  resolution, MTF, NEdT, NESZ and SAR.

### Fixed

- **A command to NASA cFS can no longer go out too early.** On **Run › Run**,
  **Send a command...** and **Start the plan** were on before cFS was
  connected, and a command sent in that time was lost. Both are now off until
  cFS is connected and the run has started. The window says why they are off,
  also in a run without its cFS and in a run that repeats a record. The
  window to choose a command closes when the run ends.
- **One possible cause of a crash is gone, when the ground map draws for the
  first time.** The map draws in the background. Its first drawing and the
  window's could make the same part of Qt at the same moment. An automatic test
  ended with a crash there. This is the likely cause, not a proven one. The
  app now makes those parts at start-up (decision K44-19).

### Who should update

- **Everyone who watches a run in the 3D view:** the card has the values that
  fit your scenario, and more of them change during the run.
- **Everyone who works with NASA cFS:** 2.38.0 could lose a command that you
  sent just after the start of a run.
- **Everyone who points at a body or a ground station:** run it again to get
  the pointing error. A saved run of an earlier version does not have it.
- **Everyone who tests device firmware:** the tests take less time, and the
  round trip in the report is that of the firmware.
- **Everyone who shares scenario files:** nothing changes for you if the
  others have 2.38.0. The scenario file stays at schema version 49.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.39.0_amd64.deb` replaces 2.38.0. On Windows, the
  setup program does the same. Check each file against `SHA256SUMS-linux`
  or `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **cFS on Windows is not tested.** cFS has no version for Windows. It needs
  WSL there, and we did not test that. On Windows, only a test program in
  place of cFS was connected to a run.
- **No person has tried the cFS guide yet.** Automatic tests ran its steps on
  Linux with the real cFS. Tell us which step is not clear.
- **The link to cFS is for one computer and one spacecraft.** It has no
  password. A run with cFS takes as long as its simulated time. Runs longer
  than one hour with the real cFS are not tested. The link is for
  simulation. It is not flight software.
- **A controller test does not qualify a controller for flight.** It flies
  your scenario from one attitude. The margins of your own design come from
  a linear model of the loop.
- **An install from source needs a build for your own design of a
  controller.** The installers have it. `cpp/README.md` says how to build it.
- **The satellites of the gallery are generic designs** of this app. They
  are not copies of real satellites. After a swap of the body only, set the
  attitude gains again.
- **The ground link stays on one computer too.** It uses only the address
  127.0.0.1, because it has no password and no encryption. It is for a
  simulation, not for a real spacecraft. AIT-Core gets the telemetry, but
  cannot send commands. The app contains no ground tool: get it from its
  makers.
- **Nobody who is new to Yamcs has tried its how-to yet.** Tests on Linux
  ran its commands with the real Yamcs. Its steps for Windows were tried on
  Windows Server, not on Windows 10 or 11.
- **A payload is beside the run.** Its data, power and heat count in a run
  only after you select **Pass on**. The numbers are first estimates. The
  page of each kind lists what it leaves out.
- **The view of a camera on the ground has no clouds and no terrain.** It
  starts at the centre of the spacecraft.
- **An install from source has no C++ parts.** It has no ground link and no
  link to cFS, and its Earth keeps 10 km for each pixel. It shows the web
  pages and uses the Python calculations, as before. They need more time,
  and the results differ by rounding only.
- **Arms, booms and docking are first models.** The segments are rigid.
  Drag, solar pressure and shadows do not see them. Spacecraft that miss
  the port go through each other in a run; a contact study shows the
  touch, beside the run. The control gains do not change when two
  spacecraft join. The model pages list every limit.
- **A guided approach has an ideal force and exact navigation.** It uses no
  thrusters and no propellant of a tank, and it has no abort.
- **Some values of the card come after the run:** the attitude mode, the
  wheels and the navigation errors. In an installation from source, the body
  rate, the battery, the stored data, the delta-V and the propellant come
  after the run too. The card has no temperatures.
- **The power bus, the heaters and the data store of a firmware test keep
  their models in Python.** Only their exchange with the firmware is in C++.
  They depend on the time of the simulation only.
- **The 3D views need OpenGL 3.3** in the installed app. Without it, for
  example in some virtual machines, the view says so in place of the
  picture.
- **NumPy's developers call its build with GCC on Windows experimental.**
  The project runs NumPy's own tests on each build, and compares every
  template of the installed app with its recorded results.
- **The Windows app cannot read STEP files.** Import STL, OBJ or glTF. On
  Linux, STEP import needs the optional reader, which the installers do not
  carry.
- **The command of magnetic torque rods can differ a little between
  computers.** In a few steps, Basilisk's solver does not converge, and the
  last digits decide the result (decision CI-12).
- **The orbit tools are first estimates.** Orbit knowledge comes from
  noise and geometry, not from an orbit determination. Coverage has no
  clouds and no terrain. Each page names what it leaves out.
- **A SIL run does not run the Mission Sequence.** A flight software export
  and SIL refuse a spacecraft with a detumble or a guided approach.
- **Firmware in the loop runs on your computer, not on your board.** It
  shows errors in the code's logic. It does not show the timing, the
  registers or the drivers of the target processor.
- **A run has no relativity and no tides.**
  `docs/reference/limitations.md` estimates what that leaves out.
- **Meshed thermal models still take the longest** of all analyses.
- **A Monte Carlo batch has no signature.** The app cannot tell if
  someone changed the numbers in the summary of a batch that you
  received.
- **The coarse sun sensors and the thermal sensor read the eclipse a
  little behind their own time.** The delay is half a step with rkf78 and
  dp87, and a whole step with the other integrators. Their output differs only in
  the one step at a shadow entry or exit (decisions SIM6-1, AR-8).

## 2.38.0 (2026-12-30)

SpaceMissionStudio 2.38.0 connects a run to NASA's core Flight System
(cFS), and lets you choose, design or program the attitude controller of a
spacecraft.

**NASA cFS.** The flight software of a run is on the Software Bus of a cFS
that you built and started on your computer. The apps of cFS get its
messages and command it. They can decide its mode changes and fly a plan.
**Attitude control.** Choose a controller, design your own without code, or
write the law in C. A test shows how each one brings the spacecraft back.
**Satellites.** A gallery with a picture of every satellite of the example
missions gives you a new spacecraft, or another body for the one you have.
**Speed.** All steps of a run are in C++. Long runs with station keeping or
formations take about a quarter of the time.

**Results change by rounding only, with one exception.** The exception is a
formation of your own with the continuous control law. On the way to a new
target, a test run differed by up to 99 m from the version before. Two days
later the difference was 0.15 m. No example uses this law. `docs/changes.md` lists
every change.

**Not tested: cFS on Windows.** cFS needs WSL there, and we did not test
that. No person has tried the cFS guide yet; only automatic tests ran its
steps, on Linux.

A scenario saved with 2.38.0 uses schema version 49 (2.37.0 used
version 46). **2.37.0 and earlier cannot open it.** Every older file
still opens.

The app comes without warranty. It is not intended for flight or
operational use without independent verification. **Help › Disclaimer and
sources...** has the full text, and names the engine, the data and the
methods that come from others. SpaceMissionStudio does not contain cFS. You
get it from NASA, with its own licence. NASA does not endorse this app.

### Added

- **A run on the Software Bus of NASA cFS.**
  `run --cfs 127.0.0.1:1234:2234` puts the flight software of a spacecraft on
  the Software Bus of a cFS that you built and started on this computer. The
  apps of cFS get its messages at real time, and the clock of cFS shows the
  time of the scenario. They can reset the flight software, switch it off,
  change its parameters and its mode, and switch wheels and instruments.
  Without a command, the results are the same as those of a run without cFS.
- **NASA cFS in the window.** **Run › Run**
  connects the next runs to a cFS, tests the connection and writes the files
  for the cFS. While the run goes on, it shows each message with its values,
  the commands and the events of cFS. **Send a command...** sends a command by
  its name. **Results › cFS** keeps the tables, and **Scenario › NASA cFS**
  has the settings of the scenario file.
- **The how-to "Connect a run to NASA cFS"**
  (`docs/user-manual/cfs.md`), from `git clone` to a command. A test does its
  steps with the real cFS.
- **Make a scenario of your own for NASA cFS.** The how-to has new steps for
  it, from an empty scenario to a run. All of template 56 can be made in the forms,
  without the JSON view.
- **Template 56, Flight software modes for NASA cFS.** The
  satellite turns its cells to the Sun when its battery is low. When it is
  charged, it goes back to nadir. The template also runs without cFS.
- **Files for NASA cFS.** `cfs files` and
  `api.cfs_files` write what a cFS needs for a scenario. C headers have the
  message IDs and the structures. A ground tool gets the messages in XTCE
  1.2. There are also the change of the schedule table, and lists of the
  commands and parameters.
  `README.txt` has each step from `git clone` to the run.
- **The settings of cFS in the scenario file** (schema version 47). The
  optional block `cfs` of a spacecraft sets how often each message goes to
  cFS, the message IDs, and the epoch of the mission. An older file opens
  and gives the same results.
- **Commands and API for cFS.** `cfs status` tests the connection, `cfs describe` lists the messages and
  commands of a scenario, and `cfs send` sends a command. The API has
  `api.run(..., cfs=...)`, `api.cfs_status`, `api.cfs_description` and
  `api.cfs_send`. The page is `docs/models/cfs.md`.
- **NASA cFS flies a plan.** The
  files for cFS can have the command schedule of an operations plan, as a
  table for the app SC (Stored Command). `cfs files --plan` and **With the
  commands of the plan** on **Run › Run** write it.
  `run --cfs-plan`, or a tick in the window, starts it with the run. The
  button **Start the plan** and `cfs start-plan` start it later.
- **NASA cFS decides the mode changes.**
  **Scenario › NASA cFS** › **Decided by** gives them to the app LC (Limit
  Checker). The files for cFS have the tables. **Results › cFS** shows the
  time of the app, of LC and of the command side by side.
- **Your own flight software program with NASA cFS.** `sil --cfs`, `api` and the mode SIL of **Run › Run** put the
  program on the Software Bus. cFS sends the commands that the program
  declares, and gets its answers and its events. `cfs describe --sil` and
  `cfs files --sil` list its commands.
- **A run with NASA cFS can be repeated without cFS.** Each run writes its messages to `cfs_messages.txt`. **Repeat
  without cFS** on **Results › cFS**, or `run --repeat-commands
  cfs_messages.txt`, runs again with them. The results are the same, bit for
  bit, and the run does not wait for real time.
- **The Timeline shows cFS.** Each command for the flight software and each
  event of the apps of cFS has a row.
- The files for cFS have entries for its apps HK (Housekeeping) and DS (Data
  Storage).
- **Choose the attitude controller of a spacecraft.** The new group
  **Controller** on the **Attitude** page has the standard MRP feedback, and
  the same without its integral term. Two steering laws keep the turn rate
  below a limit. Each has fields for its values, with units. A low-pass
  filter on the torque is there too. Until now, this took typing on
  **Software › Modules and modes**.
- **Design your own attitude controller, without code.** The group
  **Controller** on the **Attitude** page has the new choice **Your own
  design**. Give gains for each axis, a gain matrix (from an LQR design, for
  example) or a state space. Add low-pass, notch and lead-lag filters, a
  deadband and torque limits. The form shows the margins, the settling time
  and the overshoot while you type.
- **Your design flies as compiled C.** The flight software export has the
  same C file. A check before the run names a design that is not stable.
- **Write your own attitude control law in C.** **Attitude › Controller
  test › Control law in C...** writes a C file with a law that works, with
  the gains of your spacecraft's controller. You change that file only. The
  app keeps the pointing mode, the sensors and the commands to the actuators.
- **Controller test.** The new page **Attitude › Controller test** turns the
  spacecraft away from its target and shows how each controller brings it
  back. It gives the settling time, the overshoot, the final error, and the
  largest torque, rate and wheel speed. **Use this controller** takes the one
  that you pick. The command `controller-test` does the same.
- **Test your law beside the other controllers.** The controller test builds
  your law and flies it in its own process, with the same turn. The command
  `controller-test` has the new option `--programs`.
- **Fly in SIL Mode...** on **Software › Firmware** puts the program of an
  attitude project into **Run › Run**, for the whole mission.
- **Frequency response of the attitude loop.** **Attitude › Control margins**
  draws the gain and the phase about each body axis, for each controller.
  **Calculate the spread** gives the smallest margins when the inertia is
  uncertain.
- **Template 57:** a satellite that turns to the Sun with a steering law, at
  0.3 deg/s or less.
- **A gallery of all satellites.** **Choose a satellite...** on the
  **Spacecraft** page shows every satellite of the example missions with a
  picture: 45 satellites in 57 versions, with a filter by name, instrument,
  mass and kind. The chosen one becomes a new spacecraft with its 3D model,
  mass, surfaces and everything it has on board. It takes the place of
  **New from template...**, which had four satellites.
- **Swap a spacecraft's satellite.** **Choose another satellite...** on the
  **3D model** page puts another satellite in place of the one there: only
  its body, or everything on board too. It lists each value that changes
  before it does, and one **Undo** takes it back.
- **A satellite works in a blank scenario.** The gallery compares the
  scenario with the satellite and offers to set what is missing: the
  simulated attitude, the Sun in the gravity model, and the dynamics step of
  its mission.
- **Fields for two parameters that only the JSON box could set.** A
  reaction wheel has a **Location**, which its jitter uses. A thruster has
  **Apply the minimum on-time**. Without it, a run does not use the
  **Minimum on-time**, as before.
- Transparency: the script and the calls of a scenario show the switch
  between pointing modes, with each value and message that it reads.

### Changed

- **Runs take less time: all their steps are in C++.** The app's own modules that work in each step of a run are in C++
  now, for example the controllers, the sensors, the shadows and the arms. Together, 40 days of six examples with
  station keeping, formations or thrust take 70 s instead of 289 s. The robotic arm example takes 10 s instead of 35 s.
  Both installers have the new modules. An install from source uses the Python ones.
- **The results change by rounding only, with one exception.** On a processor with AVX-512, most examples stay the
  same, bit for bit. On another processor, the new modules round differently: a magnetic rod's command moves by up to
  0.07 % of its peak, and an accelerometer's reading by 0.1 %. **The exception** is a formation of your own with the
  continuous control law. In a test run it differed by up to 99 m on the way to a new target, and by 0.15 m two days
  later. The version in Python alone differed by up to 110 m between two processors. No example uses this law.
  `docs/changes.md` lists the change of each output.
- **Python still works in a step in five cases.** These are your own plugins, overrides from a file, the live view, a
  debug run and solar cells that age.
- **The scenario file moves from version 46 to 49.** Version 47 adds the settings of NASA cFS, 48 the table of your own
  controller, and 49 the firmware projects that are a control law. Older files open as before, and these steps change
  no result.
- **The installers stop at code of NASA cFS.**
  The check that no package has code of a ground tool now looks for it too.
- **Sources and credits** names NASA cFS, Yamcs and AIT-Core, the programs
  that a run can work with. The known limitations have the limits of both
  links.
- **A flight software program in the loop answers sooner, with the same
  results.** The exchange of each step is now in C++. The median of a
  round trip went from 0.18 ms to 0.14 ms with a socket, and from 0.40 ms to
  0.11 ms with pipes.
  While Python computes in the same process, it is 0.3 ms, not 16 ms as before.
  The Python exchange stays for an installation from source.
- The progress of a run shorter than 0.1 day is in minutes or seconds, for
  example "Propagating: 3.8 of 15 min". Before, it was "day 0.00 of
  0.0104167".
- **Control gains that act on nothing are hidden.** They showed also when
  the spacecraft had another controller. They stay in the file. The scenario
  files and the results do not change.
- **NASA cFS**, **Ground link** and **Modules and modes** say what they wait
  for when there is nothing to edit yet. They were grey without a reason.
- A list of messages for a spacecraft without flight software names the two
  settings that give it one.
- The interface document of exported flight software lists the parts that stay
  in the simulation without "Python" in their names.
- **No more JSON boxes in the forms.** The box "Advanced: other parameters
  (JSON)" is gone from the pointing parameters, the control gains, and each
  sensor and actuator. A scenario that sets a parameter without a field
  keeps it. The page names it, and you can change it with **JSON** at the
  top of the Scenario page. The files and the results do not change.
- **A pointing mode without parameters only says so.** The note about
  unticked parameters and **Reset to template** do not show there.
- **A save copies the app's own meshes.** A satellite of the gallery with an
  imported mesh has it copied into `meshes/` beside the scenario.

### Fixed

- On Windows, the steps of a run at real time started up to 25 ms late. A
  sleeping program wakes there each 15.6 ms only. During such a run the app
  now asks Windows for timers of 1 ms.
- **The reference said that the installers carry no zig.** They do; the text
  of `fil size` says so now.
- **An exported script of a spacecraft with a rate servo in its chain runs
  again.** The script wrote no inertia for the servo, so its own check
  stopped it. The runs in the app were right.

### Who should update

- **Everyone who works with NASA cFS:** a run can be on its Software Bus.
  Start with `docs/user-manual/cfs.md` and template 56. Do it on Linux.
- **Everyone who sets up attitude control:** the group **Controller** on
  the **Attitude** page, and **Attitude › Controller test**. Template 57 has
  a steering law.
- **Everyone who starts a new scenario:** **Choose a satellite...** on the
  **Spacecraft** page.
- **Everyone who has long runs:** they take less time in the installed app.
- **Everyone who flies a formation with the continuous control law:** run it
  again, and read `docs/changes.md` first.
- **Everyone who shares scenario files:** the scenario file goes from
  schema version 46 to 49. **A file saved with 2.38.0 does not open in
  2.37.0 or earlier.** Every file saved with an earlier version opens. A
  team updates together.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.38.0_amd64.deb` replaces 2.37.0. On Windows, the
  setup program does the same. Check each file against `SHA256SUMS-linux`
  or `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **cFS on Windows is not tested.** cFS has no version for Windows. It needs
  WSL there, and we did not test that. On Windows, only a test program in
  place of cFS was connected to a run.
- **No person has tried the cFS guide yet.** Automatic tests ran its steps on
  Linux with the real cFS. Tell us which step is not clear.
- **The link to cFS is for one computer and one spacecraft.** It has no
  password. A run with cFS takes as long as its simulated time. Runs longer
  than one hour with the real cFS are not tested. The link is for
  simulation. It is not flight software.
- **A controller test does not qualify a controller for flight.** It flies
  your scenario from one attitude. The margins of your own design come from
  a linear model of the loop.
- **An install from source needs a build for your own design of a
  controller.** The installers have it. `cpp/README.md` says how to build it.
- **The satellites of the gallery are generic designs** of this app. They
  are not copies of real satellites. After a swap of the body only, set the
  attitude gains again.
- **The ground link stays on one computer too.** It uses only the address
  127.0.0.1, because it has no password and no encryption. It is for a
  simulation, not for a real spacecraft. AIT-Core gets the telemetry, but
  cannot send commands. The app contains no ground tool: get it from its
  makers.
- **Nobody who is new to Yamcs has tried its how-to yet.** Tests on Linux
  ran its commands with the real Yamcs. Its steps for Windows were tried on
  Windows Server, not on Windows 10 or 11.
- **A payload is beside the run.** Its data, power and heat count in a run
  only after you select **Pass on**. The numbers are first estimates. The
  page of each kind lists what it leaves out.
- **The view of a camera on the ground has no clouds and no terrain.** It
  starts at the centre of the spacecraft.
- **An install from source has no C++ parts.** It has no ground link and no
  link to cFS, and its Earth keeps 10 km for each pixel. It shows the web
  pages and uses the Python calculations, as before. They need more time,
  and the results differ by rounding only.
- **Arms, booms and docking are first models.** The segments are rigid.
  Drag, solar pressure and shadows do not see them. Spacecraft that miss
  the port go through each other in a run; a contact study shows the
  touch, beside the run. The control gains do not change when two
  spacecraft join. The model pages list every limit.
- **A guided approach has an ideal force and exact navigation.** It uses no
  thrusters and no propellant of a tank, and it has no abort.
- **The body rate shows in the 3D view after the run**, not while it goes
  on.
- **The 3D views need OpenGL 3.3** in the installed app. Without it, for
  example in some virtual machines, the view says so in place of the
  picture.
- **NumPy's developers call its build with GCC on Windows experimental.**
  The project runs NumPy's own tests on each build, and compares every
  template of the installed app with its recorded results.
- **The Windows app cannot read STEP files.** Import STL, OBJ or glTF. On
  Linux, STEP import needs the optional reader, which the installers do not
  carry.
- **The command of magnetic torque rods can differ a little between
  computers.** In a few steps, Basilisk's solver does not converge, and the
  last digits decide the result (decision CI-12).
- **The orbit tools are first estimates.** Orbit knowledge comes from
  noise and geometry, not from an orbit determination. Coverage has no
  clouds and no terrain. Each page names what it leaves out.
- **A SIL run does not run the Mission Sequence.** A flight software export
  and SIL refuse a spacecraft with a detumble or a guided approach.
- **Firmware in the loop runs on your computer, not on your board.** It
  shows errors in the code's logic. It does not show the timing, the
  registers or the drivers of the target processor.
- **A run has no relativity and no tides.**
  `docs/reference/limitations.md` estimates what that leaves out.
- **Meshed thermal models still take the longest** of all analyses.
- **A Monte Carlo batch has no signature.** The app cannot tell if
  someone changed the numbers in the summary of a batch that you
  received.
- **The coarse sun sensors and the thermal sensor read the eclipse a
  little behind their own time.** The delay is half a step with rkf78 and
  dp87, and a whole step with the other integrators. Their output differs only in
  the one step at a shadow entry or exit (decisions SIM6-1, AR-8).

## 2.37.0 (2026-12-30)

SpaceMissionStudio 2.37.0 connects a run to a ground tool, and tells what
the payloads of your satellite deliver.

**Ground link.** A run sends its telemetry to a ground tool on the same
computer, for example Yamcs, while it goes on. The ground tool can send
commands to the run. The app writes the configuration files for the tool.
**Payloads.** Eight kinds, from a camera and a radar to a signal receiver,
have their own pages. Each gives what the instrument delivers, its data,
power and heat.
**The Earth.** The 3D view shows the Earth 16 times sharper, and what your
cameras see on the ground. A click on the map gives the times for a picture
of that place.

The window opens as fast again as before 2.36.0, and the thermal model of a
detailed satellite is ready faster.

**The results of your runs do not change.** Quaternions have another order
on the screen: the vector part first, the scalar part last. Saved runs and
CSV files keep their order.

A scenario saved with 2.37.0 uses schema version 46 (2.36.0 used
version 44). **2.36.0 and earlier cannot open it.** Every older file
still opens. The installers are about 90 MB larger, because of the pictures
of the Earth.

The app comes without warranty. It is not intended for flight or
operational use without independent verification. **Help › Disclaimer and
sources...** has the full text, and names the engine, the data and the
methods that come from others. The pictures of the Earth are from NASA's
Blue Marble: Next Generation (NASA Earth Observatory), with the sea floor
from GEBCO.

### Added

- **What the cameras see on the ground.** The 3D View and the 2D map draw
  the outline of the ground that each mounted camera sees, and the strip
  that it has covered so far, during a run and in playback. The outline
  follows the recorded attitude, on the ellipsoid of the Earth, and closes
  along the horizon when the camera sees past it. **Show** has a switch for
  each. A spacecraft needs a camera with a field of view on its 3D model
  (**3D model › Equipment**), and the run needs an attitude. Results do not
  change. The outline and the strip are for planning and for reading, not
  for operations. The manual gives the method, its source (Vallado) and its
  limits.
- **The ground link's packets have a description** (ground link, milestone
  1). `spacemissionstudio.ground_link` describes the packets of a run. They
  hold the ports of the flight software and the state of the spacecraft and
  its parts. It writes them as a file in XTCE 1.2, with units and alarm
  limits. The page is `docs/models/ground-link.md`.
- **The installers build the ground link's part in C++** (ground link,
  milestone 1). It is an extension of Basilisk that makes the packets in a
  run.
- **A run sends its telemetry to a ground tool** (ground link, milestone
  2). `run --ground-link tcp:10015` sends CCSDS space packets to a tool on
  this computer while the run goes on, over TCP or UDP. The tool also gets
  the events of the run as they happen. `ground-link files` writes the
  files that the tool needs, and `ground-link describe` lists the packets.
  `sil` has the option too. The API has `api.run(..., ground_link=...)`,
  `api.ground_link_files` and `api.ground_link_description`. The results of
  a run are the same with the link and without it.
- **A ground tool can send commands to a run** (ground link, milestone 3).
  With `--ground-commands`, a run takes commands to tell the flight software
  which wheels it may use, to switch an instrument or the transmitter, and
  the commands of a flight software program (`sil`). The run checks and
  answers each one. It writes them into a record, and `--repeat-commands`
  gives the same results again, bit for bit. A comparison of two runs shows
  whether commands took part.
- **The scenario file says which packets go out and how often** (ground
  link, milestone 3; schema version 46). A spacecraft can have a
  `ground_link` with the intervals of its packets, and with names, units and
  ranges for the commands of its flight software program.
- **Files for Yamcs and AIT-Core** (ground link, milestone 4).
  `ground-link files --tool yamcs` writes a configuration folder for the
  Yamcs server, and `--tool ait` the telemetry files of AIT-Core. A plugin
  can add a writer for another tool (`api.add_ground_tool_writer`). The app
  does not start a ground tool and has no part of one.
- **The window has the ground link** (ground link, milestone 5). **Run ›
  Run** has a section **Ground link**: the transport, the port, commands on
  or off, and the files for the ground tool. During the run it shows the
  packets, the commands and the events. **Results › Ground Link** has the
  same tables after the run, and repeats a run with its commands.
  **Scenario › Ground link** sets which packets go out and how often.
- **A how-to for a run in Yamcs** (ground link, milestone 5).
  `docs/user-manual/ground-link.md` goes from a scenario to its telemetry in
  Yamcs. **How-to** on **Run › Run** opens it in the app. The glossary
  explains the words, such as APID and XTCE.
- **Radar and laser altimeters as a payload** (decisions PAY-21 to PAY-23).
  **Scenario › Payloads** gives the error of the height, the footprint, and
  the distance between the ground tracks when they repeat. After a run, a
  map shows the ground track. Jason-3's 127 orbits in 9.9156 days and its
  315.55 km between the tracks come out as published. Template 55 has one.
- **A broadband antenna with several beams as a payload** (decisions PAY-27
  to PAY-30). **Scenario › Payloads** gives the capacity of up to 127
  beams, and draws them on the ground. Beams that use the same part of the
  band disturb each other. After a run, a table shows how
  long each of your places has a link. The published data rates of three
  constellations come out within 1 Mbit/s of 559 to 674 Mbit/s. Template 55
  has one.
- **Thermal infrared camera as a payload** (decisions PAY-13 and PAY-14),
  with a cooled detector or a microbolometer. **Scenario › Payloads** gives
  the smallest temperature difference (NEdT), the smallest fire, the
  saturation, the sharpness, the data and the power of the cooler. The
  numbers are compared with Landsat 8 TIRS and with CIRC. Template 55 has
  one.
- **Weather profiles from GNSS (radio occultation) as a payload** (decisions
  PAY-18 to PAY-20), with GPS, Galileo, GLONASS and BeiDou. **Scenario ›
  Payloads** gives the profiles in a day, their time, movement and
  resolution. After a run, a map shows where each one is, and **Save
  CSV...** writes them all. A day of MetOp has 641 profiles, against 636 in
  a published simulation. Template 55 has one.
- **The payloads on the globe and the 2D map** (decision PAY-31). The
  outline of a camera, a radar, an altimeter or a broadband antenna shows
  on the ground, with the strip that it has covered. The times at which a target is in view count them too.
- **Pass the values of a payload on to the run** (decisions PAY-7 to PAY-9).
  **Scenario › Payloads** gives the data and the power of a payload to an
  instrument of the memory and the battery, its heat to a node of the
  thermal model, and its detector to the operations plan. It does this only
  when you select **Pass on**. A warning tells when the payload was edited
  after that. The command `payloads` has `--pass-on`.
- **Imaging radar (SAR) as a payload** (decisions PAY-10 to PAY-12).
  **Scenario › Payloads › Add** now offers the kinds of payload. The radar
  has a strip and a spotlight mode. The page gives its resolution, noise,
  false images, pulse repetition, data, power and heat, from the design and
  along a run. The numbers are compared with TerraSAR-X and Sentinel-1.
  Template 55 has a radar next to its camera.
- **Signal receiver as a payload** (decisions PAY-15 to PAY-17), for ships
  (AIS), aircraft (ADS-B) or devices on the ground (IoT). **Scenario ›
  Payloads** gives the area in reach, the radio link, the messages lost in
  collisions and the transmitters noticed in a pass. After a run, it gives
  the same for each region that you type. The numbers are compared with
  Reports ITU-R M.2084 and M.2413. Template 55 has one for ships.
- **A camera for other satellites and debris as a payload** (decisions
  PAY-24 to PAY-26). **Scenario › Payloads** gives the faintest and the
  smallest target that it detects. After a run, a table shows which of the
  other spacecraft and of your own targets it detected, and when they were
  in sunlight and bright enough. The published goals of the Space-Based
  Visible sensor come out within 0.6 magnitudes for high orbits. Template
  55 has one.
- **Payloads, with a camera as the first kind** (decisions PAY-1 to PAY-6,
  schema 45). The new page **Scenario › Payloads** tells what a line-scan or
  frame camera with one band or more gives: the ground resolution, the
  strip, the signal-to-noise ratio, the sharpness, the data, the area in a
  day and the mean power. After a run it shows the same along the run, with
  the recorded attitude and the Sun at the place. The command `payloads`
  does it without the window. Template 55 is the example. A payload is
  beside the run, so no existing result changes.
- **Targets on the globe and the map.** The 3D View and the 2D map mark
  the targets of **Scenario › Operations**, and highlight each one while a
  camera sees it, during a run and in playback. The Timeline lists these
  times (**Targets in view**) beside the planned activities. They come from
  the recorded attitude: they tell what the camera saw, not the plan.
- **Click the map to plan a picture.** A click on the 2D map opens a panel
  with the place and the times at which a spacecraft of the run can take a
  picture of it, with the angle off nadir and the elevation of the Sun.
  **Add target** puts the place into **Scenario › Operations**. Clouds, the
  time to turn, power and memory play no part in these times; **Run ›
  Plan** looks at the last three. For planning, not for operations.
- **A camera on the satellites of templates 35 and 36**, at the opening of
  their telescope, with a field of view of 15° (from the swath and the
  altitude of Landsat 8; NASA and USGS). Their results do not change.

### Changed

- **The telemetry of a SIL run leaves from C++** (ground link, milestone
  2). `sil --telemetry-port` sends the same bytes as before.
- **Quaternions are shown as Markley and Crassidis write them.** The 3D
  view, the plots, the readout, **Compare** and **Results › Output** now
  show the vector part first and the scalar part last: q1, q2, q3 and
  "q4 (scalar)". The 3D view of 2.36.0 showed the scalar part first, as
  "q0 (scalar)". The attitude is the same: only the order and the names
  changed, not the signs. The results, the saved runs, the CSV files and
  the firmware interface keep their order, with the scalar part first.
- **The Sun sensors' fields of view are off at first in the 3D view.**
  Their wide cones hid the spacecraft. **Show › Sun sensor fields of
  view** shows them. **Fields of view and plumes** sets the others, as
  before.
- **The Earth in the 3D View is 16 times sharper.** Close up it now shows
  0.6 km for each pixel at the equator, before 10 km. The view loads only
  the part that you see, so it opens as fast as before. The picture is
  NASA's Blue Marble: Next Generation (July 2004, NASA Earth Observatory).
  The sea now shows its floor, from the data of GEBCO: that is how deep it
  is, not how it looks. The 2D map uses the same new picture. The
  installers grow by about 90 MB. An install from source draws the view
  without the C++ part, and its Earth keeps 10 km for each pixel.
- **Orbits, ground tracks and arrows in the 3D View are thicker:** 2 pixels
  for the lines and 2.5 for the arrows, before one pixel. The heads of the
  arrows are wider too. On a screen with small pixels the lines are now as
  wide as on any other.
- **A thermal model of a detailed satellite is ready faster** (decision TSP-1). The search for the parts that
  touch face to face took 1 to 5 s for each of the detailed 3D models. It now takes 0.1 to 0.2 s. The contacts,
  their areas and the results stay the same: the areas differ by less than 1e-11 of their value.

### Fixed

- **The fields of a form no longer move to the right by themselves.** On the
  spacecraft's pages **Attitude** (with magnetic momentum management on) and
  **Orbit control and propulsion** (with phasing or formation keeping on),
  the fields moved in steps to the right edge, jumped back and started
  again. 2.35.0 and 2.36.0 have this fault in the installed app. It changed
  no value in a scenario.
- **The plots show the whole run when it ends.** In some runs, **Results ›
  Plots** stopped at the last picture drawn during the run, up to 0.3 s
  before its end. A run of 24 hours then showed 22, until you
  changed something on the page. This was also so in earlier releases. The
  results, the saved runs and the exports were always complete.
- **The window opens as fast again as before 2.36.0.** In 2.36.0 every
  template got a detailed 3D model, and Home read and checked each model
  in full to show the cards. That doubled the time the window took
  to build (0.85 s to 1.72 s on one test machine). Home now reads only
  what a card shows. Opening a template still reads and checks the whole
  file.
- **Ground stations and targets stay visible close to the Earth.** The 3D
  View hid those away from the equator when the camera was near the ground, for
  example beside a satellite in a low orbit. In 2.36.0 and earlier this
  was so for the ground stations.

### Documentation

- **The ground link in the requirements, the interface document and the
  security analysis** (ground link, milestone 6): SRS-F-33, ICD-13 and S-20.
  A check in the installer builds makes sure that no code of a ground tool is
  in a package.
- **The how-to for a run in Yamcs has steps for Windows.** The makers of
  Yamcs give a package for Linux only. The page says which file of theirs to
  add, and `next_steps.txt` has the command that starts Yamcs on Windows.
- The manual, the glossary and the sources define the convention of the
  quaternions. The developer documentation asks for it in new work.

### Who should update

- **Everyone who tests with a ground tool:** Yamcs, AIT-Core or a tool that
  reads XTCE can now show a run. Start with
  `docs/user-manual/ground-link.md`.
- **Everyone who sizes a payload or plans pictures:** template 55 has the
  payloads, and templates 35 and 36 have a camera.
- **Everyone who has 2.35.0 or 2.36.0:** on two of the spacecraft's pages,
  the fields could move away while you wanted to use them.
- **Everyone who has long runs:** in earlier versions, the plots could stop
  short of the end of a run until you changed something on the page.
- **Everyone who reads quaternions in the window:** the scalar part is now
  the last one. A script that reads saved runs or CSV files needs no change.
- **Everyone who shares scenario files:** the scenario file goes from
  schema version 44 to 46. **A file saved with 2.37.0 does not open in
  2.36.0 or earlier.** Every file saved with an earlier version opens. A
  team updates together.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.37.0_amd64.deb` replaces 2.36.0. On Windows, the
  setup program does the same. The files are about 90 MB larger. Check each
  file against `SHA256SUMS-linux` or `SHA256SUMS-windows`, or its signed
  provenance with `gh attestation verify <file> --repo
  0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **The ground link stays on one computer.** It uses only the address
  127.0.0.1, because it has no password and no encryption. It is for a
  simulation, not for a real spacecraft. AIT-Core gets the telemetry, but
  cannot send commands. The app contains no ground tool: get it from its
  makers.
- **Nobody who is new to Yamcs has tried the how-to yet.** Tests on Linux
  ran its commands with the real Yamcs. Its steps for Windows were tried on
  Windows Server, not on Windows 10 or 11.
- **A payload is beside the run.** Its data, power and heat count in a run
  only after you select **Pass on**. The numbers are first estimates. The
  page of each kind lists what it leaves out.
- **The view of a camera on the ground has no clouds and no terrain.** It
  starts at the centre of the spacecraft.
- **An install from source has no C++ parts.** It has no ground link, and
  its Earth keeps 10 km for each pixel. It shows the web pages and uses the
  Python calculations, as before. The results are the same.
- **Arms, booms and docking are first models.** The segments are rigid.
  Drag, solar pressure and shadows do not see them. Spacecraft that miss
  the port go through each other in a run; a contact study shows the
  touch, beside the run. The control gains do not change when two
  spacecraft join. The model pages list every limit.
- **A guided approach has an ideal force and exact navigation.** It uses no
  thrusters and no propellant of a tank, and it has no abort.
- **The body rate shows in the 3D view after the run**, not while it goes
  on.
- **The 3D views need OpenGL 3.3** in the installed app. Without it, for
  example in some virtual machines, the view says so in place of the
  picture.
- **NumPy's developers call its build with GCC on Windows experimental.**
  The project runs NumPy's own tests on each build, and compares every
  template of the installed app with its recorded results.
- **The Windows app cannot read STEP files.** Import STL, OBJ or glTF. On
  Linux, STEP import needs the optional reader, which the installers do not
  carry.
- **The command of magnetic torque rods can differ a little between
  computers.** In a few steps, Basilisk's solver does not converge, and the
  last digits decide the result (decision CI-12).
- **The orbit tools are first estimates.** Orbit knowledge comes from
  noise and geometry, not from an orbit determination. Coverage has no
  clouds and no terrain. Each page names what it leaves out.
- **A SIL run does not run the Mission Sequence.** A flight software export
  and SIL refuse a spacecraft with a detumble or a guided approach.
- **Firmware in the loop runs on your computer, not on your board.** It
  shows errors in the code's logic. It does not show the timing, the
  registers or the drivers of the target processor.
- **A run has no relativity and no tides.**
  `docs/reference/limitations.md` estimates what that leaves out.
- **Meshed thermal models still take the longest** of all analyses.
- **A Monte Carlo batch has no signature.** The app cannot tell if
  someone changed the numbers in the summary of a batch that you
  received.
- **The coarse sun sensors and the thermal sensor read the eclipse a
  little behind their own time.** The delay is half a step with rkf78 and
  dp87, and a whole step with the other integrators. Their output differs only in
  the one step at a shadow entry or exit (decisions SIM6-1, AR-8).

## 2.36.0 (2026-12-29)

SpaceMissionStudio 2.36.0 simulates spacecraft with moving parts. Robotic
arms and booms move on their joints. Solar arrays open on springs during a
run. Two spacecraft can dock, stay joined and separate, one can fly to the
port of the other by itself, and an arm can catch it. You see all of it
move in the 3D view.

Each example mission now has a detailed satellite of its own, with solar
wings, blankets, antennas, wheels and tanks. On nine of them, the solar
panels turn to the Sun on drives. The 3D view shows the orbit and the
attitude in numbers, also while a run goes on. The body rates appear once
the run has finished. The ground track has a colour of its own.

**Some results change**, also in your own scenarios. The app now runs on
Basilisk 2.13.0, which corrects several of its models:

- Solar pressure on a spacecraft with facets is 0.5 % smaller.
- Thrusters use up to 0.6 % more propellant, and the first momentum dump
  comes one flight software step earlier.
- The noise of gyros and magnetometers has other random values, with the
  same statistics.

A meshed thermal part in a moved or turned group had wrong temperatures.
They are right now. The planned battery of **Run › Plan** counts the power
of the solar arrays. The example missions with an attitude give other
numbers, because their satellites are new. A blanket or the cells of a panel
close over a face no longer shade that face. `docs/changes.md` lists every
change with its size and its cause.

A scenario saved with 2.36.0 uses schema version 44 (2.35.0 used
version 38). **2.35.0 and earlier cannot open it.** Every older file
still opens.

The app comes without warranty. It is not intended for flight or
operational use without independent verification. **Help › Disclaimer and
sources...** has the full text, and names the engine, the data and the
methods that come from others.

### Added

- **The 3D view shows the orbit and the attitude in numbers** (VAL-1 to VAL-6), while a run goes on and in playback. One sheet has the altitude, the speed and the osculating elements. The other has the quaternion and the 3-2-1 Euler angles, from EME2000, RTN or LVLH, and, once the run has finished, the body rate from EME2000 in body axes. Each sheet names its frame. **Show** sets each one on or off, selects the spacecraft and copies the values; `V` hides both. The C++ view computes the numbers, so a run does not wait for them.
- **Arms and booms that move during a run** (decisions MB-1 to MB-8,
  schema 39). A spacecraft can carry chains of hinged or sliding
  segments. You plan the moves of each joint, and the body turns and
  shifts with them. The motion comes from Basilisk's own multi-body
  parts. The spacecraft's **Mass and drag** page has the two tables, and
  **Results** shows each joint's position, rate and motor torque or
  force. The model page "Arms and booms" has the
  method, its sources and its limits. No existing result changes.
- **Solar panels that turn on eight more satellites** (decisions SM-12 and
  SAD-13). The satellites of templates 03, 06, 26, 35, 36, 48 and 52 and
  the relay of template 49 have solar array drive mechanisms. You can see
  the drives in the 3D model, and Results › 3D View turns the panels to
  the Sun. Satellites that point their body at the Sun keep fixed panels.
- **Contact studies** (decisions MB-19 to MB-24, schema 42). A study shows
  how two spacecraft touch at the ports of a docking, or how one touches
  flat ground: the force, the rebound, and whether the ports join. The new
  page **Scenario › Contact** sets it, runs it and draws it, and the
  command `contact` does the same without the window. The contact is that of
  Basilisk's `MJScene` with the MuJoCo library. A study is beside the run
  and leaves out all devices, the propellant, the moving parts, the flight
  software and the orbit; the page and the guide say so. No existing result
  changes.
- **Solar arrays and booms that open during a run** (decisions MB-9 to
  MB-12, schema 40). A joint can open on a released spring hinge or a
  motor, and latch. The body feels the release and the latch-up shock,
  and the open array then swings. Segments can carry solar cells, so the
  power starts when the array opens. **Results** shows when each joint is
  released and latches, and the power of its cells. The model page "Arms
  and booms" has the method, its sources and its limits. No existing
  result changes.
- **Sources of the satellites' units** (decision SM-1). The page of
  sources has a table of the published sizes and masses that the
  satellites of the templates follow, with a link for each.
- **Solar array drives that you can see** (decision SM-11). The satellite
  of template 51 now has its drive mechanisms in the 3D model. One wing
  turns on a drive with a slip ring and a yoke. The other one has two
  small drives, one for each axis. Results › 3D View turns the shaft, the
  yoke and the boom with the wing, in the results and in a live run. The
  wings sit 0.45 m further out for this, so the results of template 51
  change a little.
- **Docking and separation of two spacecraft** (decisions MB-13 to MB-18,
  schema 41). Two spacecraft can start the run joined at their ports, or
  join when they meet, and separate again with a push. More than one
  docking makes a stack. The new page **Scenario › Docking** sets the
  ports, the capture, the separation and the stiffness of the port.
  **Results** shows when the ports are joined, the gap, and the force and
  the torque that the port carries. The model page "Docking and
  separation" has the method, its sources and its limits. No existing
  result changes.
- **Guided approach to a port** (decisions MB-25 to MB-29, schema 43). A
  spacecraft can fly to the port of another one by itself. It goes to a
  standoff point, waits, closes in along the axis of the port and joins.
  **Scenario › Docking** has the new group **Guided approach** with the
  distances, the speeds and the largest force. **Results** shows the
  distance from the path, the force, the velocity change and the
  propellant. The force is ideal and the navigation exact. The model page
  "Docking and separation" has the method, its sources and its limits. No
  existing result changes.
- **The loads in each joint of an arm or a boom** (decisions MB-34 to
  MB-36). **Results** shows the force and the torque that each joint
  carries, a spacecraft on the arm included. The model page "Arms and
  booms" has the method, its source and its limits. No existing result
  changes.
- **Arms and booms move in the 3D View** (decisions MB-37 to MB-39), also
  while a run goes on. Give a joint of the 3D model the name of the segment,
  and its parts move with it. A segment without parts is drawn as a box with
  its mass and inertia.
- **An arm that catches a spacecraft** (decisions MB-30 to MB-33, schema
  44). The port of a docking can be on a segment of an arm or a boom. The
  arm then catches the other spacecraft, holds it, moves it and lets it go.
  **Scenario › Docking** has the new choice **Port 1 is on**. A check warns
  when the motors of the arm are weak for the load. The model page "Docking
  and separation" has the method and its limits. No existing result
  changes.
- **Template 53, a robotic arm catches a satellite** (decision MB-40): a
  150 kg satellite flies to the arm of a 330 kg platform by itself. The arm
  catches it, moves it and lets it go. A telescopic boom takes a camera out.
- **Template 54, separation and solar array deployment** (decision MB-40): a
  carrier pushes a microsatellite away. Its two folded wings open on
  springs, latch and charge the battery. A contact study shows a touch at
  the port.
- A category "Robotic arms, booms and docking" on Home.

### Changed

- **The app now runs on Basilisk 2.13.0** (from 2.12.0). Some results
  change a little. Solar pressure on a spacecraft with facets is 0.5 %
  smaller, and thrusters use up to 0.6 % more propellant. The first
  momentum dump comes one flight software step earlier. Gyro and
  magnetometer noise gives other random values. `docs/changes.md` lists
  every change with its cause.
- **Exported flight software needs a C11 compiler** (it was C99), because
  Basilisk's C code does. GCC, Clang and Visual Studio 2019
  (16.8) or later have it.
- **The frames of the 3D view are at recorded times** (VAL-3). Before, a frame between two samples showed a point on the straight line between them, which is inside the orbit. The results of a run do not change.
- **The results of templates 06, 26, 35, 36, 48 and 52 change** (decision
  SM-12). Their panels follow the Sun now, so they make more power, and
  they flex a little. `docs/changes.md` has the numbers. Your own
  scenarios do not change.
- **A satellite without attitude faces the Earth in the 3D view when its
  panels are on drives** (decision SAD-13). Templates 03 and 49 are drawn
  like this. Their runs give the same results. The power budget of 03
  has 10 W more for the drives.
- **Explain warns less about flexing solar arrays** (decision SM-12). When
  all arrays follow the Sun, a recording too slow to show the flexing is
  a plain note now. Arrays without such a drive keep the warning.
- **Detailed satellites in every template** (decisions SM-1 to SM-4).
  Each satellite now has its own shape and payload. It has solar wings
  with hinges, blankets, radiators, antennas, wheels, tanks and
  electronics, each with its size, place and mass. A new spacecraft and the spacecraft
  presets have one too.

  The mass properties and the surfaces of the
  templates come from these models, so **the results of the templates with
  an attitude change**. `docs/changes.md` has the numbers. Your own
  scenarios do not change.
- **Drawn covers do not shade any more** (decision SM-5). A blanket
  or the cells of a panel lie within 25 mm over a face of the surface
  model. They no longer count as a shadow on that face, or as an obstacle
  in front of a sensor on it.
- **The temperature map shows the faces under blankets and solar cells**
  (decision SM-9). It leaves out the parts that only cover an outer face.
- **Generate a thermal model from a detailed 3D model** (decision SM-6).
  The model has more than 40 parts: the dialog then proposes a node for
  each part of the surface model. The other parts get one node per group.
- **Customize leaves the parts of a detailed satellite to the 3D model
  editor** (decision SM-8). The page of the spacecraft says so. All other
  settings are in the dialog as before.
- **The ground track has a colour of its own.** On the globe and on the 2D
  map of **Results › 3D View**, each spacecraft's ground track is now
  lighter than its orbit and in another colour: a purple orbit has a sky
  blue track. Before, both had the same colour. The legend of the map
  shows both colours for each spacecraft.

### Fixed

- **Meshed thermal parts sit where their group sits** (decision MG-1).
  The thermal mesh left out the place and the turn of a part's group, and
  the angle of a joint. A meshed part of such a group was solved at a
  wrong place, so its sunlight and its view to other parts were wrong.
  **Temperatures change** in a scenario with a meshed part in a moved or
  turned group. No template has one. Parts without a mesh were right.
- **Run › Plan counts the power of the solar arrays** (decision SAD-14).
  It took only the panel of the power budget, so the planned battery was
  too low for a satellite with solar arrays. Such a plan can change. The
  load of the array drives counts too. A satellite without solar arrays
  gets the same plan as before.
- **`reproduce` compares the orbit's angles the shorter way round.** 0° and
  360° are the same direction. A perigee that stays at 0° no longer counts
  as an infinite difference.
- **The test bench for thruster firmware gives each pulse its full
  impulse.** Some pulses lost up to 0.6 %, by a fault of Basilisk that the
  bench now avoids.
- **The 3D view opens at the time you picked.** You click an event in the
  Timeline, then you open **Results › 3D View** for the first time. The
  view now shows that moment. Before, it showed the start of the run.
- **The guides give the right size of the first download:** about 5 MB,
  not about 30 MB.
- **Run › Plan works for a satellite whose panels are on drives.** It
  stopped with "is not a solar array of the spacecraft", when a joint of
  the 3D model held a solar array. The spacecraft form refused such a
  satellite in an orbit-only scenario with the same message.
- **The checks after an edit stay fast when many models are open.** The
  design checks keep 16 models that they have built. The oldest one went
  first, even while you edited it. Now the one used longest ago goes first.
- **A rare error right after the start.** The app loads the simulation
  engine in the background. If you started a run or changed an orbit at
  the same moment, it could stop with a "deadlock detected" message. Now
  the second one waits for the first.
- **The stowed checks use the angles of the joints.** The field of view
  and the launcher envelope were checked with the deployed shape when a
  model folds with joints and has no stowed poses. Now the angle for
  launch of each joint counts.
- **The checks stay quick with detailed 3D models** (decisions SM-7 and
  SM-10). The app keeps the mass properties of each shape instead of
  working them out after every edit. One round of checks builds each model
  once. It takes at most 0.05 s, with the same findings.
- **The re-entry estimate of a detailed satellite takes seconds.** Like
  parts now fall once, and each fall is computed three times faster. The
  numbers are the same.
- **The 3D model editor answers quickly with many parts.** Without the C++
  view, the app now writes the picture without a step that took most of the
  time. The checks of a model with more than 40 parts run in the background.
- **The temperature map of a large mesh appears faster.** The app sends
  the outlines of the elements to the 3D view as arrays now.
- **A clearer message when a meshed thermal case has no solution.** It
  now also names the usual reason: a meshed node whose parts do not
  touch.
- **The ground map shows the Earth again after one failed read of its picture** (MAP-1). Before, the map stayed without the Earth until the app restarted. The log now names the picture and Qt's reason.
- **No stripes in the 3D model editor.** Where a thin blanket lies over a
  panel, the view of an installation from source showed stripes of the
  panel through the blanket. The view now tells depths apart about ten
  times better. The installers draw with another view, which never had the
  stripes.
- **The form of a mission-sequence step has room.** Beside the list of
  steps, the form was so narrow that the Delta-V numbers of a burn were
  cut off. It now has half of the width.
- **Home's blue button shows its icon.** The icon of "Open the starter
  mission" and "Continue" was dark on blue. It is white now.
- **The status bar forgets the old thermal solve.** After you open another
  scenario, it no longer shows the thermal solve of the one before.

### Security

- **The installers contain pillow 13.0.0** instead of 12.2.0. This closes
  55 of the 56 published advisories that Basilisk 2.12.0 made us accept.

### Documentation

- **New pictures.** Every picture of the app shows this version and the
  detailed satellites.
- **Pictures in more guides.** Eight guides had none and now have one.
  They are about the first run, the Customize dialog, your own scenario
  and the 3D View. The others are about the mission sequence, Monte Carlo,
  the design checks and the operations plan.

### Who should update

- **Everyone who meshes thermal parts:** a meshed part in a moved or turned
  group, or on a joint, was solved at a wrong place. Update, and solve such
  a model again.
- **Everyone with thrusters, facets or magnetometers in a scenario:** the
  results move a little with Basilisk 2.13.0. Compare a new run with a new
  run, not with an old one.
- **Everyone who plans arms, deployment or docking:** templates 53 and 54
  show each of them.
- **Everyone who shares scenario files:** the scenario file goes from
  schema version 38 to 44. **A file saved with 2.36.0 does not open in
  2.35.0 or earlier.** Every file saved with an earlier version opens. A
  team updates together.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.36.0_amd64.deb` replaces 2.35.0. On Windows, the
  setup program does the same. Check each file against `SHA256SUMS-linux`
  or `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **Arms, booms and docking are first models.** The segments are rigid.
  Drag, solar pressure and shadows do not see them. Spacecraft that miss
  the port go through each other in a run; a contact study shows the
  touch, beside the run. The control gains do not change when two
  spacecraft join. The model pages list every limit.
- **A guided approach has an ideal force and exact navigation.** It uses no
  thrusters and no propellant of a tank, and it has no abort.
- **The body rate shows in the 3D view after the run**, not while it goes
  on.
- **An install from source has no C++ parts.** It shows the web pages and
  uses the Python calculations, as before. The results are the same. Its 3D
  view has no sheets with the orbit and the attitude.
- **The 3D views need OpenGL 3.3** in the installed app. Without it, for
  example in some virtual machines, the view says so in place of the
  picture.
- **NumPy's developers call its build with GCC on Windows experimental.**
  The project runs NumPy's own tests on each build, and compares every
  template of the installed app with its recorded results.
- **The Windows app cannot read STEP files.** Import STL, OBJ or glTF. On
  Linux, STEP import needs the optional reader, which the installers do not
  carry.
- **The command of magnetic torque rods can differ a little between
  computers.** In a few steps, Basilisk's solver does not converge, and the
  last digits decide the result (decision CI-12).
- **The orbit tools are first estimates.** Orbit knowledge comes from
  noise and geometry, not from an orbit determination. Coverage has no
  clouds and no terrain. Each page names what it leaves out.
- **A SIL run does not run the Mission Sequence.** A flight software export
  and SIL refuse a spacecraft with a detumble or a guided approach.
- **Firmware in the loop runs on your computer, not on your board.** It
  shows errors in the code's logic. It does not show the timing, the
  registers or the drivers of the target processor.
- **A run has no relativity and no tides.**
  `docs/reference/limitations.md` estimates what that leaves out.
- **Meshed thermal models still take the longest** of all analyses.
- **A Monte Carlo batch has no signature.** The app cannot tell if
  someone changed the numbers in the summary of a batch that you
  received.
- **The coarse sun sensors and the thermal sensor read the eclipse a
  little behind their own time.** The delay is half a step with rkf78 and
  dp87, and a whole step with the other integrators. Their output differs only in
  the one step at a shadow entry or exit (decisions SIM6-1, AR-8).

## 2.35.0 (2026-12-28)

SpaceMissionStudio 2.35.0 makes the app faster, on Linux and on Windows.
The plots, the 3D views, the forms of a scenario and the look of the app
are now written in C++. The slow thermal calculations run in C++ too. The
Windows setup program is built with an open-source compiler and holds no
file from Microsoft.

The release also has new tools for the orbit. The app finds an orbit by
what it has to do, and shows how often each place on the Earth is seen. It
estimates how well an orbit can be known, lists the Sun outages of a
ground station, and makes a TLE from a run. A burn can push with thrust
over time. After separation, the torque rods can stop a tumbling
spacecraft. In the 3D view, the planets look like themselves, and a
spacecraft goes dark in an eclipse.

**Some results change.** A run whose thrusters fire in pulses now uses the
integrator rkf45 when the scenario chooses rkf78, the default. Before,
short pulses had the wrong strength. This changes templates 11, 12 and 17,
and your own scenarios with thruster attitude control or with wheel
momentum dumping. If you have such a scenario, run it again.

On Windows, sensor noise takes other values for the same seed than in the
setup programs up to 2.33.0. Apart from the last digits of a thermal
solve, no other result of a run changes.

A scenario saved with 2.35.0 uses schema version 38 (2.34.0 used
version 36). **2.34.0 and earlier cannot open it.** Every older file
still opens.

The app comes without warranty. It is not intended for flight or
operational use without independent verification. **Help › Disclaimer and
sources...** has the full text, and names the engine, the data and the
methods that come from others.

### Added

- **B-dot detumble after separation** (second-pass 42 review, I42-32 and
  I42-28). A spacecraft has a new **Detumble** group
  (scenario field `detumble`, schema 37). With it, the torque rods take out
  the body rate with the B-dot law from the start of the run. The reaction wheels rest until the
  rate stays below a limit for a hold time; then they and the pointing
  mode take over. The gain is typed, or the published one of Avanzini and
  Giulietti (2012).
- **Detumble warnings and results.** The run warns when the flight
  software step makes the law unstable, and when the detumble does not
  end. Results show `<name>.detumble.active`, the body rate and the
  dipole. New template 52 is a 150 kg microsatellite tumbling at 5.4
  deg/s after separation. A scenario without a detumble runs as before.
- **See how often each place on the Earth is seen** (GMAT review GM-02).
  The new page **Orbit › Coverage** gives a map, a table by latitude and
  the numbers of a region: accesses, time in view, mean gap and longest
  gap. It takes one spacecraft or a whole constellation, a cone or a camera
  of the 3D model, several spacecraft at once, and daylight only.
  `spacemissionstudio coverage` does the same and writes the places as CSV.
  The method and its checks are in `docs/models/coverage.md`.
- **Find an orbit by what it has to do** (GMAT review GM-01). The new page
  **Orbit › Orbit design** lists the orbits that repeat their ground track,
  are Sun-synchronous, are frozen, or are Molniya, Tundra or geostationary
  orbits. It shows the ground track on a map and gives the orbit to a
  spacecraft; Undo takes it back. `spacemissionstudio orbit-design` does the
  same. The method and its accuracy are
  in `docs/models/orbit-design.md`.
- **See how well the orbit can be known** (GMAT review GM-05). The new page
  **Orbit › Orbit knowledge** takes the tracking of your ground stations or
  of a GNSS receiver. It shows how well the orbit of the run is known over
  time, and how fast it is lost when the tracking stops.
  `spacemissionstudio orbit-knowledge` does the same. The numbers are an
  estimate from noise and geometry, not an orbit determination. The method,
  its sources and its limits are in `docs/models/orbit-knowledge.md`.
- **The central body looks like itself in the 3D view.** Mars, Mercury, Venus,
  the Moon and Jupiter have their maps, and Eros has its own shape. Each turns
  about its own axis as SPICE has it, and the Sun lights it from the right
  side. Before, they were plain spheres without a direction to the Sun.
- **A spacecraft goes dark in an eclipse in the 3D view**, also while the run
  goes on. The light is the illumination factor of the run's own eclipse
  model.

  Both need the C++ view, which the installers have. In an install from
  source the other bodies stay plain spheres, now lit from the side of the
  Sun.
- **Help › Disclaimer and sources...** shows, offline, what the results are
  not for, and where the engine, the data and the methods come from. The
  About window has the short form. The Windows setup program shows the
  disclaimer after the licence.
- **More events at which a `propagate` step stops** (GMAT review GM-03):
  the nodes, a true anomaly, an altitude or a distance on the way up or
  down, a latitude northbound or southbound, and the start or end of an
  eclipse.
- **Finite burns** (GMAT review GM-04). A `maneuver` step can push with
  thrust over time, not only change the velocity at once. It takes the
  thrust and the specific impulse, and a burn time or the delta-V. The burn
  can start at the point where the step before it ends, or have its middle
  there. The thrust can keep its direction or turn with the orbit.
- **Results › Events** and `run` show the duration, the delta-V, the
  propellant and the gravity loss of each finite burn. A sweep or a solve
  can change its burn time (`maneuver.burn_time_s`).
- **Know when the Sun takes your downlink** (GMAT review GM-07). The new
  page **Comms › Sun outages** lists when the Sun stands behind a
  spacecraft, as each ground station sees it, with the noise and the loss
  of C/N. It looks at the run shown, or at a geostationary satellite up to
  ten years ahead. The outages of a run show on the Timeline.
  `spacemissionstudio sun-outages` does the same. The method and its limits
  are in `docs/models/sun-outages.md`.
- **Get a TLE from a run** (GMAT review GM-06). The new page
  **Orbit › TLE from a run** fits a two-line element set to the run shown,
  for ground station software and pass predictors that read nothing else.
  It shows how far the TLE is from the run, in the part fitted and after
  it. `spacemissionstudio make-tle` does the same for a saved run or a
  CCSDS OEM file. The method and its accuracy are in
  `docs/models/tle-from-a-run.md`.
- **See how far apart a spacecraft is in two runs** (GMAT review GM-08).
  **Results › Compare › Trajectory** gives the radial, along-track and
  cross-track difference and the distance, for the position and the
  velocity. **Show plot** draws it over time, and **Save CSV...** writes it.
  On the command line: `compare A B --trajectory --csv DIR`.
- **Compare a run with a trajectory of another tool.** **Add ephemeris...**
  in **Results › Compare** lists a CCSDS OEM file beside the runs. In
  `compare`, a file can stand in place of a run number.
- **Wheel rotor modes in the wheel imbalance jitter** (second-pass 42
  review, I42-38). A reaction wheel can give the radial and rocking modes
  of its rotor (params `radial_mode_hz` with `radial_damping`, and
  `rocking_mode_hz` with `rocking_damping` and `rotor_inertia_ratio`, in
  the actuator form). Near a mode, the pointing budget's wheel jitter is
  larger, by the published model of Masterson, Miller and Grogan (2002)
  with the gyroscopic stiffening of the spinning rotor. A note says by how
  much. A wheel without these params gives the same jitter as before, and
  no run changes: no Basilisk wheel takes them.

### Changed

- **Sun-tracking solar arrays turn in the 3D view by themselves.** **Results ›
  3D View** now finds the parts of a driven array in the 3D model by their
  place. A joint is no longer needed. The arrays also turn while a run is
  shown live, one-axis and two-axis drives alike (SAD-12).
- **Thermal analyses and shadows are much faster in the installed app.**
  The ray tracing and the thermal solver now run in C++. One solve of
  the thermal examples (templates 33 and 48) takes a seventh of the time.
  Rays are 7 to 28 times faster. The window goes on answering while they
  run.

  The results stay the same. An install from source uses the Python code, as
  before (CPP-7).
- **The app starts and opens its pages faster.** Buttons, fields,
  tables, tabs and menus are now drawn in C++. They look the same as before.
  Building the main window takes 0.9 s of processor time instead of 2.5 s. The
  spacecraft editor opens in half the time. A change of theme takes 0.4 s
  instead of 1.5 s.

  Every number field now has the small figures of equal width that the design
  asks for. Before, some had them and some did not. An install from source
  draws as before (CPP-11).
- **The model editor's 3D view answers at once.** Its 3D view
  is now drawn in C++, not in a web page. The same goes for the 3D views of
  the **Thermal** area, of the **Generate** dialog, and of **Relative Motion**
  and **Libration Orbit** in **Results**. The view turns, zooms
  and names what is under the pointer without a delay.

  Choosing a part draws the view again in a few milliseconds. The description
  of the view is no longer checked by the plotting library first.

  The bar over the view, its keys and its menus are the same. **Fit** now
  also shows a long, thin model as a whole. An install from source
  shows the web page, as before (CPP-10).
- **The Windows version is as fast as the Linux one.** The setup program now
  holds the same C++ parts as the Linux package: the calculations, the plots,
  the 3D views, the look of the app and the forms. They are built with GCC, so
  no file of Microsoft is needed (WIN-9).

  The 3D views need a graphics driver with OpenGL 3.3. Without one, for
  example in some virtual machines, the view says so in place of the picture.
- **The scenario's forms are written in C++.** For a spacecraft these
  are orbit, orbit control and propulsion, mass and drag, attitude, sensors and
  actuators, power, communications, and navigation. The others are
  **Environment** and the forms of a ground station, a link and a mission step.
  The forms of Monte Carlo, a sweep and a solve are in C++ too, and so is the
  part form of the 3D model editor. They have the
  same fields, units, limits and help texts as before, and save the same file.
  An install from source shows the forms in Python as before (CPP-12).
- **Plots answer at once.** The plots of Results,
  Compare runs and the Monte Carlo statistics are now drawn in C++, not in a
  web page. Four plots of a run are drawn in about 15 ms. Zoom, the time
  cursor and the values under the pointer follow without a delay.

  The plots look the same, and so do the exported pictures. An install
  from source shows the web page, as before (CPP-8).
- **The 3D view of a run no longer slows the app.** **Results › 3D
  View** is now drawn in C++ with OpenGL, not in a web page. It opens at
  once, and a thread of its own draws. So the window answers while a picture
  is made, also on a computer without a graphics card.

  The view looks the same and has the same controls. An install from
  source shows the web page, as before (CPP-9).
- **The Jacchia-Roberts atmosphere divides its polynomials with our own
  code.** The old lines followed a function of GMAT that names a book whose
  code is not free. Every density is the same, to the last bit.
- **The scenario format is version 38.** Files of older versions open and
  give the same results. Version 2.34.0 and older cannot open a file of
  version 38.
- **The Windows version needs no file from Microsoft** (decision WIN-3).
  Python, Qt, NumPy, pandas and Basilisk in the setup program are now
  built with the open-source compiler GCC. The Visual C++ runtime is gone
  from the installed app, and the installation works without it on the
  computer. The versions stay the same, except for Qt (6.12.1 in place of
  6.11.2) and Python (3.14.11 in place of 3.14.8) on Windows. For the same seed, sensor noise takes other values
  than in earlier Windows versions. It now has the values of the Linux
  version, except for the gyro and the magnetometer.
- **`packaging/install.ps1` needs no Python on the computer.** It installs
  the same Python and Basilisk as the setup program. Its flags `-Python`
  and `-BasiliskWheel` are gone; `-Stack` names a downloaded archive.

### Fixed

- **The licence notices now name CFITSIO and Rust.** Basilisk contains
  NASA's CFITSIO library and a few Rust parts. The installers carried no
  notice for CFITSIO and did not list the Rust parts.
- **A number that is too long for its field shows its first digits.**
  It showed the last ones, and so looked like another number (CPP-12).
- **A table of a spacecraft keeps every digit of the file.** Saving a
  spacecraft cut the numbers of its solar arrays, slosh, instruments and antenna
  gain to six digits. This also happened where nobody changed them. Now only a
  changed cell gets a new number (CPP-12).
- **A mission step keeps the spacecraft that it names.** Its form showed the
  first spacecraft where the scenario had none of that name any more. The next
  edit then saved that one. The form now shows the name as not found.
- **The target of a sweep or a solve variable stays** when you pick another
  value that the same target can have. It went back to the first one.
- **The optics of a part's faces follow its material** at once in the 3D model
  editor. They showed the old material's until you chose the part again.
- **Drag around Mars or another body is reported before the run.** Only the
  Earth has an atmosphere model. A scenario with drag on around another body
  passed every check, and then the run stopped with an error. The Problems
  panel and `spacemissionstudio validate` now name the spacecraft and say to
  turn drag off. Such a scenario still opens.
- **A theme change no longer logs an error for an editor that is gone.**
  A page that builds itself again for the new theme can delete a text
  editor. The app still told that editor of the change, and the error stopped
  the rest of the pages from taking the new theme.
- **Short thruster pulses have the right strength** (known problem K-59).
  The default integrator, rkf78, did not see a thruster pulse shorter than
  a dynamics step. It gave each one the same strength, whatever its length.
  A run with thruster attitude control or wheel momentum dumping now uses
  rkf45 when the scenario chooses rkf78. **Run › Log**, **Explain** and the
  provenance name the integrator that ran.
  **Results change** for such runs. Template 11: the attitude error at 60 s
  was 37.6° and is now 20.2°. Template 12: the wheel speeds after the dumps
  change by 0.1 %, and the largest attitude error from 12.31° to 12.38°.
  Template 17: the propellant used goes from 16.4 g to 17.5 g. The table in
  `docs/changes.md` has all values. If your scenario has thrusters, run it
  again.
- **Problems warns about RK2 with thrusters.** RK2 counts a pulse shorter
  than a step as half a step.
- **An opened ephemeris that starts between two milliseconds** keeps its
  exact times. Before, the run was up to 1 ms early, 7.5 m along a low orbit.
- **Export evidence works for a long firmware test with dropped steps.** On
  a busy computer, such a run can have a stretch without any number. The
  report then failed with "All-NaN slice encountered". Now the plots leave
  out the stretch.
- **The app icon shows the Earth again after one failed read.** When the
  Earth picture could not be read for a moment, the icon kept a plain blue
  Earth until the app restarted. The next icon now reads the picture
  again, and the log says why the read failed.

### Removed

- **The optional STEP reader cannot be added to the Windows app.** Its
  package `cascadio` exists only for Python builds with Visual C++. On
  Windows, import STL, OBJ or glTF, or use the reader in your own Python.
- **Settings › Firmware no longer looks for Visual Studio** (decision
  WIN-6). On Windows, the app builds your firmware with GCC or Clang from
  the `PATH`, or with its bundled compiler. If you chose `cl.exe` before,
  clear the choice in **Settings › Firmware**.

### Documentation

- **A guided start for beginners.** The new page `docs/start-here.md`
  gives a path for each reader and a plan for the first hour.
  `docs/space-basics.md` explains orbits, passes, eclipses, delta-V,
  attitude and budgets in plain words, with a picture.
- **A shorter front page.** The README on GitHub starts with what the app
  is for, four pictures and one download for each system. A table tells
  which folder holds the app and which ones are Basilisk's. Basilisk's
  own README stays on the page, folded.
- **Documents and how-to guides in groups by subject.** The
  documentation index separates the guides from the project records. The
  folders of the code, the tests, the scripts, the reference pages and
  the interface records have a guide of their own.
- **Correct directions.** The guides gave the number of templates as 47
  or 48: there are 52.
- The known limitations now say that a run has no relativity and no tides,
  with an estimate of the effect.
- The page on physical constants no longer says that the app designs repeat
  ground tracks.
- The orbit files page says which version of GMAT reads which OEM version.
- **Forms for GitHub issues.** The page "New issue" has five forms made for
  the app: a problem, a wrong result, an idea, an unclear guide, and help
  with a mission. They ask for the area of the window, the template, the
  scenario and the calculation of a number. The page also links to the
  private report of a security problem.
- **The release notes name the data that the installers leave out.** They
  said that the installers hold the Earth's gravity field, the albedo maps
  and the space weather. The app fetches these on the first start.
- **Sources and credits.** A new page names all that the app takes from
  others: the engine, translated code, ideas, data, standards, books and
  papers, images, fonts and libraries. The front page links to it.
- **Disclaimer.** A new page has the statements on affiliation, warranty,
  flight use, trademarks and data in one place, and tells what the project
  does not claim.
- The forms for a problem and a wrong result warn that a project file has
  the user name in its change history.
- **2.34.0 has a Windows setup program.** It was added to the release on
  2026-12-27. It holds the app of that release and no file from Microsoft.

### Who should update

- **Everyone with thrusters in a scenario:** thruster attitude control and
  wheel momentum dumping gave wrong results with rkf78, the default. Update,
  and run these scenarios again.
- **Everyone who waits for the window:** plots, 3D views and forms answer at
  once, and a thermal solve takes a fraction of the time.
- **Everyone on Windows:** the setup program has the same fast C++ parts as
  the Linux package. It replaces the one of 2.34.0, which does not have them.
- **Everyone who designs orbits:** the pages **Orbit design**, **Coverage**,
  **Orbit knowledge** and **TLE from a run**, finite burns, and more events
  to stop at.
- **Everyone who edits tables of a spacecraft:** saving no longer cuts the
  numbers to six digits.
- **Compatibility:** the scenario file goes from schema version 36 to 38.
  **A file saved with 2.35.0 does not open in 2.34.0 or earlier.** Every
  file saved with an earlier version opens. A team that shares files
  updates together.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.35.0_amd64.deb` replaces 2.34.0. On Windows, the
  setup program does the same. Check each file against `SHA256SUMS-linux`
  or `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **An install from source has no C++ parts.** It shows the web pages and
  uses the Python calculations, as before. The results are the same.
- **The 3D views need OpenGL 3.3** in the installed app. Without it, for
  example in some virtual machines, the view says so in place of the
  picture.
- **NumPy's developers call its build with GCC on Windows experimental.**
  The project runs NumPy's own tests on each build, and compares every
  template of the installed app with its recorded results.
- **The Windows app cannot read STEP files.** Import STL, OBJ or glTF. On
  Linux, STEP import needs the optional reader, which the installers do not
  carry.
- **The new orbit tools are first estimates.** Orbit knowledge comes from
  noise and geometry, not from an orbit determination. Coverage has no
  clouds and no terrain. For a large antenna, the loss in a Sun outage is an
  upper estimate. Each page names what it leaves out.
- **A TLE moves away from the run** by some kilometres in some days,
  because SGP4 is a simple theory.
- **A finite burn is part of the Mission Sequence** and has no tank of its
  own. A flight software export and SIL refuse a spacecraft with a detumble.
- **The B-dot detumble reads the magnetic field without noise.**
- **A SIL run does not run the Mission Sequence.**
- **Firmware in the loop runs on your computer, not on your board.** It
  shows errors in the code's logic. It does not show the timing, the
  registers or the drivers of the target processor.
- **A run has no relativity and no tides.**
  `docs/reference/limitations.md` estimates what that leaves out.
- **Meshed thermal models still take the longest** of all analyses.
- **A Monte Carlo batch has no signature.** The app cannot tell if
  someone changed the numbers in the summary of a batch that you
  received.
- **The coarse sun sensors and the thermal sensor read the eclipse a
  little behind their own time.** The delay is half a step with rkf78 and
  dp87, and a whole step with the other integrators. Their output differs only in
  the one step at a shadow entry or exit (decisions SIM6-1, AR-8).

## 2.34.0 (2026-12-27)

SpaceMissionStudio 2.34.0 brings your own flight software closer to the
simulation. You can start it in Python or C++, not only in C. You can
send it commands during a run, watch its messages in ground software, and
fly it in each case of a Monte Carlo batch. You can also choose the
modules and the pointing modes of a spacecraft's flight software.

The release has more physics. The app now gives the radiation dose behind
an aluminium shield. The Moon, Venus, Mercury and Jupiter have a detailed
gravity field, and the sunlight that the Earth reflects can push a
spacecraft. In the ray-traced thermal model, Sun-tracking arrays turn.
The power modes of a budget can be the load of a run, and one report
holds all budgets.

**One thermal result changes.** Ray-traced **Arrays** (**Thermal model ›
Solver › Ray-traced radiation**) on a 3D model that also draws the fixed
solar wings gave temperatures that were far too low. The wings of
template 27 came out at about -256 °C, and are now between -72 °C and
+90 °C. If you solved such a model with 2.32.0 or 2.33.0, solve it again.
**Arrays** is off by default, and no template uses it. No other
result of the app changes.

A scenario saved with 2.34.0 uses schema version 36 (2.33.0 used
version 33). **2.33.0 and earlier cannot open it.** Every older file
still opens.

### Added

- **Commands to your flight software, and events back.** A scenario's
  `firmware.sil` entry can hold timed `commands`. A program in the loop
  declares the commands it takes, and takes or refuses each at its step. It
  can also report events. The comparison lists both in the tab **Commands
  and events**, and so do the report, the `sil` summary and the replay.
  Python checks get `await_event` and `assert_no_event`;
  programs without commands run as before (SW-19).
- **The push of the Earth's albedo and infrared on the orbit.** A
  spacecraft can now feel the sunlight that the Earth reflects and the
  infrared that it emits (`earth_radiation_pressure`, schema 34; Spacecraft
  editor › Atmospheric drag / solar radiation pressure). It is off unless
  you turn it on, so saved scenarios give the same results. The fluxes
  come from Basilisk's `earthRadiationModel`. The force uses the solar
  pressure's area and coefficient, or its facets and their shadows.

  **Scenario › Environment › Force model** and **Explain** list it.

  Two new series give the fluxes and the force. In a 550 km orbit the
  push is about 36 % of the mean solar pressure, near the 38 % published
  for GRACE (ERP-1 to ERP-9).
- **Gravity harmonics for the Moon, Venus, Mercury and Jupiter.**
  Scenario › Environment, **Enable spherical-harmonics gravity**, now
  works for each central body but the Sun and Eros: the Moon with GRGM900C
  to degree 180, Mercury with HgM008 to 100, Venus with MGNP180U to 70, and
  Jupiter with the zonal terms J2 to J10 of JUP365. The files are in the
  app. The fields of the Moon and Mercury are read in their own axes. A
  lunar polar orbit at 100 km is 4 m from the reference after one day, and
  68 m with SPICE's axes alone.
- **Magnetometers and torque rods around Mercury and Jupiter.** A
  magnetometer, magnetic momentum management, a residual dipole and
  momentum-bias torque rods read a dipole field at the planet's centre,
  Basilisk's `magneticFieldCenteredDipole`. The Moon, Venus, Mars and the
  Sun have no field model and are refused, as before.
  Scenarios that use the new fields need this version (schema version 35).
- **Choose the modules and pointing modes of a spacecraft's flight
  software (SW-22).** Software › Modules and modes adds modules of
  Basilisk's flight software: a rate-based steering law with its servo, a
  controller without an integral term, a torque filter, and turns of the
  reference attitude. It also adds further pointing modes, and changes
  between them on the pointing error, the rates, the wheels, the battery,
  the Sun or the time. The C export and SIL take the modules. A scenario
  without them runs as before. Scenario files now have schema version 36.
- **Write your flight software in Python or C++** (FSW review SW-17).
  The export of a spacecraft's flight software has two new starters
  beside the C adapter, with the same ports. `python/fsw_starter.py`
  needs no compiler: choose the file as the program of a SIL run, and
  the app runs it with its own Python. `cpp/fsw_starter.cpp` builds with
  `-DFSW_BUILD_CPP=ON`. An exception in either stops the run, and the
  app shows its text.
- **The flight software's interfaces for other tools** (FSW review
  SW-18). The export has `icd.json`, the interface document as data, and
  `icd.xtce.xml`, one CCSDS packet per message in XTCE 1.2 for ground
  software. Exports made before stay up to date.
- **Build firmware with your own Makefile or CMake project (SW-20).**
  Software › Firmware › Setup has "Own build commands" and "Program they
  make". The app shows the exact commands and the folder before it runs
  them, and asks again when either changes. They run in a copy of your
  folder. The app gives your build its own files as a CMake list and a
  Makefile list. `fil build`, `fil test` and `sil --wheel-firmware` take
  `--run-build-commands`.
- **The radiation dose behind an aluminium shield** (DOSE-1 to DOSE-10).
  **Orbit › Radiation belts** has a new tab, **Dose**. It shows the dose
  of the trapped protons and electrons, and of the X-rays that the
  electrons make, for each thickness from 0.05 to 100 mm. You choose the
  material that takes up the dose, the shape of the shield and the length
  of the mission. The new command is `radiation-dose`. The tables are
  those of NIST's SHIELDOSE-2, and the result agrees with NIST's program.
  Solar particles and cosmic rays are not in the dose. Without the
  electron maps, the app gives the dose of the protons and no total. No
  result of a run and no scenario format changes. See
  `docs/models/radiation-dose.md`.
- **Several spacecraft with flight software in one SIL run.** **Also fly**
  on the SIL form adds the program of each other spacecraft, and so does
  `sil --also SPACECRAFT=PROGRAM`. All programs step together. Each
  spacecraft has its own comparison, criteria and record (SW-25).
- **Your flight software in every case of a Monte Carlo batch.** Tick **Fly
  every case with your flight software in the loop**, or use `monte-carlo
  --sil SPACECRAFT=PROGRAM`. The largest residual, the dropped steps and
  the requirement criteria become outcomes of the batch. A case whose
  program crashes is a failed case with its reason in
  `run<N>.flight-software.txt`. **Run this case** flies it again with the
  program (SW-24).
- **The run can draw the system modes of the power budget.** On **Power ›
  Power modes**, choose the system mode that the run starts in, with or
  without margins. The battery then sees the load of that mode, not one
  constant load. A Mission Sequence step (controller **power**) changes
  the mode. An attitude mode can have a hold power, which adds to the
  load while the spacecraft holds it. The operations planner, the thermal
  model and the firmware bench use the same load. By default, nothing
  changes (B-27 to B-33).
- **Eb/N0 values and attenuation tables for the downlink.** The new page
  **Comms › Eb/N0 and attenuation** holds the Eb/N0 that a modulation and
  coding need, and the loss on the path over the elevation. The downlink
  uses the entries that you choose, in the run, the plan and every link
  budget. **Add published values** gives 18 values from ECSS, from JPL and
  for uncoded BPSK, each with its source (B-34 to B-37).
- **One budget report as PDF, Markdown or CSV.** **File › Export budget
  report...** writes the mass, power, pointing and link budgets of every
  spacecraft, with a summary, the findings and the provenance. The
  command is `budgets --report FILE`, and the Python function is
  `api.budget_report` (B-38, B-39).
- **Watch a SIL run in ground software.** **Telemetry to UDP port** on the
  SIL form, or `sil --telemetry-port PORT`, sends the run's messages live as
  CCSDS space packets to this computer. Yamcs, COSMOS or Open MCT can read
  them with the export's `icd.xtce.xml`. It is off by default (SW-21).
- **Sun-tracking arrays turn in the ray-traced thermal model** (decisions
  MA-01 to MA-04). **Thermal model › Solver › Ray-traced radiation ›
  Driven arrays** traces each array on a drive at the angle the run
  recorded at each time. The array then shades the bus and is shaded by
  it, and hides the planet from faces behind it. It also exchanges heat
  with the faces it sees, averaged over the pass. The option is off by
  default and needs **Arrays**, and it saves the thermal model as version
  12. Without it, results do not change.

### Changed

- **The `budgets` section is at version 4.** Older sections open as before
  and give the same results. Version 2.33.0 and earlier cannot open a
  scenario that has a version 4 section.

### Fixed

- **The installers name the libraries inside Basilisk.** MuJoCo, OpenCV,
  Protocol Buffers, ZeroMQ, Eigen, CSPICE, FlatBuffers, libjpeg, libpng
  and zlib come inside Basilisk's packages, which carry no licence text
  for them. The notices of the `.deb` and of the Windows setup program
  now have each one with its licence (decision LIC-1). The installers
  before 2.34.0 had these libraries without the notices.
- **A low orbit around the Moon or Mercury no longer "re-enters".** Below
  100 km, a run said that the spacecraft had re-entered and that its
  results were not physical. The Moon and Mercury have no atmosphere, so
  that was wrong. A run there now warns only when the spacecraft goes
  below the surface (GF-7). The computed orbit does not change.
- **Copy as script keeps the order of the gravity field.** A script of a
  scenario with an order below the degree
  (`gravity.central_body_order`) flew the full field.
- **The JSON page offers the fixed choices of the firmware section.** The
  kinds of faults, buses, cases, metrics and warnings had no choices, and
  their help named them as references.
- **`install.ps1` no longer reports a failed installation when only the
  download of the support data failed.** The script went on and said what
  to do, but left the exit code of the download for its caller. The
  command `spacemissionstudio kernels-status` downloads the data later.
- **Ray-traced arrays no longer sit inside the wings drawn for them**
  (decision MA-05). With **Arrays** on, a 3D model's drawn wing stayed in
  the traced scene beside the array's panel. The panel then got no
  sunlight and saw no space, so the wings came out far too cold (about
  -256 deg C in template 27). The parts drawn for a traced array now
  leave the scene. If you used ray-traced **Arrays** in 2.32.0 or 2.33.0
  on a model with drawn wings, solve it again.

### Documentation

- **The merge of System Budget Studio is finished.** Its repository no
  longer exists, so the documents name it as an earlier tool. The import
  of its project folders is dropped (B-40).
- **The documents describe version 2.34.0.** Both READMEs, the User
  Manual, the how-to guides and the reference pages cover the new
  functions: the radiation dose, the budget report, the system modes in a
  run, the starters in C, C++ and Python, and your own firmware build.
  Two new pictures show the tab **Dose** and the page **Modules and
  modes**.
- **The template descriptions name the pages of today.** The
  descriptions of 16 templates named pages that had moved, such as
  "Reports" and "Budgets".

### Who should update

- **Everyone who used ray-traced Arrays in 2.32.0 or 2.33.0** on a 3D
  model with drawn solar wings: update, and solve the thermal model again.
- **Everyone who writes flight software:** starters in Python and C++,
  commands and events, live telemetry packets, several spacecraft in one
  run, and Monte Carlo batches with your program.
- **Everyone who builds firmware with their own tools:** the app can
  run your Makefile or CMake project, after you agree to its commands.
- **Everyone who plans missions to the Moon, Venus, Mercury or Jupiter:**
  the gravity field is no longer a point mass.
- **Everyone who used Copy as script** with a gravity order below the
  degree: the script now flies the same field as the app. Copy it again.
- **Everyone who works with budgets:** one report as PDF, Markdown or
  CSV, and the system modes of the power budget in a run.
- **Compatibility:** the scenario file goes from schema version 33 to 36.
  **A file saved with 2.34.0 does not open in 2.33.0 or earlier.** Every
  file saved with an earlier version opens. A team that shares files
  updates together.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.34.0_amd64.deb` replaces 2.33.0. The Windows
  setup program comes later. Check each file against `SHA256SUMS-linux`,
  or its signed provenance with `gh attestation verify <file> --repo
  0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **No Windows setup program yet.** The setup programs up to 2.33.0 hold
  files of Microsoft that are not open source. The one of 2.34.0 will be
  added to the release when it holds none. The app itself runs on Windows:
  install it from source with `packaging/install.ps1`
  (`docs/getting-started.md`, section 4).
- **The radiation dose is of the trapped particles only.** Solar
  particles and cosmic rays are not in it. The shield is aluminium, with
  one thickness on all sides. The electron maps need a download, because
  their licence does not let the app contain them. Without them the app
  gives the dose of the protons and no total.
- **The gravity fields beyond the Earth have limits.** The Moon's stops
  at degree 180 and Jupiter's has the zonal terms J2 to J10 only. The
  dipole field of Mercury and Jupiter leaves out the higher terms and the
  currents around the planet.
- **The push of the Earth's albedo and infrared is simple.** The albedo
  and the infrared are constant, with no map, clouds or seasons.
- **Driven arrays exchange heat as an average over the pass.** The
  radiation exchange works on lumped models only.
- **A SIL run does not run the Mission Sequence.** The export and SIL
  take the modules that you choose, but not the further pointing modes.
- **Firmware in the loop runs on your computer, not on your board.** It
  shows errors in the code's logic. It does not show the timing, the
  registers or the drivers of the target processor.
- **The DE440 ephemeris is a download** (114 MiB). DE430 stays the
  default.
- **`dp87` is for orbit-only runs.** A full-attitude run refuses it: it
  needs short steps.
- **Meshed thermal solves take longer.** Template 33 with heater sizing
  takes about 2 minutes (lumped: 17 s), and template 48 about 7 minutes
  (lumped: about 4.5 minutes).
- **STEP import needs the optional reader:** `pip install
  "spacemissionstudio[step]"`. The installers do not carry it.
- **A Monte Carlo batch has no signature.** The app cannot tell if
  someone changed the numbers in the summary of a batch that you
  received.
- **The coarse sun sensors and the thermal sensor read the eclipse a
  little behind their own time:** half a step with rkf78 and dp87, and a
  whole step with the other integrators. Their output differs only in
  the one step at a shadow entry or exit (decisions SIM6-1, AR-8).

## 2.33.0 (2026-12-26)

SpaceMissionStudio 2.33.0 makes the app quicker to use. The window now
answers while a calculation runs, right after the start, and when you
open a detailed scenario, undo an edit or type.

This table gives the longest time that the window did not answer. It was
measured on Linux with 4 processors and without a graphics card. Windows
and a computer with a graphics card were not measured.

| Action | 2.32.0 | 2.33.0 |
|---|---|---|
| One repaint while a calculation runs | 0.6 s to 4.8 s | 0.012 s |
| Time that a thermal solve blocks the window | 60 % | 16 % |
| Right after the start, while the other areas are built | about 2.2 s | 0.25 s |
| Open a detailed thermal scenario (template 48) | 1.3 s | 0.35 s |
| Time that live plots of a long run block the window | 33 % | 4 % |
| First visit to **Orbit** | 0.4 s | 0.03 s |
| Undo an edit of the scenario's name | 0.4 s | 0.1 s |
| Type 11 letters of the scenario's name | 0.6 s in all | 0.08 s in all |

Some actions still take 0.2 s to 0.4 s: opening the 3D model editor or
another template, the first visit to a spacecraft's page, and undo of a
spacecraft value.

The release also has new features. A parameter sweep flies one run for
each value or combination of values. **Solve** finds the values that meet
your goals, such as the burns that reach an orbit. An override replaces a
value, a message or a module of the built simulation, with its reason. A
run can read JPL's DE440 ephemeris.

**No results change.** The stored reference results of the templates are
the same as in 2.32.0.

A scenario saved with 2.33.0 uses schema version 33 (2.32.0 used
version 28). **2.32.0 and earlier cannot open it.** Every older file
still opens.

### Added

- **A run can read JPL's DE440 planetary ephemeris** (scenario schema
  30). Scenario › Environment has **Ephemeris**: DE430 (the default, as
  before) or DE440. DE440 (`de440.bsp`, 114 MiB) is a download with
  consent in **Reference data** (or `spacemissionstudio ephemeris
  --fetch`), or an import of a copy; it is installed only when its size
  and SHA-256 are NAIF's. While it is missing, a note under the field
  offers the download. The run loads it in place of DE430 and records it
  in the provenance; Explain names it (backlog slices TR-R4-14 to
  TR-R4-16). A scenario without the field saves and runs as before.
- **A model choice can be made on the page that uses it.** Scenario ›
  Environment has **Shadowing bodies**, Comms › Link budget has
  **Atmospheric gases** and the propellant budget has **Margin policy**.
  Each shows the model in effect, its method in the tooltip, and writes
  another choice into the project configuration file, as Scenario ›
  Assumptions does (backlog slice TR-R4-20).
- **Monte Carlo draws any module attribute:** a dispersion of quantity
  `attribute` names a module attribute as Run › Pipeline does, for
  example `sat-1_mrpFeedback.K`, and draws it `uniform` or `normal` in
  Basilisk's unit. The scenario file goes to schema version 33; a
  version 32 file opens as before (backlog slice TR-R6-19).
- **The Monte Carlo page shows what each dispersion writes:** the
  dispersion form's **Writes** row lists the Basilisk paths that each run
  sets, as `runN.json` names them, or the reason the batch cannot draw
  the dispersion (backlog slice TR-R6-20).
- **Overrides in the scenario (schema 32):** the new `overrides` list
  replaces a value, a message or a module of the built simulation.
  Each override has its reason. A value override sets a module's
  attribute (`sat-1_mrpFeedback.K`) after the build. A message override
  drives an output message from a CSV time series. A playback module
  takes the producer's place in its task and writes each row into the
  producer's own message, so every reader and recorder gets it. The build journal, the run's provenance and Explain list each
  override; a target the build does not make stops the build with the
  reason (backlog slices TR-R6-01 to TR-R6-07).
- **A plugin's function in place of a module:** a plugin declares
  `add_module_override(name, function, inputs, output)`, and a scenario's
  module override names it (`"acme:guidance"`). The function reads the
  module's input messages and writes its outputs at each step; the
  module does not run. Run asks before the plugin's code runs, and the
  command line needs `--allow-scripts`. A function that fails stops the
  run, naming the plugin, the module and the time. The provenance keeps
  the plugin's distribution and version (backlog slices TR-R6-08 to
  TR-R6-14).
- **Override... in Run › Pipeline:** the module inspector replaces a
  value that the engine or Basilisk gives with a value override in the
  scenario. Pick the parameter, then type the new value and the reason.
  Undo takes it back, and the same dialog changes or removes it
  (backlog slice TR-R6-15).
- **Override... in the Trace panel:** a series of the run shown lists
  the values of its module that the scenario does not give, each with
  its source. **Override...** on a value opens the same dialog (backlog
  slice TR-R6-16).
- **A message from a file and a plugin's function, in Run › Pipeline:**
  **Drive from a file...** chooses the CSV file of an output message or
  writes a template of its payload. **Replace with a plugin...** puts an
  installed plugin's function in place of the module (backlog slice
  TR-R6-17).
- **Overrides are marked where they act:** Run › Pipeline marks each
  module with an override in its table, its graph and its inspector. The
  Trace panel gives an "Overridden by" row for a series that an override
  changes. `pipeline.json` lists the run's overrides (backlog slice
  TR-R6-18).
- **Override a value, a message or a module:** a new how-to page,
  `docs/user-manual/overrides.md`, in the How-to Guide.
- **Parameter sweeps** (decisions PS-1 to PS-8, UXR-S4). A scenario can
  hold a `sweep` section: one or more values from a fixed list, each
  with the values it takes. Examples are an altitude, a dry mass, a burn
  component or the run's epoch. A grid flies every combination; a
  paired sweep flies the n-th values together. `spacemissionstudio
  sweep SCENARIO --out DIR` flies one run per point, several at once.

  It keeps every point's outcomes and requirement results in
  `DIR/sweep.json` and can write them as a CSV table.
  `sweep --summarize DIR --point N` flies one point again as a normal
  run. The outcomes and requirements are the scenario's Monte Carlo
  ones. A point the scenario cannot take is kept as an invalid row with
  its reason. The scenario file moves to schema version 29 (`sweep`);
  older files open unchanged, and their results do not move.
- **Solving for values (targeting)** (decisions TG-1 to TG-8, UXR-S6).
  A scenario can hold a `solve` section: values to change, such as burn
  components, orbit elements or a time of flight, and goals. A goal
  names a labelled Mission Sequence command, a spacecraft and a
  quantity, such as the radius, the eccentricity or a position
  component. `spacemissionstudio solve SCENARIO` flies the scenario
  again and again and finds the values that meet every goal.

  It prints each run and the values found, and `--apply FILE` writes
  the scenario with them. On GMAT's Hohmann transfer sample it finds
  the two-body Hohmann burns within 0.002 m/s. A Mission Sequence run
  now also keeps each spacecraft's state after every labelled command.
  The scenario file moves to schema version 31 (`solve`); older files
  open unchanged, and their results do not move.
- **Solving for values in the app** (decisions TG-9 to TG-12, UXR-S6).
  The new **Scenario › Solve** page edits the solve section: the
  variables with their optional limits, and the goals. Pick **Solve** in
  the run mode beside **Run**. **Results › Solve** lists each run as it
  ends, then the values found and the goals reached. **Apply solved
  values** writes them into the scenario as one edit that **Undo** takes
  back, and **Export JSON...** writes the solve record.
- **Parameter sweeps in the app** (decisions PS-9 to PS-12, UXR-S4).
  **Scenario › Sweep** edits the sweep: its variables, the design, the
  processes and the point limit. **Sweep** is a new run mode beside
  **Run**. It flies every point into the folder on **Run › Run**, with
  progress and **Cancel**.

  **Results › Sweep** shows the points: a table, and a chart of an
  outcome against one variable (a line) or two (a heat map). **Fly this
  point** flies a point again as an ordinary run. **Export CSV...**
  writes the table, and **Open sweep...** reads a sweep folder.
- **Copy as script on Results › Compare and Results › Monte Carlo.**
  On Compare, the script runs each ticked run again. It uses the values
  and the project parameters of each run. Then `api.compare` compares
  the oldest run with each other run. The script prints each figure of
  the summary and each event.

  On Monte Carlo, the script runs the batch again with `api.monte_carlo`.
  It prints the runs, the failed runs and the spreads at the end. The
  button is on only while the scenario open is the batch's own (TR-135).
- **Edit a firmware project in the app.** Software › Firmware has a new
  Setup tab. It edits the selected project's source and build settings,
  its bus, its plant values and its own test cases. Each case's
  criteria, faults, profile and dispersions are tables below it.
  Apply checks the values and puts them into the scenario, and Undo
  takes them back. These values could only be edited in the scenario
  file before (FE-1 to FE-4).
- **Copy the standard firmware cases to change them.** Setup's Copy the
  standard cases makes them the project's own (FE-4).
- **Edit the SIL criteria in the app.** The new page Software › SIL
  criteria edits what a spacecraft's SIL runs are judged on and the
  faults they run with (FE-5). The file format and the results do not
  change.

### Fixed

- **The window answers while it is still being built after the start.**
  Home shows after about a second, and the other areas are built behind it.
  That held the window for about 2 s. It is now done in about 45 short
  steps, and the longest hold is about 0.25 s (4 processors). A click or a
  key during that time first builds what is left.
- **Detailed scenarios open faster.** The check for spacecraft faces in
  shade casts all rays of a part at once. Opening the detailed thermal
  example (template 48) took 1.3 s and takes about 0.35 s now. The result
  is the same.
- **Undo and redo are faster.** They keep the forms whose values do not
  change. Undo of the scenario's name took about 0.4 s and takes about
  0.1 s now.
- **The first visit to Orbit no longer stops the window.** Basilisk's orbit
  functions load in the background after the start, not in the first visit
  (0.35 s before, 0.03 s now).
- **Typing on the General page is smooth.** The checks ran at every letter
  of the scenario's name, epoch or description. They now run once, when you
  pause for 0.2 s, and before a save or a run.
- **The rail no longer jumps when the window opens.** In a window too
  short for the names of all areas, the rail first showed its names
  and a scroll bar. A moment later it changed to icons only, and the
  whole page jumped 39 px to the left. Now the rail shows icons only
  from the first frame (RAIL-1).
- **The window stays usable while something is calculated.** The window
  froze again and again during a thermal solve, a run or another
  calculation in the background. Each step of the drawing waited for the
  calculation, so one repaint could take 0.6 s to several seconds instead
  of 9 ms. The calculation now hands over in a tenth of a millisecond, and
  Qt asks Python far less often while it draws. A thermal solve blocked
  the window for 60 % of the time before, and for 16 % now (template 23,
  4 processors).
- **Live plots no longer stop the window during a long run.** Each update
  took about 70 ms for every line with more than 10,000 samples, also
  when Results was not shown. It takes about 1 ms now. The points drawn
  are the same.
- **A stored thermal solve reads even while a virus scanner checks it.**
  On Windows, another program such as a virus scanner can hold a file
  for a moment right after it is written. Showing a solve stored with
  its run then failed with "does not read". Now the app tries again for
  up to about a second (STORE-1).

### Documentation

- **The R4 options are in the model pages:** Dynamics and run control
  gives the task rates, the gravity order, the planetary ephemeris and
  the models chosen in place; Environment data gives the table of your
  own and the constant atmosphere; Feature access lists the new fields,
  the `ephemeris` command and the model choices (backlog slice TR-R4-21).
- **Overrides in the User Manual:** "Read the pipeline" names the module
  inspector's three override buttons and the source Override. Chapter 11
  lists the `attribute` dispersion and the **Writes** row. The how-to
  `docs/user-manual/overrides.md` explains how to vary a value in a
  batch (backlog slice TR-R6-21).

### Who should update

- **Everyone who uses the window:** it answers much sooner while a
  calculation runs, after the start, and when you open, undo or type.
- **Everyone who compares designs:** **Scenario › Sweep** flies a grid or
  a list of values, and **Results › Sweep** shows the points as a table
  and a chart.
- **Everyone who plans maneuvers:** **Scenario › Solve** finds the burns,
  orbit elements or times that meet your goals.
- **Everyone who wants to change the built simulation:** overrides
  replace a value, a message or a module from **Run › Pipeline** or the
  Trace panel. The run records each one with its reason.
- **Compatibility:** the scenario file goes from schema version 28 to 33.
  **A file saved with 2.33.0 does not open in 2.32.0 or earlier.** Every
  file saved with an earlier version opens. A team that shares files
  updates together.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.33.0_amd64.deb` replaces 2.32.0; on Windows, run
  the 2.33.0 setup over 2.32.0. Check each file against `SHA256SUMS-linux`
  or `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **Known problem: ray-traced Arrays with drawn wings gives wrong
  temperatures.** This is so when **Arrays** is on (**Thermal model ›
  Solver › Ray-traced radiation**) and the 3D model also has the fixed
  solar wings as parts. The wings then come out near absolute zero, and
  the body about 20 K too cold. Leave **Arrays** off for such a model. It
  is off by default, and no template uses it. 2.32.0 has the problem too.
  The correction is planned for 2.34.0.
- **The speed was measured on Linux without a graphics card.** The 3D
  views on a graphics card, high-resolution screens and Windows were not
  measured.
- **The DE440 ephemeris is a download** (114 MiB). DE430 stays the
  default.
- **Firmware in the loop runs on your computer, not on your board.** It
  shows errors in the code's logic. It does not show the timing, the
  registers or the drivers of the target processor.
- **`dp87` is for orbit-only runs.** A full-attitude run refuses it: it
  needs short steps.
- **The trapped radiation is a flux, not a dose.** The electron maps need
  a download, because their licence does not let the app contain them.
- **Meshed thermal solves take longer.** Template 33 with heater sizing
  takes about 2 minutes (lumped: 17 s), and template 48 about 7 minutes
  (lumped: about 4.5 minutes).
- **Ray-traced radiation does not trace everything.** Solar arrays that a
  drive turns are not traced, and the radiation exchange works on lumped
  models only.
- **STEP import needs the optional reader:** `pip install
  "spacemissionstudio[step]"`. The installers do not carry it.
- **A Monte Carlo batch has no signature.** The app cannot tell if
  someone changed the numbers in the summary of a batch that you
  received.
- **The coarse sun sensors and the thermal sensor read the eclipse a
  little behind their own time:** half a step with rkf78 and dp87, and a
  whole step with the other integrators. Their output differs only in
  the one step at a shadow entry or exit (decisions SIM6-1, AR-8).

## 2.32.0 (2026-12-26)

SpaceMissionStudio 2.32.0 tests your own firmware on your computer. You
give it the C code of a device, such as a reaction wheel. The app
builds it, runs it against its models and reports pass or fail for each
requirement. You can also stop a run, step it and read what is inside
it. A scenario exports as a Python script that shows the Basilisk calls
of the build.

The simulation has new sensors, control moment gyros, spin-stabilised
and momentum-bias pointing, and propellant slosh. It also has the
Jacchia-Roberts atmosphere, facets that the 3D model shades, and more
libration-point orbits with station keeping. The thermal model has load
profiles, heater control, a material library, a goal seek and a fit to
measured temperatures. A new page shows the trapped radiation along an
orbit. The Budgets area is gone: each budget is now with its subject.

**Results of existing rkf45 runs change slightly.** The rkf45 integrator
now has a tighter error tolerance (1e-12, before 1e-10). At a 30 s or
60 s step it was about 300 m off in ten days, and is now about 2 m off.
Such a run takes about 1.3 times as long. No template uses rkf45. Runs
with the other integrators give the same numbers as in 2.31.0.

Two estimates outside the run also change. The wheel jitter estimate of a
spacecraft with flexible solar arrays and a known wheel speed now counts
the arrays' first modes. The propellant budget of template 03 now
covers 15 years and ends in the graveyard orbit. `docs/changes.md` gives
the values before and after.

A scenario saved with 2.32.0 uses schema version 28 (2.31.0 used
version 16). **2.31.0 and earlier cannot open it.** Every older file
still opens.

### Added

- **Spin-stabilised and momentum-bias attitude modes** (scenario schema
  19; 42 review I42-09). Choose **Spin-stabilised** as the FSW mode to
  spin a spacecraft about an axis at a set rate, damp its nutation and
  turn its spin axis toward an inertial direction or the Sun, with
  thrusters or an ideal torque. Choose **Momentum bias (nadir)** for a
  nadir-pointing spacecraft with one biased wheel: the wheel holds pitch,
  and magnetic torque rods, if fitted, steady roll and yaw and keep the
  wheel at its bias speed. New series `<sc>.spin.rate`, `.axis_error`,
  `.nutation`, `<sc>.momentum_bias.pitch_error` and `.roll_yaw_error`.
- **Control moment gyros** (42 review I42-11). Add two or more
  **Control moment gyro** actuators to a spacecraft. They follow any
  pointing mode through Basilisk's VSCMG model and velocity steering
  law. They need a short dynamics step, which the run and the scenario
  checks give. Catalogue devices: Airbus CMG 15-45S and CMG 40-60S. New
  series `<sc>.cmg_gimbal_angles`, `.cmg_gimbal_rates`,
  `.cmg_wheel_speeds` and `.cmg_singularity`. Existing scenarios give
  the same results; files with the new modes or CMGs open only in this
  version and later.
- **Attitude › Attitude, Sensors and actuators and Navigation**
  (workspaces review 2026-12, slice A-2, WK-02): the spacecraft form's
  sections of those names, borrowed, not copied. An edit there is an edit
  of the scenario (Undo, the Problems panel). In orbit-only mode the
  first two say "Needs Full attitude" and switch the scenario with one
  click.
- **Attitude › Actuator sizing** (slice A-3): the run's disturbance
  torques, the momentum they build up and the wheels and torque rods they
  ask for, with the margin on the cyclic momentum, as in Results › Model
  Analyses.
- **Attitude › Results** (slice A-4): the Results Plots view on the
  Attitude and Sensors plots, the run's mode changes and sensor blinding
  on a Timeline of their own, the sensor blinding table, and **Open Sky
  View**.
- **Orbit elements on the central body's own equator** (decision EF-1,
  audit SIM-07). **Element plane** on the Orbit page can measure the
  inclination, the RAAN and the argument of periapsis from the central
  body's equator at the epoch. It is offered for every central body but
  the Earth. An inclination of 90° is then polar to the
  body. Switching the plane converts the elements, so the orbit does
  not move.

  The run's element series, Monte Carlo element spreads and
  generated constellations and formations use the same plane. The
  scenario file moves to schema version 28 (`orbit.element_frame`);
  older files open unchanged, and their results do not move.
- **Comms › Spacecraft radio and data** (workspaces review 2026-12,
  slice C-2): the spacecraft form's Communications section (RF link, data
  handling, comms pointing), borrowed, not copied. An edit there is an
  edit of the scenario (Undo, the Problems panel).
- **Comms › Results** (slice C-3): the Results Plots view on the Link and
  Data plots, the run's passes, downlinks and antenna obstructions on a
  Timeline of their own, the antenna obstruction table of the model
  analyses, and **Link margins**: a row for every RF link of the run
  (each downlink to each ground station, each link of the scenario) with
  its passes, time in view, lowest and mean margin, time closed, largest
  Doppler shift and data sent, read from the run's series.
- **Go to > Communications > <page>** in the command palette.
- **Debug run in the app** (transparency release R5, slices TR-R5-07,
  TR-R5-10 and TR-R5-13 to TR-R5-16, TR-R5-20). "Debug run" is a run
  mode beside Run. The run stops at its start; Continue (F5), Pause
  (F6), Step (F10) and Run to (a mission time, the next event or the
  next Mission Sequence command) are on Run › Run and in the command
  palette. The Inspect panel under them lists the run's messages and
  reads a payload with units, shows the spacecraft states, watches
  fields of a message with a live plot, and sets breakpoints at a time,
  on an event or on a condition on a watched field. The breakpoints
  are kept for each scenario file. In Debug run mode, "Run this case"
  of a Monte Carlo batch runs the case in a debug run. The results are
  the same as a single run's.
- **Debug run, the engine part** (transparency release R5, slices
  TR-R5-01 to TR-R5-06, TR-R5-08, TR-R5-09, TR-R5-11 and TR-R5-12).
  `engine.run_control.DebugSession` pauses a run at a task step,
  steps it one task step, runs it to a time, to the next event or to
  the next Mission Sequence command, and continues it. Breakpoints stop
  it at a time, on an event (a pass starts or ends, eclipse entry or
  exit, a burn starts or ends, the attitude mode changes) or on a
  condition on a field of a message (above, below, crosses). While
  paused, the run's messages are listed with their producers and read
  with units, and the spacecraft states are read from the dynamics
  manager. The watch probe (`engine.watch_probe`) keeps each step's
  value of the watched fields. Cancel while paused ends the run at
  once. One session runs across the segments of a long run. A debug run
  that is not paused, and one that is paused and stepped, gives the
  series of a normal run bit for bit; a normal run builds no debug part
  (decision TR-4).
- **Set a value while a debug run is paused** (transparency release R5,
  slice TR-R5-19). The Inspect panel sets a spacecraft state (position,
  velocity, attitude, body rate; on States) or a number of a message
  (on Messages). A state is where the next task step starts; a message
  value holds until its module writes it again. Each value set is kept
  in the run's provenance record (`debug_edits`: the time, the target,
  the value before and after, the unit). "Trace inputs at this time"
  refuses such a run, because a run again would not have the values.
- **Decision logs of the controllers in a debug run** (transparency
  release R5, slices TR-R5-17 and TR-R5-18). Station keeping, phasing
  keeping, GEO station keeping, the data ledger and the downlink gate
  record each decision they make: the time, the rule that fired, the
  outcome and the values they compared (for example "reboost starts,
  because the smoothed altitude fell below the target altitude less the
  deadband"). "Why this value?" on a sample of a series one of them
  logs shows the decision and its values. A normal run records nothing
  and computes nothing more.
- **The dynamics model on the Environment page** (Scenario ›
  Environment). **Relative tolerance** and **Absolute tolerance** under
  the integrator show the tolerances in effect and, when the scenario
  names a project configuration file, write a value typed into it. A
  new **Force model** part lists each force per spacecraft with its
  model as set and a **Go to** its field, and **Not modelled** lists the
  forces switched off and what no run models (relativity, tides, albedo
  and infrared pressure on the orbit, thermal re-radiation, winds).
  Explain's Simulation section shows the same force table and list
  (backlog slices TR-R4-01 to TR-R4-03).
- **The wheel bench for firmware in the loop** (slice FIL-15). A
  reaction wheel's own firmware drives the scenario's Basilisk wheel on
  a hub that cannot turn, through the motor drive model. Basilisk's
  encoder measures the speed, and the current sensor adds its noise. The
  firmware runs under the process guard and talks over the pipe link. A
  crash, a hang or a wrong answer ends that run with the reason, and the
  next run starts a fresh program.
- **Test cases and the metric library for firmware in the loop**
  (slices FIL-16 and FIL-17). A case gives the firmware a profile of
  commands, and each criterion judges one metric of the recorded series.
  There are 18 metrics, each with its equation in the catalogue and on
  the model page "Firmware in the loop". The library gives the standard
  wheel cases RW-01 to RW-11, from power on to the step time budget.
  Each limit is a default, and a limit can be a fraction of the wheel's
  own limit.
- **The command `fil`: build and test firmware from the command line**
  (slice FIL-21). `fil build` builds a firmware project of the scenario
  and prints the build key, the program and its SHA-256. `fil test`
  runs its bench cases, and `--out DIR` writes the evidence folder.
  `fil report` prints a saved report. `--expect-sources build.json`
  refuses code that differs from a known build, before anything is
  compiled. A failed case gives exit status 5.
- **The SIL link can be a pipe** (firmware in the loop, slice FIL-06).
  The new address `pipe:<read>,<write>` gives the program two inherited
  pipe handles instead of a socket, so the link needs no network. What
  the program prints goes to its log, never into the frames. Choose it
  with `sil --transport pipe` or **Link › Pipe, no socket** on the SIL
  form. Exports written from this version on carry
  `generated/fsw_transport_pipe.c` and accept the new address; older
  exports keep their socket, which stays the default.
- **A process guard for user programs** (firmware in the loop, slice
  FIL-07). `spacemissionstudio.fil.guard` starts a user program under
  limits: memory (1 GiB by default), processor time, 64 open files, no
  core file, 16 MiB of output. The environment is cleaned,
  and the run folder is the temporary folder. On Linux the program also
  gets its own network namespace where the system allows one. On
  Windows it runs in a Job Object that ends it with the app.
- **Each guarded failure has its reason.** A crash, a hang, endless
  allocation and a flood of output each end as an error with the
  reason. The guard lists the measures that were in force. Exports
  from this version on carry `generated/fsw_guard.h`: `fsw_host sil`
  sets the limits named in `SMS_FIL_LIMITS` before any flight-software
  code runs. Without that variable nothing changes.
- **The report of a firmware test and its evidence folder** (slice
  FIL-18). The report lists each criterion's value, limit, margin and
  verdict, with how the value was computed. It also names the build,
  the program's SHA-256 and the limits the plant applied. The evidence
  folder holds `fil_report.json`, an offline HTML page with plots, a
  CSV file per case, the build record and the interface files.
  `fil test --out DIR` and the Report tab write it.
- **The scenario section `firmware`, schema version 23** (firmware in
  the loop slice FIL-11). A scenario can hold firmware projects. A
  project names its device interface or the attitude flight software,
  the spacecraft and its wheels, and the source folder with its build
  choices. It also holds the motor drive values, the test cases with
  their criteria, and the last build. The
  section is written only when there is a project. Every older file
  opens, and a file without the section saves as before, except for
  its `schema_version` line (2.31.0 and earlier do not open it).
- **Device interfaces for firmware in the loop, and the reaction wheel's
  first one** (slices FIL-12 and FIL-13). A device interface is defined
  once, as data. From it the app writes the C header, a stub that
  compiles, the glue to the SIL ports, the firmware program and the
  interface ICD. The reaction-wheel interface, version 1, carries the
  configuration, the commands, the measured speed, count, current, bus
  voltage and temperature in. It carries the drive mode, the current
  or voltage set point and the status flags out. Its structs have no
  padding on 32-bit and 64-bit targets, and a firmware program links
  only the pipe link and the process guard.
- **The reaction wheel's motor drive model** (slice FIL-14). The motor
  is one winding with resistance, inductance and back-EMF. The drive
  runs in voltage or current control and has a duty limit, a driver
  current limit and the bus headroom. A current sensor adds noise and
  a step size. Basilisk has no such model, so it is the app's own.
- **Jacchia-Roberts atmosphere** (scenario schema 21; 42 review I42-14).
  Choose **Jacchia-Roberts** as the **Atmosphere model** in
  **Scenario › Environment**. It is GMAT's model, ported, so drag can be
  compared with GMAT, STK or ODTK runs that fly it. It reads the same real
  space weather as NRLMSISE-00, and the lifetime estimate uses it too.
- **More libration-point orbits** (follow-up FU-LP, decisions LP-15
  to LP-17). A libration-point orbit can now be at L3 (planar Lyapunov
  orbits), at L4 or L5 (short-period planar orbits, stable in the
  Sun-Earth system), or a Lissajous orbit around L1 or L2 with its own
  in-plane and out-of-plane amplitudes and phases. The orbit form
  offers each point only the families it has. Scenario files move to
  schema version 24; every older file still opens.
- **Results › Libration Orbit** (decision LP-18). A run with a
  spacecraft on a libration-point orbit gets a page that shows its path
  in the frame that turns with the two bodies, in 3D or on the x-y, x-z
  and y-z planes, beside the three-body orbit it started on, with the
  orbit's period and size and the run's closest and farthest distance
  from the point.
- **glTF for STK** (model editor review 2026-12, slice S15). The model
  editor's **Export mesh...** offers "glTF for STK, with joints and
  attach points", and `spacecraft model --export-stk-gltf FILE` writes
  the same file. Each joint becomes an STK articulation (its "Angle"
  starts at the deployed angle), each mounted item an attach point that
  looks along its boresight, and joints linked to a solar array a solar
  panel group with the power budget's panel efficiency. The plain glTF
  export is unchanged.
- **Joints in the 3D model** (model editor review 2026-12, slice S13,
  articulation; scenario schema 17). A joint is a hinge that turns the
  parts and groups it carries about a line in the body frame, within its
  limits. The deployed model takes its deployed angle and the stowed
  configuration its stowed angle, so facets, mass properties, the stowed
  view and the launcher check follow it. A joint can take its line from a
  solar array's root hinge or drive axis and then names that array. The
  new **Joints** tab edits them; its **Deploy** slider shows the model
  between stowed and deployed in the 3D view without changing it.
  Joints at 0° change nothing, so every template's results stay the same.
- **Spacecraft model › Mass and drag** (workspaces review 2026-12, slice
  M-3): the spacecraft form's Mass and drag section, borrowed, not
  copied. An edit there is an edit of the scenario (Undo, the Problems
  panel).
- **Spacecraft model › Results** (slice M-4): the model analyses' surface
  exposure and brightness tables of the run, as in Results › Model
  Analyses.
- **Pointing errors over a Monte Carlo batch** (backlog item PEB-D,
  decisions PE-38 to PE-43). A batch of a scenario with a pointing
  budget keeps each run's attitude error. **Attitude › Pointing budget**
  then shows, under **Measured over the Monte Carlo batch**, the
  absolute, mean and relative errors over the runs of the batch that
  Results › Monte Carlo shows, by each requirement's interpretation:
  the worst run with how many runs miss the limit (temporal), the
  largest over time of the value across the runs (ensemble), or all
  samples together (mixed). A crashed run counts as not meeting the
  requirement. On the command line: `budgets --pointing --batch DIR`.
- **Power › Power system** (workspaces review 2026-12, slice P-2): the
  spacecraft form's Power section, borrowed, not copied. An edit there is
  an edit of the scenario (Undo, the Problems panel).
- **Power › Energy balance** (slice P-3, WK-03): the last run's power,
  orbit by orbit (generation, load, net power, energy, lowest charge),
  set against the power budget of the equipment list per system mode. It
  says when the battery loses energy, when the generation does not meet
  the budget or a system mode, and when the run's load differs from the
  budget's by more than 10 %. It computes nothing new.
- **Power › Results** (slice P-4): the Results Plots view on the Power
  plots, the run's eclipses on a Timeline of their own, and the array
  shading table of the model analyses.
- **Go to > Power > <page>** in the command palette.
- **Propellant slosh** (scenario schema 20; 42 review I42-10). A
  spacecraft's new **Propellant slosh** table, on the **Power** page under
  the flexible arrays, adds the liquid that moves in a tank. Each mode is
  a spring-mass, from the tank's slosh frequency and damping ratio, or a
  pendulum, which follows the thrust. Basilisk's own state effectors carry
  them, so the liquid pushes back on the attitude. The run logs each
  mode's displacement or angles.
- **The exported script shows the Basilisk calls of the build** (transparency
  release R3, slices TR-R3-06 to TR-R3-16). The script made by
  `export-script` or **File › Export script...** has a function
  `build_basilisk()`: the calls that the app makes to build the
  simulation, from the tasks and the spacecraft to the sensors, the
  flight software and the recorders. A value comes from `SCENARIO` or
  `PARAMETERS` where the build journal names its source. Else it is a
  literal with a comment that names the source.

  Before the run, the script builds with these calls and compares the
  result with the app's build of the same values. It compares the
  tasks and the order of their modules, each value set, and the
  connections between the modules. On a difference it lists each one and
  stops with exit code 4 (`--skip-check` runs without the comparison).
  It also names each module that the calls do not make. `--plan` prints
  how the app runs the values, with the mission sequence as Python
  control flow. When the app cannot build the scenario, the script still
  has its values, and the app says that it has no Basilisk calls.
- **Copy as script on the analysis pages** (transparency release R3,
  slices TR-R3-19 and TR-R3-20). The lifetime, propellant budget, link
  budget, design checks, re-entry, power, mass and pointing budget,
  Lifetime against altitude, thermal, model analyses, control margins
  and plan pages have a **Copy as script** button. It copies a Python
  program that gives the page's numbers again: the scenario's values as
  computed (edits not saved yet included), the run when the page used
  one, the Python API call with the page's options, and one line per
  figure that the page shows. Run it with the Python that has
  SpaceMissionStudio. The exported script of every template gives the
  same series as the app's run (TR-R3-17, TR-R3-18), and a round trip
  through a script changes exactly the values edited in its blocks
  (TR-R3-21).
- **Export a scenario as a Python script, and bring its values back**
  (transparency release R3, slices TR-R3-01 to TR-R3-04). The new
  command `spacemissionstudio export-script SCENARIO --out FILE.py`
  writes the scenario as one Python file. Its values are in a marked
  block, `SCENARIO = {...}` and `PARAMETERS = {...}`, and each script
  block of the mission sequence is in a marked block of its own, with
  its code as written. Run the file with `python FILE.py OUT_DIR`: it
  runs the scenario and writes the same series as
  `spacemissionstudio run --out-dir`. Change values in the marked
  blocks, then `spacemissionstudio import-script FILE.py SCENARIO`
  brings them back: it reads only the marked blocks, never runs the
  file, validates the values, prints each difference and saves the
  scenario with its change history (`--dry-run` only prints). A changed
  `PARAMETERS` value goes into the scenario's project configuration
  file. A script changed outside its marked blocks is refused: the last
  line holds the SHA-256 of the generated text. Put custom code into a
  plugin or a script block.
- **File › Export script... and File › Import script values...**
  (TR-R3-05) do the same in the app, in a worker. The import shows each
  value that differs before it changes anything; **Apply** sets them as
  one edit that Undo takes back, and the next save writes "values from
  the script ..." into the change history. How-to:
  `docs/user-manual/scripts.md`.
- **Three more sensors: a GNSS receiver, a fine sun sensor and an
  accelerometer** (scenario schema 18; 42 review I42-07). Add them on
  the spacecraft's **Sensors and actuators** page. The GNSS receiver
  gives the position and velocity with noise at its own fix rate (1 Hz
  by default), and no fix above an altitude you set or while its
  antenna points too far from the zenith. The fine sun sensor gives two
  Sun angles inside its field of view, empty in eclipse or outside it.
  The accelerometer gives the acceleration that is not gravity (drag,
  thrust, solar pressure). Each has catalogue devices (SSTL SGR-Axio,
  Beyond Gravity NavRIX PinPoint, Solar MEMS SSOC-D60, Jena-Optronik
  fine sun sensor, Safran MS1002). New series:
  `<sc>.sensor.<name>.position`, `.velocity`, `.valid`, `<sc>.sensor.<name>`
  (`alpha`, `beta`) and `.accel`.
- **Star tracker blinding inside the loop** (42 review I42-08). With
  **Drift while blinded** set in the navigation error group
  (`navigation_error.blinded_drift_deg_h`), the attitude that the flight
  software reads drifts at the gyros' rate while every star tracker with
  exclusion angles is blinded, and is corrected when one sees stars
  again. The spacecraft then points by the drifted attitude. New series
  `<sc>.navigation_error.all_trackers_blinded` and `.blinding_drift`.
  Existing scenarios give the same results; files with the new sensors
  or the drift open only in this version and later.
- **The environment and the attitude flight software can run at rates of
  their own** (scenario schema 27). Scenario › Environment has
  **Environment every** and **Flight software every**, both "Every step"
  by default. A longer rate, a whole number of dynamics steps, puts the
  eclipse, the atmosphere, the space weather, the wind, the magnetic
  field and the albedo, or the guidance, the attitude controller, the
  wheel and thruster commands, momentum management and the Sun
  estimator, in a task of their own that holds its values in between.
  A run is faster, and the flight software runs as on a real computer.
  Their series are recorded at their own rate. The flight-software
  export and SIL take the flight software's rate, the control margins
  analysis and the gains read-out use it as the sample time, and
  Explain lists a rate that is set (backlog slices TR-R4-04 to
  TR-R4-09). A scenario without rates saves, runs and exports exactly
  as before.
- **The gravity field can stop at an order below its degree.** Scenario
  › Environment has **Order** under **Degree/order**, "Same as degree"
  by default; order 0 keeps the zonal terms only (J2, J3, ...). Explain
  and the force table name it ("GGM03S, degree 10, order 0") (backlog
  slices TR-R4-10 and TR-R4-11).
- **Drag can use an atmosphere table of your own, or one constant
  density.** Scenario › Environment has **Your own table (a file)**
  under **Atmosphere table**, read from **Table file** (altitude [km],
  density [kg/m^3], optionally temperature [K]; the run records the
  file's hash), and the **Constant** atmosphere model with **Constant
  density**. The run, the lifetime estimate, Explain and the analysis
  records use them (backlog slices TR-R4-12 and TR-R4-13).
- **Dissipation profiles and heater control in the thermal model**
  (thermal review R7, decisions TL-01 to TL-07). A dissipation's power
  can follow a table of times, sunlight and eclipse, the flown plan's
  pointing mode or the ground contacts. A heater can read a thermostat
  on another node and have a backup thermostat in series. It can fail
  stuck closed or stuck open, run at a duty cycle, and use set points
  per plan mode.

  Each case also notes the heaters' orbit-average power beside the run's
  power budget. Heaters that take more than its surplus are a finding.
  A profile or a control makes the file use thermal section version 8,
  which 2.31.0 and earlier cannot open.
- **Thermal network for other tools** (thermal review R11, decisions
  NX-01 to NX-06). **Thermal › Save... › Thermal network for other
  tools...** writes the network of the case shown. You get CSV files for
  the nodes, the conductors and the loads, an ESATAN-style deck (`.d`)
  and a SINDA-style deck (`.sinda`).

  `spacemissionstudio thermal
  --network DIR` writes them for each case solved. In the editor,
  **Import nodes and couplings...** reads nodes and conductors back from
  CSV files in the same columns.
- **Goal seek and named parameters in the thermal analysis** (thermal
  review R12, decisions GS-01 to GS-06). **Studies › Goal** finds the
  value of a parameter at which a node's highest, lowest or mean
  temperature reaches a target. An example is the radiator emissivity
  that holds the battery at 30 °C in the hot case.
  `spacemissionstudio thermal --seek PATH=LOW,HIGH --goal NODE:max=30`
  does the same.

  The thermal model can name parameters that set several fields at
  once, and a face entry can scale its radiating area (**Area ×**).
  Both make the file use thermal section version 9, which 2.31.0 and
  earlier cannot open.
- **Wheel motor heat and thermal sensors in the thermal model**
  (thermal review R14, decisions TT-01 to TT-05). A dissipation can take
  the source `wheel:<name>`. It is the heat that a wheel's motor gives
  its mount during the run (a wheel with a motor-thermal model).
  **Heat loads › Thermal sensors** ties a thermal sensor to a node.
  **Summary** then shows, per case, the node beside the sensor's own
  reading over the last orbit (also in `thermal_sensors.csv`).

  Both make the file use thermal section version 7, which 2.31.0 and
  earlier cannot open. A model without them saves and solves as before.
- **Solar arrays turn with their drives in Results › 3D View** (the last
  part of follow-up FU-SAD, decision SAD-11). The parts of a 3D model
  joint that names a driven solar array turn with the recorded drive
  angle, and a two-axis drive's parts also tip. Template 51's wings
  have such joints. A note says when a driven array has no joint.
- **End stops, two-axis drives and drive power for Sun-tracking solar
  arrays** (follow-up FU-SAD, decisions SAD-8 to SAD-10, schema version
  26). In the solar array table, a Sun-tracking drive can have end stops
  (Min stop and Max stop). It then turns only between them and waits at the stop
  nearer the Sun. The drive "Sun tracking (two axes)" also tips the
  array about its hinge line, within its elevation limit. The cells can
  then face the Sun fully; the run records the tip
  (`<sc>.solar_array.<array>.drive_elevation`) and the flexing about it.
  A drive power is drawn from the battery while the drive tracks.
  Template 51 shows a one-axis drive and a two-axis drive with end
  stops side by side.
- **Script export shows the Sun-tracking drives.** The exported script
  makes each drive with `array_drive.SolarArrayDrive` from its array and
  connects it to the spacecraft, the Sun and its array, so template 51's
  script builds every module of the app's build. The build journal now
  names the drive's messages.
- **Body-fixed antennas, store-and-forward and link contacts on links**
  (follow-up FU-XL, decisions XL-7 to XL-9, schema version 25). On
  **Scenario › Links**, an end of a link that is a spacecraft can have
  an antenna fixed to its body (boresight and half-power beamwidth): the
  link's margin then loses 12 (angle / beamwidth)² dB, read from the
  run's attitude (`link.<name>.pointing_loss`). A link can forward the
  data its transmitter received over another link: it sends only what
  came in and records what waits on the relay (`link.<name>.stored`).
  The Timeline lists each contact of a link, with the data sent in it.
- **Facets shaded by the 3D model** (scenario schema 22; 42 review I42-16).
  Tick **Shadow the facets with the 3D model** on the spacecraft's
  **Mass and drag** page. Each facet then pushes only with the part of it
  that the other parts leave open to the Sun or the flow. A solar array
  that shades the bus now changes the solar pressure and its torque. A
  bus that hides a wing from the flow changes the drag. The results
  show how much of the area is shaded.
- **A 32-bit build beside the 64-bit one (slice FIL-40).**
  `fil test --also-32-bit` builds the firmware a second time as a
  32-bit program and runs the same cases with it. The report and its
  page show both verdicts side by side and name each case that
  differs. A `long` or a pointer that wraps on a 32-bit device then
  shows up on your computer.
- **Fixed-point checks (slice FIL-40).** `fil size --fixed-point`
  compiles the firmware for a Cortex-M0+, which has no floating-point
  unit. It lists each implicit conversion and each floating-point
  function the code calls, and exits with status 5 when there is any.
- **Your own attitude flight software, built in the app** (slice
  FIL-08). A firmware project with the interface `attitude_fsw` holds
  your version of the export's `adapter/fsw_adapter.c`. `fil build`
  writes the rest of the adapter into its own build folder, builds
  `fsw_adapter_host` and prints the `sil` command that flies it. Your
  folder is never written to.
- **Firmware in the loop: inputs as bus frames.** A firmware project
  can name a `bus` in the scenario file: CAN with ISO-TP, UART with a
  CRC, or CCSDS space packets. The bench then sends each step's inputs
  as one frame of that bus. The build adds a decoder for it, or calls
  your own parser named in `source.entry.parse`. Such a program speaks
  SIL contract version 2, which adds ports of variable length. Programs
  built without a bus still speak version 1.
- **Firmware in the loop: fly the scenario with your wheel firmware**
  (slice FIL-19, case RW-12). A closed-loop case runs your firmware on
  the spacecraft's own wheels while the scenario flies. Each wheel runs
  its own build in its own process. The case compares the pointing error
  at the end with the scenario's own run, and checks the wheel speeds
  against their limit. `fil test` and **Run Tests** build the firmware
  for each wheel first. The scenario itself does not change.
- **`sil --wheel-firmware PROJECT`: your attitude flight software and
  your wheel firmware in one run** (slice FIL-19). The app builds the
  project for each wheel. Your program steps at the scenario's step, and
  each wheel at its firmware's rate.
- **Firmware in the loop: test the code that runs the data store.** New
  Firmware Test offers the data handling interface for a spacecraft
  with a data store. Your code reads the packets and each partition's
  data. It picks which partitions record, which one goes down the link
  and which one to empty. The bench runs Basilisk's
  `partitionedStorageUnit`, as a normal run does. The cases DHS-01 to
  DHS-06 check recording, a pass, a full store, a dropped link and
  broken readings.
- **Faults on the firmware bench (slice FIL-42).** A bench case can
  stick or turn off the encoder, bias the current sensor or add
  friction. It can also seize the wheel or flip one bit of an input.
  Each fault acts on its own schedule. The new standard cases RW-13 to
  RW-16 run four of them, and the report lists each fault with the
  steps it acted.
- **Software › Firmware: build and test your firmware in the app**
  (slice FIL-09). The page lists the scenario's firmware projects with
  their status. Its tabs show the source files with their SHA-256, the
  last build with its findings, the test cases and the report. **Build**
  (Ctrl+B) and **Run Tests** (Ctrl+Shift+B) run in the background with
  **Cancel**. The report tab exports the evidence folder and opens a
  saved report.
- **New Firmware Test...: add a firmware project in four steps** (slice
  FIL-10). Choose what to test: a wheel, all wheels of a spacecraft, or
  its attitude flight software. Choose your folder, or let **Create
  Starter Files** write files that build; a file that is there is kept.
  Name your entry functions and flags, review, and **Create**. The
  project shows on Software › Firmware, and Undo takes it back.
- **Firmware in the loop: test the code that drives the heaters.** New
  Firmware Test offers the heater control interface for a spacecraft
  whose thermal model has heaters, up to eight. Your code reads each
  heater's thermistor and current and sets each heater's duty. The
  bench runs the spacecraft's own thermal model over each period. The
  cases HTR-01 to HTR-08 check the cold and the warm, too little power,
  an over temperature, broken thermistors and a broken heater.
- **The installers bring a C compiler for firmware tests (slice
  FIL-22).** The `.deb` and the Windows setup program now carry zig
  0.17.1, cut to what the app builds. **Software › Firmware** finds it
  when the computer has no other compiler. On Linux it builds static
  programs, so no system C library is needed. Its licence texts are in
  `/usr/share/doc/spacemissionstudio/compiler/NOTICES.txt` and in
  `compiler\zig\NOTICES.txt` of the Windows install.
- **Firmware in the loop: test the code that drives the torque rods.**
  New Firmware Test now offers the magnetorquer interface for a
  spacecraft with one to three torque rods. Your code turns each rod's
  dipole command into a PWM duty and polarity, or a coil current. The
  bench runs the rods through Basilisk's `MtbEffector`, with a coil whose
  resistance follows the temperature. The cases MTB-01 to MTB-09 check
  the dipole step, the torque's sign, saturation, a bus drop, hot rods
  and a lost command. MTB-10 to MTB-12 open a coil, bias a current
  sensor and flip a bit, and a case may spread the coil's values.
- **Firmware in the loop: Monte Carlo of bench cases** (slice FIL-20). A
  case with spread plant values runs as many times as you ask, each run
  from its own seed. Each criterion gets its pass rate, its worst run and
  percentiles. Two checks find faults one run cannot show: state that
  survives a reset, and code that does not repeat bit for bit.
  `fil_report.json` gives the runs, draws and statistics of such a case.
- **Firmware in the loop: test the code that charges the battery.** New
  Firmware Test offers the power control interface for a spacecraft
  with a power section. Your code sets the charge current and switches
  the solar array's sections from the cells' voltages and the currents.
  The bench runs a new bus voltage model with Basilisk's
  `simpleSolarPanel` and `simpleBattery`. The cases PWR-01 to PWR-08
  check charging, the top of charge, an eclipse, a cold or empty
  battery and broken cell readings.
- **Firmware in the loop: test the code that reads the Sun sensors.**
  New Firmware Test now offers the Sun sensor interface for a
  spacecraft with one to eight coarse Sun sensor cells. Your code turns
  the cells' currents into the Sun's direction. A new sensor bench
  turns the body and moves the Sun and the shadow; Basilisk's
  `coarseSunSensor` makes the currents. The cases CSS-01 to CSS-07
  compare your direction with Basilisk's `cssWlsEst` on a tumble. They
  also check an eclipse, a lone lit cell, a lost cell and a flipped bit.
- **Firmware in the loop: test the code that calibrates the
  magnetometer.** New Firmware Test offers the magnetometer interface
  for a spacecraft with one magnetometer. Your code turns raw counts
  into the field in the body frame with the calibration it is given.
  Basilisk's `Magnetometer` makes the readings. The cases TAM-01 to
  TAM-07 check the error, a tumble, saturation, a weak field, stopped
  readings and a flipped bit.
- **Firmware in the loop: test the code that calibrates the IMU.** New
  Firmware Test offers the IMU interface for a spacecraft with one IMU.
  Your code turns the gyros' and accelerometers' raw counts into the
  body rate and the acceleration. Basilisk's `imuSensor` makes the
  readings. The cases IMU-01 to IMU-07 check the errors, a tumble,
  saturation, stopped samples, a flipped bit and the IMU's own fault.
- **Firmware in the loop: test the code that checks the star tracker's
  frames.** New Firmware Test offers the star tracker interface for a
  spacecraft with one star tracker. Your code checks each frame's age,
  norm, jump and status and turns the case's attitude into the body's.
  Basilisk's `starTracker` makes the frames, and `stComm` is the
  reference. The cases ST-01 to ST-07 check a tumble, a flipped sign,
  stopped frames, a flipped bit and the tracker's own flag.
- **Step-time budget for firmware tests (slice FIL-41).** Two metrics
  take a host-to-target scale. `target_step_time_p99` estimates the
  step time on the device. `budget_overruns` counts the steps that
  would not fit in one device period. Case RW-11 checks the overruns.
- **`fil size`.** It compiles a firmware project's own C files with zig
  for a microcontroller (a Cortex-M0+, M3, M4, M7 or 32-bit RISC-V).
  It prints their code and data sizes, and `--max-flash` gates on the
  total.
- **Firmware in the loop: test the code that drives the thruster
  valves.** New Firmware Test now offers the thruster valve interface
  for a spacecraft with one to eight thrusters. Your code turns each
  thruster's on-time command into the times its valve opens and closes
  within the step. The bench fires the thrusters through Basilisk's
  `thrusterDynamicEffector`, behind a valve with open and close delays,
  a pull-in voltage and a position switch. The cases THR-01 to THR-08
  check a pulse train's impulse and on-times under the minimum or over
  the period. They also check steady firing, a lost command and a bus
  drop, and THR-09 to THR-11 stick a valve or flip a bit.
- **Firmware in the loop: each firmware series says who made it** (slice
  FIL-23). `fil_report.json` gives each case's series their lineage. The
  firmware's outputs name your program by its SHA-256. A run with
  firmware on the wheels records it in `provenance.json`: each program,
  its SHA-256, the step the run took and the isolation in force.
- **Firmware in the loop: the pipeline shows the firmware (FT23-5).** A
  closed-loop run's `pipeline.json` marks the wheel firmware as an
  external program with its SHA-256 and build key. Its build journal
  says where each motor drive parameter came from.
- **Libration station keeping** (follow-up FU-LP, decisions LP-19 to
  LP-22). A spacecraft on a libration-point orbit around L1, L2 or L3
  can hold its orbit: **Orbit control and propulsion** gets a
  "Libration station keeping" group with the thruster, the tank, the
  smallest burn and the burn interval (automatic: half the orbit's
  e-folding time). Each burn is the smallest that makes the orbit's
  next crossing of the rotating x-z plane square, predicted with the
  real Earth, Moon and Sun (x-axis crossing control, Howell and
  Pernicka 1993). The run records the delta-V, the propellant left and
  the burns, and the propellant budget takes the flown delta-V. A
  300,000 km Sun-Earth L2 halo held for a year used about 4.4 m/s.
- **Optical properties per face for imported meshes** (model editor
  review 2026-12, slice S14). A mesh part's faces are grouped by the
  part axis they face, **+x** to **-z**, so you can clear them, give them
  a material and reflection coefficients, and have thermal take that
  material, as for a box. The part form's per-face table shows the
  absorptance and emissivity of each face's material at the beginning and
  the end of life (from the project material library's end-of-life
  optics). Nothing changes for a model that sets none of this.
- **A project material library with end-of-life optics** (thermal review
  R10, decisions ML-01 to ML-07). **Thermal model › Material library...**
  edits a file of your own optics and materials, which several scenarios
  can share. Each material can have a conductivity and end-of-life optics
  with the mission age at which they are reached.
  **Use in this spacecraft** copies the file's materials into the 3D
  model. The window then says when the file and the copies differ.

  The new **Mission age** of the thermal environment moves each such
  material from its beginning-of-life optics toward its end-of-life ones.
  A case can set it as an override, for example a hot case at end of
  life. A mission age makes the file use thermal section version 10,
  which 2.31.0 and earlier cannot open.
- **Approach zones, a rendezvous planner and close approaches**
  (follow-up FU-PX, decisions PX-9 to PX-12). Results › Relative Motion
  gets an **Approach ellipsoid** (its own size on each axis, starting at
  the space station's 1 x 2 x 1 km) and an **Approach corridor** (a cone
  about one axis that a deputy inside the keep-out sphere should stay
  in): the sheet counts the entries and the stretches outside the
  corridor, and the views draw both. A **Rendezvous plan** gives the two
  burns of a Clohessy-Wiltshire transfer from the deputy's state at the
  time cursor to a point near the chief, and draws its arc. All three are
  view settings: nothing goes into the scenario or the run. The Timeline
  lists a **close approach** while two spacecraft are nearer than 1 km
  (parameter `results.proximity_event_range_m`), with the least range
  and its trace.
- **Faults at the SIL boundary (FSW review slice SW-14).** The
  scenario's `firmware.sil` entry for a spacecraft can hold faults on a
  schedule. An input can be frozen, dropped, biased, noisy or delayed. A
  step can be left out, and a command can be held at its old value.
  Every SIL run of that spacecraft has them. The report lists each fault
  with the steps it acted, and the run's warnings say it had faults.
- **Debug values from the flight software (FSW review slice SW-12).**
  Exported flight software can call `fsw_debug("name", value)` to watch
  a value of its own. The harness prints it with the step's time. The
  SIL comparison then plots each name in its Residuals tab, the summary
  lists the names, and the report keeps the values under `debug`. The
  SIL contract, the answers and the residuals do not change.
- **Real-time pacing for SIL runs (idea I42-23).** `sil --pace FACTOR`,
  and Pace on the SIL form, hold each step to the host's clock. 1 is
  real time and 2 twice as fast. A program that cannot keep up falls
  behind but skips no step. The summary and the report's `pacing` say
  how many steps were late and by how much. Without a pace, a run goes
  as fast as the program answers, as before.
- **Requirement criteria for SIL runs (FSW review slice SW-11).** A
  scenario can list criteria for a spacecraft's SIL runs in
  `firmware.sil`. Each is a metric of a signal with a limit. The signals
  are the pointing and rate error, the wheel speed and its fraction of
  the limit, the wheels' momentum and the commanded torque. Every SIL run
  is judged on them.

  The comparison page shows a verdict table above the residuals, the
  `sil` summary lists the verdicts, and the report keeps them under
  `criteria`. A criterion that fails or has no value makes `sil` exit
  with status 5.
- **Python checks for SIL runs (FSW review slice SW-13).** `sil --tests
  FILE` runs a scenario once with the program in the loop. It then
  calls each `test_<name>(sil)` function of the file with the run. The
  run object reads signals by name and gives `assert_signal` and
  `await_signal`, and `run_until` runs a scenario up to a time. A pytest
  fixture, `sil_run`, gives the same run object.
- **JUnit XML and Markdown summaries for CI.** `sil --junit` and `sil
  --summary-md` write the criteria, `--max-error` and the tests; `fil
  test` takes both options for its cases. Both files are written also
  when a SIL run fails.
- **Checks from the SIL form.** The form's Checks field runs a test
  file on the finished run, once you tick that you trust it. The
  comparison lists each check's verdict under the criteria.
- **Correlation with measured temperatures** (thermal review R13,
  decisions CR-01 to CR-07). **Studies › Measured temperatures...**
  reads a CSV file of temperatures from a thermal vacuum test or from
  flight telemetry. **Compare** gives each column's mean, standard
  deviation, largest and RMS difference from the case shown. **Fit**
  finds the value of the parameter chosen above that brings the case
  closest to the measurements, and changes no file.
  `spacemissionstudio thermal --measured FILE --fit PATH=LOW,HIGH`
  does the same, with several parameters if you like.
- **Element moves and Nastran meshes** (thermal coherence review S5,
  decisions EE-01 to EE-06). On the thermal model's Mesh tab, **Add
  element move** splits a meshed node. The elements you number get a
  temperature of their own and keep their heat
  capacity. The 3D model editor reads the shell elements of Nastran bulk
  data files (`.bdf`, `.nas`). The element type **Imported** keeps an
  imported mesh's own triangles as the elements. Both are opt-in in
  thermal section version 11.
- **Planet shading, traced arrays and inner exchange** (thermal review
  R8, decisions RT-01 to RT-04). Three more ray-traced radiation
  options on the thermal model's Solver tab. **Planet shading** lowers
  a face's albedo and planetary infrared by what other parts hide of
  the planet. **Arrays** puts the solar arrays without a drive in the
  traced scene. **Inner ε** links each part inside a bus to its inner
  wall by radiation. All are opt-in in thermal section version 11.
- **Thermal solves stored with their runs** (thermal coherence review
  S6, decisions KS-01 to KS-07). A solve on a saved run is written into
  the run's folder. In a later session, the Thermal strip's **Kept
  solves** lists it. Pick it to show it again in seconds, without a new
  solve. The status line says when it was solved. It says "Out of date"
  when another version solved it, or another scenario than the run's.
- **The trapped radiation along an orbit** (idea I42-15). **Orbit ›
  Radiation belts** shows the flux of the protons and electrons of the
  Van Allen belts along the last run: a world map with the South Atlantic
  Anomaly, a chart over time, and a table with the mean and peak flux and
  the fluence for each energy. The new commands are `radiation-belts` and
  `radiation-maps`. The maps are NASA's AP8 and AE8, read with the
  magnetic field IGRF-14. The analysis reads a finished run: no result
  and no scenario format changes. It gives flux, not dose. See
  `docs/models/trapped-radiation.md`.
- **The electrons need a download.** The licence of NASA's electron maps
  AE8 does not let the app contain them. **Get electron maps...**,
  **Settings › Reference data** or `radiation-maps --fetch` shows the
  source and the licence, asks, and gets the two files. Without them, the
  protons still work, and the page says that the electrons are missing.
- **On-board estimates in the 3D view** (42 review I42-19). With
  navigation error, the view draws a faint outline of the spacecraft at
  the attitude its flight software believes. With a coarse sun sensor
  estimate or navigation error, a thinner Sun arrow shows where the flight
  software thinks the Sun is. **Show › On-board estimates** switches both.
  Such a run also records `navigation_error.believed_attitude_sigma_BN`
  and `navigation_error.believed_sun_heading_body`.
- **Export frames** (I42-20). **Results › 3D View › Show › Export
  frames…** writes the view's frames over a span as numbered PNG files.
  The new command `spacemissionstudio snapshot scenario.json --at 0 600`
  runs a scenario and writes the view at given times, for reports. No
  video is encoded.
- **Sun-centred camera** (I42-21). The camera list's **Sun-centred
  (planets)** shows the Sun, the planets from Mercury to Jupiter with
  their orbits, and the run at its central body.
- **Open ephemeris as run** (I42-22). **File › Open ephemeris as run…**
  shows a CCSDS OEM, and an AEM for its attitude, as a run. Results, the
  3D view, the map and the Timeline show it without simulating. Its
  scenario opens without a file.
- **Wheel jitter with flexible solar arrays, and wheel harmonics**
  (follow-up FU-WJ, decisions WJ-9 and WJ-10). With flexible solar
  arrays and a known wheel speed, **Add Wheel Jitter** and
  `spacemissionstudio wheel-jitter` give the hub's swing with the arrays'
  first modes. Near a mode it can be many times the rigid hub's, and a
  note gives the ratio. A wheel's params can list harmonics
  (`U_harmonics`). Each harmonic adds a contributor of its own, for
  example "rw-1 imbalance jitter at 2x speed".

### Changed

- **Edit attitude control on Attitude › Overview opens Attitude ›
  Attitude**, in the area, not in the Scenario area.
- **No import cycles are left in the package, and no GUI test calls a private handler** (audit 2026-12
  CQ-04 and CQ-10, closed). Nine import cycles are broken: shared pieces moved to lower modules
  (`model3d/part_frames.py`, `gui/mission_view_payload.py`, `gui/restart.py`) or are handed in (the
  service class to a long run; the `config` package wires its registry and models). The 158 GUI test
  calls of `._on_...()` handlers now click the button, trigger the action or emit the signal the handler
  is connected to, so a control that is no longer connected fails its test. Nothing the user sees changes.
- **The Budgets area is folded into the subject areas** (workspaces
  review 2026-12, slice X-1). The power budget is on **Power › Power
  budget**. The delta-V and propellant budget is on **Orbit › Delta-V
  and propellant**. The equipment list and the mass budget stay on
  **Spacecraft model**, and the pointing budget on **Attitude**.
- `Ctrl+5` now goes to **Spacecraft model**. The rail has no **Budgets**
  button, and **View › Own Windows** has no Budgets window.
- **Results › Model Analyses** is gone: each table of the model analyses
  is on the **Results** page of its subject's area. **Save...** for the
  whole report is on **Spacecraft model › Results**.
- The totals and buses tables of the power budget put each unit on a
  line of its own, as the table of the items does.
- The spacecraft picker of each subject area has a name that a screen
  reader says ("Spacecraft").
- **Edit radio and data on Comms › Overview opens Comms › Spacecraft
  radio and data**, in the area, not in the Scenario area.
- **Edit power system on Power › Overview opens Power › Power system**,
  in the area, not in the Scenario area.
- **An OEM or CSV exported from a run older than the editor says so**
  (decision DEC-11546, audit HF-05 (b)). Its first comment line reads
  "STALE: the scenario in the editor was changed after this run", as
  the image footer already did. This is the first COMMENT line of an
  OEM and the first `# ` line of a CSV. Exports from the command line
  and the API do not change.
- **A two-body run with rkf45, rkf78 or dp87 now warns at an energy or
  angular momentum drift above 1e-6, not 1 %** (decision DEC-11445). At
  7000 km, a drift of 1e-6 is 7 m (energy) to 14 m (angular momentum) of
  semi-major axis. No template
  warns: they drift 1e-12 or less. Runs with euler or rk2 keep 1 %, from
  the new parameter `dynamics.conservation_tolerance_fixed_step`. A drift
  below 0.1 % now reads as a number, such as 2.0e-06, not 0.0%.
- **A program that the app built runs without the trust tick.** The
  program must come from the app's own build and still have the SHA-256
  of its build record. The SIL form then shows a line in place of **I
  trust this program**. A program that you pick or build elsewhere still
  needs the tick.
- **rkf45 has its own error tolerance, 1e-12** (decision RKT-1). It
  shared rkf78's 1e-10, at which rkf45 was about 300 m off in ten days
  at a 30 s or 60 s step. It is now 2.5 m and 1.5 m off, and a run takes
  about 1.3 times as long. The new parameters are
  `dynamics.rkf45_relative_tolerance` (1e-12) and
  `dynamics.rkf45_absolute_tolerance` (1e-8). Results of rkf45 runs
  move slightly; rkf78 and dp87 do not change. No template uses rkf45.
- Template 03 (GEO station keeping) has a propellant budget for 15 years
  that ends in the graveyard orbit, and an equipment list of 17 items in
  three modes. Its run is unchanged.
- Templates 28, 32 and 43 mount their units on the 3D model: 28 and 32
  their star tracker, IMU, sun sensor and wheels, 43 its magnetometer head
  and camera aperture. Their runs are unchanged.
- **The installer builds survive a short outage of the data sources**
  (CI-10). The release and Windows installer workflows reuse the
  reference data that CI keeps in its cache, after a checksum check.
  The installers carry the same files as before.

### Fixed

- **Comms › Link budget now points to Comms › Results › Link margins for
  a run's own link margin** (WK-05): the margin of each link has a page
  of its own.
- **A small number written into a project configuration file reads back
  as a number.** The app wrote 1e-11 as `1e-11`, which the YAML reader
  takes as text, so setting such a value (or uncommenting a tolerance
  line of the defaults file) made the file unreadable. It now writes
  `1.0e-11`; `config/defaults.yaml` shows the four tolerances that way.
- **The run record names the solar flux the faceted radiation pressure
  really uses** (audit SIM-14). Basilisk 2.12.0 compiles its faceted
  model with 1368 W/m² at 1 AU, not the 1361 W/m² of its constants. The
  record said 1361 for every spacecraft; a spacecraft with facets now
  shows 1368. No run result changes. A faceted spacecraft feels a
  radiation pressure 0.5 % above 1361 W/m², as before; the constants
  page and the disturbance analysis say so.
- **The pipeline kept every connection** (decision PG-1). Now and then
  `spacemissionstudio pipeline`, the Pipeline page and the run's
  `pipeline.json` left out a connection: in template 01, the SPICE
  ephemeris to the Earth's orientation. It depended on the memory layout
  of the computer, and the next build could show it again.
- A propellant budget from a run without drag no longer notes that the
  run's solar activity percentile is not AD10's: the percentile only sets
  the density.
- **The field you type in keeps the focus while the form is built.** Some
  labels and buttons were made visible before they had a place in the
  window. For a moment each one was a window of its own, which took the
  activation and the focus from the main window. This happened while
  the spacecraft form built its later sections, on Home and in other
  areas. Now each widget is placed first and shown after (STRAY-1).

### Security

- **A Monte Carlo batch reads back only run files your account wrote**
  (decision AR-7, audit BLD-01). On Linux and macOS a run file is
  skipped when another account owns it, every account may change it, or
  it is a link. Its case counts as not finished, and the log
  says why. Before, the batch read every run file in its folder.

### Documentation

- **Scenario scripts** (`docs/user-manual/scripts.md`, TR-R3-22) describes
  the whole build in the script, the check, `--plan` and **Copy as
  script**; the Python API, the User Manual and the feature access table
  name them too. Transparency release R3 is done.
- **How-to "Step and inspect a run"** (`docs/user-manual/step-and-inspect.md`): start a debug run, move it on with Continue, Pause, Step and Run to, read the messages and states, watch a field, add breakpoints, set a value while paused, read a controller's decisions and debug one Monte Carlo case. The User Manual's chapter 6 has a short section and the mode table a Debug run row (TR-R5-21).
- **Test your own firmware: a screenshot and the measured times (slice
  FIL-25).** The page shows the Report tab after a run. A table gives
  the build times with GCC and zig, the time of the 15 bench cases and
  the reference firmware's step time.
- **User Manual: testing your own firmware** (slice FIL-24). Chapter 16
  has a new section, and there is a new task guide, [Test your own
  firmware](docs/user-manual/firmware-in-the-loop.md). They cover the
  wizard, the build and the tests, the wheel's interface and the cases.
  They also give the commands, and what the app does and does not guard
  against.

### Who should update

- **Everyone who runs rkf45:** the integrator has a tighter error
  tolerance. **Results of existing rkf45 runs change slightly**, and a
  run takes about 1.3 times as long. Run again the studies that you
  compare, so that old and new results are not mixed. To get the old
  behaviour back, set `dynamics.rkf45_relative_tolerance` to `1.0e-10`
  in the project configuration file. Runs with the other integrators
  give the same numbers as in 2.31.0.
- **Everyone who writes firmware or flight software:** you can test your
  own C code against the app's models, with a report for each
  requirement, and fly your wheel firmware in the scenario. The
  installers bring a C compiler. SIL runs have requirement criteria,
  faults, debug values and JUnit files.
- **Everyone who wants to see how a number comes about:** a debug run
  stops, steps and shows the messages; the script export shows the
  Basilisk calls of the build; and **Copy as script** gives the program
  behind an analysis page.
- **Everyone who designs attitude control:** the release has
  spin-stabilised and momentum-bias modes, control moment gyros,
  propellant slosh, three more sensors, a rate of its own for the
  flight software, and pointing errors over a Monte Carlo batch.
- **Everyone who does thermal analysis:** load profiles, heater control,
  a goal seek, a material library with end-of-life optics, a fit to
  measured temperatures, and files for ESATAN and SINDA.
- **Everyone who used the Budgets area:** it is gone. The power budget is
  on **Power**, the propellant budget on **Orbit**, the mass budget on
  **Spacecraft model** and the pointing budget on **Attitude**. `Ctrl+5`
  goes to **Spacecraft model** now.
- **Compatibility:** the scenario file goes from schema version 16 to 28,
  and a spacecraft's thermal section goes up to its own version 11.
  **A file saved with 2.32.0 does not open in 2.31.0 or earlier.** Every
  file saved with an earlier version opens. A team that shares files
  updates together.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.32.0_amd64.deb` replaces 2.31.0; on Windows, run
  the 2.32.0 setup over 2.31.0. Check each file against `SHA256SUMS-linux`
  or `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **Firmware in the loop runs on your computer, not on your board.** It
  shows errors in the code's logic. It does not show the timing, the
  registers or the drivers of the target processor.
- **`dp87` is for orbit-only runs.** A full-attitude run refuses it: it
  needs short steps.
- **The trapped radiation is a flux, not a dose.** The electron maps need
  a download, because their licence does not let the app contain them.
- **Meshed thermal solves take longer.** Template 33 with heater sizing
  takes about 2 minutes (lumped: 17 s), and template 48 about 7 minutes
  (lumped: about 4.5 minutes).
- **Ray-traced radiation does not trace everything.** Solar arrays that a
  drive turns are not traced, and the radiation exchange works on lumped
  models only.
- **STEP import needs the optional reader:** `pip install
  "spacemissionstudio[step]"`. The installers do not carry it.
- **A Monte Carlo batch has no signature.** The app cannot tell if
  someone changed the numbers in the summary of a batch that you
  received.
- **The coarse sun sensors and the thermal sensor read the eclipse a
  little behind their own time:** half a step with rkf78 and dp87, and a
  whole step with the other integrators. Their output differs only in
  the one step at a shadow entry or exit (decisions SIM6-1, AR-8).

## 2.31.0 (2026-12-25)

SpaceMissionStudio 2.31.0 makes long orbit runs faster and more accurate.
A new Prince-Dormand 8(7) integrator flies orbit-only missions of months
to ten years at steps of 300 s to 600 s: ten years of a 700 km
Sun-synchronous orbit took 13.5 minutes. The rkf78 and rkf45 integrators
now take the eclipse and the air density at the middle of each step,
which removes an orbit error that grew with time. New Orbit and Power areas join the navigation rail, and the
Model area opens at an overview of every spacecraft. You can set attitude
gains from a bandwidth and a damping ratio, show plots in the Earth-fixed
or the orbit frame, cut and label the 3D model, read and zoom the thermal
plots, and add cases to a Monte Carlo batch in the window.

**Results of existing rkf78 and rkf45 runs can change.** A scenario that
uses rkf78 (the default) or rkf45 and has an eclipse or drag gives
slightly different eclipse times, power, air density, drag and orbits
than in 2.30.0. All templates use rkf78, and the results of 41 of the 50
move slightly. The new values are closer to a fine-step reference, except
for rkf45 at steps above 10 s, where its own tolerance error now shows.
Euler and RK2 runs do not change. `docs/changes.md` gives the values
before and after.

A scenario saved with 2.31.0 uses schema version 16 (2.30.0 used
version 14), and 2.30.0 and earlier cannot open it. Every older file
still opens.

### Added

- **Attitude gains from a bandwidth and a damping ratio** (42 review
  I42-02 step 2). The spacecraft's **Attitude** page has
  **Gains from bandwidth and damping**: type the loop's natural
  frequency (Hz) and damping ratio, pick the moment of inertia to design
  on (largest, the default, mean or smallest), and K and P are worked out
  from the inertia (K = 4 I w_n², P = 2 ζ I w_n). Turned on, the fields
  start at what the gains in force give. K and P then follow the design
  and the inertia. The scenario keeps the design and K and P, and the run
  applies K and P, so no result changes. When the gains no longer match
  the design, the page keeps them and offers **Apply design**, the checks
  while editing warn (rule `attitude.design_stale`), and **Attitude ›
  Control margins** adds a note; that page shows the design under
  **Gains designed for**, and `control_margins.json` writes it as
  `design`.
- **Spacecraft model › Overview** (workspaces review 2026-12, slice M-1,
  WK-06). The **Model** area now opens at a table with a row for each
  spacecraft: the state of its 3D model ("Modelled", "No model", "Model
  problems"), its parts, the mass and the centre of mass that the model
  gives, its facets, whether the spacecraft's values match the model, and
  whether the stowed spacecraft fits its launcher. **Open 3D model** opens
  the picked spacecraft's model on the **Parts** page. The spacecraft
  picked on one page of the area is picked on the others.
- **An Orbit area on the navigation rail** (workspaces review 2026-12,
  slice O-1, WK-07). Go › Go to Orbit and lifetime, `Ctrl+Shift+2`, or
  the rail's Orbit button, after Spacecraft model. Its
  **Overview** has a row per spacecraft: the orbit (classical elements,
  Cartesian state, TLE, or the halo or Lyapunov orbit), the semi-major
  axis, eccentricity, inclination and period, and the lifetime and
  delta-V of the latest estimates from its **Lifetime and disposal** and
  **Delta-V and propellant** pages while the scenario is as they were
  made for. **Edit orbit** opens the spacecraft's orbit under **Orbit ›
  Orbit**; **Open lifetime**, **Open propellant budget** and **Open Monte
  Carlo** open those pages. **Constellations and formations** has the Walker, phasing and
  ROE generators of Tools › Scenario as buttons, each with a line on
  what it makes. Nothing here changes a file or a result.
- **A Power area on the navigation rail** (workspaces review 2026-12,
  slice P-1; `Ctrl+Shift+4`, **Go › Go to Power**). Its list has the
  pages **Overview**, **Power modes** and **Power budget**. No file
  format and no result changes.
- **Power › Overview** shows one row for each spacecraft. The row says
  what describes its power (Simulated, Budget only, No power model,
  Needs Full attitude). It gives the panel, the flexible arrays, the
  battery, the bus load and the budget's duty-cycle average. From the
  last run it gives the lowest battery charge and the time in eclipse.
- **Power › Power modes** lists the power modes of each powered item of
  the equipment list, and the system modes that use them. It is read
  only: **Edit equipment list** opens Spacecraft model › Equipment list.
  **Power › Power budget** is the Budgets › Power page itself, which
  moves to the area that shows it.
- **Section, labels, grid and handles in the 3D model view** (model editor
  review 2026-12, the rest of slice S4). The view's new **Tools** menu
  shows each part's name (key L), a grid in the body x-y plane through B
  with its spacing (G), and a section across x, y or z that cuts every
  part at a plane you move under the buttons, with the cut outlined. In
  the model editor it also puts move arrows and turn rings on the
  selected part (H): a click moves it one **Move step** along a body
  axis or turns it one **Turn step** about it, as one undo step.
  **Larger view** (M) gives the view the full window. The section
  changes only the view, never the facets, the mass or the results.
- **Orbit batch envelopes** (backlog item MC-L1, decision MC-54).
  Results › Monte Carlo › Plots of an orbit batch now has the envelope
  of the altitude and of the radial, along-track and cross-track
  offsets: the percentiles of all the runs at each step, as a thermal
  or operations batch already had.
- **Add cases... and a convergence plot in the window** (backlog item
  MC-L2, decisions MC-55 and MC-56). Results › Monte Carlo has **Add
  cases...**: it adds cases to the orbit batch shown, as
  `monte-carlo --add-cases` does, in the background with progress and
  Cancel. It first offers the runs that the requirements still need. The
  Requirements tab plots the picked requirement's estimate and upper
  bound against the number of cases, with its allowed probability.
- **Custom outcomes pick their series from a list** (backlog item
  MC-L3, decision MC-57). The Series field of a custom outcome lists
  the series that a run records for the spacecraft picked. A typed name
  still works; a note says when the scenario does not record it.
- **Orbit › Orbit and Orbit › Orbit control and propulsion** (slice O-3):
  the spacecraft form's two sections of those names, borrowed, not
  copied. An edit there is an edit of the scenario (Undo, the Problems
  panel), and the sections go back to the Scenario Editor when another
  area shows. Picking a spacecraft on one page picks it on the other.
- **Orbit › Results** (slice O-4): the Results Plots view, moved in with
  its catalog on the Orbit and Propellant plots only, and the run's
  eclipses, burns and thruster firings on a Timeline of their own, with
  **Open Relative Motion** and **Open 3D View**. Back in Results, the
  Plots view lists every plot again.
- **Plots in the Earth-fixed frame or the orbit frame** (Results ›
  Plots, **Frame**). A position, a velocity or an impulsive burn's
  delta-V, recorded in EME2000, can be shown Earth-fixed (ECEF: the
  run's ITRF93, or IAU_EARTH without the IERS files; a velocity relative
  to the turning Earth) or on the spacecraft's orbit frame (RTN: radial,
  along-track, normal). The title and the readout say the frame, and
  **Export all** also writes the shown values as a CSV that names its
  frame. For the plots only: runs, golden files, Export CSV, reports and
  bundles are unchanged (slices TR-R4-17 to TR-R4-19).
- **A Prince-Dormand 8(7) integrator for long orbit-only runs**
  (`sim_settings.integrator` `dp87`, scenario schema 16). Choose it in
  Propagation setup for runs of months to ten years. It runs on
  Basilisk's own generic embedded Runge-Kutta class with the
  Prince-Dormand table, takes steps of 300 s to 600 s and keeps the
  orbit: thirty days in a 700 km Sun-synchronous orbit with degree-8
  gravity, drag, SRP, the Sun and the Moon were 380 m off a 10 s
  reference at a 300 s step (rkf78 at 60 s: 8.6 m). Ten
  years of that orbit took 13.5 min at 300 s (rkf78 at 60 s: 29 min).
  With dp87 the gravity model turns the planet orientation exactly to
  mid-step, and the eclipse and the air density are taken at mid-step,
  so a long step does not bias SRP and drag. Its eclipse, density and power series are stamped half a step before their
  step (decision MSE-2). Its tolerances are the new
  parameters `dynamics.prince_dormand_relative_tolerance` (1e-12) and
  `dynamics.prince_dormand_absolute_tolerance` (1e-8); the pre-run
  checks flag a step above `checks.long_step_prince_dormand_s` (600 s).
  dp87 is refused for full-attitude runs. Files that use dp87
  open only in this version and later.
- **Read and zoom the thermal plots** (thermal review TH-10, decisions
  TPR-1 to TPR-6). On **Temperatures** and **Heat flows**, pointing at
  a plot gives the value of each line at that time; the arrow keys move
  the cursor and `Ctrl+C` copies the values. A drag across a plot zooms
  both plots into that time span; **Zoom out**, `Esc` or a double-click
  shows all of it again. Click a legend entry to hide or show its line;
  click a line of the all-nodes plot to show that node.
  **Eclipses** shades the eclipses, and **Time axis** can count orbits.
  The exported SVG and PNG files do not change.

### Changed

- **The scenario file moves to schema version 16.** Version 15 adds a
  spacecraft's optional `control_design` (`natural_frequency_hz` [Hz],
  `damping_ratio`, `inertia_axis`), written only when set. Version 16
  adds the integrator `dp87`. Older files open unchanged (each step only
  sets the version); a file saved with 2.31.0 does not open in 2.30.0 or
  earlier. The templates change only on their `schema_version` line.
- **The equipment list, the mass budget and the design checks moved to
  the Model area** (slice M-1, WK-10, WK-11). Budgets › Equipment is now
  **Spacecraft model › Equipment list**, Budgets › Mass is **Spacecraft
  model › Mass budget**, and Run › Design Checks is **Spacecraft model ›
  Design checks**. Each is the same page as before, with a spacecraft
  picker. **Add equipment item** (`Ctrl+Shift+N`), **Remove equipment item**
  (`Ctrl+Del`), **Copy as CSV** (`Ctrl+Shift+C`), **Analyses › Design
  Checks** and a budgets problem in the **Problems** panel lead to the new
  pages. No file format and no result changes.
- **The spacecraft's page is cut by subject** (workspaces review 2026-12,
  slice W0-1, finding WK-01, decision D-3). Its sections are now Orbit,
  Orbit control and propulsion, Mass and drag, Attitude, Sensors and
  actuators, Navigation, Power, Communications, 3D model and Thermal
  model. "Power / propulsion / link budget" held 13 unrelated groups:
  the RF link and data handling are now in Communications, the momentum
  management in Attitude, station keeping, the formations, constant
  thrust and the fuel tank in Orbit control and propulsion, optical and
  landmark navigation in Navigation. The flexible solar arrays moved from
  "Orbit / mass" to Power, the initial attitude to Attitude, comms
  pointing and the navigation errors from "Attitude control" to
  Communications and Navigation. "Budget (AD10)" is the last group of
  Orbit control and propulsion. The fields, the scenario file and the
  results do not change; only the section that shows a field does.
- **Orbit only: the Power section says why it is empty.** The power
  system and the arrays need the attitude, so in Orbit only the section
  says so and offers **Switch to Full attitude**, as Thermal model does.
- **A new part starts at 0 kg** (review ME-14). A box, prism, cylinder,
  cone, sphere or panel added in the model editor used to bring a default
  mass with it (an 80 kg prism), which changed the total at once. It now
  adds no mass, and its row in the parts list says "needs a mass" until
  it has one or stops counting toward the mass.
- **The 3D view has more of the model editor's width by default**
  (S4): 610 of 1,280 px instead of 570.
- **Run › End of Life and Budgets › Propellant moved to the Orbit area**
  (workspaces review 2026-12, slice O-2, WK-07). They are **Orbit ›
  Lifetime and disposal** and **Orbit › Delta-V and propellant** now:
  the same pages, with their fields, results and exports. Analyses ›
  End of Life, Analyses › Budget, the palette and the Orbit Overview's
  buttons open them there. Run no longer has an End of Life tab, and
  Budgets keeps only Power.
- **rkf78 takes the eclipse and the air density at the middle of each
  step** (decision MSE-1), as dp87 does. Before, they came from the
  state at the start of the step, half a step behind, which pushed the
  orbit in one direction. Ten days of a 700 km orbit at a 60 s step are
  now 0.5 m from a 10 s reference (338 m before).
  **Results of existing rkf78 runs with an eclipse or drag move
  slightly:** eclipse times, power, air density, drag and the orbit. Their
  sunlight, density and power series are stamped half a step before their
  step, not a full step (decision MSE-2). For example, the first eclipse
  of template 08 (10 s step) was at 1285 to 3435 s and is now at 1290 to
  3440 s. RK2 and Euler do not change.
- **rkf45 takes the eclipse and the air density at the middle of each
  step** (decision MSE-4), as rkf78 and dp87 do. Ten days of a 700 km
  orbit at a 10 s step are now 1.2 m from a dp87 reference (55 m
  before). At 30 s and 60 s rkf45 now shows its own tolerance error,
  about 300 m in ten days: use rkf78 for longer steps. No template uses
  rkf45, so no example result moves, but **results of your existing
  rkf45 runs with an eclipse or drag can change**.

### Fixed

- **A form's fields start at one x also beside a drop-down in the label
  column** (the orbit's True anomaly / Mean anomaly choice). Before, the
  Orbit page put Name and the orbit's fields at two x.
- **Run this case runs a case added to the batch.** A case added with
  `--add-cases` was refused ("the batch has no case N"), because the
  check used the scenario's number of runs, not the batch's.

### Security

- **pillow's CVE-2026-137940 is accepted, not reached.** ImageMath's
  integer divide and modulo can crash the process on a crafted 32-bit
  image. The fix, pillow 13.1.0, is not released yet, and the qualified
  Basilisk keeps pillow at 12.2.0. Nothing in the app, Basilisk or the
  other bundled packages calls ImageMath, so the advisory is accepted with
  that reason in `packaging/audit-exceptions.txt`.

### Who should update

- **Everyone who runs orbits with drag or solar radiation pressure:**
  rkf78 and rkf45 take the eclipse and the air density at the middle of
  each step. Ten days of a 700 km orbit with rkf78 at a 60 s step were
  338 m from the reference and are now 0.5 m. **Results of existing rkf78
  and rkf45 runs can change.** Run again the studies whose eclipse times,
  power, drag or orbits you compare, so that old and new results are
  not mixed.
- **Everyone who runs missions of months to years:** the new integrator
  `dp87` takes steps of 300 s to 600 s in orbit-only runs.
- **Everyone who plans orbits and power:** the Orbit area holds the
  orbit, the lifetime, the propellant and the orbit results in one place,
  and the Power area gives each spacecraft's power at a glance.
- **Everyone who designs attitude control or thermal control:** the gains
  K and P can follow a bandwidth and a damping ratio, and the thermal
  plots give their values, zoom and shade the eclipses.
- **Everyone who builds 3D models:** the view has a section, labels, a
  grid and move handles, and the Model area gives the state of each
  spacecraft's model. A new part starts at 0 kg: give it a mass.
- **Everyone who runs Monte Carlo batches:** an orbit batch has
  envelopes, and you can add cases to it in the window.
- **Compatibility:** the scenario file goes from schema version 14 to 16
  (15 the attitude gains' design, 16 the integrator `dp87`). A file saved
  with 2.31.0 does not open in 2.30.0 or earlier. Every file saved with
  an earlier version opens.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.31.0_amd64.deb` replaces 2.30.0; on Windows, run
  the 2.31.0 setup over 2.30.0. Check each file against `SHA256SUMS-linux`
  or `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **`dp87` is for orbit-only runs.** A full-attitude run refuses it: it
  needs short steps.
- **rkf45 at steps above 10 s is less accurate than rkf78.** At 30 s and
  60 s it was about 300 m off in ten days. Use rkf78 or, for an
  orbit-only run, dp87.
- **Libration-point orbits have no station keeping.** A halo or
  Lyapunov orbit holds for some months, then the spacecraft drifts away;
  the run warns when it leaves the orbit.
- **The Budgets area still holds the Power budget.** It is also on the
  Power area. The other budgets have moved to their subjects' areas.
- **Firmware in the loop is not finished.** The app builds the exported
  flight software for this computer, but nothing builds or runs your
  firmware on hardware yet. Software in the loop (SIL) works.
- **Meshed thermal solves take longer.** Template 33 with heater sizing
  takes about 2 minutes (lumped: 17 s), and template 48 about 7 minutes
  (lumped: about 4.5 minutes).
- **Ray-traced radiation does not trace everything.** Flexible arrays,
  albedo and planetary infrared are not traced, and the radiation
  exchange refuses a meshed model.
- **STEP import needs the optional reader:** `pip install
  "spacemissionstudio[step]"`. The installers do not carry it.
- **Two audit findings are fixed in part.** Some import cycles are left
  (CQ-04) and some GUI tests still call handlers directly (CQ-10). These
  do not change what the app does.
- **The coarse sun sensors and the thermal sensor read the eclipse of
  the step before.** Their output differs only in the one step at a
  shadow entry or exit (decision SIM6-1).
- **Not yet done from the audit's decisions:** a signature (HMAC) on
  Monte Carlo batches (BLD-01) and an element frame on the central
  body's equator (SIM-07).

## 2.30.0 (2026-12-19)

SpaceMissionStudio 2.30.0 brings thermal analysis you can follow and
trust, and new spacecraft and mission features from a review of NASA's
42 simulator. A thermal solve now shows its progress live, can be
cancelled and keeps the cases it has solved. The Thermal area holds the
whole job in order, from the model to the results, with a workflow
strip, a mesh workbench with triangle elements and face sizes, and 3D
views that read out temperatures. New in the simulation: Sun-tracking
solar arrays, links between two terminals with Doppler, an attitude
timeline that changes the pointing during a run, halo and Lyapunov
orbits around L1 and L2, Results › Sky View, Results › Relative Motion,
wheel imbalance jitter in the pointing budget, and attitude control
margins and actuator sizing. New Model, Comms and Attitude areas on the
navigation rail gather each subject's work in one place.

A scenario saved with 2.30.0 uses schema version 14 (2.29.0 used
version 10), and 2.29.0 and earlier cannot open it. Every older file
still opens. The results of
every existing template are unchanged; template 32 adds the blinding
outputs of its star tracker, and templates 49 and 50 are new.

### Added

- **What the attitude gains give.** The **Attitude control** page of a
  spacecraft shows, under **Control gains**, the natural frequency, the
  damping ratio, the settling time and the overshoot that K and P give
  about each body axis. A warning shows when the loop is too fast for the
  integration time step, or barely damped (42 review I42-02).
- **Control margins.** **Attitude › Control margins** and the new command
  `control-margins` find the gain margin and the delay margin of a
  spacecraft's attitude loop. The test runs the scenario again with a
  gain and a delay between the controller and the actuators, and shows
  each run and the predicted delay margin of the small-angle loop.
  `--gains-only` gives the read-out without a run (42 review I42-03).
- **Actuator sizing from the disturbance momentum.** **Results › Model
  Analyses** shows the secular torque, the cyclic momentum, the wheel
  momentum needed with a margin that you set, the time between dumps and
  the torque-rod dipole that cancels the secular torque. The record
  `model_analyses.json` gives them under `disturbances.sizing`, and
  `model-analyses --wheel-margin` sets the margin (42 review I42-04).
- **Attitude timeline: change the pointing during a run.** A new FSW
  mode, **Attitude timeline**, flies a list of pointing entries. Each
  entry points a primary body axis exactly at a target and turns the
  spacecraft until a secondary axis is as near as possible to a second
  target. Targets: the Sun, nadir, the velocity, the orbit normal, a
  ground station, a tracked body, another spacecraft or a fixed J2000
  direction. An entry starts at a time, or each time an event occurs:
  eclipse entry or exit, a pass start or end over a station, periapsis
  or apoapsis. The entry that started last is in force. The spacecraft
  editor's **Attitude control** page has a table of the entries and a
  form for each. The run records the entry in force and the pointing
  error of each axis, and the Events tab shows each entry's spans as
  mode events. The idea comes from NASA's 42 simulator; the app uses its
  own code. **Scenario schema version 13**: the migration from version
  12 only sets the version, so every older file opens as it was. A file
  saved with version 13 does not open in 2.29.0 or earlier. No template
  changes its results.
- **Results › Sky View: the Sun, the Earth and the Moon in the body
  frame** (idea I42-18, review of NASA's 42). After a run with attitude
  whose spacecraft has a sensor, camera or antenna, a new tab after the
  3D View shows an equal-area map of the sky around the spacecraft, seen
  from inside in its body frame: the paths of the Sun, the central body
  and the Moon over the run, each item's boresight, field of view and
  exclusion cones (Sun, Earth, Moon), the bodies and the Earth's disc at
  the time cursor, and a table with the share of the run that each body
  blinds each item (the sensor blinding analysis's rule), the share with
  the lit Sun in each field of view, and whether each item is blinded at
  the time shown. A click on a path moves the time cursor. When the run
  did not record the Sun or the Moon, the view computes them (ERFA). No
  file format or simulation changes.
- **Links between two terminals: crosslinks, downlinks and uplinks with
  Doppler.** A new **Links** page in the **Scenario** area joins two
  spacecraft, or a spacecraft and a ground station, with a radio of its
  own (frequency, power, antenna gains, noise temperature, data rate).
  After the run, each link has range, range rate, light time, Doppler
  shift and rate, in view, margin, link closed and data volume, as
  `link.<name>.*` series in the Plots catalog. The Earth blocks a
  crosslink below a grazing altitude that you set, and the Moon or
  another third body can block it too. Scenario files go to schema
  version 12; every older file still opens.
- **Template 49 "Relay crosslinks and Doppler".** An imager sends its
  data through a relay in geostationary orbit to Berlin, talks to a twin
  on an S-band crosslink, and Berlin commands it directly.
- **Libration-point orbits (42 review idea I42-12).** The orbit form has a
  fourth type, **Libration point**: a halo (northern or southern) or a
  planar Lyapunov orbit near L1 or L2 of the Sun-Earth or Earth-Moon
  system, given by its amplitude in km and a start phase. The app finds
  the periodic orbit in the circular restricted three-body problem
  (Richardson's third-order guess, then Howell's differential
  correction, with continuation to large amplitudes) and starts it on the
  real Sun and Moon (DE430) at the scenario epoch; the run propagates it
  with real gravity. The results add the position from the point along
  the rotating axes (`<name>.libration.position_R`, frame R) and the
  distance from the point, with their plots; a note gives the periodic
  orbit's period and a warning the time the spacecraft left the orbit
  (there is no station keeping yet). The scenario file gets six
  `orbit.libration_*` fields, written only for this type, and moves to
  schema version 14; files of version 14 do not open in earlier versions.
- **Template 50: a halo orbit around the Sun-Earth L2 point.** A 500 kg
  observatory on a 300,000 km halo for 120 days, seen in the rotating
  frame: it holds the orbit for about three months, then drifts away
  without station keeping.
- **A 600 s step limit for Sun-Earth libration-point orbits**
  (`checks.long_step_libration_s`): when every spacecraft flies one, the
  long-step warning starts above 600 s instead of 60 s.
- **A workflow strip above the Thermal pages** (TC-08): Model, Run, Solve
  and Results, each with its status icon and words ("Solve: 4 cases, the
  model changed since"), and one button for the next step: Run and solve,
  Solve, Solve again (model changed) or Show results. Run and solve runs
  the scenario, then solves on that run.
- **Kept solves** (TC-09): a new run no longer discards a thermal solve.
  The solve of each run and spacecraft is kept for the session (at most
  eight, not saved), and Kept solves shows one again with its run,
  without a new solve.
- **Results › Relative Motion: proximity operations for any two spacecraft** (42 review I42-13). After a run with two spacecraft or more, pick a chief and a deputy. The page shows the deputy in the chief's Hill frame: R-bar radial, V-bar along-track, H-bar cross-track. The views are a chief-centred 3D view with a keep-out sphere, the V-bar / R-bar and V-bar / H-bar planes, and the range over time. A sheet gives the closest approach and its UTC time, the greatest and final range and the span on each axis. It also counts the entries into the keep-out sphere and the time inside it.
- **Save the relative motion as CSV** (I42-13). **Save CSV...** writes the relative position, velocity, range and range rate, with the run's provenance beside the file. The time cursor moves the deputy's marker. The states come from the run's own positions and velocities. There is no scenario setting and no new result series, so every run gives the results it gave before.
- **Sun-tracking solar arrays.** A flexible solar array can sit on a
  drive (**Drive** in the solar array table): **Sun tracking** turns it
  about the direction it extends toward, so that its cell side faces the
  Sun as well as one axis allows, never faster than its **Drive max
  rate** (0.5 deg/s by default), and it still bends on its hinge. A
  **fixed** drive with an initial angle holds the array turned. The run
  records each array's drive angle and, when it tracks, its angle to
  the Sun; the power and the thermal model's array faces follow the
  turned panel. The scenario file moves to schema version 11; files
  without a drive save as before apart from their version line, and
  every older file opens (idea I42-05 of the review of NASA's 42).
- **Numbers in the thermal 3D views** (thermal coherence review TC-05,
  slice S4). The 3D views of a thermal result showed colours but no
  numbers. Now the tab **3D model** of the **Thermal** page has:
  - a time bar with **Play** and **Pause** (Space), tied to the time
    cursor of the plots, the **Timeline** and **Results › 3D View**;
  - readouts beside the view: the time, sunlit or eclipse, the heaters'
    power, the hottest and coldest element, and each node's temperature
    now, its range over the run, its margin to the nearer limit, its
    status in words and its heaters;
  - labels in the view for the hottest and the coldest element, and
    labels you pin on a node (click an element) with its temperature
    now and its status;
  - each element's range over the run and its margin in its hover text.
- **Results › 3D View reads out the temperatures too**: the same
  readouts under the colour bar, at the time shown.
- **A Mesh tab in the thermal model editor.** It shows the mesh that the
  solver uses in 3D, each node in its own colour. Click a node's elements
  to select it. Its table gives each node's element type, element size,
  shell thickness and conductivity (the same cells as the Nodes tab) and
  what the cut gives: the element count, the smallest and largest element
  and the worst aspect ratio. Each edit cuts the model again after a
  moment (thermal coherence review TC-03).
- **Triangle elements.** A meshed node can use triangles instead of
  quadrilaterals. Triangles also cut a sphere and an imported mesh to the
  element size, so an imported part gets a temperature gradient
  (TC-04). Quadrilaterals stay the default, and their results do not
  change.
- **Element sizes per face.** On the Mesh tab, **Add face size** gives a
  face of the selected node its own element size, for example a finer
  mesh on a radiator or a mounting face.
- **The Generate dialog keeps its choices.** With **Keep these choices
  for the next Generate** (on by default), the choices are saved with the
  thermal model and the dialog opens with them again. The dialog also
  has an element type for the model and for each part. Generate again
  keeps the face sizes of a node that keeps its name.
- **Follow a thermal solve as it runs** (thermal coherence review
  TC-01, TC-02, TC-10). Solve used to give one line of text for
  minutes. Meanwhile the page said "No thermal result. Press Solve".
  Now the page shows the Solve monitor while it solves:
  - the case and step now, a bar, the time elapsed and about how long
    is left;
  - a table of the cases: their state, orbits, what was left to go,
    heater-sizing steps and time;
  - a chart of each periodic start converging against the tolerance;
  - a log of every step, to copy or export.

  **Cancel** stops the solve at its next step and keeps the cases
  already solved. Each case shows in the tabs as soon as it is solved.
  A case that cannot be solved no longer drops the others. **All
  cases** beside **Solve** picks the cases to solve. The status bar
  shows the solve from any area. **Solve log** shows the monitor again
  after it. The temperatures do not change.
- **Wheel imbalance jitter in the pointing budget.** **Attitude ›
  Pointing budget › Add Wheel Jitter** adds the jitter of each reaction wheel
  with an imbalance as a periodic, sinusoidal performance contributor.
  Its spread about each body axis is the swing that the imbalance gives
  the hub, above the attitude loop. Its period comes from the wheel
  speed (the bias speed, or else the start speed). Each value has its
  source. Also in **Tools › Pointing Budget** and the command palette.
- **Static and dynamic imbalance of a reaction wheel.** The actuator
  form has **Static imbalance** [kg·m] and **Dynamic imbalance** [kg·m²]
  (params `U_s` and `U_d`). Without them, a named Basilisk wheel model
  gives its own values. The run uses them only with `RWModel`
  `JitterSimple`; before, they were ignored.
- **`spacemissionstudio wheel-jitter`.** It prints the jitter of each
  wheel. With `--run`, it also measures the jitter in a short Basilisk
  run of the hub and its `JitterSimple` wheels, beside the estimate
  (`--speed WHEEL=RPM`, `--spectrum FILE.csv`). The method is in
  `docs/models/wheel-jitter.md`.
- **The 3D model editor as pages of the main window** (workspaces review
  2026-12, slice M-2, WK-06). A new **Model** area on the navigation rail (Go › Go to Spacecraft
  model, Ctrl+Shift+1) lists **Parts** and one page for each tab
  of the editor, from **Mass properties** to **Use**, with a spacecraft
  picker at the top. On a tab's page the 3D view stays above the tab. It
  is the same editor as the window of Tools › 3D Model...: **Apply to**
  *spacecraft* does what OK does, **Discard changes** goes back to the
  scenario's model, and **Open in own window** and **Move it here** move
  the editor, with its changes, between a window and the pages. Each
  spacecraft still has one editor. While the focus is in it, the editor
  keeps its own keys (Ctrl+Z, Ctrl+Y, Ctrl+N, Ctrl+D, Delete). Tools ›
  3D Model... still opens a window for a spacecraft whose editor is not
  on the pages.
- **A Comms area on the navigation rail (Ctrl+Shift+5)** (workspaces
  review 2026-12, slice C-1, WK-04). It holds the communications work in
  one place, between Budgets and Thermal. Its **Overview** shows the
  network (ground stations, and links by kind) and a row for each
  spacecraft: its radio (Downlink and data, Downlink, Data with no
  downlink, Links only or No radio), the downlink frequency, rate and
  transmit power, the data its instruments make, its storage and its
  links. **Edit radio and data** opens the spacecraft's RF link in its
  form. **Ground stations** and **Links** are the Scenario area's own
  pages, shown here, so an edit is an edit of the scenario (Undo, the
  Problems panel). **Link budget** is the downlink budget at a geometry.
- **An Attitude area on the rail** (workspaces review 2026-12, slice A-1,
  WK-02; `Ctrl+Shift+3`, Go › Go to Attitude and pointing). Its
  **Overview** has a row for each spacecraft. The row gives its state
  ("Controlled", "No controller" or "Needs Full attitude") and guidance
  mode. It counts the actuators and sensors by kind and gives the pointing
  budget status. **Open pointing budget** opens the budget of the spacecraft
  that you pick. **Edit attitude control** opens its attitude control in
  the Scenario area.

### Changed

- **Template 32 checks its star tracker for blinding** (decision
  SKY-8). The star tracker has exclusion angles (Sun 30°, Earth limb 20°
  with 100 km of atmosphere, Moon 10°) and the template runs the sensor
  blinding analysis: the tracker is blinded by the Earth for 48.3 % of
  the orbit. Only new outputs; `docs/changes.md` has the entry.
- **Blinding series have plot titles and a lineage.** Results › Plots
  lists `<spacecraft>.blinding.<item>` and
  `<spacecraft>.blinding.all_star_trackers` under Sensors › Blinding,
  with each body's column named, and Results › Lineage says which
  analysis computes them.
- **The Thermal area holds the whole thermal job, in the order of the
  work** (thermal coherence review S2, TC-07, TC-11). Its list is
  **Overview**, **Model** (Nodes, Faces, Couplings, Heat loads),
  **Cases** (Cases and Monte Carlo, Margins and solver), **Solve**,
  **Results** (Temperatures to Notes) and **Studies**. Model and Cases
  show the thermal model editor in the area. It is the same editor as
  Scenario › Spacecraft › name › Thermal model, so edits, Undo and the
  Problems panel work as before. **Edit thermal model** (Overview, the
  empty thermal page, the command palette) opens it under Model, and no
  longer leaves for the Scenario area. Studies is a step of its own, not
  a tab among the results. Run › Thermal and Results › Thermal stay: they
  show the same page.
- **One name for each page.** The texts that said "Run › Thermal" now say
  Thermal › Solve, Results or Studies.
- **One colour scale for both 3D temperature views** (TC-06). Results ›
  3D View used another scale and painted each part in its node's mean,
  so the same bus had two colours. Now it takes the bands, the palette
  and the range of the tab **3D model**, and draws each element of a
  meshed node in its own colour. **Auto range** now spans the case's
  coldest to hottest element over the whole run in every colour mode,
  so a colour means the same temperature at every time.
- **Show on 3D View** (and choosing a case's temperatures there) moves
  the camera from **Whole orbit**, where the spacecraft is a dot, to
  **Follow** the spacecraft.
- **Thermal section version 6.** The element type, the face sizes and the
  kept Generate choices make a file use thermal section version 6, which
  SpaceMissionStudio 2.29 and earlier cannot open. A model that uses none
  of them saves as before. The templates do not change.
- **The navigation rail follows the order of the work** (workspaces
  review 2026-12, slice W0-2, decision D-2). Thermal and Software now sit
  after Budgets and before Timeline and Exports, where the subject
  workspaces (Spacecraft model, Orbit, Attitude, Power, Comms) will join
  them one slice at a time. Every shortcut stays as it was: Ctrl+6
  Timeline, Ctrl+7 Exports, Ctrl+8 Thermal, Ctrl+9 Software. The Go menu
  lists the areas in the same order.
- **The Thermal and Software lists look like the Scenario tree.** They
  are flush with the area's edge, no longer inset in a box, and their
  rows have the Scenario tree's height.
- **Tools › Link budget at a geometry... opens Comms › Link budget**, a
  page of the Comms area, not a window of its own. Results › Dashboard's
  **What if...** opens the same page. The figures and Show calculation
  are as before; an input's source in the calculation now reads
  "option: Comms › Link budget, Range".
- **The pointing error budget moved from Budgets › Pointing to Attitude ›
  Pointing budget.** The page, its commands (Tools › Pointing Budget,
  `Ctrl+Shift+E`, `Ctrl+Shift+T`), its Copy as CSV and its "Measured
  from Run N" are the same. A problem or a trace that names a field of the
  pointing budget opens it there. The Budgets area keeps Equipment,
  Power, Mass and Propellant.

### Fixed

- **Closing the 3D model editor during a long import no longer freezes
  the window.** The editor waited for the file read (a large STEP or
  OBJ file can take seconds) before it closed, and the whole window
  stopped answering until the read ended. Now the editor closes at once,
  and the read ends in the background without effect. The same applies
  to the editor's other slow steps and to the thermal Generate dialog.
- **A view opened in its own window stays centred when Qt enlarges it as
  it shows.** On Windows, the Thermal window opened 59 px right of the
  main window's centre. Its fonts made it wider than the size it was
  centred with. It is now centred again after it shows.
- **Results › Overview shows no orbit cards for the Sun, the Earth or the
  Moon.** Some runs record a body's position: template 32's sensor
  blinding analysis, a thermal model, a link's occultation. Their
  Overview showed cards such as "ephemeris.earth: Altitude above
  equatorial radius −6378.1 km", and named the one spacecraft's cards.
  The orbit figures now skip the bodies, as the other figures did.
- **The Thermal and Software lists had rows 16 px apart instead of
  24 px** (WK-14). They were filled at start-up, before the style sheet
  reached them, and nothing laid them out again. They are now laid out
  again when they show and when the style or font changes.
- **Software › SIL runs starts at the top of the page.** Before the
  first SIL run, its text and list sat in the middle of the page's
  height.
- **The link budget no longer sends you to an empty Dashboard** (WK-05).
  Its text said that a run's link margin is on Results › Dashboard, which
  shows only a spacecraft with Comms pointing. It now points to
  Results › Plots, group Link.

### Documentation

- **Screenshots for 2.29.0.** The screenshots in `docs/images/` are
  captured again from 2.29.0. Four are new. They show the Generate
  dialog of the thermal model, the banded temperature map on
  Run › Thermal › 3D model, Lifetime against altitude and
  **Help › Template files**. The 3D model editor, the IDM-CIC import and
  the Customize dialog are now shown at their full size; before, the
  offscreen screen cut them to 800 px wide.
  `scripts/capture_screenshots.py` captures the new views, and gives Qt
  a screen of at least 1920 x 1080 px on the offscreen platform.
- **A smaller test plan PDF.** The tables of the unit and integration
  test cases in `SMS-SUITP.pdf` no longer split each test's name into
  tagged pieces at its break points, so the edition stays under the
  repository's 10,000 KiB limit (decision PDF-30). The text is the same.

### Who should update

- **Everyone who works on thermal design:** the Solve monitor shows a
  solve as it runs, Cancel keeps the cases already solved, and the
  Thermal area takes you from the model to the results in order. The
  Mesh tab, triangle elements and face sizes control the mesh, and the
  3D views read out the temperatures with one colour scale. The
  temperatures of every template are unchanged.
- **Everyone who designs attitude control:** the attitude timeline
  changes the pointing by time or event, the Attitude control page shows
  what the gains give, `control-margins` measures the gain and delay
  margins, Model Analyses sizes the wheels and torque rods, and the
  pointing budget takes the wheels' imbalance jitter.
- **Everyone who plans power, links or orbits:** solar arrays can track
  the Sun, the Links page gives crosslinks, downlinks and uplinks with
  Doppler and occultation, and the orbit form has halo and Lyapunov
  orbits around L1 and L2.
- **Everyone who checks sensors or formations:** Results › Sky View
  shows the Sun, the Earth and the Moon against each sensor's field of
  view, and Results › Relative Motion shows one spacecraft from another
  with a keep-out sphere.
- **Compatibility:** the scenario file goes from schema version 10 to
  14 (11 solar array drives, 12 links, 13 the attitude timeline, 14
  libration-point orbits). A file saved with 2.30.0 is at version 14
  and does not open in 2.29.0 or earlier. A thermal model that uses
  triangles, face sizes or the kept Generate choices is saved at thermal
  section version 6, which 2.29.0 cannot open. Every file saved with
  an earlier version opens, and the results of every existing template
  are unchanged; template 32 adds outputs only.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.30.0_amd64.deb` replaces 2.29.0; on Windows, run
  the 2.30.0 setup over 2.29.0. Check each file against `SHA256SUMS-linux`
  or `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **Libration-point orbits have no station keeping.** A halo or
  Lyapunov orbit holds for some months, then the spacecraft drifts away;
  the run warns when it leaves the orbit.
- **The subject workspaces are coming one at a time.** The Model, Comms
  and Attitude areas are in this release. The Orbit and Power areas are
  not yet.
- **Firmware in the loop is not finished.** The app builds the exported
  flight software for this computer, but nothing builds or runs your
  firmware on hardware yet. Software in the loop (SIL) works.
- **Meshed thermal solves take longer.** Template 33 with heater sizing
  takes about 2 minutes (lumped: 17 s), and template 48 about 7 minutes
  (lumped: about 4.5 minutes).
- **Ray-traced radiation does not trace everything.** Flexible arrays,
  albedo and planetary infrared are not traced, and the radiation
  exchange refuses a meshed model.
- **STEP import needs the optional reader:** `pip install
  "spacemissionstudio[step]"`. The installers do not carry it.
- **Two audit findings are fixed in part.** Some import cycles are left
  (CQ-04) and some GUI tests still call handlers directly (CQ-10). These
  do not change what the app does.
- **The coarse sun sensors and the thermal sensor read the eclipse of
  the step before.** Their output differs only in the one step at a
  shadow entry or exit (decision SIM6-1).
- **Not yet done from the audit's decisions:** a signature (HMAC) on
  Monte Carlo batches (BLD-01) and an element frame on the central
  body's equator (SIM-07).

## 2.29.0 (2026-12-18)

SpaceMissionStudio 2.29.0 brings meshed thermal models, a much richer
3D model editor and a flight software workflow that stays in the app. A
thermal node can now be cut into elements, each with its own
temperature, and Run › Thermal shows them as a banded temperature map
on the 3D model. Generate from the 3D model always meshes, through a
dialog with a live preview. The 3D model editor places parts against
each other, groups them, measures them, reports the mass properties and
reads STL, glTF and STEP files. The exported flight software builds in
the app, and each SIL run can be followed live, stopped early and
replayed offline. Home shows in about 1 s.

The meshed templates 33, 34 and 48 resolve the temperature over each
panel, so their thermal results change; `docs/changes.md` lists every
number before and after. The results of every other template are
unchanged. The scenario file stays at schema version 10.

### Added

- **Build the exported flight software in the app** (FSW review SW-06,
  FSW-UX-02; firmware-in-the-loop slices FIL-04 and FIL-05). **Build**
  on an export's card in **Software › Projects** (`Ctrl+B`) builds
  `fsw_host` and `fsw_adapter_host` with the compiler of
  **Settings › Firmware**, in a worker with **Cancel Build**. No CMake
  or terminal is needed. The card names the programs, the compiler and
  the time, and lists each compiler warning or error with its file,
  line and flag. The build reads a snapshot of the folder, compiles in
  parallel with a time limit per file, and reuses a build of the same
  files, flags and compiler. Each build writes a record, `build.json`
  (ICD-09): the compiler, each command line, the findings and a SHA-256
  of every source and program. The SIL form takes the newest app build
  from that record when its SHA-256 still matches, and its **Kind** row
  says "built in the app".
- **Meshed thermal models.** A thermal node can be cut into elements of
  a size you give (Spacecraft › Thermal model › Nodes, **Element [m]**),
  each element with its own temperature; **Shell t** and **Shell k** give
  the wall's conducting thickness and conductivity. Conductors, heat
  pipes, links, heaters and dissipation land on the elements; the results
  still list each node, with its coldest and hottest element. **Save**
  writes each case's elements and their temperatures as CSV. A model with
  a mesh saves as thermal section version 5.
- **Banded temperature map** on Run › Thermal › 3D model: each element in
  the flat colour of its band, a legend in °C, a fixed range with `<` and
  `>` bands, element edges, a caption naming the case and time, Plasma or
  Rainbow, and **Export picture…**.
- **Generate from the 3D model always meshes**, at an element size
  suggested for about 4000 elements (5 cm on a 150 kg microsatellite);
  command line: `thermal --generate` with `--element-size`;
  `api.thermal_model` meshes too. A single node can still be made lumped
  in the editor by clearing its **Element [m]**.
- **Groups of parts in the 3D model editor** (model editor review 2026-12, slice S12, finding ME-11). A group has its own position and rotation. Its parts and inner groups are placed in its frame, so they move with it. The new **Groups** tab makes, places, nests and takes apart groups, and adds a mirrored copy of a group with its parts. A part put in a group with its **Group** choice, or taken out, stays where it is. The scenario format gains the optional fields `groups` and `group`, written only when used.
- **Several parts at once in the 3D model editor** (slice S12). Ctrl or Shift click selects several parts, and a filter shows only the matching parts. The **Selected parts** menu changes them all in one undo step: group, show or hide, mass, facets, material. The **Place** row works in the body axes for a part in a group.
- **Measure and check your 3D model** (model editor review 2026-12, slice S6). The 3D model editor has a new tab, **Measure and check**. Choose two parts to see the shortest distance between their surfaces, how far apart they are along x, y and z, and the two closest points; the 3D view draws the distance as a dashed line. The tab also shows the bounding box of the selected part or of the whole model, and checks the model: parts that overlap (their surfaces cross, or one reaches into the other), a part inside another whose faces still count as facets, and an imported mesh wound inside out (its facet normals point inward). The checks only warn; they change no value.
- **A mass properties report** (slice S7, findings ME-09 and ME-13). The new tab **Mass report** lists every part and equipment item with its mass, share of the total, centre of mass, volume, area and material (sortable, copyable), shows the inertia about the centre of mass, body point B or a point you type, and names the parts that count toward the mass but have 0 kg. **Export report...** writes JSON (the total and every row) or CSV (the total); both open again with **Mass properties › Import file**. **Export table...** writes the rows as a CSV table. **Spread a mass by volume...** shares a total mass over the parts you tick, for example the groups of an imported CAD model.
- **Mass from density** (ME-09). **From density** beside a part's mass sets it to the material's density times the part's exact volume (solid parts). A part that counts toward the mass with 0 kg says so in its form.
- **Place parts like an engineer** (model editor review 2026-12, slice S5, finding ME-06). The part form of the 3D model editor has a **Place** row. **Place against...** puts a face of the part on a face of another part, facing it, with a gap and either centred on that face or kept where it is in its plane: the panel of template 28 lands at y = 1.7 m without working out the bus's apothem and the panel's half-length by hand. **−90°** and **+90°** turn the part a quarter turn about the body x, y or z axis (Ctrl+[ and Ctrl+]). **Point an axis...** turns the part so one of its own axes points along a body axis. **Mirror copy** adds a mirrored copy across the x, y or z = 0 plane, named with +y and −y swapped, with its face settings. Each is one undo step and only writes the position and rotation you could have typed.
- **STEP files in the 3D model editor** (model editor review 2026-12, slice S11). **Import mesh...** also reads STEP files (`.step`, `.stp`) when the optional STEP reader is installed: `pip install "spacemissionstudio[step]"` (cascadio, which meshes the solids with Open CASCADE). Each product of the assembly becomes a part, placed and coloured as in the file, in metres. The installers do not include it, and without it the import says how to install it. Nothing changes in the scenario format: the file's extension says how it is read.
- **STL and glTF in the 3D model editor** (model editor review 2026-12, slice S10). **Import mesh...** (was **Import .obj...**) also reads STL files, binary or text, and glTF 2.0 files (`.gltf` with its buffers, or `.glb`). Each STL `solid` becomes a part; each glTF node with a mesh becomes a part, placed by the file's node tree and coloured by its material. A glTF file is read in metres with +Y up, as its format says, and turned to the body's +Z up. Copying the file beside the scenario also copies a `.gltf`'s buffer and image files. **Export mesh...** (was **Export .obj...**) writes `.obj`, `.glb` or `.gltf`, and `spacemissionstudio model --export-gltf FILE` writes glTF from the command line. Nothing changes in the scenario format: the file's extension says how it is read.
- **Follow a SIL run live, and stop it early** (FSW review SW-15,
  FSW-UX-15). While a SIL run goes, **Software › SIL runs** shows the
  step, the simulated time and the largest residual so far with its
  signal, and plots the residuals and the program's commands so far.
  A new **Stop above** option on the SIL form ends the run at the first
  residual larger than a value, as a failed run that names the signal,
  the step and its inputs. The comparison keeps the steps run before
  the stop. It is off by default, and it is remembered with the other
  SIL choices.
- **Each SIL run is recorded and can be replayed offline** (FSW review
  SW-08, FSW-UX-11). The app records every SIL run, also a failed one,
  in `~/.spacemissionstudio/sil-runs` and keeps the newest 10. A run
  folder holds the inputs that the program received, its answers and
  the reference answers of the simulation, in the export's trace format,
  with the report and the program's output. **Replay Offline** on the
  comparison's **Program output** tab runs the recorded steps again
  without the simulation and says if the answers are the same. **Copy
  Replay Command** gives the command to run it under a debugger. On the
  command line, `sil --trace-dir DIR` records a run.
- **The SIL form remembers your last run** (FSW review SW-09,
  FSW-UX-14). The program, link, step deadline, step timeout and
  "Start through" of the last SIL run come back for the same scenario
  and spacecraft. They are kept in the app's settings, not in the
  scenario file. The trust tick is not kept. A new **Kind** row says
  which program is chosen: the export's own `fsw_host`, your adapter
  build, or your own program.
- **Fly a thermal case at its own epoch, beta angle or attitude** (thermal
  review R6, TH-04). A case can set an epoch, the year's highest or
  lowest |beta|, a beta target or an attitude mode (Spacecraft › Thermal
  model › Cases). Solve then flies the spacecraft alone for one and a half
  to two orbits at that epoch and attitude, with the orbit's node moved by
  its J2 drift, and solves the case on that pass; cases with the same
  epoch and attitude share one pass. Run › Thermal › Notes shows where
  each case flew and the beta angle over the year after the run's epoch;
  a hot or cold case far from the year's extreme gets a note. The record
  holds each case's `flight` and `model.beta_year_deg`; the CLI prints
  them. Earth orbits only. A model with such a case saves as thermal
  section version 3; cases without the new fields solve as before.
- **Generate dialog for the thermal model.** Generate from the 3D model
  opens a dialog with a live preview of the mesh, each node in its own
  colour. Choose the element size, the contact coefficient and contacts,
  and per part whether it is included, its node (give parts one name to
  merge them), its element size, shell thickness and conductivity, its
  material and a coating. The choices go into the thermal model's
  tables; the file format does not change (TG-01).
- **Worst case per node, with review margins** (thermal review R5,
  TH-05). Run › Thermal › Summary first shows each node's coldest and
  hottest temperature over every case, with the case that gives each,
  its margins to the operating range and its status. A new `margins`
  section of the thermal model (Spacecraft › Thermal model › Solver ›
  Margins) sets an uncertainty margin, which widens the computed range
  before it is held against the limits (ECSS-E-ST-31C), and acceptance
  and qualification margins, which give the test ranges. With no margin
  (the default) the verdicts are as before; the temperatures never
  change. A node that keeps its limits only without the margin gets the
  finding `thermal.margin`. The record holds the table
  (`results.worst_case`), the exports add `thermal_worst_case.csv`, and
  `spacemissionstudio thermal` prints it.
- **Studies are kept and saved** (thermal review TH-09). The last sweep
  or sensitivity table stays on Run › Thermal › Studies after the next
  Solve, marked as made on an earlier solve. **Export table as CSV...**
  beside the study buttons writes it with its provenance, and **Save... ›
  Everything to a folder...** puts it in `thermal.json` (`studies`) and a CSV file.
- **Ray-traced shading and radiation exchange in the thermal model, opt-in**
  (thermal review R8). Spacecraft › Thermal model › Solver › Ray-traced
  radiation has two options, both off by default. Shading lowers each
  face's direct sunlight by the part that other parts of the 3D model
  block, cast toward each Sun direction of the pass; the shading warning
  then goes away. Exchange finds the view factors between the outer faces
  by Monte Carlo ray tracing (fixed seed) and solves the grey exchange
  between them (Gebhart factors): a face radiates to space only through
  what it sees of space, and nodes whose faces see one another get a
  radiative link. Run › Thermal › Notes and the record `thermal.json`
  say which faces were shaded and each node's share of its emission that
  reaches space. Flexible arrays, albedo and planetary infrared are not
  traced. A model with an option on saves as thermal section version 4;
  without it, results are unchanged.
- **Help › Template files** (template recreatability audit TR-03)
  opens the folder of the built-in templates and the sample files they
  use, such as the camera mesh of template 43. A user who builds that
  template from a blank scenario can now find the file for
  **Import .obj...** in the 3D model editor.
- **Lifetime against altitude on the End of Life page.** Type the
  altitudes (for example `400, 450, 500, 550`) and press **Sweep
  altitudes**. The page estimates the lifetime at each altitude and
  shows a table (inclination, re-entry date, lifetime, the 5-year rule
  and the 25-year guideline) and a plot of the lifetime against the
  altitude. **Keep Sun-synchronous** sets the inclination again at each
  altitude. The sweep runs in the background and can be cancelled. A
  row opens its calculation (`Ctrl+Shift+I`). Before, the user had to
  change the orbit and estimate once per altitude, so the altitude
  sweep example could not be done in one step in the app (template
  recreatability audit TR-04).

### Changed

- **Templates 33, 34 and 48 are meshed** (their structure, arrays and
  radiators): their thermal results now resolve the temperature over each
  panel and differ from before (docs/changes.md). The other templates'
  results are unchanged.
- **The 3D model editor says what OK applies** (slice S9, ME-12). A strip at the top shows the mass, the centre of mass and the number of facets, a line such as "OK applies to sat-1: mass, centre of mass, inertia; 36 facets", and the two switches **Apply the mass properties** and **Apply the facets**. Before, the switches were in the last tab, **Use**, and nothing in view said that OK changes the next run.
- **The 3D model editor keeps answering with detailed models** (model editor review 2026-12, slice S8, finding ME-10). A detailed CAD export is read in the background, with **Reading** and the file's name above the tabs and a **Cancel** button; the window no longer freezes for the seconds a 14 MB `.obj` takes to read. A model that takes long to work out is derived, drawn, checked and measured in the background too, and the top row says **Updating the model…** meanwhile. Each edit now re-places only the part it changed: a later edit of a 192 720-triangle model takes 0.01 s to work out instead of 0.2 s, and the values are exactly the same as before. Measuring between a detailed part and a small one leaves out the triangles that cannot be nearest: 0.17 s instead of 4 s for that model, with the same exact distance.
- **Honest SIL timing** (FSW review SW-04, FSW-UX-10). The comparison's
  tile now says **Jitter (p99 - p50)**, not a standard deviation that a
  few host stalls made ten times the p99. A new **Timing** tab lists
  the mean, p50, p99, maximum and jitter of the host round trip and of
  the program's own step time, with a histogram of the round trips on
  log axes, and says that these are times on this computer. The report's
  JSON is unchanged (`jitter_s` stays the standard deviation).
- **The window shows Home in about 1 s instead of 2.6 s** (start-up review 2026-12). This meets the home screen review's target of under 1.5 s. The app first builds and shows Home, the navigation rail, the top bar, the menus and the status bar. It builds the other areas right after Home is painted.
- **Everything works as before while the other areas are built.** A command or a shortcut used in that moment waits for the area it needs. The whole window is ready after about 2.6 s, as before. When the app opens a scenario file given to it (`spacemissionstudio gui my.json`, **Open with**), it builds the whole window at once, as before. Measured offscreen on a 4-CPU Linux machine with `scripts/measure_start_up.py` (new).
- **The thermal section goes up to version 5** (decisions TW-01 and
  TM-01). Each version adds one feature: 2 the `margins`, 3 a case's
  epoch, beta angle and attitude, 4 the ray-traced radiation and 5 a
  node's `mesh`. A model is saved at the lowest version that holds what
  it uses, so a model that uses none of them is still saved as
  version 1. Files of every earlier version open as before. 2.28.0 and
  older do not open a model saved at version 2 or higher, which includes
  the meshed templates 33, 34 and 48.
- **The thermal shading finding** now says how to turn on ray-traced
  shading, and the findings `thermal.shading` and `thermal.margin` no
  longer name a tuning parameter (they name scenario fields in their
  text).
- **`examples/altitude_lifetime_sweep.py` uses the app's sweep.** It
  calls `engine.lifetime_sweep`, so the example and the app give the
  same numbers. The altitude is now measured from the equatorial radius
  that the app uses (6378.1366 km) and not from 6378 km, so each
  lifetime is about 0.01 to 0.02 years longer (400 km: 2.68 years, was
  2.67; 550 km: 17.29 years, was 17.27). See `docs/changes.md`.

### Fixed

- **The runs of earlier sessions are listed once.** The window reads
  them in a worker. When a run ended, or the window closed, before the
  worker's result was handled, the window read them itself. The
  worker's result came after that and listed every earlier run a
  second time. Now the late result changes nothing.
- **Every key a template sets has its own form row** (template
  recreatability audit TR-01). A reaction wheel's **Momentum capacity**
  (`maxMomentum`, set by 19 templates), **Start wheel speed** (`Omega`,
  template 12) and **Motor surroundings temperature**
  (`motor_thermal_ambient_temp_c`, template 20) were shown only in the
  **Advanced: other parameters (JSON)** box, so a user who built such a
  template from a blank scenario had to know to type them as JSON. They
  are now optional rows of the wheel's form, with their units. The file
  format and the results do not change.
- **Meshed thermal analyses no longer slow down several times when the
  computer is busy.** The meshed solver made and applied its
  preconditioner with numpy's BLAS/LAPACK, whose thread pool stalls when
  other programs or a parallel test run keep the processors busy: one
  inverse of template 48's 186-node network took 0.7 s instead of
  2.5 ms, and a case took 57 s instead of 12 s with four solves side by
  side. The solver now stays off that thread pool. Results are the same
  to 2e-11 K.
- **Closing the Generate dialog starts no new preview.** A change made
  just before Generate or Cancel left the preview's timer running. Its
  preview then started in the closed dialog, and the window waited for
  it. Now the dialog stops the timer and drops the results it no longer
  needs when it closes.

### Who should update

- **Everyone who works on thermal design:** a node can be meshed, and
  Run › Thermal shows the banded temperature map on the 3D model. The
  worst case per node with review margins, cases flown at their own
  epoch, beta angle or attitude, and opt-in ray-traced radiation are
  new. Templates 33, 34 and 48 are meshed, so their thermal results
  differ from 2.28.0 as `docs/changes.md` lists.
- **Everyone who builds 3D models:** the editor places parts against
  each other, groups them, selects several at once, measures, reports
  the mass properties and reads STL, glTF and (with the optional reader)
  STEP files. Detailed CAD exports load without freezing the window.
- **Everyone who plans an orbit's lifetime:** the End of Life page
  sweeps a list of altitudes and shows the lifetime against altitude in
  a table and a plot.
- **Everyone who tests flight software:** the exported flight software
  builds in the app, a SIL run can be followed live and stopped early,
  each run is recorded and can be replayed offline, and the timing tab
  shows honest jitter.
- **Compatibility:** the scenario file stays at schema version 10. The
  thermal section goes up to version 5. A model that uses margins, case
  flight fields, ray tracing or a mesh is saved at version 2 to 5, which
  2.28.0 and older cannot open. Scenarios saved with 2.28.0 open
  unchanged, and the results of every template but 33, 34 and 48 are
  unchanged.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.29.0_amd64.deb` replaces 2.28.0; on Windows, run
  the 2.29.0 setup over 2.28.0. Check each file against `SHA256SUMS-linux`
  or `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **Firmware in the loop is not finished.** The app builds the exported
  flight software for this computer, but nothing builds or runs your
  firmware on hardware yet. Software in the loop (SIL) works.
- **Meshed thermal solves take longer.** Template 33 with heater sizing
  takes about 2 minutes (lumped: 17 s), and template 48 about 7 minutes
  (lumped: about 4.5 minutes).
- **Ray-traced radiation does not trace everything.** Flexible arrays,
  albedo and planetary infrared are not traced, and the radiation
  exchange refuses a meshed model.
- **STEP import needs the optional reader:** `pip install
  "spacemissionstudio[step]"`. The installers do not carry it.
- **Two audit findings are fixed in part.** Some import cycles are left
  (CQ-04) and some GUI tests still call handlers directly (CQ-10). These
  do not change what the app does.
- **The coarse sun sensors and the thermal sensor read the eclipse of
  the step before.** Their output differs only in the one step at a
  shadow entry or exit (decision SIM6-1).
- **Not yet done from the audit's decisions:** a signature (HMAC) on
  Monte Carlo batches (BLD-01) and an element frame on the central
  body's equator (SIM-07).

## 2.28.0 (2026-12-17)

SpaceMissionStudio 2.28.0 makes the templates closer to real missions
and the app quicker to get back into. Home now leads with Continue, your
last scenario, and opens recent scenarios with one click. The templates
for small satellites, Earth observation and constellations carry
datasheet sensors, four reaction wheels, degree-80 gravity and, for four
of them, a thermal model. A new template 48 shows an Earth-observation
microsatellite with a 39-node thermal model. The whole app uses one
spacing grid and names its commands in sentence case.

The detailed templates fly other hardware, so the results of 14
templates change; `docs/changes.md` lists every number before and
after. The scenario file stays at schema version 10.

### Added

- **`examples/build_a_scenario.py --hardware`** builds the 150 kg microsatellite preset with all its hardware in full attitude (TD-10).
- **Templates 23, 26, 35 and 36 have a thermal model** (template detail review, wave 3; decisions TD-W3-1 to TD-W3-3). Run › Thermal solves six nodes on 23 and seven on the imagers. They are the MLI-covered structure, a radiator, the arrays, the battery with two heaters, the avionics on a heat pipe and the camera. Every unit stays within its limits in the nominal, hot and cold cases. Their run results do not change.
- **Template 48: an Earth-observation microsatellite with a detailed thermal model.** 39 nodes built from its 3D model: six bus panels and the primary structure, two radiators, the array panels, the telescope with its mirrors and focal plane, and every unit (power, computer, memory, transmitters, wheels, magnetorquers, battery strings, tank, lines and thruster) as a node of its own. Its conductors come from bolted-joint contact coefficients and NIST aluminium data, with a copper strap and two heat pipes; an estimate of the radiation inside the bus links the units to the panels. Five cases run from cold safe mode to hot end of life (UV-aged radiator paint and MLI), with a Monte Carlo of the hot end-of-life case. Run › Thermal solves it in about 4 minutes, or about 30 s without sizing the heaters. The thermal solver and the file format do not change, and no other template's results change.
- **Pin a recent scenario** (the pin at the right of an entry, or the right-click menu): pinned entries stay at the top and never drop off the list; **Clear** keeps them.
- **A filter for the recent scenarios** once more than three are listed (`Ctrl+F` on Home).
- **Learn on Home**: a folded section with the user manual, how the app computes, the keyboard shortcuts and the command palette, with **Hide**. **Settings › Layout › Home** shows it again.
- **Settings › Layout › At start**: **Show Home** (the default) or **Open the last scenario again**, to skip Home.
- Four Lucide icons from the bundled `lucide-static` 1.52.0 archive: pin, pin-off, history and book-open.

### Changed

- **Templates 07, 22, 23 and 26 and the four spacecraft presets are more detailed** (template detail review, wave 1; decisions TD-W1-1 to TD-W1-5). The presets of **New from template...** and the spacecraft of 07, 23 and 26 now carry flight hardware with the datasheet values of the device catalog: an ASTRO APS star tracker, an ARIETIS-NS gyro, an SS200 sun sensor on each of the six faces, an MM200 magnetometer and four reaction wheels in a pyramid. The flight software now sees the attitude, the rate and the Sun through the errors of those sensors. Sun-safe pointing therefore holds the Sun within about 1.2 deg. Templates 07, 22, 23 and 26 use degree-80 gravity, as Explain asked next to solar pressure (ECSS-E-ST-10-04C 4.2.1b). Templates 07, 23 and 26 add Earth's albedo on the sun sensors. Their results change; `docs/changes.md` lists the numbers.
- **Templates 07 and 19 have a real bus load** (TD-05): 35 W and a 150 Wh battery. Before, 07 had 12 W and 80 Wh, and 19 had 8 W and 40 Wh.
- **Template 23's equipment list has 16 items**: four reaction wheels (12 kg), six sun sensors, a magnetometer and a GNSS receiver; the payload allocation is 49.5 kg, so the list still adds up to 150 kg.
- **Templates 04, 26, 27, 28, 32, 35, 36, 38, 41 and 43 are more detailed** (template detail review, wave 2; decisions TD-W2-1 to TD-W2-4). The low-orbit showcases with solar pressure use degree-80 gravity, as Explain asks (ECSS-E-ST-10-04C 4.2.1b). Templates 27, 35, 36 and 41 fly the datasheet sensors and the four-wheel pyramid of the presets. Templates 35, 36 and 41 also take the navigation errors those sensors give. Their results change; `docs/changes.md` lists the numbers.
- **Template 04 has two ground stations**, Berlin and Santiago de Chile. Each sees the constellation about 33 times a day.
- **Template 26 has an equipment list**: 23's platform with the camera and a mass memory, in safe, imaging and downlink modes.
- **Home gets you back into your work at once** (home screen review 2026-12, Burki approved 2026-12-16). The Start column now leads with **Continue**: the scenario you opened or saved last, its folder, its last save and what it is, with the one accent button (`Enter` on Home, `Ctrl+Shift+O` anywhere, **File › Continue Last Scenario**). On the first start, **Start here** takes its place: the starter template 22 and one instruction ("Open it, then press Run"). **New blank scenario** and **Open a scenario file...** follow as secondary buttons; **Open template** is secondary too. The Start column is wider (360 px), so names are no longer cut.
- **Recent scenarios open with one click** and show three lines: the name, the folder and last save, and what the scenario is (read one file at a time, so Home never waits). `Alt+1` to `Alt+9` open the entries shown.
- **After a crash, the recovered work is a card on Home** (**Restore**, **Discard**), not a box that must be answered before the window can be used.
- **The window opens faster**: 2.5 s instead of 3.0 s to Home on a 4-CPU Linux machine. Each area's content is now put into its page once, not moved four times while the window is built.
- **The reference-data question shows only when a file needs attention** (missing or out of date). When every file is in order, Home starts without the card.
- **Commands are named in sentence case** (UX/UI review 2026-12, decision UXP-8). Menus, the command palette, the area headers, the keyboard shortcut list and the buttons that run a command now read like the rest of the app: **New scenario**, **Save as...**, **Cancel run**, **Clear time cursor**, **Add spacecraft**, **Open in own window**, **Bring back**. Names of places keep their capitals (**Design Checks**, **3D View**, **Reference Data...**, **User Manual**), and so do proper names (Monte Carlo, Walker, CCSDS, ROE). An action has one name everywhere: Results › Thermal's empty page says **Edit thermal model**, as the Thermal area does. Shortcuts and command IDs do not change. The manual, the guides and the reference pages use the new names.
- **Results › Plots has one Export... button** (UX/UI review 2026-12, decision UXP-5). Export CSV..., Save PNG..., Save SVG... and Export all (with the reproduction bundle and the CCSDS ephemeris) are in its menu, with their old names. The toolbar has one row fewer in a narrow window. The Exports page, the manual and the guides name the new path.
- **Temperatures on a 3D model use a sequential colour scale** (UXP-6). Run › Thermal's 3D model and Results › 3D View colour the parts from dark blue (cold) through magenta and orange to yellow (hot): the perceptually uniform plasma scale. It was a blue-white-red scale whose white middle looked like a meaningful temperature. The values do not change.
- **One spacing grid everywhere** (UX/UI review 2026-12, decision UXP-1). Every gap and margin in the window, the toasts, the forms, the dashboards, the Monte Carlo and SIL result pages, the scenario explainer and the template wizard comes from the theme's 4 px spacing scale. Gaps of 2, 6, 10, 14 and 26 px are gone. All forms use the same label gap (12 px) and row gap (8 px), so a field sits at the same place on every page. The top bar is 4 px lower, which gives the page that space.
- **Results › Overview cards read in rows** (UXP-2). The labels of the cards in a row start on one line, and each unit stands on the baseline of its value, not below it.
- **One icon size in lists** (UXP-3). The Mission Sequence list draws its step icons at the interface size of 16 px, as every other list does.

### Fixed

- **A single spacecraft's result cards no longer carry its name when it has a thermal model** (decision TD-W3-4). The Sun's and the Earth's recorded positions were counted as a second spacecraft. Templates 32, 33, 34 and 48 showed "microsat-1: Eclipses" where "Eclipses" was meant.
- **For developers: the release guard works with Issues turned off.**
  This repository has Issues off. So from the 2.27.0 merge on, the
  guard failed on GitHub's refusal (HTTP 410), not on the release. Now
  it opens its issue only where Issues are on, and a failed write never
  decides the run. Otherwise the run summary holds the report: a
  warning on the release's day, then a failed run that names it. A
  clean `develop` stays green.
- **A theme switch no longer risks a crash when a widget goes during
  the restyle.** Qt restyles every widget from a list it makes before it
  starts; a widget deleted meanwhile (by Python's garbage collector, or
  as the last reference to a window went) was read later and the
  program stopped with an access violation (Windows) or a segmentation
  fault (Linux). Widgets now stay alive until Qt has finished.
- **The Results area no longer scrolls sideways after a run** (visual sweep VS-01). The 3D View's control bar needed 1054 px, so every page of the **Results** area, Compare too, scrolled sideways with the Inspector open. The bar now puts its view choices on a second row when the page is narrow.
- **The facet table shows 0.64, not 0.6400000000000001** (VS-02). A cell shows at most 12 significant digits, numbers are on the right, and the normal's columns say `[-]`. An unedited cell still saves every digit.
- **The initial body rate shows its whole value** (VS-03). The three fields go under their label, each as wide as a single number, so a rate converted from rad/s is no longer cut.
- **Long tooltips wrap** (VS-04). A long plain tooltip was one line up to the screen's width; it now wraps at the width of the other long tooltips.
- **The thermal pages' Spacecraft choice says why it is empty** (VS-05). Before a run it reads "No run yet", on a run without a thermal model "No thermal model", and it is off in both cases.
- **The 3D View's camera choice reads "Camera" until a run is shown** (VS-06), instead of a blank field.
- **Smaller layout fixes** (VS-07 to VS-12). No dark mark in the corner between two scroll bars. Software › SIL runs and Settings › Firmware each show one empty state and one button. The device editor keeps the device choice under its heading, and Budgets table columns have room between their texts. The Mass source column, shown after an item is added, is no longer a few pixels wide. The Timeline's colour swatches stand apart from their check boxes.
- **More layout fixes** (VS-13 to VS-17). The Run mode menu shows no icon beside one mode. The Simulation mode choice shows its whole entry. Export Project's path fields show the start of the path, with the full path as tooltip. The ROE formation dialog's note sits right under its fields. The 3D page has no scroll bars before its style arrives.

### Who should update

- **Everyone who starts from a template:** 14 templates carry more
  detailed hardware, power or gravity. Their results differ from 2.27.0
  as `docs/changes.md` lists (04, 07, 19, 22, 23, 26, 27, 28, 32, 35,
  36, 38, 41 and 43). Templates 23, 26, 35 and 36 also solve a thermal
  model, and template 48 is new.
- **Everyone who uses the app daily:** Home opens your last scenario
  with one key, and pinned recent scenarios stay at the top.
- **Everyone who switches themes:** a theme switch could crash the app
  when a widget went during the restyle. 2.28.0 fixes it.
- **Compatibility:** the scenario file stays at schema version 10, and
  no field is added. Scenarios saved with 2.27.0 open unchanged. Menu
  commands have new names in sentence case, but their shortcuts and
  command IDs do not change.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.28.0_amd64.deb` replaces 2.27.0; on Windows, run
  the 2.28.0 setup over 2.27.0. Check each file against `SHA256SUMS-linux`
  or `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **Firmware in the loop is not finished.** Settings › Firmware finds
  and tests a C compiler, but nothing builds or runs your firmware on
  hardware yet. Software in the loop (SIL) works.
- **Template 48's full thermal solve takes about 4 minutes** with heater
  sizing, or about 30 s without it.
- **Two audit findings are fixed in part.** Some import cycles are left
  (CQ-04) and some GUI tests still call handlers directly (CQ-10). These
  do not change what the app does.
- **The coarse sun sensors and the thermal sensor read the eclipse of
  the step before.** Their output differs only in the one step at a
  shadow entry or exit (decision SIM6-1).
- **Not yet done from the audit's decisions:** a signature (HMAC) on
  Monte Carlo batches (BLD-01) and an element frame on the central
  body's equator (SIM-07).

## 2.27.0 (2026-12-16)

SpaceMissionStudio 2.27.0 makes thermal analysis, flight software and the
3D model editor easier to use. Thermal and Software now have their own
areas on the navigation rail. Run › Thermal solves the thermal model you
edited, and the thermal editor shows the values the solver uses. A failed
SIL run says where, how and with which inputs it failed, and you can debug
your flight software in the loop. The 3D model editor has undo and redo,
part picking and standard views, and every number field reads a typed
unit. Every template spacecraft now has a real 3D model, and the app is
easier to read at large UI scales and in the new Dim theme.

The 3D models set the mass properties of the templates, so 20 templates
give different attitude results (inertia, control gains, lifetime area);
orbit-only templates give the same results. `docs/changes.md` gives each
change with its values before and after. The scenario file stays at
schema version 10.

### Added

- **Undo and redo in the 3D model editor** (model editor review ME-02).
  Ctrl+Z takes back the last edit in the editor window, Ctrl+Y or
  Ctrl+Shift+Z makes it again, and the parts panel has Undo and Redo
  buttons that name the edit. Typing a value is one step. Delete (the
  key, in the parts list, or the button) removes the part at once and a
  toast says "Deleted bus. Undo: Ctrl+Z.". Ctrl+D duplicates the part
  and Ctrl+N opens the Add menu; the tooltips name the keys.
- **Pick parts and use standard views in the 3D model editor** (model
  editor review ME-05, ME-08). Click a part in the 3D view to select
  it. The bar above the view looks from each body axis (+X to −Z) or
  isometric (keys 1 to 7), and **Fit** (key F) shows the full model
  again. **Display** switches to an orthographic projection, a
  wireframe of each part's edges, and the outward normal of each facet
  that drag and sunlight act on. A hidden part that you select shows
  as a dashed box.
- **For developers: a prepared release can no longer be left
  untagged without notice** (2.25.0 was merged on 2026-12-11 and never
  tagged). The workflow "SpaceMissionStudio release guard" checks that
  each dated CHANGELOG section has its tag and a published release. It
  runs every day and after each push, tag and release. Until then one
  issue names the release for the owner; from the next day the run fails
  and the issue gets a daily reminder. A release that will never be
  tagged is listed with its reason in `packaging/withdrawn_releases.txt`.
  The guard never tags or publishes, and the app is unchanged.
- **Debug your flight software in the loop** (FSW review SW-07,
  FSW-UX-16). `spacemissionstudio sil --debug` removes the handshake
  and step time limits and the deadline, so a program can stop at a
  breakpoint for as long as you need, and prints its process ID with a
  command to attach a debugger (`gdb -p`, `lldb -p`, Visual Studio or
  `windbg`). In a terminal it waits for Enter before the run starts.
  `--wrapper "gdb --args"` (or `"lldb --"`, `"valgrind"`) starts the
  program through that command, in your terminal. Debug mode refuses
  `--deadline-ms`. In the app, tick **Debug mode** on Run › Run (SIL);
  **Start through** takes a debugger in a terminal window, such as
  `xterm -e gdb --args`. The progress strip names the process to attach
  to.
- **Every scenario shows a real spacecraft, not a box.** The 41
  templates that drew a 1 m cube now have a 3D model of their own, made
  from simple shapes to match what each one describes (arrays, antennas,
  sensors, thrusters). A new spacecraft, the spacecraft presets and the
  examples start with one too. Templates that already had a model keep
  it. The models set the mass properties, and the surface model where
  drag or SRP is on, so **the template files change and 20 templates
  give different attitude results** (inertia, control gains, lifetime
  area; `docs/changes.md`). Orbit-only templates give the same results.
- **Thermal and Software areas on the navigation rail** (thermal review
  R2, FSW review SW-10). The two areas share one design: a list of
  pages at the left, as in the Scenario area. **Thermal** (`Ctrl+8`)
  has **Thermal model**, a row per spacecraft with its model's state,
  nodes, conductors, radiative links, heaters and cases, and **Edit
  Thermal Model**. It also has **Analysis**, the thermal page with its
  tabs in the list. Run › Thermal and Results › Thermal stay, as the
  same page. **Software** (`Ctrl+9`) has **Projects**, the flight
  software export cards, and **SIL runs**. That page lists the SIL runs
  of this session, newest first, over the comparison of the run picked.
  Its **Prepare a SIL Run** chooses SIL and opens Run › Run.
- **Thermal analysis is easy to find** (thermal review TH-02, TH-03,
  TH-11). Each spacecraft has a **Thermal model** node in the scenario
  tree (Scenario › Spacecraft › name › Thermal model), its own section
  with the thermal editor, which was at the bottom of the 3D model
  section. In Orbit only mode that section says that thermal needs the
  attitude and offers **Switch to Full attitude** (Undo goes back). The
  command palette has **Thermal › Edit Thermal Model of** each
  spacecraft, **Solve Thermal Model** and **Thermal Results**; typing
  `thermal` lists them before the templates. **Results › Thermal** shows
  the same page as Run › Thermal: the one page moves to the area you
  open. Template 20 is now "Sensor and wheel-motor temperatures" and
  points to templates 33 and 34. The thermal editor now knows the
  flexible solar arrays, so their nodes can show a capacitance.
- **The thermal model editor shows the values the solver uses**
  (thermal review TH-06). The tables have read-only columns **C used**
  (nodes), **G used** (conductors), **α used** and **ε used** (faces),
  computed as the solver computes them, with their source on hover. A
  value that cannot be computed shows "—" and why. The **Conductance**
  button is gone: **G used** shows every conductor's value.
- **Structured inputs in the thermal model editor** (TH-07). A
  conductor shows only the inputs of its kind, in a form under the
  table. A range is two numbers (lowest, highest). cp(T) and k(T) are
  tables with a plot, under their table. A case's overrides are rows
  with a parameter picker, the value and the model's value; a wrong
  value or path is refused at its row. The scenario file does not change.
- **Number fields read a typed unit** (model editor review ME-01).
  `12 mm` typed into a field in metres was taken as 12 m, because the
  field refused the keys " mm" one by one without a sign. Now every
  number field converts a unit typed after the number to its own unit
  and shows the value in that unit: `12 mm` is 0.012 m, `3 ft` is
  0.9144 m, `1 rad` is about 57.3°, `300 K` is 26.85 °C, `1.5 min` is
  90000 ms. A unit of another quantity (`12 kg` in a length) or an
  unknown unit is kept as typed, the field keeps its value from before
  and is marked as an error that says which units it takes, and
  Problems lists it. `6,928` is still refused (HF-04). Files and results
  are unchanged.
- **A Dim theme** (VC-07). View › Theme › Dim and Settings › Appearance
  offer a calm low-light theme beside Light and Dark: grey surfaces
  (#212429) and body text at about 11:1 instead of 16:1, with its own
  plot colours. Light and Dark keep their look; System still picks light
  or dark.
- **Settings › Appearance names the largest UI scale at which the
  window fits this screen** (VC-01): 150 % on 1280 x 720, 200 % on
  1920 x 1080.

### Changed

- **The documentation matches 2.26.0.** The guides and the manual give
  the exit codes 5 and 6, schema version 10, the comment lines of the
  exported CSV files, the OEM segments at burns, the data that the
  packages leave out, Settings › Firmware and Help › PDF Documents. The
  console and Python examples were run again, and the manual's
  screenshots show the current window. No behaviour changes.
- **The 3D model editor's part form stays readable** (model editor
  review ME-03, ME-04, ME-07, ME-14). With the Equipment tab open, the
  part form's fields no longer move off to the right. Every part's form
  has its units in the fields, not only the first part's. The position
  and rotation boxes are captioned x, y, z and roll, pitch, yaw.
  Duplicate and Delete are off while no part is selected.
- **For developers: records no longer make pull requests conflict.**
  A pull request writes its CHANGELOG entry, decisions and test changes
  as new files in `changes/` (`changes/README.md`), not by editing `CHANGELOG.md`, `docs/DECISIONS.md` and
  `docs/ui/TEST_CHANGES.md`. `python packaging/records.py release X.Y.Z`
  puts them into the documents at the release. The SUITP and SVS
  test-case lists and the SDD component table are regenerated at the
  release, not in each pull request. The release check refuses a release
  while a record file waits or a listing is out of date. The app is
  unchanged.
- **A failed SIL run says where, how and with which inputs** (FSW
  review SW-03, FSW-UX-08 and FSW-UX-13). A crash is named by its
  signal or Windows exception ("segmentation fault (SIGSEGV, signal
  11)", "access violation (0xC0000005)"), not "status -11", with the
  time and the step ("at t = 30 s, step 31"). `sil` lists the inputs the
  program received at that step and the file that keeps the program's
  whole output (kept when a run fails). `sil --report` and
  `--residuals-csv` are now written when the run fails too, for the
  steps run before it: the report has `"completed": false` and its first
  warning gives the reason. Its keys are unchanged. The exit status
  stays 1. When the program wrote no output at all, the summary says "no
  output written by the flight software" instead of "largest |residual|
  0"; when every step missed the deadline, it says so. The exit status
  without `--max-error` is unchanged. In the app, the comparison on
  Software › SIL runs shows the step the run stopped at, a **Last
  inputs** tab and where the whole output is; **Save report...** writes
  the reason as the report's first warning too.
- **SIL signals have names in words** (review FSW-UX-11, -12):
  "Commanded torque, body x" instead of
  `mrpFeedback_cmdTorqueOutMsg.torqueRequestBody[0]`, which stays in the
  tooltip and in **Ctrl+C**. The residual plots are in a new plot group,
  **Flight software**, with titled axes and named lines. The largest
  residual's tile shows the value and unit, and the signal on its own
  line. The report, its JSON and its CSV keep the message names.
- **The flight software left Exports** (FSW review SW-10, FSW-UX-06,
  decision FIL-6). Exports › Flight Software is now Software › Projects,
  and a SIL run ends on Software › SIL runs. Exports › All exports names
  the new places of the flight software and SIL report exports, and
  opens them. Ctrl+1 to Ctrl+7 keep their areas.
- **The navigation rail scrolls when its buttons do not fit**, rather
  than cutting each button a little (decision WS-7).
- **An error you are still typing shows at the field only** (VC-06,
  rule G8). The banner and the problem counts follow when you leave the
  field, pause for a second or save. The Problems panel no longer opens
  by itself; the status bar's count shows the problem. In the spacecraft,
  ground station and propagation forms the banner sits below the form,
  so the field you type in does not move.
- **Every plot colour of the dark theme is 4.5:1 on the plot background**
  (VC-09; slot 1, which draws every single-series plot, was 3.2:1). The
  order and hue families stay, and the colour-vision checks still pass.
  The 3D View and the live map take the new colours too.
- **Status colours of the light theme are a little darker**, so they
  pass on a hovered or selected row too (VC-10; a warning icon on a
  hovered row was 2.86:1). Links on a selected row and disabled text
  (now 3:1) are checked as well.
- **Error and warning notifications stay at least 10 s, wait while the
  mouse is over them, and are logged and shown in the status bar**
  (VC-05).
- **Budgets › Equipment shows the power modes, system modes and power
  settings as tabs** below the equipment list (VC-13). A mass source that
  every item shares is shown once above the list; **Edit Sources** shows
  the column.
- **Reduce motion follows the system's animation setting** until you set
  it, and with it on the busy bars stand still (VC-14).
- Unticked attitude gains show four significant figures, as the legend
  beside them does (VC-11).

### Fixed

- **The body axis labels in the 3D model view are no longer cut**
  ("_B", "y_") when the model has no parts (review ME-14).
- **A rebuilt flight-software program no longer blocks every SIL run**
  (review FSW-UX-01, -03, -04, -09). Before, after a rebuild, **Run**
  said "start the run again" each time, and the only way out was to
  pick the file again. Now **Run** reads the program again: a rebuild
  shows "Rebuilt" with the new file's time and SHA-256 in the form and
  clears the trust tick; tick it and run. **Run › Run** finds a build
  made while the app is open (when the `build` folder changes, and when
  the page is shown). Each refusal says its own cause (not built yet,
  not a program, not ticked) and shows on Software › SIL runs
  as "SIL run not started" with the full reason.
- **The export card keeps saying "Not saved" until you save** (review
  FSW-UX-05). The hint "save the scenario to keep the record" went away
  after a third of a second. The SIL panel now also says whether its
  program was built from the export, with the export's time and state
  (FSW-UX-17).
- **Run › Thermal solves the thermal model you edited** (thermal review
  TH-01, High). Solve used the thermal model of the last run, so after an
  edit it showed the old temperatures: in template 33 a battery that
  reaches 31 °C with a degraded radiator showed 22 °C, within limits.
  Now Solve solves the editor's thermal model on the last run when only
  thermal models changed after it, and the status line says "with the
  thermal model as edited after the run". After any other change (orbit,
  attitude, 3D model, other settings), Solve is off and says to re-run
  first. A solve on screen says when the editor's model changed after
  it. The empty Thermal page now has **Open the thermal model** and
  **Run** buttons (TH-08). A model that you do not edit gives the same
  temperatures as before; no file format changes.
- **The main window no longer grows past the screen** at UI scale 150 %
  or 200 % (VC-01): a page that needs more room scrolls inside the
  window, and so does the navigation rail.
- **The Inspector leaves the page its room in a window narrower than
  1455 px**: it opens at 22 % of the window (282 px at 1280 px) and keeps
  a width you drag it to. Normalize goes under a vector's boxes, and the
  template wizard's hints under their fields, when the line has no room.
- **Dialogs fit the screen at every UI scale and cut off no text**
  (VC-02 to VC-04): the Walker constellation, ROE formation, IDM import,
  project import report, phasing, propagation setup, startup fetch and
  other dialogs scroll their body instead. The 3D model editor's view
  bar wraps onto a second line in a narrow view.
- Compact empty states (the Trace and Inspector panels) show all their
  lines in a narrow panel (VC-08).
- The top bar leaves out the source, then the save state, before it cuts
  the run state; the run phase in the status bar has room for a mission
  sequence step; Home's template filters go under the title in a narrow
  column (VC-12).
- An edit still waiting in a spacecraft's or ground station's form when
  the list changed elsewhere (a rename, Add, Undo) no longer raises an
  error.
- **Windows: Visual Studio is no longer left out of the compiler list
  when it is slow to set up** (Settings › Firmware, Find Compilers).
  Setting up MSVC's environment (`vcvars64.bat`) usually takes about
  6 s, but took 55 s once on a busy machine, close to the old limit of
  60 s. The limit is now 180 s, and Cancel stops this step as it stops
  the others. When Visual Studio is installed but its C++ compiler
  cannot be set up, the search now says why in its notes, for example
  "Visual Studio's C++ compiler could not be set up: vcvars64.bat did
  not finish in 180 s", instead of leaving it out without a word.

### Who should update

- **Everyone who uses thermal analysis:** Run › Thermal in 2.26.0 can
  show the temperatures of the thermal model of the last run, not the
  one you edited after it (TH-01). Solve again with 2.27.0.
- **Users of attitude templates:** the 20 templates whose spacecraft
  now has a 3D model give other inertia, control gains and attitude
  series (`docs/changes.md`).
- **Flight software and SIL users:** a rebuilt program no longer blocks
  SIL runs, a failed run says why, and `sil --debug` lets you attach a
  debugger.
- **Compatibility:** the scenario file stays at schema version 10. The
  templates' golden outputs changed only as `docs/changes.md` lists.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.27.0_amd64.deb` replaces 2.26.0; on Windows, run
  the 2.27.0 setup over 2.26.0. Check each file against `SHA256SUMS-linux`
  or `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **Firmware in the loop is not finished.** Settings › Firmware finds
  and tests a C compiler, but nothing builds or runs your firmware on
  hardware yet. Software in the loop (SIL) works.
- **Two audit findings are fixed in part.** Some import cycles are left
  (CQ-04) and some GUI tests still call handlers directly (CQ-10). These
  do not change what the app does.
- **The coarse sun sensors and the thermal sensor read the eclipse of
  the step before.** Their output differs only in the one step at a
  shadow entry or exit (decision SIM6-1).
- **Not yet done from the audit's decisions:** a signature (HMAC) on
  Monte Carlo batches (BLD-01) and an element frame on the central
  body's equator (SIM-07).

## 2.26.0 (2026-12-15)

SpaceMissionStudio 2.26.0 is the release of the December 2026 audit. A
review of five areas (simulation, interface, code, build and human
factors) found 81 problems, and this release fixes 79 of them in full
and 2 in part. Results that are not valid now say so: a run that
re-entered is "Done with problems", and the command line exits with
status 6. Stale results and analyses show a banner. Event, pass and
eclipse times are more exact, and the series of the eclipse, the solar
panels and the atmosphere carry the time of the position they were
computed for. Exported CSV files name their frame, time scale and unit.

It also brings everything prepared for 2.25.0, which was never
published: Run › Pipeline, which shows how the app builds the Basilisk
simulation of your scenario, the `spacemissionstudio pipeline` command,
and the User Manual in 18 task-first chapters (see 2.25.0 below). The
scenario file moves to schema version 10. 2.26.0 opens every older
file, but a file it saves does not open in 2.24.0. Computed results
change where this list says so; `docs/changes.md` gives each change
with its values before and after.

### Added

- **Open a scenario from the file manager** (audit 2026-12 X-01).
  `spacemissionstudio gui my.json` opens the file; a missing file stops
  with status 1, as for every scenario command. The Linux desktop
  entries pass the file (`%f`, MIME type `application/json`), and the
  Windows setup program adds the app to
  **Open with** for `.json` files without making it the default.
- **`kernels-status` warns when a NAIF kernel differs from the published
  file** (HF-O5): the four SPICE kernels are compared with their known
  SHA-256 and a changed file is named with a `WARN` line.
- **Install script checks in CI** (BLD-05) and a weekly run of the suite
  with the newest dependency versions (BLD-02), both on their own
  workflows.
- **Settings › Firmware: the C compiler for firmware in the loop**
  (slice FIL-02, decision FIL-1). Type or browse to a compiler, or leave
  it empty for automatic. **Find Compilers** lists the C compilers of
  the computer (on Linux `$CC`, `cc`, `gcc`, `clang`; on Windows MSVC
  through Visual Studio, `clang-cl`, `clang`, `gcc`) and compiles and
  links a small C file with each. A compiler that fails says why, for
  example "the C library headers are not installed (no stdint.h)".
  Cancel stops the compiler that runs. Nothing builds your code yet: the build comes with slice FIL-04. No
  computed value changes.

### Changed

- **Every length of time reads the same way** (audit 2026-12 CQ-12):
  the largest unit and the next one down, "45 s", "1 h 30 min",
  "3 d 4 h". This covers the run's length, Run › History, the event
  timeline and Gantt, the mission sequence, Mission output, the
  Duration tile and the pass and check messages. Before, one length
  could read "1.5 h", "90.0 min" or "1 h 30 min". No result changes.
- **For developers: the main window, the scenario schema and the command
  line are split into smaller modules** (audit 2026-12 CQ-04, CQ-08,
  CQ-10). `gui/main_window_*.py`, `schema/base.py`, `model.py`,
  `formations.py`, `records.py`, `schema/findings.py` and the package
  `spacemissionstudio/commands/`; every name is still importable from its
  old module. A test now fails on a new import cycle, and GUI tests click
  a list's Add and Remove buttons. The app and every result are unchanged.
- **A reproduction bundle from the app holds every file of a command-line
  run folder** (audit 2026-12 CQ-05). Results › Export › Reproduction
  bundle now also writes `pipeline.json` and, for a Mission Sequence run
  that the app still holds, `command_summary.csv`, as
  `spacemissionstudio run --out-dir` does. Both write the run folder with
  one function. No value in any file changes.
- **Packages leave out data whose redistribution right is not clear**
  (owner's rule, audit 2026-12 Q-02; BLD-08). The wheel no longer carries
  CelesTrak's `SW-All.txt` and NASA MSFC's solar-cycle prediction; the
  `.deb` and the Windows setup program also leave out two gravity fields,
  the albedo maps and the atmosphere tables. On first start the app asks
  to fetch them (about 30 MB). The space weather download also fetches
  the newest MSFC prediction from NASA's page. A run that needs space
  weather or an MSFC forecast that is not installed stops with the
  command that fetches it. The licence gate now fails on any data set
  marked `open` that a package carries.
- **The from-source install is pinned** (BLD-02): the README files and
  Getting started install with `-c packaging/constraints.txt`.
- **The install scripts check Python before anything else** (BLD-04):
  `install.sh --python PATH` and `install.ps1 -Python`, a clear error
  for a Python older than the one `pyproject.toml` requires, and a failed
  install removes what it created.
- **Smaller installers** (BLD-12): the bundle drops Qt translations,
  Basilisk's static libraries, bokeh and tornado, and links identical
  shared libraries. The `.deb` is 447 MB (was 469 MB) and 1.51 GB
  installed (was 1.66 GB).
- **The support link of the Windows setup program** points to the
  project's issues (BLD-11).
- **The network log is kept below 1 MB** (BLD-13): a full log moves to
  `network.log.1`.
- **The October 2026 pre-release audit moved** to
  `docs/audit/2026-10/AUDIT.md`, marked as superseded (BLD-14).
- **A test run without the support data or the Qt libraries stops at
  once** with the commands that install them (X-04), instead of about 300
  failures. `SMS_TESTS_WITHOUT_SUPPORT_DATA=1` skips the check.
- **A scenario's runs are found by its file, not its name** (audit
  2026-12 HF-06). The app writes a scenario ID into a file when it is
  first saved (schema version 10; Save As of a saved study gives the copy
  a new ID), and each run records its file. Two studies made from one
  template no longer list and compare each other's runs. Compare, Run ›
  History and Compare with name each run's file. Save As from a template
  or New names the scenario after its file. Files of version 10 do not
  open in 2.25.0 and earlier.
- **No saved run is deleted silently; Pin keeps one** (HF-07). A toast
  and the Log name each run that the 20-run limit deletes. Run › History
  has **Pin**: a pinned run is never deleted to make room.
- **Compare › Environment** (HF-10): versions, data files, configuration
  and plugins that differ between the runs; the command line prints them
  and the comparison JSON has `environment_differences`.
- **Compare › Inputs and Undo use the field's words and a unit**
  ("Semi-major axis (my-sat › Orbit)", km) (UX-11).
- **Recent scenarios show their folder and last save** (UX-17).
- **An export of a run older than the editor says so** (HF-05 (b)):
  STALE in an image's footer, `"scenario_matches_editor": false` in its
  provenance, a line on Reports › Exports.
- **A run whose results are not valid says so** (audit 2026-12 HF-01).
  A run that re-entered (at its start, or later) or hit a small body is
  "Done with problems" in the status chip, the top bar and Run ›
  History, not a green "done". A banner above every view of the run
  names the finding. Results › Overview always shows Run length, and
  "Stopped at 0.00 of 24.00 h" when the run ended early. Run asks **Run
  anyway?** when an initial perigee is below the surface, a position is
  inside the Earth or a velocity escapes. `spacemissionstudio run` ends
  with the new exit status 6 for such a run, and `validate` with exit
  status 5 for such an initial state.
- **Three levels of warning** (HF-12): Results affected, Warning and
  Note. Notes (no or predicted IERS data, a space-weather forecast or
  prediction) are listed last and are not counted in the status bar.
- **The stale-results banner shows over every view of a run** (HF-05):
  Results › Overview, the 3D View, Model Analyses, the Timeline and
  Reports, and the top bar says when the run shown is older than the
  scenario.

- **RK2 and Euler are flagged** (audit 2026-12 SIM-01). They stay in the
  Integrator list, but Problems, `validate` and a note under Integrator
  now warn: rk2 above a 0.03 s step (new parameter
  `checks.long_step_rk2_s`; a one-day LEO orbit was 130 km off at the
  default 10 s step) and euler at every step. The manual no longer says
  that 60 s is safe with every integrator.
- **A scenario with third bodies must stay inside the planetary
  ephemeris** (SIM-02): an epoch and Duration outside 1550-01-01 to
  2650-01-24 is refused at validation (rule `schema.ephemeris_span`), and
  a Mission Sequence that runs past it stops with an error. Before, SPICE
  ended the whole process, the window with it. A run with the central
  body alone keeps any epoch.
- **An inclination outside 0 to 180 deg is warned about** (SIM-11, rule
  `orbit.inclination_range`); the file still loads.
- **'Record every' that is not a whole number of steps is warned about**
  (SIM-10, rule `recording.rounded`), with the interval used, in
  Problems and under the field. The run's provenance adds
  `record_interval_s` and `effective_record_interval_s`.

- **One unit per quantity in the editors** (audit 2026-12 HF-14).
  Heights and altitudes show in km and rates in deg/s everywhere; the
  scenario file keeps m and rad/s, and a value you do not edit is saved
  as it was.
- **Scenario › Overview lists the start values to check** (HF-16): the
  default epoch and duration of a new scenario, until you change them.
- **One run-mode selector, beside Run in the top bar; the Reports area is
  now Exports** (UX-12), with the tabs All exports and Flight Software.
- **The status bar always shows the frames; the top bar gives the run
  state before the file** (HF-17). **UI scale up to 200 %, with Restart
  now** (HF-18).
- **The reference-data fetch has Cancel and lists what failed first**
  (UX-07); the card stays with Try again and Dismiss.
- **Template 23 has a mass and power budget; template 22's description
  says what it models** (UX-18, X-03).
- **Plots of RAAN and argument of periapsis are unwrapped when they drift
  slowly through 360°, and each wrapping angle's axis gives its range**
  (HF-09). Saved and exported values stay in 0 to 360°.
- **Events start and end midway between samples** (audit 2026-12
  SIM-05). Before, an event ran from its first to its last sample, so
  every duration was one record interval short: Contact time −12 % at a
  30 s interval and −26 % at 60 s, and a one-sample pass lasted 0 s. Each
  edge is now within half an interval, and Contact time and Eclipse time
  say so ("each pass edge ±30 s"). Pass, eclipse and mode times change.
- **The eclipse, solar-panel and battery net-power series are stamped
  with the time of the position they were computed for** (SIM-06). They
  were one dynamics step late (sunlight 0.82 where it should read 0 in
  the audit's example). The forces and the orbit do not change. Such a
  series, recorded every step, ends one step before the run.
- **A station's access follows the geodetic elevation that the plot
  shows** (SIM-08). Before, Basilisk's access used the geocentric
  elevation, so a pass could start or end at another time than the
  elevation plot crosses the minimum. Passes, contact time, comms
  pointing and the downlink gate change slightly.
- **An OEM file starts a new segment at each impulsive burn** (SIM-04),
  so no interpolation runs across a velocity jump. A run records each
  Mission Sequence burn as `<sc>.impulsive_burn.position_at_burn_N`,
  `velocity_before_burn_N` and `delta_v_N`.
- **Exported CSV files start with comment lines** (HF-15): the series,
  its unit, the frame (EME2000) and `time_s` as TDB seconds since t0,
  with t0 in UTC. A program that reads these files must skip the lines
  that start with `#`. The app's own readers do, and `events.csv` is
  unchanged. The frame is named EME2000 everywhere, no longer "ECI".
  All 47 golden files changed with these five fixes (`docs/changes.md`,
  2026-12-12).

### Fixed

- **The atmosphere density is stamped with the time of the position it
  was computed for** (audit 2026-12 SIM-06). It was one dynamics step
  late, like the eclipse and solar-panel series before 2026-12-12: at a
  30 s step on an eccentric orbit, up to 10 % off the density at that
  time. This moves the density series and the atomic-oxygen flux and
  fluence of the surface exposure analysis. The drag force and the orbit
  do not change (`docs/changes.md`, 2026-12-15).
- **A 3D model's checks see an edited mesh file** (audit 2026-12 CQ-15).
  After an `.obj` file was saved again, the checks kept the mass
  properties of a part as first read from it, and kept every saved
  version in memory. The cache now keeps only the newest version of each
  file and reads its parts again.
- **Tests and records** (audit 2026-12, fix thread F12, decisions
  F12-1 to F12-14). A test's child process that hangs now fails in
  minutes instead of holding CI; four flaky tests (Monte Carlo cancel,
  the Qt fatal-error probe, the build-journal child, the dialog-growth
  test) are fixed at their cause. Coding standard rules C-7 (complexity) and C-9 (test docstrings)
  are enforced by tests against lists that only shrink; mypy checks
  `schema/` and `engine/` against a baseline; every CLI subcommand has a
  smoke test; three templates have long golden cases (3, 14, 110 days);
  the metrics and performance records are current. The pipeline-build
  and reference-data processes now end by themselves after their result,
  so coverage sees them. No computed value changes.

- **Mean orbital elements read 0 to 360°** (audit 2026-12 HF-09). The
  mean RAAN, argument of periapsis and true anomaly were not wrapped: a
  mean RAAN of −100.6° next to an osculating 259.4°, a mean argument of
  periapsis up to 920°.
- **Compute RAAN for LTAN uses the mean Sun in J2000** (SIM-03). It used
  the true Sun of date: up to 4° (16 min of LTAN) off, plus 0.4° of
  precession. The bundled templates keep their RAAN values.
- **The Orbit page says that elements around Mars, the Moon or Eros are
  Earth-equator (EME2000) elements** (SIM-07), and the altitude cards
  say "above equatorial radius" (HF-13).
- **The ground map and the 3D View's track are in the run's Earth-fixed
  frame** (SIM-12): up to 21 km off before; the Sun is ERFA's.
- **Re-run during a run no longer freezes the window** (UX-01). The
  banner's Re-run started a second run and the window waited for the
  first to end; now Run says that a run is going and starts nothing.
- **The run state is right during a run and after New or Open** (UX-05):
  the banner hides while a run goes, the top bar says "Run N running",
  and New or Open clears the chip and the top bar of the run before.
- **Undo back to the saved state no longer says "Unsaved changes"**
  (UX-10).
- **Save PNG... saves the plot again** (audit 2026-12 UX-03). A click
  did nothing: the button gave the save its own state in place of the
  format. An error that nothing catches now shows "Something went
  wrong: ..." in the window and the status bar, with the details in the
  Log, in place of only a line in the log file.
- **An epoch with a UTC offset** (HF-08). The plots' "t0 = ... UTC" and
  a click on a plot with the Epoch (UTC) axis now use the time in UTC:
  `2030-01-01T08:30:00+02:00` is 06:30 UTC, not 08:30. When you leave
  the **Epoch (UTC)** field, a time with an offset changes to the same
  time in UTC (`2030-01-01T06:30:00Z`), and a line below the field says
  what you typed. The run was already right; a file you only open does
  not change.
- **Exported plot images name their run where you can see it** (HF-11):
  Save PNG, Save SVG and Export all add a footer with the scenario and
  its file, the run and when it ran (UTC), the app and Basilisk versions
  and the first 8 characters of the scenario's SHA-256. A copy pasted
  into a slide keeps it. **Settings › Appearance › Exported plots**
  turns it off. The record inside the file does not change.
- **Plots that do not draw say so** (UX-06). Where the graphics give the
  plot view no usable GPU compositor (a virtual machine, a remote
  desktop), the plot area stayed white with no message. Results › Plots
  now says so, and the new **Settings › Appearance › Draw plots without
  GPU compositing** (or `SMS_SOFTWARE_PLOTS=1`) makes them draw from the
  next start.
- **An event note shows once, and goes with the result** (UX-16): two
  plots of one spacecraft gave "Eclipses ... too many to draw" twice, and
  it stayed after New.
- **Typing an epoch no longer fills the log** (X-02): each keystroke of
  a half-typed epoch wrote a traceback.
- **The links of the Help window lead somewhere you can read**
  (audit 2026-12 BLD-03). 86 links of the manual and of the model pages,
  to the how-to guides, troubleshooting and the reference, ended at
  "read it in the SpaceMissionStudio folder", a folder that an installed
  app does not have. Now a link to a page in a PDF edition opens that
  PDF in your PDF viewer, where the installer put the PDFs, and the note
  under the page names the document, the chapter and the section. A link
  from a model page to another bundled page opens it in the window. A
  page that is in no PDF shows its address on GitHub, which the app does
  not open.
- **Closing a page or the window while it works no longer risks ending
  the app** (SRelD K-44, audit 2026-12 CQ-01). Results › Overview, End
  of Life (lifetime and re-entry), Design Checks, Budgets, Plan and
  File › Export or Import Project had the fault already fixed in Run ›
  Thermal: their worker threads were Qt children of the page, so a page
  deleted while one ran stopped the process ("QThread: Destroyed while
  thread is still running"). Their workers now run to their end on
  their own, and a result that comes after the page is gone is dropped.
- **A test-process crash during the theme restore is found and fixed,
  for developers** (SRelD K-44, audit 2026-12 CQ-01). The test fixtures
  that put the app's style sheet back set it straight over the theme's,
  and Qt then read widgets that were already deleted. They now clear the
  sheet first, as the app always did (`theme.set_app_style_sheet`). No
  app behaviour changes.

- **Smaller interface fixes** (audit 2026-12 UX-13, UX-14, UX-15): the
  Dashboard after a run no longer offers Run again for a missing comms
  view; link buttons show the focus ring; the space-weather source reads
  "Bundled with the app" or "Your own file"; a bad epoch no longer shows
  Python's own error text.

### Security

- **The package build tools are pinned with hashes** (BLD-06, BLD-07):
  `build_wheel.sh` and `build_wheel.ps1` install `build` and `setuptools`
  from `packaging/constraints-build-hashes.txt` with `--require-hashes`
  and build without isolation, so no unpinned tool is fetched.
- **Every GitHub Action the project's workflows use is pinned to a commit**
  (BLD-09), and Dependabot proposes updates weekly. Two actions used only
  by upstream Basilisk's disabled workflow are not pinned.
- **The installer build retries its downloads** and a failed step prints
  its exit status and error output (BLD-08).
- **Adding cases to a Monte Carlo batch no longer loads the batch's
  pickle files** (audit 2026-12 BLD-01). `monte-carlo --add-cases`
  loaded the `run<N>.data` and message files of the batch folder. These
  are pickle files, and a batch folder from someone else could run code
  with your rights. Now the batch's cases come from its pickle-free
  summary, and only the files of the new cases are read. A batch without
  a summary that holds its cases (such as a batch from an older version)
  is refused with status 1. If the added cases cannot be read or moved
  into the batch, the batch stays as it was. The added cases' message
  files go beside the batch's, as `<name>.added-<first case>.data`, and
  `archive.provenance.json` lists them. Security analysis S-04 and the
  manual say which files of a batch are safe to receive.

### Who should update

- **Everyone who uses 2.24.0:** this release corrects event and pass
  times, warns about runs and inputs that are not valid, and fixes a
  freeze on Re-run during a run and a crash when a page closes while it
  works. Check results
  that you made with 2.24.0 against the list above, mainly contact
  time, eclipse time and pass times.
- **Users of scripts that read the app's output:** `run` exits with
  status 6 for a run whose results are affected, `validate` with status
  5 for an initial state that cannot be flown, and a missing scenario
  file stops `gui` with status 1. Exported CSV files start with `#`
  comment lines.
- **Compatibility:** files are saved at schema version 10, which 2.24.0
  does not open. 2.26.0 opens files of every older version, and a file
  you only open is not changed. The 47 templates' golden outputs
  changed with the fixes listed above.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.26.0_amd64.deb` replaces 2.24.0; on Windows, run
  the 2.26.0 setup over 2.24.0. The installers no longer carry data
  whose licence does not clearly allow redistribution; the app fetches
  it on its first start. Check each file against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **Firmware in the loop is not finished.** Settings › Firmware finds
  and tests a C compiler, but nothing builds or runs your firmware yet.
- **Two audit findings are fixed in part.** Some import cycles are left
  (CQ-04) and some GUI tests still call handlers directly (CQ-10); a
  test lets each list only shrink. These do not change what the app
  does.
- **The coarse sun sensors and the thermal sensor read the eclipse of
  the step before.** Their output differs only in the one step at a
  shadow entry or exit (decision SIM6-1).
- **Not yet done from the audit's decisions:** a signature (HMAC) on
  Monte Carlo batches (BLD-01) and an element frame on the central
  body's equator (SIM-07).

## 2.25.0 (2026-12-11)

SpaceMissionStudio 2.25.0 completes See the pipeline: you can now see
how the app builds the Basilisk simulation of your scenario. Run ›
Pipeline lists the modules in the order that they run, with their
spacecraft, task and rate. It also draws them as a graph with their
connections. Click a module to see its parameters as built and where
each value comes from. Its model page is one click away. The page builds
the scenario before you run it, and `spacemissionstudio pipeline`
prints the same record from the command line.

The User Manual has a new structure, tasks first, in 18 chapters, and
opens in a redesigned Help window. The Inspector shows which module
attributes a field sets, and Explain ends with how the simulation runs.
"Configured by" in the Calculation panel now comes from the build
itself. The installers carry the 22 PDF editions. No computed value
changes. The scenario file stays at schema version 9, so 2.24.0 and
2.25.0 open each other's files.

### Added

- **See the simulation's pipeline from the command line** (TR-R2-12).
  `spacemissionstudio pipeline scenario.json` builds the scenario
  without a run and prints its modules in the order that they run, each
  with its spacecraft, device, class, task, rate and priority, then the
  connections and the inputs without a source module. `--format json`
  gives the record with the build journal, and `--format dot` a
  Graphviz graph. `run --out-dir` now also writes `pipeline.json`, and
  the Log shows a one-line summary of each build. No computed value
  changes.
- **See the simulation's pipeline in the app** (TR-R2-13). Run ›
  **Pipeline** lists the modules of the last run in the order that they
  run, each with its spacecraft, class, tag, task, rate and priority.
  Click a heading to sort, and type in the filter to keep the modules of
  one spacecraft, class or task. The page shows the same record as
  `spacemissionstudio pipeline` and `pipeline.json`.
- **See the simulation's pipeline as a graph** (TR-R2-14). Run ›
  Pipeline › **Graph** draws the modules of the last run with one lane
  per task, in the order that they run, and a line for each connection.
  Point at a line to see its messages. Click a module to show its
  connections. Ctrl+wheel zooms and Ctrl+0 fits the graph. The graph
  follows the light and dark themes.
- **Large constellations in the pipeline** (TR-R2-15). Run › Pipeline ›
  Graph groups the modules by spacecraft. Choose a spacecraft to see its
  modules with the shared ones. Above 300 modules the graph shows one
  spacecraft at a time. The table and the graph stay responsive with
  1000 spacecraft.
- **Inspect a module of the pipeline** (TR-R2-16). Click a module in Run
  › Pipeline (table or graph) to see its details, its parameters as
  built with the source of each, its messages and what they connect to,
  and Open model page for the model page that describes it.
- **See the pipeline before you run** (TR-R2-17). Run › Pipeline now
  builds the scenario without running it and lists its modules,
  connections and parameters as built, before the first run and after
  each change. A line under the page's controls says whether you see
  the scenario before a run or the last run; Cancel stops a build.
- **Explain shows how the simulation runs** (TR-R2-18). Explain
  (Overview) ends with a Simulation section: the integrator, step,
  tolerances, recording interval and seed; the tasks and the modules of
  each spacecraft from the last run's `pipeline.json` record, the same
  as `spacemissionstudio pipeline`; and a "Not modelled" list of the
  gravity terms, forces and torques that the scenario switches off.
- **The Inspector shows which module attributes use the focused field:**
  a "Used by" table with the module, the attribute, its unit, the fields
  that set it and the templates whose build sets it (slice TR-R2-20,
  decision TR-102).

### Changed

- **Help › User Manual is redesigned:** the contents and a search across
  the manual at the left, one chapter at a time in a centred reading
  column, Back and Forward (Alt+Left, Alt+Right), Find in page (Ctrl+F)
  and links to the next chapter. Text, tables, lists and code follow the
  app's type and colours in both themes, and screenshots fit the column
  and open at full size on a click. The model pages use the same window.
- **The User Manual has a new structure** (**Help**, `F1`; decision
  DOC-50). It has 18 chapters. The tasks come first: install, first
  run, the window, build, run, read and check the results, save, 3D
  view, Monte Carlo. Then come the detail of each scenario page and
  analysis, the glossary and the online documents. Each chapter is one
  page of one subject, with short sections; lists have two levels at
  most. The texts of the app that name a part of the manual name the
  new chapters.
- **The pipeline of a run is documented** (TR-R2-22). The model page of
  the run has "The pipeline": the order of the modules, the build
  journal, `pipeline.json`. Explain's page has its Simulation section.
  The how-to "See the pipeline" gives the steps for **Run › Pipeline**,
  the module inspector, **Used by** and `spacemissionstudio pipeline`.
  The User Manual shows the pipeline in chapters 4, 6, 7 and 8.
- **The PDF editions come with the installers, not as release files**
  (decision PDF-29). The .deb installs the 22 PDFs in
  `/usr/share/doc/spacemissionstudio/pdf/`, the Windows setup in its
  `docs` folder with a Start Menu shortcut, and Help › PDF Documents
  opens that folder. A release has 11 files again; the release workflow
  checks that each installer holds every PDF, byte for byte.
- **"Configured by" of a series comes from the build journal**
  (TR-R2-21). The Calculation panel and `trace.json` now list the
  scenario fields and parameters that the build really set on the module
  that writes the series (with its gravity bodies and task), not a table
  per series family. Some lists are longer (the hub's mass with the
  propellant, each controller field) and some are shorter (the
  navigation module names only its errors; drag and SRP flags are on
  their effectors). The app, `spacemissionstudio run` and `api.run`
  build with the journal; no computed value changes. The journal now
  records `dynamics.shadowing_bodies` on each eclipse module. Fixed on
  the way: with the journal on, a run's provenance listed wheel and
  thruster factory switches as defaults it used.
- **The field-usage map** (TR-R2-19, for developers).
  `scripts/build_field_usage.py` builds each template with the build
  journal and writes `schema/field_usage.json`: for each scenario field,
  the module attributes it sets (class, attribute, unit, the fields it
  sets them with, and the templates). `schema.fields.used_by` reads it
  for the Inspector. A test keeps the file current. No computed value
  changes.
- **The build journal records the environment and the forces**
  (TR-R2-05, for developers). SPICE and its kernels, the mid-step
  orientation, the eclipse, wind, space-weather and atmosphere models,
  the WMM magnetic field, and the drag and SRP effectors are now in the
  journal, each with its source and unit. A message link reads
  `<tag>.<message>`; a spacecraft added to a shared model is the input
  with its index. No computed value changes.
- **The build journal records power, data handling and links**
  (TR-R2-06, for developers). The solar panels, bus load, battery,
  flexible arrays and their degradation, the instruments, storage and
  transmitter, the data ledger, the link gate and the ground stations
  are now in the journal, each with its source and unit. A load keeps
  Basilisk's sign (negative W). No computed value changes.
- **The build journal records the flight software** (TR-R2-07, for
  developers). The navigation, the guidance of each mode, mrpFeedback
  with its gains as applied, the wheel and thruster mapping and
  momentum management are now in the journal, each with its source and
  unit. A default gain names the formula and the inertia it comes from.
  No computed value changes.
- **The build journal records sensors, actuators and orbit control**
  (TR-R2-08, for developers). Each sensor's noise, bias, limits and
  faults, each wheel, thruster and torque rod, the fuel tank, and the
  gains, targets and deadbands of the station-keeping, GEO, phasing,
  formation and ROE controllers are now in the journal, each with its
  source and unit. Each random model's seed names where it comes from.
  No computed value changes.
- **The build journal is complete** (TR-R2-09, for developers). Each
  attribute that a template's build sets now has a journal entry: 3311
  of 3311 in the 46 templates that build, up from 83.4 %. This adds
  optical navigation, the link gate, the ROE configuration, the
  disturbance recorder, SPICE's data path, the gravity bodies' names and
  the record intervals. A slow test reports the share per template and
  keeps it at 100 %. No computed value changes.
- **A crashed test process says why, for developers** (SRelD K-44,
  audit 2026-12 CQ-01). When Qt ends a test process with a fatal error,
  its message and every thread's Python stack are kept, and the test
  run's summary prints each crashed worker's exit code, its last tests
  and that file, so the CI log names the cause. On Windows, ProcDump
  keeps a dump of a crashed test process and CI prints its native
  stacks; the Windows job fails if a deliberate crash leaves no dump. A
  nightly workflow runs the tests that crashed many times on Windows and
  Linux (`--repeat N`). No app behaviour changes.
- **Timing tests run alone in CI, for developers** (audit 2026-12
  CQ-07). The tests that hold an action to a time limit carry the
  marker `timing` and run in one process after the parallel suite, so
  another test worker cannot hold the processor during a measurement.
  The limits are unchanged.

### Fixed

- **Closing Run › Thermal while it draws, solves or runs a study no
  longer ends the app** (SRelD K-44, audit 2026-12 CQ-01). The page's
  worker threads were its Qt children: when the page was deleted while
  one ran (a closed window, a theme switch that asked for new pictures
  just before), Qt stopped the process with "QThread: Destroyed while
  thread '' is still running". Seen on the Windows test runner. The
  workers now run to their end on their own, and a result that comes
  after the page is gone is dropped.
- **Closing a window or dialog while it works in the background no longer
  risks ending the app** (SRelD K-44, audit 2026-12 CQ-01). The same
  fault as Run › Thermal's was in the run history, the FSW workbench's
  export, the 3D View's scene builders, the data panel, the operations
  editor's target reader, the IDM import dialog, the scenario explainer
  and the startup download dialog. Their workers now run to their end on
  their own too.

### Who should update

- **Users who want to see a run's simulation:** Run › Pipeline and
  its module inspector show the modules, their settings and the source
  of each. The Inspector's **Used by** table shows the
  module attributes that a field sets. Explain's Simulation section
  shows the integrator, the tasks and the modules. The how-to "See the pipeline" gives the steps.
- **Users of the command line:** `spacemissionstudio pipeline
  scenario.json` prints the pipeline as text, JSON or a Graphviz graph,
  and `run --out-dir` also writes `pipeline.json`.
- **Readers of the manual:** the User Manual's chapters changed. A
  bookmark or a note that names a section number of 2.24.0 may now
  point to another chapter.
- **Compatibility:** the scenario file stays at schema version 9 and a
  spacecraft's budgets section at its own version 3. 2.24.0 and 2.25.0
  open each other's files. The 47 templates and their stored outputs
  are unchanged, byte for byte.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.25.0_amd64.deb` replaces 2.24.0; on Windows, run
  the 2.25.0 setup over 2.24.0. Check each against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`. The PDF
  editions are in the installation (Help › PDF Documents), not on the
  release page.

### Known limits

- **A saved run does not keep its pipeline yet.** Run › Pipeline shows
  the last run of the session or the scenario as built; a run opened
  from History does not change the page. The run folder of the command
  line keeps `pipeline.json`.
- **A Monte Carlo case and a long run keep no build journal.** Their
  pipeline has no parameters as built, and the module inspector says
  where to find them. A run longer than 90 days keeps the pipeline of
  its first segment.
- **Basilisk's connection graph can differ between two reads.** For
  template 06, the first call of Basilisk's `GetMessageConnectionGraph`
  in a process lists the eclipse model's input `positionInMsgs[0]`, and
  each later call leaves it out. The app reads the graph once per run.
- **The deep trace covers one plain run.** It traces a series that a
  Basilisk module writes. A series computed after the run, a Mission
  Sequence and a Monte Carlo case are refused with the reason, and in a
  run longer than 90 days only samples of the first segment can be
  traced.
- **Latin hypercube sampling covers the one-number dispersions.** The
  others, such as the centre of mass or the error of each thruster,
  wheel or burn, are still drawn at random. You cannot add cases to a
  Latin hypercube batch, and a requirement's bound still treats the
  runs as independent draws.
- **The pointing budget measures one run at a time.** It does not yet
  give the errors over a Monte Carlo batch.
- **A project file does not carry the installed reference data or your
  Settings.** It records the SHA-256 of the reference data, and the
  import tells you when yours differ.
- **The bundled space weather is not refreshed.** 2.25.0 carries the
  file of 2.23.0, with observations to 2026-12-07. Fetch the current
  file before a drag study: Settings › Reference data › Reference
  Data..., or `spacemissionstudio spaceweather-download`.
- **Basilisk's own pull request checks are turned off** (decision
  CI-2). When they last ran, the framework test
  `LambertInputValidation.RejectsCollinearityBeforeLambdaAndTimeScaling`
  failed on Windows with the MSVC 19.52 compiler. It belongs to the
  framework, which SpaceMissionStudio never changes, and the installers
  carry Basilisk 2.12.0 from PyPI.
- **A crashed test worker on CI leaves no native stack yet.** These rare
  crashes, on Linux and Windows, were never reported from use of the
  app.
- **pillow stays at 12.2.0,** the highest the qualified Basilisk allows;
  its accepted advisories are listed, with the reason, in
  `packaging/audit-exceptions.txt`.
- **The PDF editions match this release.** Between releases, the
  Markdown files are the current text.

### Fixed

- **Run › Plan says when the plan is older than the scenario** (audit
  2026-12 HF-02, the part left open). After a change to the scenario, a
  bar above the plan says it was made for an earlier version, with
  **Plan** to plan again; **Save plan...** and **Export...** are off
  until then. Undo back, and the bar goes. Lock, Unlock, a move or a
  delete on the page does not make the plan old. A plan opened from a
  file has no bar.
- **A view of a run in its own window has the run's banners** (HF-05,
  the part left open). The 3D View, the 2D map and Run › Thermal in
  their own window showed an older run, or a run done with problems,
  with no banner. Each such window now has both banners at its top,
  whatever the main window shows.
- **The CSV files of Export all say their time scale, epoch and frame**
  (HF-15, the part left open). The CSV files that Results › Plots ›
  Export all writes beside the images now start with the same `#` lines
  as those of Export CSV. No number changes.
- **An analysis is no longer shown as current after the design changed**
  (audit 2026-12, HF-02). End of Life, its re-entry casualty estimate,
  Design Checks and the propellant budget compute when you ask and kept
  their result after the scenario changed: a lowered orbit still showed
  "5-year rule: not met, 25-year guideline: met". These pages now show
  a bar "Computed for an earlier version of the scenario" with the button
  that computes again, the rules read "not current", and Export, Save or
  Copy is off until the result is current. Undo back to the scenario it
  was computed for, and the bar goes. Design Checks, the re-entry
  estimate and the copied budget now record the scenario that they were
  computed for in their provenance, not the one in the editor.
- **A typed number is no longer stored as another number** (HF-03).
  197.59 typed into the inclination (0 to 180 deg) was stored as 19.0,
  with no mark. The field now keeps and shows the typed value, marks it
  with its range, and **Problems** lists it as an error, so the scenario
  does not run until you correct it.
- **"6,928" is no longer read as 6.928** (HF-04, decision of the owner).
  A comma between one to three digits and exactly three more can be a
  thousands separator or a decimal comma. The number fields now do not
  read such a value: they show it, keep the value from before and name
  both readings. Other commas stay decimal signs. The robustness fields
  of the Plan page and the SIL run dialog now read a point on every
  system, as all other fields do (HF-O4).

## 2.24.0 (2026-12-09)

SpaceMissionStudio 2.24.0 lays the engine base for the next step of the
transparency plan, See the pipeline. It is a release for developers:
the app looks and works as in 2.23.0, and no result, file or command
changes. Inside the engine, the model of a run's pipeline now knows each
Basilisk module's class, rate, inputs, spacecraft and device. A build
journal, off by default, records where each value of the dynamics and
the gravity comes from. A reader gives a module's settings and a
message's contents as plain data, with the C types and units of
Basilisk's headers.

These parts are the base of the Run › Pipeline page, the
`spacemissionstudio pipeline` command and the module inspector, which
later releases add. The scenario file stays at schema version 9, so
2.23.0 and 2.24.0 open each other's files. The 47 templates and their
golden outputs are unchanged.

### Changed

- **The pipeline model knows more about each module** (TR-R2-01, for
  developers). `engine/pipeline.py` now keeps each module's Python
  class, its rate, the priorities of its process and task, its input
  messages, and the payload type of each message. Each connection keeps
  its payload type, and the linked inputs that no module writes are
  listed. `pipeline.in_order` gives the modules in execution order.
  This is the base of release R2's Run › Pipeline page; nothing that
  you see changes yet.
- **Each module has its spacecraft and device** (TR-R2-02, for
  developers). `pipeline.with_owners` adds to each module the spacecraft
  and the device that its tag names (`sat-1` is the hub, `sat-1_css-1` a
  sensor, `sat-1Drag` the drag model), marks flight software, and lists
  the environment, ephemeris and ground-station modules as shared.
  `pipeline.by_spacecraft` groups them. All 847 modules of the templates
  that build have an owner or are shared.
- **Build journal: the recorder** (TR-R2-03, for developers). The new
  `engine/build_journal.py` keeps each attribute that the build sets on
  a Basilisk module: tag, class, attribute, value, source (field,
  parameter, engine default, Basilisk default), field path or parameter
  name, and unit. `SimulationService(journal=True)` holds it in
  `service.journal`. It is off by default; a `record` call then costs
  about 70 ns and keeps nothing. The build records no values yet.
- **A general reader for module attributes and message payloads**
  (TR-R2-10, for developers). `pipeline.read_attributes` and
  `pipeline.read_payload` give a module's attributes and a message's
  payload as plain data: numbers, flags, text and lists, nested objects
  as fields, and the `repr` with a note for an uncommon type. The read
  does not change the simulation: an unlinked message is not read. This
  is the base of release R2's module inspector.
- **The build journal records the dynamics and the gravity** (TR-R2-04,
  for developers). With `SimulationService(..., journal=True)` the build
  records each hub attribute (mass, inertia, centre of mass, initial
  state and attitude), the integrator, its tolerances and step, each
  gravity body (`gravBody.<name>`: mu, radius, central body) and the
  spherical-harmonics field, with the scenario field or parameter that
  gives each value. Results do not change.
- **The reader gives the C types and units of the headers** (TR-R2-11,
  for developers). `pipeline.read_attributes` and `read_payload` add
  `c_type`, `unit` and `doc` to each entry, from Basilisk's vendored C
  headers (25 payloads, 15 flight software configurations), in the
  order of the header. Other objects keep their order and give "".

### Who should update

- **Developers who build on the engine:** the pipeline model
  (`engine/pipeline.py`), the build journal (`engine/build_journal.py`)
  and the reader are the base of release R2. `docs/DECISIONS.md`,
  decisions TR-86 to TR-91, gives their rules.
- **Users of the app:** nothing that you see or compute changes. Update
  to stay on the current version; there is no other reason.
- **Compatibility:** the scenario file stays at schema version 9 and a
  spacecraft's budgets section at its own version 3. 2.23.0 and 2.24.0
  open each other's files. The 47 templates and their stored outputs
  are unchanged, byte for byte.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.24.0_amd64.deb` replaces 2.23.0; on Windows, run
  the 2.24.0 setup over 2.23.0. Check each against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **You cannot see the pipeline yet.** The pipeline model, the journal
  and the reader have no page, command or file of their own. Run ›
  Pipeline, the `spacemissionstudio pipeline` command and the module
  inspector come in later releases of R2.
- **The build journal covers the dynamics and the gravity only.** The
  environment, the forces, power, data and communication, the flight
  software, the sensors and the actuators follow. The segments of a run
  longer than 90 days and the Monte Carlo dispersions are not in the
  journal yet. The hub's state has no units in the reader yet, because
  its payload is not in the vendored headers.
- **Basilisk's connection graph can differ between two reads.** For
  template 06, the first call of Basilisk's `GetMessageConnectionGraph`
  lists the eclipse model's input `positionInMsgs[0]`, and each later
  call leaves it out. The app reads the graph once per run.
- **The deep trace covers one plain run.** It traces a series that a
  Basilisk module writes. A series computed after the run, a Mission
  Sequence and a Monte Carlo case are refused with the reason, and in a
  run longer than 90 days only samples of the first segment can be
  traced.
- **Latin hypercube sampling covers the one-number dispersions.** The
  others, such as the centre of mass or the error of each thruster,
  wheel or burn, are still drawn at random. You cannot add cases to a
  Latin hypercube batch, and a requirement's bound still treats the
  runs as independent draws.
- **The pointing budget measures one run at a time.** It does not yet
  give the errors over a Monte Carlo batch.
- **A project file does not carry the installed reference data or your
  Settings.** It records the SHA-256 of the reference data, and the
  import tells you when yours differ.
- **One CI check of the Basilisk framework is still red on Windows,** as
  in 2.23.0. The framework test
  `LambertInputValidation.RejectsCollinearityBeforeLambdaAndTimeScaling`
  fails in the "Windows (MAX Python)" job with the MSVC 19.52 compiler.
  It belongs to the framework, which SpaceMissionStudio never changes,
  and the installers carry Basilisk 2.12.0 from PyPI.
- **A crashed test worker on Windows CI leaves no dump yet.** Each test
  process now writes the order of its tests and faulthandler's output
  to files of its own. Windows Error Reporting wrote no dump on GitHub's
  hosted runner, so the native cause of these rare crashes is still
  open. They were never reported from use of the app.
- **pillow stays at 12.2.0,** the highest the qualified Basilisk allows;
  its accepted advisories are listed, with the reason, in
  `packaging/audit-exceptions.txt`.
- **The PDF editions match this release.** Between releases, the
  Markdown files are the current text.

## 2.23.0 (2026-12-08)

SpaceMissionStudio 2.23.0 completes "Trace every number": every figure
the app computes can now tell you how it was computed. The design
checks, the model analyses, the re-entry estimate, the operations
plan's resources, the Budgets area, the thermal summary, the Monte
Carlo statistics and the tiles of Scenario › Overview all answer **How
was this computed?** with the formula, the inputs and where each input
came from, down to the run, the field or the sample. From a Monte Carlo
statistic you can go straight to the run behind it.

It also fixes a crash: the app no longer stops when the Exports page
goes away while a calculation report is being written. A long message
in the status bar is no longer cut off at its first entry. The bundled space
weather is current again. The scenario file stays at schema version 9,
so 2.22.0 opens every file that 2.23.0 saves.

### Added

- **Monte Carlo statistics explain themselves** (TR-R1b-11). Each
  statistic of a batch (the number of runs, the minimum, every
  percentile, the maximum) and each 1-sigma spread now has a trace. It
  lists the value of every run that counted, each one linked to the
  run's `run<N>.json` with its drawn values and seeds, and it names by
  number the runs that were left out: those without the outcome and
  those that failed. A percentile also shows which percentile and which
  method the batch used, so you can redo the number by hand.
- **From a Monte Carlo statistic to the run behind it** (TR-R1b-12).
  On Results › Monte Carlo, **How was this computed?** now works on
  every cell of the Statistics tab and on the spread and extreme tiles.
  In the Trace panel, **Go to** on one of the runs takes you to its row
  on the Runs tab, picked, so you see what it drew and **Run This Case**
  is one click away; the status bar names its `run<N>.json`. A batch
  of many runs lists the first 100 in the panel and says how many more
  there are; Copy, Copy JSON and Export... still hold every run.
- **Explain's tiles show their working** (TR-R1b-13). On Scenario ›
  Overview, every tile now answers **How was this computed?**: the
  number of spacecraft, how long the run lasts (also when a Mission
  Sequence decides it), the gravity model, and for a single spacecraft
  its inclination, its altitude and why its orbit is or is not called
  Sun-synchronous. The altitude trace makes clear that it is the
  semi-major axis minus the equatorial radius, and each input links
  back to the field it comes from.
- **The deep trace on an attitude control loop, and the how-to**
  (TR-R1b-17). The deep trace is now tested on the ADCS template too:
  its control torque, run again to one sample, agrees exactly and shows
  the guidance error and the wheel speeds that produced it. The how-to
  page "Trace a number" and the User Manual now explain **Trace inputs
  at this time**, Monte Carlo statistics and the overview's tiles.
- **The design checks explain their figures** (TR-R1b-07). On Run ›
  Design checks, every figure now opens its calculation with **How was
  this computed?** (right-click, or `Ctrl+Shift+I` on the current cell):
  how much of a field of view or a plume cone is blocked, counted in
  rays, with its standard error and each part's share; each thruster's
  torque at the beginning and end of life and how far its arm moves; the
  matrix's rank; how far a part sticks out of the launcher envelope, and
  the launcher's mass and centre of mass. The mass budget under the
  table opens its own traces. Each input points at the field, the
  constant or the figure it came from.
- **The model analyses explain their figures** (TR-R1b-08). On Results
  › Model Analyses, each figure opens its calculation too: a torque's
  largest and mean magnitude, its orbit average and its analytical worst
  case; the momentum the disturbances build up about each axis and what
  the wheels hold; and every figure of the blinding, obstruction,
  shading, exposure and brightness tables. Each trace names the series
  of the run it was read from, down to the sample where one sample
  decides it, so **Go to** opens that plot at that point.
- **The re-entry estimate explains its figures** (TR-R1b-09). In End of
  Life › Re-entry casualty, a fragment's fate, its casualty area in
  either bound, the two totals, the risk and the verdict each open their
  calculation. A fragment that demises shows the heat it had stored
  against the heat it needed to melt; one that lands shows how much of it
  melted, its impact energy and whether that energy counts.
- **The operations plan explains its resource figures** (TR-R1b-10).
  Run › Plan has a new table, **Resources over the horizon**: per
  spacecraft, the activities, the contacts and their total time, the
  lowest state of charge, the most memory used, and the data lost and
  downlinked, as the plan report's summary gives them. Each of those,
  and the state of charge, memory and time to the next activity in the
  status at the time cursor, opens its calculation. A plan opened from
  its file gets the same traces.
- **Ask the Budgets area how it got its numbers** (TR-R1b-04).
  Right-click a figure on the Power, Mass or Pointing page, or select it
  and press `Ctrl+Shift+I`, and choose **How was this computed?**: the
  Calculation panel opens the trace of that very cell, whether it is a
  bus's source power, a line's growth allowance or a requirement's
  margin. The mass totals under the table answer too. The data totals
  of a run now carry stable ids in their traces as well.
- **The thermal summary explains itself** (TR-R1b-05). For every case
  of a thermal analysis, each node's lowest, highest and mean
  temperature, its cold and hot margins and whether it stayed within
  its limits now carry a trace, as do its orbit-average heat flows,
  each heater's duty, energy, orbit-average and sized power, and each
  radiator's emitted, absorbed and rejected heat. An extreme points at
  the very sample of the solve where it happened.
- **Ask the Thermal page how it got its numbers** (TR-R1b-06).
  Right-click a cell of the Summary, the Heat flows, or the Heaters and
  radiators tables, or select it and press `Ctrl+Shift+I`, and choose
  **How was this computed?**: the Calculation panel opens that value's
  trace for its case. A cell with an input, such as an operating range
  or a heater's power, opens the row's main figure, whose trace names
  the input and its field.

### Changed

- **The bundled space weather is current again.** It is CelesTrak's
  file of 2026-12-08, with observations to 2026-12-07 and the daily
  forecast to 2027-01-21. CelesTrak revised its values from 2026-10-28,
  so drag on dates from then to the end of April 2027 can change a
  little. The golden outputs of the 47 templates do not change.

### Fixed

- **No crash when the Exports page goes while a calculation report
  ends.** Reports › Exports › **Calculation report...** writes the
  report in a background thread that belonged to the page. When the
  page was deleted while that thread was still running, for example
  when the window closed during a report or just as one ended, the
  whole app stopped at once. Now the thread no longer belongs to the
  page: it finishes on its own, and closing the window waits for a
  report being written. CI showed the crash as a test process that
  stopped.
- **A long message in the status bar is no longer cut off at its
  first entry.** A message with a path is shortened in the middle so
  its file name stays in view. When the status bar showed several
  entries, for example "Reference data: ... need attention" and Earth
  orientation, the message still ran up to 20 px under the first entry.
  The thin rules between the entries are wider than they ask for, and
  the room is now measured with their real width.

### Who should update

- **Anyone who has to explain a number:** every figure now has its
  calculation, on the analysis pages, in the Budgets area, on the
  Thermal page, on the Monte Carlo page and on the overview's tiles.
- **Anyone who writes calculation reports:** closing the window or the
  Exports page while a report is written no longer stops the app.
- **Anyone who studies drag:** the bundled space weather has CelesTrak's
  values to 2026-12-07.
- **Compatibility:** the scenario file stays at schema version 9 and a
  spacecraft's budgets section at its own version 3. 2.22.0 and 2.23.0
  open each other's files. The 47 templates and their stored outputs
  are unchanged, byte for byte.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.23.0_amd64.deb` replaces 2.22.0; on Windows, run
  the 2.23.0 setup over 2.22.0. Check each against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **The deep trace covers one plain run.** It traces a series that a
  Basilisk module writes. A series computed after the run, a Mission
  Sequence and a Monte Carlo case are refused with the reason, and in a
  run longer than 90 days only samples of the first segment can be
  traced.
- **A trace explains one figure.** You cannot yet see the whole
  pipeline of a run: which Basilisk modules ran, with which messages
  and task rates. That is the next step of the transparency plan.
- **Latin hypercube sampling covers the one-number dispersions.** The
  others, such as the centre of mass or the error of each thruster,
  wheel or burn, are still drawn at random. You cannot add cases to a
  Latin hypercube batch, and a requirement's bound still treats the
  runs as independent draws.
- **The pointing budget measures one run at a time.** It does not yet
  give the errors over a Monte Carlo batch.
- **A project file does not carry the installed reference data or your
  Settings.** It records the SHA-256 of the reference data, and the
  import tells you when yours differ.
- **One CI check of the Basilisk framework is still red on Windows,** as
  in 2.22.0. The framework test
  `LambertInputValidation.RejectsCollinearityBeforeLambdaAndTimeScaling`
  fails in the "Windows (MAX Python)" job with the MSVC 19.52 compiler.
  It belongs to the framework, which SpaceMissionStudio never changes,
  and the installers carry Basilisk 2.12.0 from PyPI.
- **pillow stays at 12.2.0,** the highest the qualified Basilisk allows;
  its accepted advisories are listed, with the reason, in
  `packaging/audit-exceptions.txt`.
- **The PDF editions match this release.** Between releases, the
  Markdown files are the current text.

## 2.22.0 (2026-12-08)

SpaceMissionStudio 2.22.0 makes Monte Carlo batches much closer to a
real mission. Burns can miss in size and direction, thrusters can be
stronger, weaker or crooked, reaction wheels get friction and a torque
bias, and the propellant load and the centre of mass can vary. You can
turn any recorded series into an outcome of your own and put a
requirement on it, grow a batch case by case until a requirement is
shown met, spread the draws over a Latin hypercube so that a small batch
covers each range evenly, and see percentile envelopes of a thermal or
operations batch over time.

The traces reach further, too. The mass, power and pointing budgets
explain every figure, and the Inspector now tells you, for the field you
are on, its unit, default, range and help, and where its value came
from. Every run folder carries a `trace.json`, and a calculation report
for a whole run is one click away, as Markdown and as an offline HTML
page. For a series that a Basilisk module writes, **Trace inputs at this
time** runs the scenario again up to the sample and shows every message
that fed the module at that moment. The scenario file moves to schema
version 9: 2.22.0 opens every older file, but 2.21.0 and earlier cannot
open the files that 2.22.0 saves.

### Added

- **Deep trace: run it again up to one sample** (TR-R1b-14). For a
  series that a Basilisk module writes, `engine/deep_trace.py` rebuilds
  the run from the scenario as run and the recorded seeds. It records
  every message that feeds that module up to the sample's time, then
  checks the new sample (within 1e-6 of the series' scale). The hub's
  drag and solar-pressure effectors count as part of it, so the
  atmosphere and the Sun are inputs of a spacecraft's state. A series
  computed after the run, a Mission Sequence or a Monte Carlo case is
  refused with the reason.
- **Deep trace: every input message, field by field** (TR-R1b-15). The
  deep trace now reads each message that feeds the module, one field at
  a time. The drag template's atmosphere gives its density and
  temperature, and the Sun its position and name. A field of an unusual
  type shows as text, with a note saying so. In a run longer than 90
  days, only samples of the first segment can be traced; a later sample
  is refused with the reason, because each later segment starts from a
  carried state rather than from the scenario.
- **Trace inputs at this time** (TR-R1b-16). Open the trace of a
  recorded sample, for example with **Why this value?** on a point of a
  plot. A new button under "How the series was made" runs the scenario
  again up to that sample, in the background, with **Cancel** at hand.
  You see whether it gives the same sample and, field by field,
  every message that fed the module at that moment (**Copy JSON** and
  **Export...** include them).
- **The mass budget explains its figures** (TR-R1b-01). Every figure
  of a spacecraft's mass budget now carries its calculation trace: each
  line's growth allowance, in percent and in kilograms, and each total,
  from the basic dry mass to the launch mass and the headroom to the
  limit. A line's trace names the field its mass comes from; a total
  names the figures it adds up, and a line of unknown mass shows up in
  a note instead of quietly counting as zero.
- **The power budget explains its figures** (TR-R1b-02). In each system
  mode, every known figure of the static power budget now has its
  trace: an item's effective power and its power with the margin, each
  subsystem's sums, each bus's load through to the power its source
  must deliver, the mode's totals and the duty-cycle average. Each
  input points at the field of the `budgets` section it came from or at
  the figure it was built on. A figure that is unknown still says
  "unknown" and has no trace; the findings tell you what is missing.
- **The pointing error budget explains its figures** (TR-R1b-03). For
  each requirement, the share each contributor enters with, each term's
  mean and standard deviation, each axis's sums and the requirement's
  factor, mean, deviation, value, margin and status now carry their
  trace, in arcsec as the page shows them. A periodic contributor's
  share shows the window rule with its period and window; a correlated
  group shows its own sum before the root-sum-square.
- **Latin hypercube sampling in the Monte Carlo engine** (MC-C5a). A
  batch can now spread its one-number dispersions (dry mass,
  coefficients, density scale, propellant load) over a Latin hypercube
  instead of drawing them at random, so even a small batch covers each
  range evenly. Pick **Sampling › Latin hypercube** on the Monte Carlo
  page, or set `monte_carlo.sampling` to `latin_hypercube` (MC-C5b).
  Files without the setting keep random draws and their hash.
- **Percentile envelopes for thermal and operations batches** (MC-C4).
  Next to the mean and its band, Results › Monte Carlo now plots an
  envelope for each node or profile: the runs' P1, P5, P50, P95 and P99
  at every step (whatever percentiles the batch shows). It tells you at
  a glance how the hottest five percent of runs evolve over an orbit.
- **Grow a Monte Carlo batch, and watch it converge** (MC-C3).
  `monte-carlo SCENARIO --archive-dir DIR --add-cases 50` adds 50 cases
  to an existing batch. Each new case draws exactly what it would have
  drawn in one bigger batch, so you can start small and add runs until
  a requirement is shown met. The command also prints how each
  requirement's estimate and bound settle as cases are added, and how
  many runs it would take to show the requirement met.
- **Your own Monte Carlo outcomes** (MC-C2). `monte_carlo.outcomes`
  turns any recorded series of a spacecraft into a per-run number: its
  minimum, maximum, mean, final value, or the largest length of the
  vector. Name it, and it shows up in the Runs table and can carry a
  requirement, for example "the peak wheel speed stays under 600 rad/s".
  The Monte Carlo page has a **Custom outcomes** list to add, edit and
  remove them, and a requirement's Outcome list offers each one.
- **The propellant load and the centre of mass can vary in a Monte Carlo
  batch** (MC-C1d). `propellant_mass_kg` draws the fuel tank's starting
  load between empty and full, and `center_of_mass_b_m` moves the hub's
  centre of mass around its configured place. A new propellant
  dispersion starts at the tank's own load, so it never empties the tank
  by surprise.
- **Reaction wheels get friction and a torque bias in a Monte Carlo
  batch** (MC-C1c). `wheel_coulomb_friction` sets each wheel's Coulomb
  friction and `wheel_torque_bias` adds a steady torque to each wheel's
  command, every wheel with its own draw. The flight software never sees
  the bias; the wheels feel it and still respect their torque limit.
- **Thrusters can be stronger, weaker or crooked in a Monte Carlo
  batch** (MC-C1b). `thruster_force_error` and `thruster_misalignment`
  give each thruster of a spacecraft its own error, once per run. The
  force error scales the thrust and the propellant flow together, and the
  flight software keeps flying on the nominal values, as it would in
  orbit. The Runs table has a column per thruster.
- **Burns can miss in a Monte Carlo batch** (MC-C1a). Two new
  dispersions, `burn_magnitude_error` (a percentage of the commanded
  delta-V) and `burn_direction_error` (a pointing error in degrees), give
  every maneuver and Lambert transfer of a spacecraft its own execution
  error, drawn afresh for each burn the run flies, loops included. The
  Runs table lists each burn's error, the batch seed reproduces them,
  and Run This Case flies a case with exactly the errors it had. The
  scenario file moves to schema version 9; older files open unchanged,
  and the templates change only in their version line.
- **Every form widget knows its field** (TR-R1a-18). The generic forms,
  that is the parameter rows of a device, of the pointing mode and of
  the control gains, and the form under a device list, now tag each
  widget with the scenario field it edits, such as
  `sensors[0].params.noise_std`. Nothing changes on screen yet: the
  Inspector reads these tags in the next steps, to show a field's unit,
  default, help and where its value came from. A test changes each
  tagged widget as you would and checks that the field it names is the
  one that changed.
- **The Scenario editor's forms know their fields too** (TR-R1a-19).
  Every widget on the scenario's pages that changes a value now carries
  the full path of that value, such as `spacecraft[0].orbit.raan_deg`,
  `ground_stations[1].min_elevation_deg` or
  `operations.requests[2].priority`. That covers the scenario and
  environment pages, the spacecraft and station forms (orbit, devices,
  pointing, power, links, navigation, thermal model, propellant budget,
  model analyses), Monte Carlo and Operations. The 3D model editor, the
  Budgets area and the mission sequence follow in a later step.
- **The Inspector explains the field you are on** (TR-R1a-20). Click
  into a value of a scenario form, say a spacecraft's dry mass, and the
  Inspector adds a sheet for that scenario field: its name as the file
  writes it, its value and default with the unit, the allowed values or
  range, the help text from the schema, and the page of the field
  reference that lists the record. A field outside the scenario still
  shows its label, value, range and tooltip as before.
- **The Inspector says where a value came from** (TR-R1a-21). Under the
  field's sheet, a Source sheet tells its story: whether it came from a
  preset, a CCSDS or IDM-CIC file or the scenario file, the last saved
  change to it (when, who, old and new value, and the reason), whether
  the app computed it (the Sun-synchronous inclination, for one) or you
  overrode a computed value, and which spacecraft or station it belongs
  to.
- **The Inspector follows the number you select** (TR-R1a-22). Select a
  card on a run's Overview, or any other number that can tell how it
  was computed, and the Inspector shows that calculation in short: the
  value with its unit, the equation and the inputs. Press
  `Ctrl+Shift+I` for the full trace in the Trace panel.
- **Every run folder says how its numbers were computed** (TR-R1a-23).
  `spacemissionstudio run --out-dir` now writes `trace.json` next to
  `provenance.json`: each headline figure with its full trace, what made
  every series (the Basilisk module, message and field, the task and
  the rate), and the equations used. Reproduction bundles and the app's
  saved runs hold it too, and a saved run reads its series' lineage back
  from it. Older run folders still open; where they lack the file, the
  lineage is worked out again from the series' names. ICD section
  5.3.3.11 describes the file and its JSON schema.
- **The app saves trace.json too** (TR-R1a-24). Results › Plots ›
  **Export all** now puts `trace.json` beside the plots, their CSV files
  and `provenance.json`, and the Exports page says so for Export all and
  the reproduction bundle. The app's saved runs keep it, so a run you
  open again from Run history shows the lineage it recorded.
- **A calculation report for a whole run** (TR-R1a-25). **Reports ›
  Exports › Calculation report...** writes the shown run's figures, each
  with its equation, inputs and where they came from, plus how every
  series was made, as `calculation_report.md` and an offline
  `calculation_report.html` you can open in any browser or attach to a
  review. `spacemissionstudio run --out-dir DIR --explain` writes the
  same two files into `DIR`.
- **The Calculation panel is now the Trace panel, and Help explains the
  whole chain** (TR-R1a-26). View › Calculation is now **View ›
  Trace**. Typing "why", "trace", "how computed", "equation", "source"
  or "provenance" in `Ctrl+K` finds **How was this computed?**. The new
  page **Help › How SpaceMissionStudio Computes** walks from the
  scenario through the build and the run to the results, with a link to
  the model page of each step.
- **A first nudge towards traces** (TR-R1a-27). The Mission guide on
  the Scenario page has a sixth step, **Trace**, which explains
  `Ctrl+Shift+I` and points at one number of the open scenario to try it
  on: its run length on Results › Overview. After your first run, one
  toast says "Click any number or plot point to see how it was computed
  (Ctrl+Shift+I)". It shows once per user; Settings › Appearance › Tips
  brings it back.
- **Documents for tracing a number** (TR-R1a-28). A new how-to, [Trace
  a number](docs/user-manual/trace-a-number.md), walks through tracing a
  figure, a plot point and a scenario field, and keeping a run's traces.
  The User Manual has a short "Trace a number" section, the
  feature-access page lists the Inspector's field and source sheets, the
  calculation report and `trace.json`, and the definition of done's
  walkthrough names the new ways in. Timing the walkthrough with five
  testers is now human action H14.
- **Every form now knows its fields** (TR-R1a-19b). The 3D model
  editor (parts, materials, equipment and mounts, stowed poses, the mass
  budget and the launcher), the Budgets area and the mission sequence
  editor now tag their widgets with the scenario field they edit, like
  the Scenario editor's forms already did. So the Inspector can explain
  a field wherever you edit it.

### Fixed

- **The Inspector beside Run › Thermal has its width at once.** When a
  thermal analysis has limit events, the Timeline shows its "Thermal
  limits" filter and its page becomes wider, also while it is hidden.
  The window took that width only when some other change came, at a
  random moment, so the Inspector got narrower later and the sweep
  table could scroll sideways until then. Now the window lays out on
  the next event.
- **A plot is drawn at its own height down to 160 px.** A plot view
  lower than 240 px got a 240 px picture drawn smaller, so its text was
  smaller than the theme's (Run › Thermal › Heat flows at 1000 x 640:
  229 px on Windows). Now each plot view, which is never lower than
  160 px, gets a picture of its own size.
- **A thermal sweep fits beside the Inspector on Windows too.** Each
  heading is now the node's name over "min" or "max" over "[°C]", so a
  column is as wide as the node's name. With "min [°C]" on one line,
  the table scrolled sideways at 1280 px with Windows' wider text.

### Who should update

- **Anyone who runs Monte Carlo batches:** burn execution errors,
  thruster force and misalignment errors, wheel friction and torque
  bias, the propellant load and the centre of mass are new dispersions.
  Custom outcomes, `monte-carlo --add-cases`, Latin hypercube sampling
  and the percentile envelopes help you show a requirement met with
  fewer runs.
- **Anyone who has to explain a number:** the mass, power and pointing
  budgets now trace every figure, the Inspector explains the field you
  are on and where its value came from, and Reports › Exports ›
  Calculation report... writes a report of a whole run for a review.
- **Anyone who checks a run against Basilisk itself:** **Trace inputs at
  this time** runs the scenario again up to a sample and lists every
  input message, field by field.
- **Anyone on Windows who uses Run › Thermal:** the page now has its
  width at once, its plots are drawn at their own height, and a sweep
  fits beside the Inspector.
- **Compatibility:** the scenario file moves to schema version 9. 2.22.0
  opens every file of 2.21.0 and earlier, but 2.21.0 and earlier refuse
  each file that 2.22.0 saves, by its version, so a team should update
  together. The 47 templates change only in their version line, and
  their stored outputs stay the same, byte for byte. A spacecraft's
  budgets section stays at its own version 3. The batch summary keeps
  format 1, and the project file's manifest stays at version 1.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.22.0_amd64.deb` replaces 2.21.0; on Windows, run
  the 2.22.0 setup over 2.21.0. Check each against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **Not every number has its trace yet.** The data budget, the thermal
  summary, the design checks, the model analyses, re-entry, the
  operations plan's resources and the Monte Carlo statistics are still
  to come in the next steps of "Trace every number".
- **The deep trace covers one plain run.** It traces a series that a
  Basilisk module writes. A series computed after the run, a Mission
  Sequence and a Monte Carlo case are refused with the reason, and in a
  run longer than 90 days only samples of the first segment can be
  traced.
- **Latin hypercube sampling covers the one-number dispersions.** The
  others, such as the centre of mass or the error of each thruster,
  wheel or burn, are still drawn at random. You cannot add cases to a
  Latin hypercube batch, and a requirement's bound still treats the
  runs as independent draws.
- **The pointing budget measures one run at a time.** It does not yet
  give the errors over a Monte Carlo batch.
- **A project file does not carry the installed reference data or your
  Settings.** It records the SHA-256 of the reference data, and the
  import tells you when yours differ.
- **The bundled space weather is 2.21.0's,** with observations to
  2026-12-06: CelesTrak did not answer when this release was prepared.
  Fetch the current file before a drag study (Settings › Reference
  data, or `spacemissionstudio spaceweather-download`).
- **One CI check of the Basilisk framework is still red on Windows,** as
  in 2.21.0. The framework test
  `LambertInputValidation.RejectsCollinearityBeforeLambdaAndTimeScaling`
  fails in the "Windows (MAX Python)" job with the MSVC 19.52 compiler.
  It belongs to the framework, which SpaceMissionStudio never changes,
  and the installers carry Basilisk 2.12.0 from PyPI.
- **pillow stays at 12.2.0,** the highest the qualified Basilisk allows;
  its accepted advisories are listed, with the reason, in
  `packaging/audit-exceptions.txt`.
- **The PDF editions match this release.** Between releases, the
  Markdown files are the current text.

## 2.21.0 (2026-12-08)

SpaceMissionStudio 2.21.0 lets you ask almost any number of a run how it
was computed. Click the small calculator on a card of the Overview,
right-click a figure on the Propellant budget, End of Life, the
Dashboard or the Timeline and choose **How was this computed?**, or ask
a point of a plot **Why this value?**. The Calculation panel now reads
like a sheet: the number, the equation with its model page in Help, and
each input with its value, unit and source. **Go to** takes you to the
field, constant or data file that a number came from, and **Export...**
saves the whole trace as a JSON file. A new test makes sure that no
number added later skips the explanation.

You can now hand a whole project to a colleague in one file: File ›
Export Project... packs the scenarios of a folder, every file they need
and their change history into a `.smsproj`, and File › Import
Project... checks every byte before it writes anything (on the command
line too, as `project export` and `project import`). The pointing
budget now puts the absolute, mean and relative errors that a run really
had beside the budget's values. Drag after CelesTrak's forecast follows
NASA MSFC's December 2026 prediction, so lifetimes grow by up to a few
days, and the bundled space weather is current again. The 22 PDF
editions of the documents are attached to the release from now on. The
scenario file stays at schema version 8, so 2.20.0 opens every file
that 2.21.0 saves.

### Added

- **The pointing budget measures the absolute error of a run**
  (PEB-C1). `engine.pointing_budget.measured_indices` reads the attitude
  error angle that a run records (the Mission Plan's executor or comms
  pointing) and gives each performance requirement its absolute error at
  the requirement's probability, with a margin against the limit, next
  to the budget's own value. The angle covers the whole error, so the
  measured value is an upper bound for one axis or a half-cone, and the
  note says so. A spacecraft that records no error series gets "not
  measured" rather than a made-up number.
- **The mean and relative errors of a run, too** (PEB-C2). The
  measured indices now include the mean error, taken over consecutive
  windows of the requirement's observation period, and the relative
  error, each sample against the mean of its window (the stability time
  when one is given). Only full windows count. The mean is an upper
  bound like the absolute error. The relative error is not: an error
  that only turns in direction does not show in the angle, and its note
  tells you so.
- **Measured pointing errors in the app and on the command line**
  (PEB-C3). Budgets › Pointing now has a "Measured from Run N" table
  under the result: after each run it puts the absolute, mean and
  relative errors the run really had beside the budget's values, with
  their margins and a status you can read without colour. On the command
  line, `budgets --pointing --run N` does the same for a saved run, as
  text or, with `--csv`, as CSV. This completes scope C of the pointing
  budget; the Monte Carlo view (scope D) comes later.
- **The PDF editions come with each release** (REL-PDF-01). The release
  workflow now attaches the 22 PDFs of `docs/pdf/` of the tagged commit
  to the GitHub release, with their checksums in `SHA256SUMS-linux` and
  a signed build provenance. The runner builds none of them: they are
  the files the release pull request rebuilt and checked. If one is
  missing, the release stops and attaches nothing.
- **The release check and notes know the PDF editions** (REL-PDF-02).
  `packaging/release_check.py` refuses a commit whose `docs/pdf/`
  lacks one of the 22 PDFs, or holds an empty one, and names them. The
  release notes list the PDFs in the downloads table. A release has 33
  files now; the release guide counts them.
- **The project file's export engine** (PROJ-01).
  `spacemissionstudio/project_file.py` writes the scenarios of one
  folder to `name.smsproj`, a ZIP file: each scenario as it is on disk,
  its change history, every file it names (meshes, the project
  configuration, space-weather files), and `manifest.json` with each
  file's SHA-256, the app and schema versions, the plugins and the
  SHA-256 of the installed reference data. The last runs go in only on
  request. The command line, the import and the menu items follow
  (PROJ-02 to PROJ-04).
- **The project file's import engine** (PROJ-02).
  `project_file.import_project` reads a `.smsproj` into a folder. It
  checks the whole archive first: its size, each entry's size, name and
  compression, and each file's SHA-256 against the manifest. A changed
  byte, a path with `..` or a file that is not listed stops it, and
  nothing is written. Each scenario opens as Open opens it. The report
  names missing plugins, reference data that differs, older scenarios
  and scenarios with a script block, which runs only with your consent.
- **The Calculation panel reads like a sheet now** (TR-R1a-11). The top
  gives the number, then what kind of number it is, the model in effect
  and the function that computed it. The equation comes with its
  catalogue entry and its general form. **Open model page** opens the
  section of the models reference that explains it, in Help and without
  a network. The inputs are rows of name, value and unit, with each
  source on the line below, so the panel reads well at the Inspector's
  width. The data files used, how a
  series was made and the notes follow.
- **Every source in the Calculation panel takes you to it** (TR-R1a-12).
  **Go to** on a scenario field opens its page and puts the cursor in
  the field itself. A spacecraft's field is that of the spacecraft the
  number is about. A constant
  opens the table of physical constants in Help. Each data file the
  number used has **Go to** as well, which opens the Reference data
  window with that file's row selected. Parameters, series and other
  computed numbers already opened.
- **Save a trace as a file** (TR-R1a-13). **Export...** in the
  Calculation panel writes the trace you are reading to a `.json` file.
  It holds the same record that **Copy JSON** copies, and for a value
  of a series, how the series was made. **Back** now sits at the top of
  the panel, next to where the number came from.
- **A small calculator shows where you can ask** (TR-R1a-14). Hover
  over a card of a run's Overview, or give it the focus, and a 16 px
  calculator icon appears in its corner; click it to see how the figure
  was computed. It stays hidden otherwise. The cards' tooltip now says
  "Click: how this was computed". On a window narrower than 1440 px,
  the first "How was this computed?" also brings back the Inspector,
  with the Calculation panel on top.
- **Ask any number how it was computed** (TR-R1a-15). Right-click a
  figure on the Propellant budget, End of Life, the Dashboard or a row
  of the Timeline and choose **How was this computed?**, or select it
  and press `Ctrl+Shift+I`. The link figures, the power figures and the
  budget's totals open their own trace. The pointing error and the
  slant range on the Dashboard open the recorded sample they show, with
  how its series was made. The **Show calculation** buttons stay.
- **Why this value? on the plots** (TR-R1a-16). Click a point of a
  plot, then right-click the plot and choose **Why this value?**: the
  Calculation panel shows that sample of the series, at that time, and
  how the series was made. Hover over a plot and its row of buttons now
  has a small calculator, **How was this series made?**, which opens the
  series' lineage: the Basilisk module and message it was recorded
  from, the task and the rate, and what configures it.
- **A test keeps every number explained** (TR-R1a-17). It opens each
  page of results that this work covers and checks that every number on
  it offers **How was this computed?**, or is on a short list with the
  reason why not. A number added later without the action fails it.
- **`spacemissionstudio project export` and `project import`**
  (PROJ-03). `project export FOLDER` writes the scenarios of a folder to
  `FOLDER/<name>.smsproj` (`--out` for another file, `--results` for
  the last runs). `project import FILE FOLDER` checks the file and reads
  it into a folder; it prints each note of the report. A refused folder
  or file ends with exit status 1 and writes nothing. The ICD describes
  the file and its manifest (5.3.1.4).
- **Export Project... and Import Project... in the File menu** (PROJ-04).
  You no longer need the command line to send a project: File › Export
  Project... picks the folder and the file, with a check box for the
  last runs (off by default), and writes the `.smsproj` in the
  background. Esc cancels it and leaves no file behind. File › Import
  Project... asks for the file and the folder, checks everything, then
  opens a "Project imported" window that lists the scenarios and what
  needs a look: older scenarios, missing plugins, different reference
  data, missing files and script blocks. Both are in the command
  palette, and a new how-to page, "Send or receive a project", walks
  through them.

### Changed

- **NASA MSFC's December 2026 solar-cycle prediction replaces
  November's.** Drag beyond CelesTrak's daily forecast now comes from
  `dec2026f10-prd.txt`, which starts in June 2026 and still runs to
  October 2041. It predicts a slightly quieter Sun for the next few
  years (January 2030 at the 50th percentile: F10.7 74.0 sfu and Ap
  10.8, were 74.1 and 11.3); from December 2031 on the two issues agree.
  So orbits decay a little more slowly. Runs in 2030 move by a third of
  a metre of semi-major axis at most. Lifetimes move more: after a
  year, perigee ends up 1 m to 0.5 km higher in most templates
  and 1.9 km higher in LEO station keeping, whose satellite, with its
  own drag coefficient, now re-enters after 331.0 days instead of 327.6.
  Template 22's satellite re-enters a day later (2047-04-09). The
  formation follower with three times its chief's drag area now needs
  30 burns instead of 36 to hold its tolerance, and in template 37's
  batch only 1 of 30 runs now loses more than 19 m (was 2). Template
  45's description names the new issue. Every change is listed in
  [`docs/changes.md`](docs/changes.md). A study that set its own file
  under **MSFC prediction** is not affected. This closes known limit
  K-55.
- **The bundled space weather is current again.** It is CelesTrak's
  file of 2026-12-07, with observations to 2026-12-06 and the daily
  forecast to 2027-01-20. CelesTrak revised its values from 2026-10-27,
  so drag on dates from then to the end of April 2027 can change a
  little. No template's results change.

### Who should update

- **Anyone who has to explain a number:** the figures of the Overview,
  the Propellant budget, End of Life, the Dashboard and the Timeline,
  and any point of a plot, now tell you how they came about. The
  Calculation panel opens the model page and takes you to each source,
  and **Export...** saves the trace for a report or a review.
- **Anyone who sends studies to others or gets them:** File › Export
  Project... and File › Import Project... move the scenarios of a folder
  with every file they name, and the import checks each file before it
  writes one. The how-to page "Send or receive a project" walks through
  it.
- **Anyone with a pointing requirement:** Budgets › Pointing shows the
  errors that the last run really had, beside the budget's values, and
  `budgets --pointing --run N` prints them for a saved run.
- **Anyone who studies lifetime or long drag runs:** NASA MSFC's December
  2026 prediction gives a slightly quieter Sun until late 2031, so
  orbits decay a little more slowly. Template 18's satellite now
  re-enters after 331.0 days instead of 327.6. `docs/changes.md` lists
  every number that moved.
- **Anyone who wants the documents on paper or offline:** the 22 PDF
  editions are attached to the release and in `docs/pdf/`, and show
  2.21.0 on their cover.
- **Everyone else:** 20 of the 47 templates give their stored outputs
  unchanged, byte for byte. The other 27 move only with the new
  prediction, and the notes of templates 37 and 45 follow it.
- **Compatibility:** the scenario file stays at schema version 8 and a
  spacecraft's budgets section at its own version 3, so 2.20.0 and
  2.21.0 open each other's files. The batch summary keeps format 1. A
  project file has a manifest of its own, at version 1.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.21.0_amd64.deb` replaces 2.20.0; on Windows, run
  the 2.21.0 setup over 2.20.0. Check each against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **"How was this computed?" does not reach every field yet.** The
  forms and the Inspector do not trace a field's value, and a run
  writes no trace file of its own. A calculation report is still to
  come too. The next steps of "Trace every number" add them.
- **The pointing budget measures one run at a time.** It does not yet
  give the errors over a Monte Carlo batch. Only a spacecraft that
  records its attitude error (the Mission Plan or comms pointing) gets
  measured values; the others show "not measured".
- **A project file does not carry the installed reference data or your
  Settings.** It records the SHA-256 of the reference data, and the
  import tells you when yours differ.
- **One CI check of the Basilisk framework is still red on Windows,** as
  in 2.20.0. The framework test
  `LambertInputValidation.RejectsCollinearityBeforeLambdaAndTimeScaling`
  fails in the "Windows (MAX Python)" job with the MSVC 19.52 compiler.
  It belongs to the framework, which SpaceMissionStudio never changes,
  and the installers carry Basilisk 2.12.0 from PyPI.
- **pillow stays at 12.2.0,** the highest the qualified Basilisk allows;
  its accepted advisories are listed, with the reason, in
  `packaging/audit-exceptions.txt`.
- **The PDF editions match this release.** Between releases, the
  Markdown files are the current text.

## 2.20.0 (2026-12-07)

SpaceMissionStudio 2.20.0 is the first step towards making every number
in the app traceable. Put the focus on a figure of a run's Overview and
press Ctrl+Shift+I (View › How Was This Computed?), or right-click a
row of the plots' readout and choose "Why this value?": the Calculation
panel now shows the equation the app used, where it is explained, the
model in effect, the code that computed it, and how the series behind
it was made, down to Basilisk's module and message. An orbital element
at the time cursor is even computed again, step by step, from the
recorded position and velocity.

The documents also come as PDFs now. All 22 of them, from the User
Manual to the fifteen ECSS documents, are in `docs/pdf/` for this
version, so you can read or print them without building anything, and
the ECSS documents themselves are easier to read. A handful of fixes
round it off: a new row of a thermal table is ready to use, the theme
switch no longer reports a JSON error, noisy sun sensors in the
Sun-heading estimate draw their own noise, and the bundled space
weather is current again. The scenario file stays at schema version 8,
so 2.19.0 opens every file that 2.20.0 saves, and the 47 templates give
the same results as before.

### Added

- **A plan to make every number traceable.** Testers told us the app
  still feels like a black box: the explain tools are hard to find, too
  shallow, and stop where Basilisk starts. The new developer page
  [Transparency, part 2](docs/developer/transparency-design.md) sets out
  what exists, what is missing and six releases to close the gap, with
  the owner's answers to its open questions (decisions TR-1 to TR-5).
  The first release, "Trace every number", is under way. The old
  transparency audit no longer claims that nothing of it was built: its
  header now points to what 2.0.0 delivered.
- **Every calculation trace now says which equation it used, and which
  code.** The traces behind the budgets, the lifetime, the link budget,
  the events and the run's headline figures each name an entry of a new
  equation catalogue (its general form, its reference and the section of
  the model pages that explains it), the selectable model in effect, and
  the function and version of the app that computed it. Each input that
  names a scenario field, a parameter, a constant, a series or another
  trace now carries a link to it, ready for the app to open. The JSON
  records (`--out`) gain these keys (trace record version 2, in the
  ICD); every key they had stays, and `--explain` prints the same text
  as before. This is the first step of "Trace every number".
- **Every series of a run now knows what made it.** Each series carries
  its lineage: whether Basilisk recorded it from a module's message, the
  app computed it after the run, or one of the app's own controllers
  logged it; the module and its tag, the message and field, the task,
  priority and recording interval, the frame and unit, the scenario
  fields and parameters that configure it, and its model page. The task
  and priority come from Basilisk's own connection graph, read once per
  run. A result read back from disk gets the same lineage from the
  series' names. The Python API gives it as `result.lineage`; the app
  shows it in a later step. Runs take no longer.
- **Any value of any series can now explain itself.** For an orbital
  element, the app computes the value again from the position and
  velocity recorded at that moment, with the same Basilisk function the
  run used, and shows the distance, speed, energy and eccentricity on the
  way; the result matches the plotted value exactly. Any other value
  shows the sample it comes from, its time, and the module and message
  (or the app's own function) that made it. A time between two samples
  shows the interpolation the readout uses. Available from Python as
  `point_trace.at(result, name, column, time_s=...)`; the app's "Why this
  value?" uses it in a later step. The model page
  [Reading a run's results](docs/models/reading-results.md) explains it.
- **"How was this computed?" on the focused number, and "Why this
  value?" on the plots' readout.** Press `Ctrl+Shift+I` (View › How Was
  This Computed?) on a card of the run's Overview, or use its context
  menu, and the Calculation panel shows its trace. Right-click a row of
  the readout beside the plots and choose "Why this value?" to see how
  that value at the time cursor came about: the sample it comes from, or
  the interpolation between two samples, and how the series was made. The
  panel now also names the equation's catalogue entry and model page,
  the model in effect and the code that computed the number, offers
  "Copy JSON", and has a "Go to" button that opens a parameter on the
  Assumptions page or a series' plot at the sample.
- **The other ECSS documents as PDFs.** `python scripts/build_pdf_docs.py
  --all` now also writes the fifteen other documents of
  `compliance/docs`, one PDF each: the SRS, CSD, SDD, SUM, SDP, SPAP,
  SMP, SVerP, SValP, SUITP, SVS, SVR, SRF, SPAMR and SRelD. Each has the
  same cover, document control page, contents, page numbers and
  bookmarks as the ICD. The cover shows the document's own ID, issue,
  date and DRD; the issue numbers are unchanged. The status and the
  change record are on the control page, and the generated component
  list and test-case lists are annexes of the SDD, the SUITP and the SVS.
- **The PDF editions are now in the repository.** All 22 PDFs, from the
  User Manual to the Software Release Document, are in
  [`docs/pdf/`](docs/pdf/README.md), so you can read or print them
  without building anything. They match the last release; the Markdown
  stays the current text between releases. Each release rebuilds them,
  and a test fails if a PDF still shows an older version. The build now
  compresses each PDF with qpdf, which halves their size and keeps the
  tags that screen readers use, and it refuses a PDF that is too large
  for the repository (10 000 KiB).

### Changed

- **The ECSS documents are easier to read.** The long histories are
  tables now: the CSD's notes on what each version changed in frames
  and time, the SDP's release lines, and the SRelD's status of some
  1,600 lines, which is now one paragraph, a list of releases and a
  record per release in a new section 8, with each release's file
  digests in a table. Long table cells are split: each SRS requirement
  reads one sentence per row, and so do the SRelD's known problems; the
  CSD has a sub-section per coordinate system, and the SVR, SDD, SRF,
  SUM, SMP and SPAMR have lists and sub-sections in place of long
  paragraphs. Each document lists its abbreviations and now passes the
  writing check. No requirement, identifier, section number or fact
  changed. Three blank lines that broke the SRelD's table of known
  problems in four (on GitHub too) are gone.
- **The generated test-case list no longer loses text.** A test whose
  docstring quoted `<template name>` hid the rest of
  `SUITP_test_cases.md` in the PDF, and the quoted words on GitHub. The
  generator now writes such a `<` so that it shows as typed.
- **Noisy sun sensors in the Sun-heading estimate draw their own
  noise.** The flight software's copies of the sun sensors kept one
  shared seed unless the sensor had a fault, so all noisy copies drew
  the same noise, and none drew the noise the sensor reading shows. Now
  each copy has its sensor's seed. Results change only for a scenario
  that uses the estimate with noisy sun sensors; no template does, so
  no template result changes (`docs/changes.md`).
- **The bundled space weather is current again.** CelesTrak's file,
  downloaded on 2026-12-06: observations to 2026-12-05 and CelesTrak's
  daily forecast to 2027-01-19 (they ended on 2026-11-18 and 2027-01-02
  in 2.13.0 to 2.19.0). CelesTrak also revised its values from
  2026-10-10, so drag on dates from 2026-10-10 to 2027-01-19 changes.
  Later dates use NASA MSFC's November 2026 prediction, as before, so no
  template's results change.

### Fixed

- **Three facts of the ECSS documents are right again.** The Software
  User Manual no longer says that the window has no menu bar (it has
  one since 2.8.0). The Coordinate Systems Document now says that the
  attitude file (CCSDS AEM) that the operations planner writes has
  quaternions, and gives their convention. The Software Release
  Document's record of 2.14.1 now says what that release held.
- **A new row of a thermal table is ready to use.** Add on the thermal
  model's tables used to put an empty row there, and the spacecraft
  stayed invalid until you had typed every cell it needed. Now each new
  row starts valid: a free name, the first nodes for a conductor, heat
  pipe or radiative link, the first face of the 3D model that has no
  entry yet, a case or a dispersion that keeps the thermal Monte Carlo
  valid, and a small value for each number (1000 J/K, 0.1 W/K, 0 W for
  a heat load). If a row needs a node that is not there yet, the status
  line says so and nothing is added. The buttons now name their row
  ("Add heat pipe", "Remove heat pipe"), since one tab holds several
  tables.
- **Switching the theme no longer reports a JSON error.** With a
  scenario open, View › Theme added "JSON view: line 1, column 1:
  Expecting value" to Problems. The new colours of the JSON text counted
  as an edit, and the JSON page, still empty, was applied. Worse, a JSON
  page that had not been shown since a form edit could put the older
  text back. Now only a change of the text itself is an edit.
- **More texts name the place as the window does.** The status bar's
  reference data tooltip, the albedo-map warning of the thermal
  analysis and the start-up download's space weather tooltip name the
  Reference data window (Tools › Reference Data...) and Scenario ›
  Environment. The tooltips of the ROE formation dialog and of a ground
  station's receive gain name the spacecraft's page, Scenario ›
  Spacecraft › (name), and its section Power / propulsion / link budget.
  The flight-software export's `TRACEABILITY.md` names the same page,
  and the right section for the momentum dumping, the magnetic momentum
  management and the inertia.
- **Template 43's note is right about Save As.** It said to give the
  mesh's full path after Save As in another folder. Save As copies the
  mesh since 2.19.0, and the note now says so. The template's
  two scenario hashes change with the text; no result changes.
- **The developer tools are clear of filelock's new advisories.** On
  the day of the release, 30 security advisories were published against
  filelock 4.2.4, a package that pip-audit and pre-commit use. It is
  only a developer and CI dependency and was never in the installers.
  Its pin in `packaging/constraints-dev.txt` moves to 4.3.0, which
  fixes them all, so the dependency audit passes again.

### Who should update

- **Anyone who has to explain a number:** a card of the run's Overview
  and any value of a plotted series can now tell you how it came about,
  with the equation, its reference and model page, the model in effect,
  the code and version that computed it, and the module, message, task
  and recording interval behind the series. "Copy JSON" gives you the
  whole trace for a report, and "Go to" opens the parameter or the plot
  it names.
- **Anyone who reads the JSON records of `--out`:** the calculation
  traces move to trace record version 2. Each trace now names its
  equation, the model in effect and the code, and its inputs link to
  what they name. Every key they had stays, and `--explain` prints the
  same text as before.
- **Anyone who wants the documents on paper or offline:** the 22 PDF
  editions are in `docs/pdf/` and show 2.20.0 on their cover.
- **Anyone who builds a thermal model in the forms:** Add now puts a
  row that is valid at once in each thermal table.
- **Anyone who studies noisy sun sensors in the Sun-heading estimate:**
  each copy now draws its own sensor's noise, so run such a scenario
  again. No template uses noisy sun sensors in the estimate.
- **Anyone who runs drag studies near today's date:** the bundled space
  weather now has observations to 2026-12-05.
- **Everyone else:** the 47 templates give their golden outputs
  unchanged, byte for byte. Only template 43's note changed.
- **Compatibility:** the scenario file stays at schema version 8 and a
  spacecraft's budgets section at its own version 3, so 2.19.0 and
  2.20.0 open each other's files. The batch summary keeps format 1.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.20.0_amd64.deb` replaces 2.19.0; on Windows, run
  the 2.20.0 setup over 2.19.0. Check each against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **"How was this computed?" reaches only part of the window so far.**
  It works on the cards of the run's Overview and on the plots'
  readout. The budgets, the lifetime, the dashboard, the timeline and
  the other pages get it in the next steps of "Trace every number", and
  so do a trace file in the run folder and a calculation report.
- **The pointing budget still adds up the numbers you give.** It does
  not measure the errors of a run yet.
- **One CI check of the Basilisk framework is still red on Windows,** as
  in 2.19.0. The framework test
  `LambertInputValidation.RejectsCollinearityBeforeLambdaAndTimeScaling`
  fails in the "Windows (MAX Python)" job with the MSVC 19.52 compiler.
  It belongs to the framework, which SpaceMissionStudio never changes,
  and the installers carry Basilisk 2.12.0 from PyPI.
- **NASA MSFC's December 2026 prediction is not bundled yet.** The app
  still carries the November 2026 issue for dates after CelesTrak's
  forecast. A newer issue moves the drag of long runs, so adopting it
  is a decision of its own. You can set your own file with **MSFC
  prediction** on Scenario › Environment.
- **pillow stays at 12.2.0,** the highest the qualified Basilisk allows;
  its accepted advisories are listed, with the reason, in
  `packaging/audit-exceptions.txt`.
- **The PDF editions match this release.** Between releases, the
  Markdown files are the current text.

## 2.19.0 (2026-12-01)

SpaceMissionStudio 2.19.0 lets sensor faults reach the flight software
and makes Save As take a scenario's own files along. A stuck sun sensor
now pulls the estimated Sun heading, and a stuck or spiking magnetometer
changes the torque rods' commands, as it would on a real spacecraft.
When you save a scenario into another folder, the files it names next
to it (a 3D model's mesh, the project configuration) are copied too, so
the copy still finds them. A new test changes every scenario field
through the app's forms, and the problems it found are fixed: a few
edits that were lost at Save, a crash in the 3D model editor, and a
reaction wheel that was not valid when you added it.

The documents can now be built as PDF books: the Interface Control
Document, the User Manual, the How-to Guide, the Models and Methods
Reference, the Reference Guide, the input and output formats and the
Developer Guide. A new page lists every file the app reads and writes,
and the ICD is easier to read. Scenarios without sensor faults give
exactly the same results as before, and the scenario file stays at
schema version 8, so 2.18.0 opens every file that 2.19.0 saves.

### Added

- **A test now changes every field of the scenario in the app's forms.**
  It opens the templates in the Scenario editor, the 3D model editor and
  the Budgets area, sets each field through its widget as you would, and
  checks the scenario takes the value, in the unit shown. 567 of the 653
  fields that are not a record pass; the 86 others are listed with their
  reason on the [feature access](docs/reference/feature-access.md) page.
- **A page lists every file the app reads and writes.** The new page
  [Input and output formats](docs/reference/io-formats.md) gives each
  file's format and standard (CCSDS OPM, OMM, OEM and AEM, IDM-CIC, OBJ,
  GeoJSON, CSV, JSON), the conventions every file follows (SI units, UTC,
  the J2000 frame), the formats to use with other tools, and the points
  still to agree with them.
- **The Interface Control Document as a PDF.** `python
  scripts/build_pdf_docs.py --doc icd` writes `build/pdf/SMS-ICD.pdf`: a
  cover, a document control page with the change record and the commit
  it was built from, a table of contents with page numbers, a running
  header and footer ("Page X of Y"), bookmarks and clickable links. The
  generated scenario field list (RD1) and command list (RD5) are its
  annexes A and B. The build uses pandoc and Chromium (through
  Playwright) with the app's own fonts, and fetches nothing. The other
  documents follow in a later step. The app itself is unchanged.
- **The user, reference and developer documents as PDFs.** `python
  scripts/build_pdf_docs.py --all` now also writes six more PDFs, each
  with the same cover, document control page, contents, page numbers and
  bookmarks as the ICD: the User Manual (with Getting started,
  Troubleshooting, the FAQ, the tips and the glossary as annexes), the
  How-to Guide (all 27 how-to pages in one book), the Models and Methods
  Reference, the Reference Guide (the Python API and the reference
  pages), Input and Output Formats (the ICD's companion) and the
  Developer Guide. Screenshots are numbered figures with captions, and a
  link between two pages of the same PDF jumps inside the PDF. The
  decision and progress logs of the developer pages stay out: they are
  records, not guides.

### Changed

- **Easier to find your way in three long pages.** Section 3 of the
  User Manual ("Starting the app") has five sub-sections now: the parts
  of the window; fields, menus and the command palette; the panels; the
  top bar and the status bar; Home. The Known limitations page groups
  its long list under eight headings (dynamics and navigation, sensors
  and attitude, Monte Carlo, and so on). A table in the IDM-CIC design
  note that fell apart halfway (decisions IDM-19 to IDM-32 showed as one
  long paragraph, on GitHub too) is whole again. No fact changed.
- **The ICD is easier to read.** The long version history in its status
  line is now a change record table, one row per release. The dense
  table cells (the run's `provenance.json`, the Monte Carlo files, the
  reproduction bundle, the versioning rules, the flight-software export,
  the SIL link, the 3D-model and IDM-CIC files) are now sub-sections
  with their own tables of keys, types, units and meanings, lists, and
  short examples taken from real files. Section 5.3 starts with an
  interface summary, 5.3.2 lists all 38 commands and has a table of the
  exit statuses, and section 3 lists the abbreviations. No interface
  changed. ICD-04 now says what the code writes: an OMM with `SGP4` only
  (an `SGP4-XP` OMM is checked, not imported), and an OPM with the
  osculating elements for an Earth orbit only. The ICD now passes the
  writing check.
- **Sensor faults now reach the flight software.** Until now a faulty
  sun sensor or magnetometer only changed the reading you saw: the Sun
  heading estimated from the sun sensors and the torque rods' momentum
  management worked from their own fault-free copies. Now those copies
  carry the same fault, and they draw from the sensor's own seed, so a
  stuck sun sensor pulls the estimated Sun heading and a stuck or
  spiking magnetometer changes the torque rods' commands. Scenarios
  without faults give exactly the same results as before, and no
  template's results change. Template 47's note now says so (decisions
  SF-1 to SF-4, the owner's choice of 2026-11-30).
- **Save As takes a scenario's own files with it.** When you save a
  scenario into another folder, the app now copies the files it names
  relative to its folder (a 3D model's mesh, the project configuration)
  to the same place in the new folder, so the saved scenario finds them.
  This works for a template and for a Customize result too: template
  43's camera mesh lands in `meshes/` next to your copy. A file with the
  same contents is left alone; a different file of the same name makes
  the app ask whether to replace it, keep it or cancel. A missing file,
  or a path that leaves the folder, is named in a warning, and the
  status bar tells you what was copied. The command line's `--out`
  (`ccsds-import`, `idm-import`, `generate-...`) copies the same files
  and stops, saving nothing, when a different file is in the way.

### Fixed

- **The input and output formats page now says what the code does.**
  The series CSV columns keep the unit text as recorded (`x_m/s`, `e_-`,
  orbit angles in `i_rad`), not `v_m_s`; the events CSV writes `m_s` and
  `percent`. The UTC text has five forms, not one with `Z`: microseconds
  without `Z` in the CCSDS files, milliseconds with `Z` in the operations
  products, a space and no `Z` in the events CSV, `+00:00` in provenance.
  There is no TLE file reader: give the two lines or a TLE-based OMM. The
  app also writes an OMM for a TLE spacecraft, with `SGP4` only, and
  imports `SGP4`, `SGP` and `SGP/SGP4`. An OEM has no `INTERPOLATION`
  below 4 states, and a Lagrange OEM of degree 7 needs 8 states.
  `pointing.csv` also has `range_rate_m_s`, some derived series are in deg
  or deg/s, and only the planned attitude goes out as an AEM.
- **An optional group's tick, a removed table row, a thermal cell and
  Remove the model now count as edits.** On a spacecraft's page they
  were applied only with your next other edit, so a save right after
  them lost them.
- **Unticking a part's Shown in the 3D model editor no longer crashes
  the app.**
- **A reaction wheel added with Add is valid at once.** It starts with a
  maximum torque, a rotor inertia and a maximum speed.
- **The thermal model's tables offer their choices.** A conductor's
  kind, a node, a part, a face, a coating or material and a power load
  are picked from a list, and yes-or-no cells offer yes and no.

### Who should update

- **Anyone who studies sensor faults:** a fault on a sun sensor or a
  magnetometer now reaches the flight software that reads it, so the
  Sun-heading estimate and the torque rods' momentum management see the
  same stuck or spiking values as you do. Run such a scenario again to
  see what the fault does to the attitude.
- **Anyone who saves scenarios into new folders:** Save As (and `--out`
  of `ccsds-import`, `idm-import` and the `generate-...` commands) now
  copies a scenario's own files with it. If a different file of the
  same name is already there, the app asks before it replaces it, and
  the command line stops without saving.
- **Anyone who edits a spacecraft in its forms:** an optional group's
  tick, a removed table row, a thermal cell and Remove the model now
  count as edits at once, so a save right after them keeps them.
- **Anyone who wants the documents on paper or offline:** `python
  scripts/build_pdf_docs.py --all` builds the PDF books from a source
  checkout (it needs pandoc, Node.js with Playwright and poppler).
- **Everyone else:** scenarios without sensor faults compute exactly
  what 2.18.0 computed. The 47 templates give their golden outputs
  unchanged, byte for byte.
- **Compatibility:** the scenario file stays at schema version 8 and a
  spacecraft's budgets section at its own version 3, so 2.18.0 and
  2.19.0 open each other's files. Only template 47's description
  changed. The batch summary keeps format 1.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.19.0_amd64.deb` replaces 2.18.0; on Windows, run
  the 2.19.0 setup over 2.18.0. Check each against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **Sun sensors without a fault still share one noise seed in the
  Sun-heading estimate.** The flight software's copies of sun sensors
  that have no fault keep Basilisk's default seed, so noisy copies draw
  the same noise. A fix is in the backlog. Template 14, which uses the
  estimate, has no noisy sun sensors.
- **A new row in a thermal table is not valid yet.** Add puts an empty
  row in the table, and you fill in its values before the scenario
  validates. A fix is in the backlog.
- **The first change to the dark theme with a scenario open** can still
  add the error "JSON view: line 1, column 1: Expecting value" to the
  Problems panel, as in 2.18.0. It changes nothing in the scenario. A
  fix is in the backlog.
- **A few more texts of the window name a place differently from the
  window,** for example a tooltip that speaks of the "Reference data
  dialog". They are listed in the backlog.
- **The pointing budget still adds up the numbers you give.** It does
  not measure the errors of a run yet.
- **One CI check of the Basilisk framework is still red on Windows,** as
  in 2.18.0. The framework test
  `LambertInputValidation.RejectsCollinearityBeforeLambdaAndTimeScaling`
  fails in the "Windows (MAX Python)" job with the MSVC 19.52 compiler.
  It belongs to the framework, which SpaceMissionStudio never changes,
  and the installers carry Basilisk 2.12.0 from PyPI.
- **The bundled space weather is still 2.13.0's,** with observations to
  2026-11-18: CelesTrak reset the connection when this release was
  prepared. Fetch the current file in **Settings > Reference data**
  before a drag study near today's date. Scenario › Environment shows
  which file a run will read.
- **pillow stays at 12.2.0,** the highest the qualified Basilisk allows;
  its accepted advisories are listed, with the reason, in
  `packaging/audit-exceptions.txt`.

## 2.18.0 (2026-11-30)

SpaceMissionStudio 2.18.0 gives the operations planner a form and gives
a gyroscope its angle error in the pointing budget. Scenario ›
Operations edits the planner's activity types, targets, requests,
scheduler, what-if events and verification tolerances on pages and in
tables, so no feature of the app is hidden behind the JSON any more.
Budgets › Pointing takes the time between attitude fixes, and Add
Scenario Sensors then turns a gyroscope's rate noise into an angle
error. Nothing that a run computes has changed.

The User Manual, the reference pages, the Python API page and the
developer documents are rewritten in Simplified Technical English, with
their stale facts fixed. The compliance documents give the current
counts again, and some texts of the window that sent you to the wrong
place now name the right one. The scenario file stays at schema
version 8. A spacecraft's budgets section moves to its own version 3,
which 2.17.0 does not open.

### Added

- **The operations section has a form: Scenario › Operations.** Until
  now the planner's inputs (activity types, targets, requests, the
  scheduler, the what-if events, the verification tolerances) could only
  be edited as JSON. A scenario with an operations section now has an
  Operations node in the Scenario tree, with the horizon and geometry on
  its page and a page for each part under it. The lists are tables with
  Add, Duplicate and Remove and a form for the row you pick; fields that
  only apply to some kinds (a contact's shortest pass, a maneuver's
  impulse) show only for them. Edits apply as you type, mark the field
  and list the problem when a value breaks a rule, show on the JSON page
  and go back with Undo; renaming an activity type, a target or a
  request carries the new name into everything that uses it. Templates
  35 and 36 go through every page and save byte for byte. A scenario
  without the section gets one from Add Operations Section (Tools ›
  Scenario, or the empty Run › Plan page), and Tools › Scenario adds an
  activity type, target, request or what-if event in one step. Targets ›
  Import... reads targets from a CSV or GeoJSON file, which only the
  library could do before. The JSON page's completion and help now know
  the fields inside the operations lists too. The feature-access page
  has no hidden feature left.
- **Budgets › Pointing gives a gyroscope its angle error.** Until now a
  gyroscope that Add Scenario Sensors added was "TBD": its rate noise
  gives an angle error only over a time. The pointing budget now has a
  **Time between attitude fixes [s]** with its source ("TBD" until you
  set it). With it, Add Scenario Sensors gives each gyroscope the angle
  that its rate noise builds up over that time: the rate noise (stated
  for a 1 s tick) times the square root of the time. The contributor's
  source gives the rule and its numbers. The budgets section is now at
  its own version 3; older files open as before, and a section at version
  3 does not open in 2.17.0 or earlier. Template 38 is saved at version 3
  (one line); no result changes.

### Changed

- **The User Manual is rewritten in the same Simplified Technical
  English.** `USER_MANUAL.md`, which the app also shows as its help
  (`F1`), keeps its 13 numbered sections and every heading, so every
  link into it still works. The tasks are now numbered steps, and the
  menus, settings, columns, keys and the glossary are tables. Its facts
  were checked against the app, and the stale ones are fixed: for
  example the status bar shows the Basilisk version and the reference
  data only when they need attention (**View › Status Bar: All
  Details** shows them always), the Scenario area has no validation line
  at its bottom (the **Problems** panel lists the problems), and Home
  counts 47 templates. The manual also names the buttons and lists as
  the window shows them (**Work offline: no downloads**, **Enable
  spherical-harmonics gravity (Earth, Mars)**, **Import IDM-CIC
  model...**, the solar activity **Conservative: MSFC 95th percentile
  (AD10 operations)**), says that a Mission Sequence report, a live 3D
  run and a SIL run open their own view after the run, lists every file
  of Reports › Exports and every import of the Reference data window,
  and names the commands that feature access lists but the manual did
  not (Apply the model, Size the heaters, Remove Operations Section, the
  Time Cursor and Own Windows commands, and others).
- **The reference pages and the Python API page are rewritten in the
  same Simplified Technical English.** Capabilities, the known
  limitations, data and standards, network use, feature access, template
  coverage and `docs/api.md` now use short sentences, lists and tables,
  and the app's own names and "›" paths; every value, unit, measurement
  and source is as it was, and the API examples still run as written.
  Stale facts are fixed: the install scripts install only the Basilisk
  you name (the installers contain Basilisk 2.12.0 and all the reference
  data, and download nothing), the bundled space weather is that of
  2026-11-19, and the known limits are those of this version, not of
  2.0.0. Every link and anchor into these pages still works.
- **The developer documents are rewritten in the same Simplified
  Technical English.** `CONTRIBUTING.md`, the design system
  (`docs/DESIGN.md`), the developer guide and the other pages of
  `docs/developer/` now use short sentences, lists and tables, and "›"
  paths. The design and decision logs keep their IDs, numbers and
  sections, and the release checklist keeps every step. Stale facts are
  fixed: `CONTRIBUTING.md` now explains the sign-off (`git commit -s`)
  that pull requests from forks need, the developer guide lists all of
  SpaceMissionStudio's workflows and developer pages, and the design
  system says that the window has a menu bar and that the status bar
  shows the Basilisk version only when it needs attention.
- **The compliance documents tell the current facts again.** In the
  ECSS documents of `compliance/`, the counts that had aged are
  corrected (329 package modules, 349 test designs, 47 templates, the
  security items S-01 to S-18), with the coverage command CI runs, the
  lint rules in use, the EUPL licence header and the code review guide's
  file sizes. The text, the DRD sections and the generated parts are
  unchanged.

### Fixed

- **Texts of the window that sent you to the wrong place.** Reports ›
  Exports said the starting orbits come from Tools › Export Orbits as
  CCSDS...; the item is in the File menu. It and two notes (End of Life's
  re-entry group and Run › Design Checks) named a "Scenario › 3D Model..."
  that does not exist: the 3D model editor is Tools › 3D Model..., or the
  3D Model button of the Scenario area. The re-entry export now names its
  group as the window does, Re-entry casualty (preliminary). The message
  for a missing support-data file, and the tooltip of Check Reference
  Data, spoke of a "Reference data dialog" and a "Download... menu"; they
  now name the Reference data window (Tools › Reference Data...) and its
  Download... button. Three texts that spoke of "the spacecraft editor"
  (the Propellant page's note, two tooltips of the phasing formation
  dialog and the rule for an imported power budget) now name the Scenario
  area, and two filter boxes say "for example" instead of "e.g.". Only
  the words changed.

### Who should update

- **Anyone who plans operations:** the planner's inputs now have their
  own pages under Scenario › Operations, with checks as you type, Undo
  and renames that follow. Targets › Import... reads a CSV or GeoJSON
  file of targets. You no longer need to edit the JSON.
- **Anyone with a gyroscope in a pointing budget:** set the time between
  attitude fixes on Budgets › Pointing, and Add Scenario Sensors gives
  the gyroscope a number with its source, not "TBD".
- **Anyone who reads the documents:** the User Manual, the reference
  pages, the API page and the developer documents are shorter to read
  and tell the facts of this version.
- **Everyone else:** nothing that a run computes has changed. The 47
  templates give their golden outputs unchanged, byte for byte.
- **Compatibility:** the scenario format stays at version 8, and 2.18.0
  opens every file that earlier versions saved. A spacecraft's budgets
  section moves to its own version 3. 2.17.0 still opens a file that
  2.18.0 saves without a budgets section, but it refuses one with a
  budgets section (of the 47 templates, only template 38 has one). Keep
  a copy for 2.17.0 if a colleague still uses it. The batch summary
  keeps format 1.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.18.0_amd64.deb` replaces 2.17.0; on Windows, run
  the 2.18.0 setup over 2.17.0. Check each against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **The first change to the dark theme with a scenario open** can still
  add the error "JSON view: line 1, column 1: Expecting value" to the
  Problems panel, as in 2.17.0. It was seen in a test run without a
  screen, and it changes nothing in the scenario. A fix is in the
  backlog.
- **A few more texts of the window name a place differently from the
  window,** for example a tooltip that speaks of the "Reference data
  dialog" or the "Spacecraft editor". They are listed in the backlog.
- **The pointing budget still adds up the numbers you give.** It does
  not measure the errors of a run yet.
- **One CI check of the Basilisk framework is still red on Windows,** as
  in 2.17.0. The framework test
  `LambertInputValidation.RejectsCollinearityBeforeLambdaAndTimeScaling`
  fails in the "Windows (MAX Python)" job with the MSVC 19.52 compiler.
  It belongs to the framework, which SpaceMissionStudio never changes,
  and the installers carry Basilisk 2.12.0 from PyPI.
- **The bundled space weather is still 2.13.0's,** with observations to
  2026-11-18: CelesTrak reset the connection when this release was
  prepared. Fetch the current file in **Settings > Reference data**
  before a drag study near today's date. Scenario › Environment shows
  which file a run will read.
- **pillow stays at 12.2.0,** the highest the qualified Basilisk allows;
  its accepted advisories are listed, with the reason, in
  `packaging/audit-exceptions.txt`.

## 2.17.0 (2026-11-30)

SpaceMissionStudio 2.17.0 puts every feature within reach of the window
and adds five templates. The last tasks that only the command line could
do are now in the app: Reports › Reproduce a Bundle runs a reproduction
bundle again and compares the two runs, Results › Compare exports the
comparison as JSON, Tools › Link Budget at a Geometry gives the
downlink's budget at a range, elevation and pointing error that you
choose, and Scenario › Environment names the space-weather file that a
run will read. Nothing that a run computes has changed.

The pointing budget's actions have their own Tools submenu, a new Tools
› Scenario menu adds spacecraft, constellations, formations and ground
stations, the File menu exports the ephemeris and a reproduction bundle,
and the command palette finds every export by name. Templates 43 to 47
show a 3D model made of shapes and an imported mesh, a Monte Carlo batch
that draws attitude, inertia, body rate, SRP and density, solar activity
over 110 days, a Mission Sequence with if, while and a script block, and
sensor faults. The README, the first pages a new user reads, the model
pages and the how-to guides are rewritten in Simplified Technical
English. The scenario file stays at schema version 8, so 2.16.0 and
2.17.0 open each other's files.

### Added

- **Five new templates cover the features that still had none.**
  *43 - 3D model: cylinders, spheres and an imported mesh* builds a
  150 kg microsatellite from a cylinder bus, a sphere tank, a cylinder
  boom with a sphere magnetometer, and a camera read from an `.obj` file
  in millimetres (a synthetic one, shipped with the template); the
  run flies the mass, center of mass and inertia they give. *44 - Monte
  Carlo: attitude, inertia, body rate, SRP and density* draws the five
  quantities no template drew before in 12 runs, and shows that the
  density scale alone moves the orbit while every case still turns onto
  the Sun. *45 - Solar activity at the 95th percentile, past 104 days*
  flies 110 days, longer than one Basilisk simulation can hold, as one
  chained run, and loses about 9.2 km where the 5th percentile loses
  6.0. *46 - Mission Sequence: assignment, if, while and a script block*
  raises an orbit to 420 km with a thruster that the sequence switches
  off and on, a loop that fires until the altitude is reached, a check,
  and a short script that adds the new period to Results › Output (the
  run asks before it runs the script). *47 - Sensor faults* flies two
  satellites side by side, one with a sun sensor stuck at full output, a
  spiking magnetometer axis and a thermal sensor stuck at 20 C. Each has
  a Customize wizard. Three features cannot be a template: an IDM-CIC
  import, a plugin and a project configuration; the template coverage
  page says why and where each is shown.
- **Every feature in reach.** A new page,
  [Feature access](docs/reference/feature-access.md), lists each feature
  with where it is in the app (menu, palette, keys), its manual section
  and the test that follows its path, and says what is still hidden.
  The pointing budget's actions are now in **Tools › Pointing Budget**
  and the palette: **Add Pointing Requirement** (`Ctrl+Shift+E`) and
  **Add Pointing Contributor** (`Ctrl+Shift+T`) open Budgets › Pointing
  from anywhere. A new **Tools › Scenario** menu adds a spacecraft, one
  from a template, a Walker constellation, a phasing or ROE formation,
  or a ground station. **File** has **Export Ephemeris as CCSDS OEM...**
  and **Export Reproduction Bundle...** for the run shown; before, they
  hid in the Plots page's Export all... menu. The command palette finds
  every export by name ("Export ›") and opens the view that makes it.
- **Empty views that say what to do.** Before your first run, Plots,
  3D View, the map, Timeline, Compare and Dashboard each have a **Run**
  button; Output offers **Go to Mission Sequence** (add a Report step
  there) and Dashboard **Open Template 19**.
- **The last command-line-only features are in the app.** Results ›
  Compare has **Export JSON...** (also **File › Export Run
  Comparison...**): the same file `compare --out` writes, for the two
  runs you tick. **Reports › Reproduce a Bundle...** checks a
  reproduction bundle, runs it again with progress and Cancel, asks first
  if the bundle has script blocks, and then shows the bundle's run and
  the new one side by side in Compare, with the report `reproduce`
  prints. **Tools › Link Budget at a Geometry...** gives the downlink's
  budget at a range, elevation and pointing error you pick, with Show
  calculation; the Dashboard's **What if...** opens it at the time
  cursor. **Scenario › Environment** now names the space-weather file
  the run will read, with its days, before you run. The feature-access
  page has no "CLI only" row left, and a test keeps it so.

### Fixed

- **The command palette no longer cuts off shortcuts.** Since the
  templates show their category, the longest entries were wider than the
  palette: the list scrolled sideways and the keys at the right of a
  command were cut. Each row now fits the palette, its name shortened
  with "…" before the keys.

### Changed

- **The README and the first pages a new user reads are rewritten:
  shorter, and in Simplified Technical English.** The root README is now
  a front door of about a hundred lines: what the app is, how to install
  it, a first mission in three steps, a table of what it can do with a
  link to each how-to, and the status and licence; the long version
  history lives in this changelog. The tool's README, Getting started,
  the FAQ, the tips, troubleshooting, the glossary, the documentation
  index, the examples, the template catalog (one line per template),
  the packaging page and the space weather notes follow the same rules,
  and their facts were checked against the app (47 templates, schema
  version 8, the real menu and button names). A new writing standard,
  `docs/developer/writing-style.md`, holds the rules and the app's own
  names for its parts, and `scripts/check_writing.py` checks them.
- **The model pages are rewritten in Simplified Technical English, with
  their math untouched.** The 21 pages of `docs/models/` (every model,
  rule and assumption) now use short sentences, lists and tables, and the
  app's own names for its places; every equation, unit, number, validity
  range and source citation is as it was. Their facts were checked
  against the code, and the stale ones were corrected: the ITU-R P.676-13
  data file is not in the installers (you fetch or import it), the
  lifetime estimate also takes the tabular atmosphere, the propellant
  budget lives in Budgets › Propellant, and the index lists every place
  where Show calculation opens a trace. The history of old values moved
  to `docs/changes.md`, where it already was.
- **The how-to guides are rewritten in the same Simplified Technical
  English.** All 28 pages of `docs/user-manual/` now open with what the
  page is for, give each task as numbered steps with what you should see
  after the important ones, and put options and outputs in short tables.
  Every menu path, button, field, shortcut and printed output was checked
  against the app, and the stale ones are fixed: for example the CCSDS
  export and check live in **File** and **Tools** (not only the command
  palette), there is no **File › New from template**, the Scenario area
  shows **No problems** in the status bar rather than "✓ valid", the
  pointing modes and bodies carry the names the lists show, and
  `validate` prints schema version 8. Every link and anchor into these
  pages still works.

### Who should update

- **Anyone who uses the command line for a task the window lacked:**
  reproduce a bundle, export a comparison, compute a link budget at one
  geometry, or find the space-weather file of a run. Each is now in the
  app and gives the same result as its command: the same bytes for the
  comparison file, the same figures and traces for the link budget, and
  the same report for a reproduced bundle.
- **Anyone who looked for a feature and did not find it:** the new page
  [Feature access](docs/reference/feature-access.md) says where each
  feature is, in the menus, the palette and the keys.
- **Anyone who learns by example:** templates 43 to 47 show the 3D model
  editor's shapes and mesh import, more Monte Carlo dispersions, a long
  chained run, the Mission Sequence's control flow and sensor faults.
  Each has a Customize wizard.
- **Everyone else:** nothing that a run computes has changed. The 42
  templates of 2.16.0 are unchanged, and their golden outputs pass
  unchanged, byte for byte.
- **Compatibility:** the scenario format stays at version 8. 2.17.0
  opens every file that earlier versions saved, and 2.16.0 opens every
  file that 2.17.0 saves, the five new templates too. 2.15.0 and earlier
  still refuse a version 8 file. The batch summary keeps format 1.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.17.0_amd64.deb` replaces 2.16.0; on Windows, run
  the 2.17.0 setup over 2.16.0. Check each against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **The operations section still has no form.** You edit its
  activities, requests, scheduler and what-if events in **Scenario ›
  JSON**, with completion and help. A form is in the backlog.
- **The first change to the dark theme with a scenario open** can add
  the error "JSON view: line 1, column 1: Expecting value" to the
  Problems panel. It was seen in a test run without a screen, and it
  changes nothing in the scenario. A fix is in the backlog.
- **The pointing budget still adds up the numbers you give,** as in
  2.16.0, and a gyroscope from Add Scenario Sensors still reads "TBD".
- **Not all documents are in Simplified Technical English yet.** The
  User Manual, the reference pages and the developer documents follow
  in later releases.
- **One CI check of the Basilisk framework is still red on Windows,** as
  in 2.16.0. The framework test
  `LambertInputValidation.RejectsCollinearityBeforeLambdaAndTimeScaling`
  fails in the "Windows (MAX Python)" job with the MSVC 19.52 compiler.
  It belongs to the framework, which SpaceMissionStudio never changes,
  and the installers carry Basilisk 2.12.0 from PyPI.
- **The bundled space weather is still 2.13.0's,** with observations to
  2026-11-18: CelesTrak reset the connection when this release was
  prepared. Fetch the current file in **Settings > Reference data**
  before a drag study near today's date. Scenario › Environment now
  shows which file a run will read.
- **pillow stays at 12.2.0,** the highest the qualified Basilisk allows;
  its accepted advisories are listed, with the reason, in
  `packaging/audit-exceptions.txt`.

## 2.16.0 (2026-11-24)

SpaceMissionStudio 2.16.0 adds a pointing error budget, lets a Monte
Carlo batch vary the atmospheric density, and brings five new templates.
The new Pointing tab of the Budgets area adds up your pointing
requirements and sources of error per error index and axis, and tells
you for each requirement the value at its probability, the margin and
whether it is met. A Monte Carlo batch can now draw a scale on the
atmospheric density, so you see how much of the spread in orbit decay
the atmosphere explains.

Home now shows the 42 templates in nine groups, from Getting started to
Deep space and navigation. Template 38 shows the Budgets area with a
complete equipment list, and templates 39 to 42 show orbits given as a
TLE or a state vector, continuous low thrust, velocity pointing with
navigation errors, and drag from a published density table. A Monte
Carlo dispersion whose range has no width no longer makes every run
fail, a cancelled batch leaves no process behind, and the window no
longer stalls while the 3D View draws without a graphics card. The
scenario file moves to schema version 8: 2.16.0 opens every older file,
but 2.15.0 and earlier do not open a file that 2.16.0 saves.

### Added

- **A pointing error budget.** The Budgets area has a new **Pointing**
  tab, after Mass. You list your pointing requirements (which error
  index, about which axis or the line of sight, the limit in arcsec and
  the probability) and the sources of error (biases, noise, periodic
  terms, drifts, transients), each with its spread, its mean and where
  the numbers come from. The tab adds them up per index and axis and
  shows, for each requirement, the value at its probability, the margin
  and whether it is met, with the contributors behind it. **Add Scenario
  Sensors** brings in your star trackers, gyroscopes and sun sensors as
  knowledge errors, with the catalog or scenario source of their noise.
  Nothing is guessed: a number you have not given yet reads "TBD", and
  so does every result that needs it. A new requirement has no
  probability until you set one. On the command line,
  `spacemissionstudio budgets scenario.json --pointing` prints the same
  budget (`--csv` for CSV), and `api.pointing_budget()` returns it. The
  budgets section's own version is now 2: older files open as before,
  but SpaceMissionStudio 2.15.0 cannot open a file saved with this
  version. A budgets section with no powered equipment no longer reports
  missing power margins and losses.

- **Four new templates show features no template used before.**
  *39 - Orbit inputs* flies three satellites whose orbits are given three
  ways: a TLE (a synthetic one, clearly labelled, not a real satellite),
  a position and velocity, and classical elements; its description also
  shows how to import a CCSDS OPM or OMM. *40 - Continuous low thrust*
  puts a 1 mN electric thruster (the ENPULSION MICRO R3 from the device
  catalogue) on one of two satellites at 400 km: it climbs about 2.8 km
  in three days while its twin sinks under drag, and the run shows the
  8.8 g of propellant it used. *41 - Velocity pointing* flies a
  microsatellite along its velocity with a magnetometer and navigation
  errors, and shows that a small rate error turns the spacecraft more
  than an attitude error of the same size. *42 - Atmosphere models*
  takes drag from a published density table and compares it, in its
  "Try changing", with NRLMSISE-00 near the 2024 solar maximum and with
  the exponential model; the End of Life estimate reads the same table.
  Each template has a Customize wizard. A new page,
  `docs/reference/template-coverage.md`, lists every feature with the
  templates that show it, and the ones still to come.

- **A new template shows the Budgets area: 38, "Budgets: equipment list,
  power, mass and propellant".** Until now no template had an equipment
  list, so the Budgets area opened empty on every one of them. Template
  38 is a small imager in a 550 km Sun-synchronous orbit with a complete
  budgets section: twelve items across structure, power, ADCS, OBC,
  comms, payload, thermal, harness and propulsion, each with its mass
  and maturity; their power modes; four system modes (safe, nominal,
  imaging, downlink) whose duty cycles add up to 1, so the Power page
  ends with the duty-cycle average; two buses with their converter
  efficiencies, a distribution loss, a system margin and a power margin
  for each maturity. Its 3D model holds every item, so the Mass page
  lists them with their AIAA S-120 growth against a mass limit, the run
  flies the same mass. A small pointing budget has three requirements
  and five sources of error, all met, and the Propellant page computes
  a five-year budget for its tank without a run. Every number in
  the budgets is an example, and its source says so. The run itself
  takes seconds.

- **A Monte Carlo batch can now vary the atmospheric density.** Pick
  `density_scale` in Scenario › Monte Carlo › Dispersions: each run draws
  one scale (uniform or normal) and the drag of every spacecraft reads
  the atmosphere model's density times that scale, for the whole run. A
  scale of 1 is the model's own density; 0.7 to 1.3 is a typical spread.
  It works with all three atmosphere models (NRLMSISE-00, exponential and
  tabular) and with faceted spacecraft too, which could not vary their
  drag before. The scale is the atmosphere's, so it names no spacecraft.
  The drawn scale shows in the Runs table, its CSV, the statistics, the
  sensitivity and the report like any other drawn value, so you can see
  at once how much of the decay spread the density explains. A scenario
  that could not use the scale (no spacecraft with drag, two scales, a
  negative bound) is refused with the reason, rather than drawing a
  number that changes nothing. Scenario files move to schema version 8;
  every older file still opens, and 2.15.0 and earlier do not open a
  version 8 file.

### Changed

- **The Monte Carlo choices that 2.15.0 called provisional are now
  final.** The percentiles the Statistics tab shows (1, 5, 50, 95 and
  99 %), template 37, and the answers behind the requirements (a crashed
  run counts against them, a confidence level for each, exit status 5)
  stay exactly as they were; they are simply no longer marked as open.

- **Home now shows the templates in groups by category.** The cards used
  to come in the order of their numbers, 01 to 42, which only tells in
  which order we added them. Now they sit under nine headings, from
  **Getting started** to **Deep space and navigation**, each with a line
  on what its templates show, and in each group they go from simple to
  advanced. A category list beside the filter shows one group at a
  time, and the two filters work together; when nothing matches, Home
  says so and **Show all templates** brings them all back. The count
  beside **Templates** now always matches the templates folder. The
  numbers and file names stay as they were, so "template 22" still means
  the same file. The command palette lists the templates in the same
  order with their category, and the template catalog in
  `scenarios/templates/README.md` and the User Manual follow it too.

### Fixed

- **Monte Carlo plot pages no longer pile up in the temporary folder on
  Windows.** When a statistics plot was drawn again while the previous
  one was still loading, the old page (a few megabytes) could not be
  deleted and stayed until you closed the view. It is now tried again a
  moment later.
- **A new Monte Carlo dispersion no longer makes every run fail.** When
  you added a dry-mass, drag-coefficient, SRP-coefficient or body-rate
  dispersion and ran the batch before widening its range, the new
  dispersion still had the same lower and upper bound, and every run
  of the batch failed with a division by zero inside Basilisk. A range
  with no width is now simply that value, so the batch runs and the
  other dispersions draw exactly what they drew before.
- **Cancelling a Monte Carlo batch that uses several processes no longer
  leaves a process behind.** When you cancelled such a batch, one of its
  worker processes could stay running after the batch had stopped,
  waiting for work that never came. It used no CPU, but it stayed until
  you ended it yourself, and it kept SpaceMissionStudio's output open:
  when that output went to another program (a log filter, say), the
  program never finished. This is also what sometimes made our own test
  suite run without end. The process pool replaced the workers that
  Cancel ended, and Cancel did not see the replacements. A batch's
  processes now form one group (a job on Windows) that ends with the
  batch, so nothing is left running.
- **The window no longer stalls while the 3D View draws without a
  graphics card.** On a computer without a usable graphics card, the
  3D View is drawn in software, on every processor, by threads that ran
  at a higher priority than the window itself. Each time the view
  changed size, for example when you moved it into its own window or
  back, the window could wait for that drawing: on our Windows test
  machine a move took up to 64 ms instead of about 8. The window now
  runs at the same priority as the drawing, so it answers at once
  (13.6 ms at most in 60 moves). Background work that the window starts,
  such as a run or a study, gets the same priority as the window, as
  before. The 3D View also draws each new size
  once instead of twice, which halves the drawing after a move and while
  you resize its window.
- **Closing the Monte Carlo results while a plot or report is still
  being prepared no longer shows an error.** The Statistics and
  Sensitivity plots, the statistics and the batch report are prepared in
  the background. If the results view was closed at that moment, the
  background work could report back to a view that was already being
  removed, and on Windows that raised an error in the window. The work
  now reports through a messenger of its own, and a view that has been
  closed simply gets nothing.

### Who should update

- **Anyone who keeps a pointing budget in a spreadsheet:** open
  **Budgets › Pointing**, enter your requirements and sources of error,
  and let **Add Scenario Sensors** bring in your attitude sensors.
  Template 38 has a small pointing budget to start from. In scripts,
  `spacemissionstudio budgets scenario.json --pointing` prints it.
- **Anyone who runs Monte Carlo batches with drag:** add a
  `density_scale` dispersion to see what the atmosphere's uncertainty
  does to your decay. If a batch ever failed on every run just after you
  added a dispersion, or a cancelled batch left a process running, this
  release fixes it.
- **Anyone new to SpaceMissionStudio:** Home now leads you from the
  simplest templates to the advanced ones, group by group, and the five
  new templates show features that no template showed before.
- **Everyone else:** nothing that a run computes has changed. The 37
  templates of 2.15.0 give 2.15.0's results, and their golden outputs
  pass unchanged, byte for byte.
- **Compatibility:** the scenario format moves to version 8, and 2.16.0
  saves every file at version 8, with or without a density scale.
  2.15.0 and earlier refuse such a file ("scenario file is
  schema_version 8, but this build of SpaceMissionStudio only
  understands up to version 7"). If you share scenarios with someone on
  an older version, update together. 2.16.0 opens every file the
  earlier versions saved, and a 2.15.0 file saved again by 2.16.0
  changes only in its version line. The batch summary keeps format 1.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.16.0_amd64.deb` replaces 2.15.0; on Windows, run
  the 2.16.0 setup over 2.15.0. Check each against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **The pointing budget adds up the numbers you give.** It does not
  measure pointing errors from a run yet; that comes later, as its own
  step. A gyroscope brought in by Add Scenario Sensors reads "TBD",
  because its angle error depends on the time between attitude fixes,
  which the scenario does not state yet.
- **The density scale is one number per run,** constant for the whole
  run and the same for every spacecraft with drag. A density error that
  changes with time, place or solar activity is not modelled, and F10.7
  and Ap are not dispersed.
- **The numbers in template 38 are examples,** and each source says so.
  Do not take them for a real spacecraft's.
- **The sensitivity is one drawn value against one outcome,** and the
  percentiles describe the runs and carry no confidence, as in 2.15.0.
- **One CI check of the Basilisk framework is still red on Windows,** as
  in 2.15.0. The framework test
  `LambertInputValidation.RejectsCollinearityBeforeLambdaAndTimeScaling`
  fails in the "Windows (MAX Python)" job with the MSVC 19.52 compiler.
  It belongs to the framework, which SpaceMissionStudio never changes,
  and the installers carry Basilisk 2.12.0 from PyPI.
- **The bundled space weather is 2.13.0's,** with observations to
  2026-11-18: CelesTrak reset the connection when this release was
  prepared. Fetch the current file in **Settings > Reference data**
  before a drag study near today's date.
- **The 3D View without a graphics card is slow,** as before: about 15
  frames a second in software rendering. The window now stays
  responsive while it draws.
- **pillow stays at 12.2.0,** the highest the qualified Basilisk allows;
  its accepted advisories are listed, with the reason, in
  `packaging/audit-exceptions.txt`.

## 2.15.0 (2026-11-24)

SpaceMissionStudio 2.15.0 helps you trust a Monte Carlo batch and
understand what drives it. A batch can now have its own seed: two
batches with different seeds are independent samples, and the same seed
gives exactly the same batch again. A thermal batch counts the runs in
which a node leaves its operating or survival range and, at the
confidence you give, puts an exact upper bound on the true rate. The new
Statistics tab gives each outcome's percentiles and plots its
distribution, and the new Sensitivity tab shows which drawn value drives
which outcome, strongest first.

Before you rely on a batch, the Problems panel now warns you when a
dispersion no longer fits its spacecraft, and a batch shown next to
another scenario says so. Everything a batch says goes into one report,
Markdown to read or JSON for your scripts, from the window or with
`monte-carlo --report`. On the command line, `--summarize` shows a batch
you ran earlier without running it again, and `--runs` and
`--processes` change one batch's size or processes without editing the
scenario. Template 37 shows all of this in a 30-run batch that takes
about a minute.

Two smaller changes come with it. The Home page's Customize and
open... button no longer goes past the edge of the template details,
and the new Monte Carlo plots are written in the background, so even a
batch of 100 000 runs does not pause the window. Nothing that a single
run computes has changed. The scenario file moves to schema version 7
for the seed: 2.15.0 opens every older file, but 2.14.2 and earlier do
not open a file that 2.15.0 saves.

### Added

- **A Monte Carlo batch can now have its own seed.** Until now, two
  batches of the same scenario drew exactly the same values, so a second
  batch told you nothing new (SRelD K-24). Scenario › Monte Carlo has a
  new "Batch seed" field. Leave it at "Not set" and every run draws what
  it drew before, so your earlier batches and their numbers stay as they
  were. Give it a number and each run's draws come from that seed and
  the run's number: another seed gives an independent batch, and the
  same seed gives the same batch again, with one process or with many.
  The batch's summary and its provenance record the seed, `monte-carlo`
  prints it, and Run This Case still reproduces any case of a seeded
  batch exactly.
- **A thermal Monte Carlo now tells you how often a node leaves its
  limits.** For every node with an operating or a survival range, the
  new Node limits tab of Results › Monte Carlo counts the runs whose
  temperature leaves the range at any time step, shows the observed rate
  and, if you give the thermal Monte Carlo a confidence, an exact upper
  bound on the true rate at that confidence (the same Clopper-Pearson
  bound as the requirements). There is no default confidence: without
  one you get the counts and the rate. A run whose draw the model
  refuses counts as leaving every range and is shown apart. The thermal
  batch's summary keeps the table, and `spacemissionstudio thermal
  --monte-carlo` prints it. Template 34's warm battery now shows up
  there directly: 4 of 20 runs above 30 °C.
- **Results › Monte Carlo now shows what your outcomes look like.** The
  new Statistics tab lists every outcome of the batch (where each run
  ended against the batch mean, and the Overview figures it recorded)
  with the number of runs, the minimum, a few percentiles and the
  maximum. Pick a row and you see its empirical distribution: the
  fraction of runs at or below each value, as a step plot that climbs
  to 1. The percentiles are computed exactly as NumPy computes them by
  default, so you can check any of them from the Runs table's CSV. Which
  percentiles you see (1, 5, 50, 95 and 99 % for now) and how they are
  computed are project parameters, `monte_carlo.percentiles` and
  `monte_carlo.percentile_method`.
- **Results › Monte Carlo now tells you which drawn values drive your
  outcomes.** The new Sensitivity tab gives, for each drawn value and
  each outcome, Spearman's rank correlation over the runs that recorded
  both: close to +1 when the outcome always grows with the value, close
  to -1 when it always falls, near 0 when the two are unrelated. The
  table puts the strongest links first and shows how many runs each one
  rests on; a value that does not vary shows "—". Pick a row to see the
  runs as a scatter plot, with each run's number on hover. A project can
  choose Pearson's correlation instead (`monte_carlo.sensitivity_measure`).
  The numbers are worked out in the background the first time you open
  either tab, and each plot's page is written in the background too, so
  even a batch of 100 000 runs does not freeze the window.
- **The Problems panel now warns you when a Monte Carlo dispersion no
  longer fits its spacecraft.** A dispersion of the dry mass, the drag
  coefficient or the SRP coefficient keeps its own numbers. If you then
  edit the spacecraft, the batch would still draw around the old value.
  Now, while Monte Carlo is on, a dispersion whose bounds do not contain
  the spacecraft's value, or whose mean is not that value, is listed in
  the Problems panel, and double-clicking it takes you to the spacecraft's
  field. None of the templates shows it.
- **A batch opened next to another scenario says so.** When you open a
  Monte Carlo batch (or one finishes) and the scenario open in the
  editor is not the one the batch was run with, a warning under the
  title gives both scenario hashes and reminds you that Run This Case
  needs the batch's own scenario.
- **A Monte Carlo batch now gives you a report you can keep.** Results ›
  Monte Carlo has a new Export report... button, and `monte-carlo`
  takes `--report FILE`. You get one file, Markdown (`.md`) to read or
  JSON (`.json`) for your own scripts, with everything the batch says:
  how many runs and processes it used and its seed, the dispersions, the
  spread at the end, every requirement with its estimate, its bound and
  its verdict, the outcome statistics with their percentile method, the
  sensitivity table with its measure, the runs that crashed with what
  they drew, and the provenance (the scenario's hash, each data file's
  hash and the versions). The numbers are the very ones the view shows,
  worked out by the same code, and the file is written in the
  background, so the window never waits for it.
- **`monte-carlo` can show a batch you ran earlier without running it
  again.** `spacemissionstudio monte-carlo --summarize DIR` prints the
  batch's summary, the requirements, the outcome statistics and the
  strongest correlations, and writes its Runs table as CSV
  (`monte_carlo_runs.csv`, or the file you give with `--csv`). Add
  `--report FILE` for the full report. Nothing in the batch folder
  changes. It exits with 5, as after the batch, when a requirement is
  not shown met. A batch run now prints the outcome statistics and the
  strongest correlations too, and can write its Runs table with `--csv`.
- **Run a different number of cases, or on more processes, without
  editing the scenario.** `monte-carlo --runs N` and `--processes N`
  change the batch's size and its processes for that one batch. The
  scenario file stays exactly as it is (so Run This Case still matches
  it), and the batch's `archive.provenance.json` records both the file's
  value and the one used. Every new batch's provenance also records the
  settings it ran with and its dispersions, which the report reads.
- **A new template shows the Monte Carlo tools at work.** Template 37,
  "Monte Carlo: requirements, statistics and sensitivity", is template
  25's satellite as a 30-run batch with a batch seed and two
  requirements with a confidence: one is met, the other shows its
  estimate and bound. The Sensitivity tab finds that the drag
  coefficient drives the orbit's decay. It runs in about a minute in one
  process. Template 25 is unchanged.

### Changed

- **The scenario file is at schema version 7**, which adds the optional
  Monte Carlo batch seed and the thermal Monte Carlo's confidence. Every
  older file still opens, unchanged. A file saved by this version, with
  or without them, does not open in 2.14.2 or earlier. No computed
  result changes, and batches saved by earlier versions open as before.
- **The Monte Carlo editor's "Thread count" is now called "Processes"**,
  which is what it is: each run goes in its own process.
- **The starting attitude of a Monte Carlo dispersion is in degrees in
  the form**, like every other angle in the app. The scenario file keeps
  radians, and a value you do not touch is saved exactly as it was.
- **The "Failed" tile of a Monte Carlo batch shows how many runs failed**
  instead of a list of their numbers. The numbers are in the tile's
  tooltip, and the Runs table lists the failed runs with their status:
  "crashed" for an orbit batch and, new, "failed" for a thermal batch,
  with the values each one drew.
- **The "mean ± 3 sigma" lines of a thermal or operations batch now say
  what they are.** They are now labelled "mean - 3 standard deviations
  (not a probability bound)" and "mean + 3 standard deviations (not a
  probability bound)", and the line under the title says the same. The
  lines themselves have not changed. For how likely a value is, use the
  new Statistics tab, a requirement or, for a thermal batch, the Node
  limits tab.

### Fixed

- **The Home page's Customize and open... button can always be
  reached.** The template details put Open template and Customize and
  open... side by side. When the two were wider than the details column,
  for example with a larger font, the second button went past the
  column's edge, where you could not see or click it. Now it moves below
  Open template when the two do not fit side by side.

### Who should update

- **Anyone who runs Monte Carlo batches:** this release is for you. Set
  a **Batch seed** under **Scenario › Monte Carlo** when you want a
  second, independent batch, read the new Statistics and Sensitivity
  tabs of **Results › Monte Carlo**, and keep the batch's report with
  **Export report...**. Open template 37 to see it all on one batch. In
  scripts, `spacemissionstudio monte-carlo --summarize DIR` reads a
  batch without running it, and `--report FILE` writes its report.
- **Anyone who runs a thermal Monte Carlo:** the new Node limits tab
  counts the runs outside each node's range. Give the thermal Monte
  Carlo a confidence to get the bound as well.
- **Everyone else:** nothing that a run computes has changed. The 36
  templates of 2.14.2 give 2.14.2's results, and their golden outputs
  pass unchanged, byte for byte.
- **Compatibility:** the scenario format moves to version 7, and 2.15.0
  saves every file at version 7, with or without a seed. 2.14.2 and
  earlier refuse such a file ("scenario file is schema_version 7, but
  this build of SpaceMissionStudio only understands up to version 6").
  If you share scenarios with someone on an older version, update
  together. 2.15.0 opens every file the earlier versions saved,
  unchanged, and a 2.14.2 file saved again by 2.15.0 changes only in its
  version line. Batches saved by earlier versions still open, and a
  batch without a seed draws what it drew before. The batch summary
  keeps its format: 2.15.0 only adds optional keys, which older versions
  ignore.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.15.0_amd64.deb` replaces 2.14.2; on Windows, run
  the 2.15.0 setup over 2.14.2. Check each against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **The batch seed relies on how Basilisk 2.12.0 seeds a run.** The
  seed takes effect after Basilisk's own seeding and before the draws.
  A Basilisk version that seeds in another order fails every run of a
  seeded batch with a message; it does not draw other values silently.
  A batch without a seed is not affected.
- **Some Monte Carlo choices are provisional.** The percentiles shown
  (1, 5, 50, 95 and 99 %) and the new template 37, instead of a changed
  template 25, are the project's choices until the owner decides. The
  same is true of the answers to the Monte Carlo plan's open questions
  Q1 to Q8. They can change in a later release.
- **The sensitivity is one drawn value against one outcome.** It shows
  what goes with an outcome, not what causes it, and does not separate
  the effects of several drawn values. The percentiles describe the
  runs and carry no confidence. The node limits' bound, like a
  requirement's, is one-sided and assumes independent runs.
- **Batches made by 2.14.2 or earlier** have no node limits and did not
  record their processes and dispersions: run a thermal batch again for
  its node limits; the report of an older batch says what it lacks.
- **A requirement limits one outcome,** and **Run This Case needs the
  batch's own scenario and data,** as in 2.14.0.
- **One CI check of the Basilisk framework is still red on Windows,** as
  in 2.14.2. The framework test
  `LambertInputValidation.RejectsCollinearityBeforeLambdaAndTimeScaling`
  fails in the "Windows (MAX Python)" job with the MSVC 19.52 compiler.
  It belongs to the framework, which SpaceMissionStudio never changes,
  and the installers carry Basilisk 2.12.0 from PyPI.
- **Moving the 3D View into its own window, or back, can take 64 to
  73 ms** on the Windows CI runner, above the 50 ms the interface aims
  at. The Budgets area is quick since 2.14.2.
- **The bundled space weather is 2.13.0's,** with observations to
  2026-11-18: CelesTrak reset the connection when this release was
  prepared. Fetch the current file in **Settings > Reference data**
  before a drag study near today's date.
- **The 3D View without a graphics card is slow,** as before: about 15
  frames a second in software rendering.
- **pillow stays at 12.2.0,** the highest the qualified Basilisk allows;
  its accepted advisories are listed, with the reason, in
  `packaging/audit-exceptions.txt`.

## 2.14.2 (2026-11-23)

SpaceMissionStudio 2.14.2 is a small patch on top of 2.14.1. The
Budgets area now appears at once when you open it or move it into its
own window and back, also on a slow Windows machine, where it could
make the window pause for up to about 80 ms. It looks exactly as
before. Nothing the tool computes has changed, and 2.14.1 and 2.14.2
open each other's files.

### Fixed

- **The Budgets area shows quickly again on a slow Windows machine.**
  Showing it, or moving it into its own window and back, took 50 to
  81 ms on such a machine and made the window pause. The Equipment
  page's wrapped note made Qt measure every hidden area at each show.
  The areas' pages now tell Qt that their height does not depend on
  their width, and the area shows in about 1 ms on Linux (8 to 11 ms
  before). It looks exactly as before (SRelD K-40).
- **The Inspector no longer changes width at a random moment.** When a
  hidden area became wider (Timeline's row of filters, once a scenario
  is open), the window kept its old layout until some other change: the
  Inspector beside the area stayed wider than the areas allow, then
  narrowed later. Run > Thermal's sweep table could then scroll sideways
  at 1280 px. The window now lays out again as soon as a hidden area
  changes its size.

### Who should update

- **Anyone who uses the Budgets area on Windows:** it no longer makes
  the window pause when it opens or moves.
- **Everyone on 2.14.1:** the update is small and safe. Nothing that a
  run computes has changed, and the scenario format is still version 6.

### Known limits

- The bundled space weather is still 2.13.0's (observations to
  2026-11-18): CelesTrak refused the connection when this release was
  prepared. Fetch the current file before a drag study (Home, or
  **Settings > Reference data**).

## 2.14.1 (2026-11-23)

SpaceMissionStudio 2.14.1 is a small patch on top of 2.14.0. The first
Monte Carlo batch or case of a session no longer makes the window
pause: the library that a batch needs now loads in the background,
where the batch runs, so the start feels instant. Nothing the tool
computes has changed, and 2.14.0 and 2.14.1 open each other's files.

The other fix removes a rare error message that could appear when a
window or a form was closed and later tidied away, such as "Slot
'MainWindow::' not found". Its cause is now found and fixed. The rest
of the release is for the project itself: its automatic tests try a
reference data download again when the server has a short outage.

### Fixed

- **Starting the first Monte Carlo batch or case no longer freezes the
  window for a quarter of a second.** Both need pandas, and the window
  used to load it on its own thread before the batch or the case
  started, which held everything for about 280 ms the first time in a
  session. The batch's or the case's own background thread now loads it,
  and starting takes well under a millisecond of the window's time. That
  load was once moved to the window's thread because a plot drawn at the
  same moment could fail on a half-loaded pandas; the plots now wait for
  the load to finish instead, which only happens if one is drawn in
  exactly that quarter of a second.
- **No more "Slot '...' not found" errors when a window or a list is
  freed.** When Python's garbage collector freed a closed window or
  form, it could delete a list or a tab page before the widget that held
  it, and the list's or the tab's last signal then went to a widget that
  was already half gone. You saw an error such as "Slot 'EmptyStack::' not
  found" or "Slot 'MainWindow::' not found". Those signals now reach a
  widget only while it is alive (SRelD K-44). The Monte Carlo editor's
  Requirements list uses the shared list-or-empty-state widget again.
- **CI tries a reference data download again before it gives up.** On
  2026-11-22 the ITU server answered "not found" for the ITU-R P.676-13
  data file for a few minutes, and CI stopped before running a single
  test. Each download step now makes up to four attempts, a minute
  apart, and still fails if the last one does. The long stress run of
  the whole suite now uses the same software graphics set-up as CI, so
  its 3D View and map tests run as they do there. The app itself is
  unchanged.

### Who should update

- **Anyone who runs Monte Carlo batches or runs a case again:** the
  first start of a session no longer holds the window for about a
  quarter of a second.
- **Everyone on 2.14.0:** the update is small and safe. Nothing that a
  run computes has changed: the 36 templates give 2.14.0's results, and
  the golden outputs pass unchanged.
- **Compatibility:** the scenario format is unchanged (schema version
  6), and so are the templates, the command line, the exported files
  and the batch folders. 2.14.0 and 2.14.1 open each other's files.
  2.13.1 and earlier still refuse a file saved at version 6, as they
  refuse 2.14.0's.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.14.1_amd64.deb` replaces 2.14.0; on Windows, run
  the 2.14.1 setup over 2.14.0. Check each against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **One rare test fault is still unexplained.** On Windows, the child
  process of one start-up check once ended with an access violation and
  no output. It has not come back, could not be reproduced, and has not
  been reported from use of the app.
- **Two batches of the same scenario still draw the same values,** as
  in 2.14.0. A batch seed is planned for the next Monte Carlo phase.
- **A requirement limits one outcome,** and **Run This Case needs the
  batch's own scenario and data,** as in 2.14.0.
- **One CI check of the Basilisk framework is still red on Windows,** as
  in 2.14.0. The framework test
  `LambertInputValidation.RejectsCollinearityBeforeLambdaAndTimeScaling`
  fails in the "Windows (MAX Python)" job with the MSVC 19.52 compiler.
  It belongs to the framework, which SpaceMissionStudio never changes,
  and the installers carry Basilisk 2.12.0 from PyPI.
- **The bundled space weather is 2.13.0's,** with observations to
  2026-11-18: CelesTrak reset the connection when this release was
  prepared. Fetch the current file in **Settings > Reference data**
  before a drag study near today's date.
- **The Budgets area can take 50 ms or more to show on a slow Windows
  machine,** as in 2.14.0.
- **The 3D View without a graphics card is slow,** as before: about 15
  frames a second in software rendering.
- **pillow stays at 12.2.0,** the highest the qualified Basilisk allows;
  its accepted advisories are listed, with the reason, in
  `packaging/audit-exceptions.txt`.

## 2.14.0 (2026-11-22)

SpaceMissionStudio 2.14.0 makes a Monte Carlo batch answer the question
you usually ran it for: does the design meet its requirement, and how
sure can you be? Every run of a batch now keeps its headline figures,
such as the lowest altitude, the delta-V or the lowest battery charge.
You can state requirements on them in the scenario, each with a
confidence you choose, and the batch reports how many runs missed each
one together with an exact upper bound on the true failure rate, so a
handful of clean runs is never mistaken for proof.

When one case looks odd, you can now run exactly that case again, with
the draws and random seeds it had in the batch, and study it as a normal
run with every plot. A crashed run no longer disappears from the table:
it is listed with the values it drew. Nothing that a single run computes
has changed. To hold the requirements, the scenario file moves to schema
version 6: 2.14.0 opens every file that 2.13.1 and earlier saved, but
files saved by 2.14.0 do not open in 2.13.1 or earlier.

### Added

- **Monte Carlo batches can now tell you whether a requirement is met,
  and how sure you can be.** Under Scenario › Monte Carlo you can list
  requirements such as "the lowest altitude stays at least 400 km" or
  "delta-V stays at most 2 m/s", each with the confidence you want and,
  if you like, the probability of failure you can accept. After the
  batch, the new Requirements tab of Results › Monte Carlo shows for
  each one how many runs were judged, how many missed it, the observed
  rate, and an exact upper bound on the true rate at your confidence
  (the Clopper-Pearson bound). With an allowed probability you get a
  plain verdict, "met" or "not shown", and a tile counts the
  requirements met. The bound sits right next to the estimate on
  purpose: twenty runs without a single failure still only show a
  failure rate below about 14 % at 95 % confidence. There is no default
  confidence: you choose it per requirement. `spacemissionstudio
  monte-carlo` prints the same table and exits with status 5 when a
  requirement is not shown met, so a script can tell "it ran but does
  not meet its requirement" from "a run failed" (still status 3).
- **Every Monte Carlo run now keeps its headline figures.** Each run
  records what Results › Overview would show for it on its own: run
  length, orbital period, lowest and highest altitude, delta-V,
  propellant used, mean semi-major axis change, lowest link margin,
  lowest battery charge, passes, contact time, eclipses, eclipse time
  and data downlinked, whenever the run recorded what the figure comes
  from. The Runs table and its CSV export gain a column per figure, and
  the command line prints each figure's lowest and highest value over
  the runs. Measured on the 3-day template 25, this adds a few
  milliseconds to a case of about 4.5 seconds.
- **A crashed run now shows what it drew.** The Runs table lists crashed
  runs with their drawn values and the status "crashed", so you can see
  which inputs made a case fail. Cases you stop by cancelling a batch
  are not listed as crashed.
- **Any Monte Carlo case can be run again on its own.** Pick a run in
  Results › Monte Carlo › Runs and choose **Run This Case** (the button
  under the table, the right-click menu, Ctrl+Shift+R or the command
  palette). The case runs again with exactly the draws and random seeds
  it had in the batch, and opens in Results as a normal run with every
  plot, the events and the Overview, so you can see in detail why case
  7 came so close to the limit. A case that crashed in the batch crashes
  again with its own error, which the Log shows in full. On the command
  line, `spacemissionstudio monte-carlo SCENARIO --archive-dir DIR
  --case 7 --out-dir case7` does the same and writes what `run
  --out-dir` writes; scripts use `api.monte_carlo_case`. The run's
  provenance names the batch folder, the case and the batch's scenario
  hash. If the scenario changed since the batch, the case is not run,
  because the same case number would then be a different case: the
  Problems panel (or the command line) shows both scenario hashes and
  tells you to open the batch's own scenario first. The same goes for
  the reference data: if a file the case used, such as the space weather,
  has changed since the batch (say, a newer download), the case is not
  run, and you are told which file changed and how to get the batch's
  numbers back.

### Changed

- **The scenario file is at schema version 6**, which adds the optional
  Monte Carlo requirements. Every older file still opens, unchanged.
  A file saved by this version, with or without requirements, does not
  open in 2.13.1 or earlier. No computed result changes, and batches
  saved by earlier versions open as before.

### Who should update

- **Anyone who runs Monte Carlo batches:** this release is for you.
  Add a requirement under **Scenario › Monte Carlo › Requirements**, run
  the batch, and read the verdict on **Results › Monte Carlo ›
  Requirements**; the [Monte Carlo chapter](docs/user-manual/monte-carlo.md)
  walks through it. In scripts, `spacemissionstudio monte-carlo` now
  exits with status 5 when a requirement is not shown met.
- **Everyone else:** nothing that a run computes has changed. The 36
  templates give 2.13.1's results, and the golden outputs pass
  unchanged.
- **Compatibility:** the scenario format moves to version 6, and 2.14.0
  saves every file at version 6, with or without requirements. 2.13.1
  and earlier refuse such a file ("scenario file is schema_version 6,
  but this build of SpaceMissionStudio only understands up to version
  5"). If you share scenarios with someone on an older version, update
  together. 2.14.0 opens every file the earlier versions saved, and a
  2.13.1 file saved again by 2.14.0 changes only in its version line.
  Batch folders keep their format: 2.14.0 opens batches made by 2.13.1,
  and 2.13.1 opens a 2.14.0 batch without the new columns.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.14.0_amd64.deb` replaces 2.13.1; on Windows, run
  the 2.14.0 setup over 2.13.1. Check each against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **Two batches of the same scenario still draw the same values.**
  Basilisk's Monte Carlo controller seeds each run from its number, so a
  second batch repeats the first (SRelD K-24). A batch seed is planned
  for the next Monte Carlo phase.
- **A requirement limits one outcome.** Its bound is one-sided and
  assumes independent runs with one probability of failure each. There
  is no requirement on a combination of outcomes, no outcome from other
  series (a pointing error, a wheel speed), and a crashed run counts as
  not meeting every requirement.
- **Run This Case needs the batch's own scenario and data.** If the
  scenario or a reference data file, such as the space weather, has
  changed since the batch, the case is refused rather than run with
  other inputs. Batches made by 2.13.1 or earlier did not record their
  data files, so their cases are not checked for them. A case runs
  without the live 3D View.
- **The first Monte Carlo start of a session holds the window for about
  0.3 s** while a library loads, above the 50 ms the interface aims at.
  This was already so for a batch, and is now also so for a case run
  again.
- **One CI check of the Basilisk framework is still red on Windows,** as
  in 2.13.1. The framework test
  `LambertInputValidation.RejectsCollinearityBeforeLambdaAndTimeScaling`
  fails in the "Windows (MAX Python)" job with the MSVC 19.52 compiler.
  It belongs to the framework, which SpaceMissionStudio never changes,
  and the installers carry Basilisk 2.12.0 from PyPI.
- **The bundled space weather is 2.13.0's,** with observations to
  2026-11-18: CelesTrak reset the connection when this release was
  prepared. Fetch the current file in **Settings > Reference data**
  before a drag study near today's date.
- **The Budgets area can take 50 ms or more to show on a slow Windows
  machine,** as in 2.13.1.
- **The 3D View without a graphics card is slow,** as before: about 15
  frames a second in software rendering.
- **pillow stays at 12.2.0,** the highest the qualified Basilisk allows;
  its accepted advisories are listed, with the reason, in
  `packaging/audit-exceptions.txt`.

## 2.13.1 (2026-11-20)

SpaceMissionStudio 2.13.1 is a small patch on top of 2.13.0, and its
most important fix is one you will hopefully never have noticed. Now
and then the window could crash while a run, an export or the start-up
checks were busy in the background; the main cause turned out to be
Python's garbage collector tidying up the window from the wrong thread,
and it now only ever runs on the window's own thread.

The rest is polish that the UI audit left over. Event bands and some
Timeline events no longer borrow the colours of the data, a value that
barely moves gets short tick labels, reaction wheels are called by their
names, and the Budgets › Power and thermal sweep tables fit a 1280 px
window. Nothing the tool computes has changed, and 2.13.0 and 2.13.1
open each other's files.

### Fixed

- **Plots read more clearly in four small ways.** The shaded event
  bands behind the Results plots (eclipses, passes, burns and the rest)
  are now a quiet grey, and a mode change is a grey dashed line, so a
  band can no longer be mistaken for one of the lines in front of it.
  The Timeline draws model-analysis, thermal-limit and planned-activity
  events in a neutral grey rather than the blue reserved for the main
  action and for selection. A value that barely moves, such as an
  osculating inclination that drifts by a hundred-billionth of a degree,
  now gets short tick labels like "97.03001" instead of
  "97.03000000000399"; the plotted values are untouched. And reaction
  wheel lines carry the wheel's name from the scenario ("rw-1") in the
  legend, the readout and the Compare tab, where they used to say
  `wheel_0`. The series names, the CSV columns and every exported file
  stay exactly as they were.
- **Run › Thermal › Notes writes each check with three significant
  figures.** The energy residual column showed 5.11e+03 next to 4.9e+03,
  because a trailing zero was dropped; it now reads 4.90e+03, and the
  throughput and half-step columns follow the same rule.
- **Budgets › Power fits beside the Inspector.** On a 1280 px window
  with the Inspector open, the table of the items scrolled sideways
  inside itself. Its number headings now sit on two or three lines, the
  name above the unit, as on the Equipment page, and the page's tables
  fit. A table that still cannot fit its headings scrolls sideways and
  keeps its first column whole.
- **The thermal sweep table fits at 1280 px.** Each column heading is
  now the node's name over "min [°C]" or "max [°C]", so a sweep of
  template 33 no longer scrolls sideways, with or without the
  Inspector.
- **Home writes a dash as a dash.** A few template descriptions showed
  "--" where a dash belongs; Home now shows "–". The template files
  themselves are unchanged.
- **The heater energy column reads "Wh".** Run › Thermal › Heaters and
  radiators wrote "W·h"; it now writes watt-hours the way the rest of
  the window does.
- **The window could crash now and then while something ran in the
  background:** at start-up, during a run, or while an export was being
  written. Python's garbage collector ran in whichever thread happened to
  be allocating, and when it ran in a worker it could tear down parts of
  the window from that worker. Qt does not allow that, and the process
  stopped with an access violation or a segmentation fault. Garbage is
  now collected on the window's own thread only, and the start-up
  warm-ups no longer import their heavy packages at the same time as each
  other or as a run (SRelD K-44). Two small event filters also no longer
  keep their own Python state, so Qt can call them safely at any time.

### Who should update

- **Everyone on 2.13.0:** the crash fix alone is worth it, and nothing
  you computed before changes.
- **Anyone who reads plots closely:** event bands, mode changes and the
  extra Timeline events are now grey, so only the data and your
  selection carry colour, and wheel lines are named after the wheels in
  your scenario.
- **Anyone on a 1280 px wide screen:** Budgets › Power and the thermal
  sweep table fit, also with the Inspector open.
- **Compatibility:** the scenario format is unchanged (schema version
  5), and so are the templates, the command line, the exported files
  and every result. 2.13.0 and 2.13.1 open each other's files.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.13.1_amd64.deb` replaces 2.13.0; on Windows, run
  the 2.13.1 setup over 2.13.0. Check each against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **Two rare test faults are still unexplained.** The crash fixed here
  accounts for two of the four faults seen in CI on 2026-11-19. The other
  two, a Windows access violation in a separate process that builds a
  plot and a Qt "slot not found" message in a template wizard test, have
  not come back and could not be reproduced. Neither has been reported
  from use of the app.
- **One CI check of the Basilisk framework is still red on Windows,** as
  in 2.13.0. The framework test
  `LambertInputValidation.RejectsCollinearityBeforeLambdaAndTimeScaling`
  fails in the "Windows (MAX Python)" job with the MSVC 19.52 compiler.
  It belongs to the framework, which SpaceMissionStudio never changes,
  and the installers carry Basilisk 2.12.0 from PyPI. The owner decided
  to merge with this one check red; SpaceMissionStudio's own workflow,
  which tests and builds the release, is a separate check.
- **The bundled space weather is 2.13.0's,** with observations to
  2026-11-18. Fetch the current file before a drag study near today's
  date.
- **The Budgets area can take 50 ms or more to show on a slow Windows
  machine,** as in 2.13.0.
- **The 3D View without a graphics card is slow,** as before: about 15
  frames a second in software rendering.
- **pillow stays at 12.2.0,** the highest the qualified Basilisk allows;
  its accepted advisories are listed, with the reason, in
  `packaging/audit-exceptions.txt`.

## 2.13.0 (2026-11-20)

SpaceMissionStudio 2.13.0 is about a window that feels finished. Every
view was photographed and checked, and this release works through what
that audit found: forms share one grid and one page margin, every table
looks and behaves the same, plots use colours that are easy to tell
apart, and dialogs, notes and empty lists all speak the same quiet
language. The way runs are computed is unchanged, and files move
freely between 2.12.0 and 2.13.0.

Most of the changes are small on their own, but you notice them
together. Each view now has a single accent button, so the top bar's
**Run** is always the thing to press, and it says why when it cannot
start. Empty views say what they are waiting for and offer the action
that fills them. Lists and fields name things the way you would ("Star
tracker", "Sun pointing") instead of showing internal codes, and groups
of values sit in short sheets with their units rather than in runs of
numbers. The Settings page, the top bar, the panels, the status bar,
the thermal page, Home, the command palette and About were all
reworked, and the bundled space weather is current again.

### Changed

- **The bundled space weather is current again.** CelesTrak's file,
  downloaded on 2026-11-19: observations to 2026-11-18 and CelesTrak's
  daily forecast to 2027-01-02 (they ended on 2026-11-14 and 2026-12-29
  in 2.8.0 to 2.12.0). CelesTrak also revised its 81-day averages from
  2026-10-08, so drag on dates from 2026-10-08 to 2027-01-02 changes.
  Later dates use NASA MSFC's November 2026 prediction, as before, so no
  template's results change.

### Fixed

- **Empty states everywhere** (UI audit batch B3). An empty view, list or
  panel now says what it is waiting for, with the action that fills it,
  in one style across the window. The ground station, spacecraft and
  plot lists, the mission sequence and the IDM-CIC import's devices no
  longer show a blank box, and Edit and Remove stay off until you select
  a row. A short list is as tall as its rows.
- End of Life shows its results first, with the inputs below them in a
  section you can fold. Before an estimate it says so instead of showing
  an empty plot box.
- Run › Plan says what a plan is and opens template 35 when the scenario
  has no operations section. It no longer tells you to edit JSON.
- The Problems panel says "No scenario is open" when none is, instead of
  "the scenario is valid".
- The Timeline says "No events in this run" once, with the reasons as a
  short list. Run › Design Checks offers Check before the first check.
  Run › Thermal › Heat flows asks for a node in one compact line, so the
  table gets the room.
- **One primary action, stable headers** (UI audit batch B2). Each view
  now has at most one accent button: the top bar's Run. The Run area's
  own Run, Check, Estimate and the empty states' buttons are plain
  buttons. On Home, Open template is the accent until a scenario is open.
- Run is disabled when no run can start: with no scenario, with an error
  in the scenario or while a run goes. Its tooltip and its command
  palette entry say why. Clear Time Cursor is enabled only while a time
  cursor is set.
- Every area shows its title in a header of one height, Reports, Home
  and Settings too, so the tab rows no longer jump between areas. A
  header without room for its buttons' names shows their icons. The
  breadcrumb names the Reports page.
- The top bar's Save always says Save; the save state stays in the line
  beside the scenario name, now with its own icon. Run and the other
  buttons no longer move when you change the run mode or when the
  problem count appears. With the Inspector open at 1280 px the search
  field shows only its icon and Ctrl+K, so the save state stays readable.
- **Value sheets instead of sentences** (UI audit batch B5). The default
  control gains, the Overview's orbit, what Budgets and End of Life take
  from the last run, and the IDM-CIC import's preview now show one value
  per row with its unit, not a line of numbers. The last run's start time
  reads like 2026-11-17T18:49:48Z.
- Results › Overview adds the orbital period and the altitude (or the
  lowest and highest altitude) when the run recorded the orbit, gives
  every card the same height, and writes the battery's unit as Wh.
- A warning is written out in one place, the Problems panel. The line
  under the scenario editor ("✓ valid" and the warnings) is gone, and the
  run's warnings moved from Results › Plots to the Problems panel, where
  hovering a row shows its rule. The top bar and the status bar keep the
  count, which opens the panel.
- The status bar names the file you opened or saved instead of printing
  its whole path; the path is in its tooltip.
- Messages that pointed at files of the source tree (such as
  docs/models/reentry.md or SpaceMissionStudio/README.md) now point at
  the user manual's section.
- The 3D View's scale note is one line, shown in the views where it
  helps, and the dark strip at the right edge of the view is gone.
- **Labels instead of identifiers** (UI audit batch B4). The sensor and
  actuator lists name each device's kind ("Star tracker: st-1", not
  "star_tracker: st-1"), and so does the Kind field. The FSW mode field
  names the guidance modes as the Overview does ("Sun pointing", not
  "sunSafePoint"), and the central body and third-body fields name the
  bodies ("Mars barycentre"). The scenario file keeps the codes: it is
  written exactly as before.
- Scenario › Assumptions names each parameter ("Residual propellant
  fraction") with its key as a muted second line, right-aligns the
  numbers and shows the areas as section headings. Tables have no grid
  lines, their headings are left-aligned (a column of numbers right),
  and a heading row no longer looks selected.
- The Reference data window lists the tabular atmosphere's files as
  atmosphere tables, not SPICE kernels, shows each status as a word with
  its icon ("Present", "Out of date"), writes "–" for a file without
  dates and fits a 1280 x 720 screen without a sideways scroll bar.
- The window writes a dash as "–", not "--", and writes units as °, m²,
  kg·m² and Wh instead of deg, m^2, kg*m^2 and W*h; so does the user
  manual. File formats, JSON keys and the command line are unchanged.
- **One form grid and page inset** (UI audit batch B6). Every page of
  every area starts its content 16 px from its edges; Results › Output,
  the JSON page and Reports › Flight Software had no margin. On each
  page the fields of all its forms start at one x, a long label wraps
  instead of pushing the fields right, a drop-down list is at most
  320 px wide (a long entry ends in "…") and a number field at most
  224 px. Run › End of Life's numbers are number fields with their unit.
- The Scenario area's first form is **General** (it was a third
  "Scenario"), and the scenario tree is wide enough for "Power /
  propulsion / link budget".
- A disabled field or button says why in its tooltip and what turns it
  on: the Pace of the live 3D View, Degree/order, Gravity from the shape
  model, a dry mass the 3D model gives, the re-entry Estimate and more.
- The 3D model's thermal editor has six tabs that fit the page (Nodes,
  Faces, Couplings, Heat loads, Cases, Solver) instead of ten cut ones.
  Its tables have no grid lines, are as tall as their rows and fit the
  page's width; a list with no row shows Add.
- Scenario › Monte Carlo keeps its lines at the top of the page, and the
  third bodies are check boxes in the form, not a list in a framed box.
- **Settings page controls and keyboard table** (UI audit batch B7).
  Settings › Appearance picks the theme in a segmented control (System,
  Light, Dark). Settings › Layout shows the menu bar, the panels, the
  status-bar details and icons-only navigation as check boxes. Reset
  Layout, Reference Data..., About, the licences and the manual are
  framed buttons. They looked like plain text before. Each control
  follows its command, so the menu, the shortcut and the palette agree
  with it.
- The commands in the area headers (Scenario's 3D Model and Change
  History, the Run area's controls, Results' Clear Time Cursor) are
  framed buttons in both themes.
- Settings › Keyboard is a table that fills the page's width, with
  left-aligned headings, no grid lines and the keys in the monospace
  font. Ctrl+C copies it.
- The Settings sections line their fields up on one column. A drop-down
  list sized to its entries shows them whole: "100 %" read "10…" in
  Settings, and "As fast as possible" was cut on the Run page.
- **Top bar, panels, status bar and toasts** (UI audit batch B8). The
  top bar spans the window under the menu bar, so the Inspector starts
  under it and the scenario's state reads whole at 1280 px ("Unch…"
  before). A window narrower than 1440 px starts without the Inspector,
  which opens 320 px wide (380 px before). Each panel's title bar has
  Float and Close buttons of the interface's size, with tooltips, that
  Tab reaches.
- Notes (toasts) sit in the work area, above the status bar and beside
  the panels, and move up so that they cover no button, field or link;
  a click on one goes to what is under it. "New blank scenario" covered
  a link of the scenario guide. A short note is one line.
- A status-bar message that names a long path is shortened in the
  middle, so the file name stays in view; pointing at the bar shows all
  of it. With no scenario open, the status bar no longer says "No run
  yet" and "No problems".
- On wide screens a Scenario form's scroll bar sits beside the Inspector
  instead of in the middle of the window. Section titles ("Appearance")
  start where the line under them starts. The top bar's Undo, Redo and
  Save are framed buttons, as the area headers' commands. A layout saved
  by an earlier version opens the default layout once.
- **One table style, no cut headings** (UI audit batch B9). Reports ›
  Exports fits the window at 1280 px, with the Inspector open or closed:
  no sideways scroll, and the last column is in view. A long text ends in
  "…" and shows whole under the pointer. The line over the table no
  longer carries a developer's remark about version 1.1.0.
- Every table has the same look: headings on the left (a number's on
  the right), no grid lines and rows 26 px high. This includes the
  Problems panel, which also lost the frame inside its panel, the
  Budgets grids, Run › History, the readouts, the scenario overview, the
  SIL comparison and the editors' tables.
- The thermal model's tables never cut a heading. The headings are
  short, with the unit ("C [J/K]" for the capacitance), and name the
  field in full under the pointer. A table too wide for the window
  scrolls sideways on its own, for example the conductors with the
  Inspector open at 1280 px.
- The Reference data window names each file's kind from Basilisk's own
  list of support data, so no file is called a SPICE kernel by default.
- The Flight Software card names the pointing mode ("Sun pointing"),
  not its code ("sunSafePoint").
- **Distinct series colours and display units in plots** (UI audit
  batch B10). The plot colours are new. The x and z lines of a position
  plot were two purples that were hard to tell apart. Now every pair of
  the first six colours differs clearly in both themes, also with a
  red-green or a blue-yellow colour-vision deficiency, and each colour
  reads against the plot background.
- Settings › Plot units says what it does: "Display units (altitudes in
  km, °, h)". Position stays in m and velocity and delta-V in m/s, by
  the owner's rule. With the display units a body rate and a gyroscope
  now read degrees per second, and a wheel speed RPM. "As recorded"
  shows rad/s and seconds. The Thermal plots' time axis follows the
  choice too. Axis titles write the
  unit as the rest of the window does ("Inclination [°]", "Torque
  [N·m]"). The exported files do not change.
- End of Life draws perigee and apogee in plot colours instead of the
  accent, names the re-entry line in its legend and labels its axis
  "Altitude [km]". The 3D View and the live map draw spacecraft in the
  colours made for a dark background in both themes, as they show them
  on black space and on the Earth's image.
- **Thermal page values, studies and header** (UI audit batch B11).
  Run › Thermal has one **Save...** button. Its menu saves everything to
  a folder, or the temperature plot as SVG or PNG; the files are the
  same as before. The findings count is a chip with a warning icon, and
  **Show in Problems** is a button.
- The status line says how many cases were solved. Each case's start
  and its solution checks are now a table on the **Notes** tab, with the
  beta angle beside it. The notes no longer repeat the case's name
  ("nominal: nominal: ...") or a note that several cases share, and they
  write units as the window does (W/m², °).
- The thermal page's own window fits on a small screen again: no tab
  makes the page wider than its header. The window's toasts no longer
  raise errors after a window is closed.
- **Summary** gives each node a status with an icon and words ("Below
  operating", "Within limits"), and the operating range in one column.
  Node and heater names are on the left.
- **Heat flows** gives the table the room once a node is picked: the
  table is as tall as its rows and the plot takes the rest. Kinds of heat
  that are zero for every node are hidden. The thermal tables no longer
  scroll sideways at 1280 px, with the Inspector open or closed.
- **Studies** offers the parameters by name and unit ("Heater battery
  heater A: power [W]"), with the path on hover. **Other parameter**
  still takes any path. **Monte Carlo...** says why it is off and what
  turns it on, and so do Save..., Solve and the 3D model's time slider.
- A heading's unit on its own line stays there. The Timeline's columns
  were meant to show it so.

- **Home, command palette, run pages, log and dialogs** (UI audit batch
  B12). Home's template cards are as tall as their title and kind, and
  the selected card has an accent edge. A card has no buttons of its
  own: Open template opens the selected one (so do a double-click and
  Enter), and Customize and open... runs the wizard first.
- Home's recent list says what it lists: a scenario file you open or
  save. A template opens unsaved, so it is listed once you save it. The
  list follows an open or a save at once.
- The command palette shows each shortcut in a column of its own at the
  right, in the monospace font. A command that cannot run now says why,
  under its name and on hover. Every command the window turns off now
  has a reason.
- The window writes a path with "›" only: Run › Run, the tooltips, the
  palette and the Problems panel.
- Run › Run in SIL mode shows the "Spacecraft" label only with its list.
- Run › Log no longer fills with about 60 "x% complete" lines per run:
  the progress is in the status bar, and the log file keeps the lines.
- About is a small window in the app's look, with the version, the
  Basilisk version, the licence and buttons for the licences and the
  manual. A confirmation shows the theme's caution sign, not a question
  mark.
- The Problems panel keeps the warnings listed while the scenario has an
  error, under the errors.
- Reports › Exports wraps its long entries onto more lines, so each reads
  whole at 1280 px with the Inspector open. The Budgets grids fit the
  window at 1280 px: long headings are two lines, and the three grids
  under the equipment list share the row by what each needs.
- Moving a view into its own window no longer fails now and then with an
  error about a "QWidgetItem". Reading a layout's items left stale
  references behind, and a new window could pick one of them up. The
  window now reads layout items in a way that leaves nothing behind.

### Who should update

- **Everyone who uses the window:** forms, tables, plots and dialogs are
  consistent across the app, and the window tells you why a command is
  off and what turns it on. Nothing you computed before changes.
- **Anyone on a 1280 px wide screen:** Reports › Exports, the thermal
  page, the Reference data window and the Budgets grids fit without a
  sideways scroll bar, and the Inspector starts closed on a window
  narrower than 1440 px.
- **Anyone who reads plots closely,** including with a red-green or
  blue-yellow colour-vision deficiency: the first six series colours
  differ clearly in both themes, and the display units now cover body
  rates, gyroscopes and wheel speeds.
- **Keyboard users:** the command palette shows every shortcut in its
  own column and explains a command that cannot run.
- **Anyone running drag studies near today's date:** the bundled space
  weather has observations to 2026-11-18.
- **Compatibility:** the scenario format is unchanged (schema version
  5). 2.12.0 and 2.13.0 save the 36 templates and a file with a
  `budgets` section byte for byte the same, and each opens every file
  the other saves. Results, the command line and the files it writes are
  as in 2.12.0. Run › Log no longer lists the run's progress lines; the
  log file still has them.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.13.0_amd64.deb` replaces 2.12.0; on Windows, run
  the 2.13.0 setup over 2.12.0. Check each against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **One CI check of the Basilisk framework is red on Windows, and it
  does not affect SpaceMissionStudio's results.** The repository also
  runs the Basilisk framework's own tests. On GitHub's newer Windows
  runner (image 20261111, with the MSVC 19.52 compiler) the framework
  test `LambertInputValidation.RejectsCollinearityBeforeLambdaAndTimeScaling`
  fails in the "Windows (MAX Python)" job; it passes with MSVC 19.51.
  That test and that build belong to the framework, which
  SpaceMissionStudio never changes, and the installers carry Basilisk
  2.12.0 from PyPI, not a build from this repository. The owner decided
  on 2026-11-19 to merge with this one check red. SpaceMissionStudio's
  own workflow, which tests and builds the release, is a separate check.
- **Rare crashes around background threads were seen in testing.** On
  2026-11-19 three intermittent faults turned up in CI and could not be
  reproduced on demand: a Windows access violation while three
  background threads loaded the space weather, the plot library and the
  simulation engine at once, a Linux crash in a test that cancels an
  export, and a Qt "slot not found" error in a template wizard test.
  None has been reported from use of the app so far, and the cause is
  being investigated.
- **A few plot details are still rough.** Event bands can share a hue
  with a plotted line, some Timeline events are drawn in the accent
  colour, an angle that hardly changes can get long tick labels, and
  reaction wheel lines are labelled `wheel_0` rather than by name.
- **Run › Thermal › Notes** writes the energy residual (`Energy residual
  [J]`) with two or three significant figures from case to case.
- **Budgets › Power:** with the Inspector open on a 1280 px wide window,
  the items table scrolls inside itself.
- **The Budgets area can take 50 ms or more to show on a slow Windows
  machine,** as in 2.12.0 (50 to 81 ms on the Windows CI runner when it
  moves into its own window or back).
- **The 3D View without a graphics card is slow,** as in 2.12.0: about
  15 frames a second in software rendering.
- **pillow stays at 12.2.0,** the highest the qualified Basilisk allows;
  its accepted advisories are listed, with the reason, in
  `packaging/audit-exceptions.txt`.

## 2.12.0 (2026-11-18)

SpaceMissionStudio 2.12.0 is about seeing more of a mission at once.
Results › 3D View, Run › Thermal and the Budgets area can each move into
a window of their own, so the globe can sit on a second screen while you
work through the budgets on the first. It is still the same live view:
the run, the camera and the playback come along, and a run that is
still running carries on in the new window. The globe now draws every
spacecraft's ground track by default, ground stations finally stand out,
and a new live 2D map shows the tracks, what each station can see and
the night side as the run plays back or runs.

The thermal results got the same care. Run › Thermal is now a set of
tabs that fits the window, and its plots no longer stretch out of shape.
Once a case is solved, the 3D View can colour each part of the
spacecraft by its temperature as the run plays back. Dialogs now fit on
a 1280 x 720 screen, and the app has a new icon that stays visible on
dark and light panels, along with AppStream metadata so that software
centres can describe the `.deb`. Nothing a run computes has changed, and
the scenario format is still 2.11.0's, so files move freely between the
two versions.

### Added

- **AppStream metadata in the `.deb`**
  (`/usr/share/metainfo/io.github._0h3xn4.SpaceMissionStudio.metainfo.xml`):
  software centres such as the Ubuntu App Center now show the app's
  description, licence (EUPL-1.2), four screenshots, age rating and its
  newest releases. `packaging/metainfo.py` writes it from a template and
  the CHANGELOG when the package is built. The app never reads it.
- The `.deb` and `install.sh` install the app icon at every hicolor size
  from 16 to 512 px and as a scalable SVG, not only at 256 px.
- The Windows setup program, its shortcuts and its entry under Apps show
  the app icon (`packaging/windows/spacemissionstudio.ico`, made by
  `packaging/make_ico.py`), not Python's icon. `install.ps1`'s Start Menu
  shortcut gets it too.
- CI validates the desktop entry (`desktop-file-validate`) and the
  AppStream metadata (`appstreamcli validate --no-net`), and the release
  workflow checks the icons and the metadata in the built `.deb`.

- **A view in its own window.** Results › 3D View, Run › Thermal and the
  Budgets area can open in a window of their own, for example on a
  second screen. Press `Ctrl+Shift+D` on the view, click **Open in Own
  Window** at the end of its toolbar, or use **View > Own Windows** or
  the command palette. It is the same view, not a copy: the run, the
  camera, the playback and the tables stay, and a run shown live goes on
  there. Its place in the main window says so, with **Bring Back**.
  `Ctrl+Shift+D` in the window, **Bring Back** or closing the window puts
  the view back. Each window keeps its size and place (only on a screen
  that is still there; on Wayland only the size). Every view starts in
  the main window. Budgets in its own window counts as shown (decision
  "Breakout windows", B-26).
- The 3D View recovers when its graphics (WebGL) context is lost, for
  example when it moves to another window: it draws the same scene again,
  with the camera and the time kept.
- **A live 2D map in Results › 3D View.** **Globe**, **Map** or **Both**
  (keys `G`, `M` and `B`, **View > 3D View** or the palette; remembered)
  shows each spacecraft's ground track on a flat map of the Earth (NASA's
  Blue Marble, equirectangular, geocentric latitude), with where each
  spacecraft is now, the night side, a latitude and longitude grid and a
  legend. Each ground station has its glyph, its name, a line to each
  spacecraft it sees and the visibility circle of its elevation mask at
  each spacecraft's altitude (Wertz and Larson, SMAD 3rd ed., 5.2), in
  the line-of-sight colour while that spacecraft is in view. The map
  follows the playback, the slider and the time cursor, and it is drawn
  live while a run runs. It can open in a window of its own (**Open in
  Own Window** on its bar, **View > Own Windows**), with its own **Play**
  and the time; bringing it back shows it beside the globe. Its **Show**
  menu switches the tracks, the stations, day and night, the grid and the
  labels (decision "Ground tracks, stations and the live map").

- **Temperatures on Results › 3D View.** After Run › Thermal solves the
  run shown, the 3D View's new **Colours** list offers each thermal case.
  Pick one, and each part of the spacecraft takes its thermal node's
  temperature as the run plays back, as the slider moves and as the time
  cursor moves. A colour bar gives the case, the coldest and the hottest
  temperature in °C. **Show on 3D View** on the Thermal page's 3D model
  tab opens it. A run shown while it runs has no temperatures: the
  thermal analysis runs after the run (thermal decisions T-01, T-42).

### Changed

- **Run › Thermal is a set of tabs:** Temperatures, Heat flows, Summary,
  Heaters and radiators, 3D model, Studies and Notes, under one row with
  the case and the node. The page fits the window with no scroll bar of
  its own. The findings are in the Problems panel; the page shows how
  many there are, with **Show in Problems** (T-41).
- The 3D model on the Thermal page is made when you open its tab, not
  when the solve ends.
- **The ground track is on by default** on the 3D View's globe (the
  owner: "I am missing the ground-tracks on the earth surface"). It is
  solid where a spacecraft has flown and dashed where it is still to fly.
  **Show > Ground track** still turns it off, and that choice is kept.
- **A ground station is easy to see on the globe:** a 14 px glyph (a
  triangle on a mast) with a dark outline and its name, instead of an
  8 px near-white square that was lost on clouds and ice. A ring on the
  surface shows what it sees above its elevation mask for each
  spacecraft, stronger and in the line-of-sight colour while the
  spacecraft is in view.
- A run shown live is extended in a worker (`gui/live_scene.py`): the
  window's thread only sends the new frames to the globe and the map, so
  it stays responsive with many spacecraft.
- **A new app icon.** It shows a mission instead of a lone satellite: the
  real Earth (the 3D view's NASA Blue Marble texture), an orbit flown and
  predicted, a satellite on it with a link beam to a ground station, and
  the Sun. Detail drops out cleanly down to 16 px. The README banner
  shows the same icon.
- **The Windows taskbar shows the app's own icon.** The running app sets
  its own taskbar identity (AppUserModelID), so its taskbar button is no
  longer grouped under Python.

### Fixed

- **Dialogs fit a 1280 x 720 screen** (UI audit batch B1). The 3D model
  editor asked for a minimum height of 967 px and the IDM-CIC import for
  820 px, so OK and Cancel were off the screen. A dialog is now never
  taller than the screen less 64 px for the title bar (656 px on a
  720 px screen), and tall content scrolls. The generate-phasing-formation
  dialog (886 px) now scrolls its groups. A test opens every dialog of
  the GUI on a 1280 x 720 screen.
- The 3D model editor's part form fits its column: all three Position
  and Rotation fields, the whole "Shown" label and every face's label are
  in view, with no sideways scrolling. A long material name made the form
  750 px wide.
- The 3D model editor's Equipment tab says "No equipment", with Add,
  when there is nothing to select, instead of a disabled form.
- The SIL dialog shows no error before you choose a program, no empty
  SHA-256 row, and its whole placeholder text.
- The Customize dialog: the contents list has 26 px rows and shows its
  first heading in full, and the labels of every section have one width,
  so the fields line up.
- **The app icon was hard to see on Ubuntu's panels.** The glyph had no
  background: its blue panels had 2.55 : 1 on the dark dock (#303030) and
  its gold body 1.86 : 1 on light panels (#FAFAFA). The icon now sits on
  a dark rounded plate with a light rim: 3.33 : 1 or more on the dark
  panels and the Windows dark taskbars, 11.4 : 1 or more on the light
  ones (`tests/gui/test_icons.py`).
- **The thermal plots on Run › Thermal were stretched and cramped** (the
  owner's report): the title and the legend were up to 1.7 times too wide
  when the window was wide. A plot now fills its tab at its own aspect
  ratio, at the tab's size, in the theme's colours and fonts, and it is
  drawn again after a resize and a theme change. **Save SVG...**, **Save
  PNG...**, **Save...** and `spacemissionstudio thermal --tables` write
  the same files as 2.11.0, byte for byte (T-40).

### Who should update

- **Anyone who wants a view beside their other work, or on a second
  screen:** press `Ctrl+Shift+D` on Results › 3D View, Run › Thermal or
  the Budgets area, or use **View > Own Windows**.
- **Anyone who works with ground stations or ground tracks:** the globe
  shows the tracks and the stations clearly, and Results › 3D View has a
  live 2D map (**Globe**, **Map** or **Both**, keys `G`, `M` and `B`).
- **Anyone who runs thermal analyses:** the plots fit their tabs, and
  **Show on 3D View** colours the spacecraft by temperature during
  playback.
- **Anyone on a 1280 x 720 screen:** OK and Cancel of the 3D model
  editor and the IDM-CIC import are now on the screen.
- **Ubuntu and Windows desktop users:** the icon is visible on dark and
  light panels, and the Windows shortcuts and taskbar show it instead of
  Python's.
- **Compatibility:** the scenario format is unchanged (schema version
  5). 2.11.0 opens every file 2.12.0 saves, and 2.12.0 opens every file
  2.11.0 saves. Results, the command line and the files it writes are as
  in 2.11.0; the thermal plot files are the same byte for byte. 2.10.0
  and earlier still refuse files at schema version 5, as with 2.11.0.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.12.0_amd64.deb` replaces 2.11.0; on Windows, run
  the 2.12.0 setup over 2.11.0. Check each against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **The Budgets area can take 50 ms or more to show on a slow Windows
  machine.** On the Windows CI runner each move of the area into its own
  window or back took 50 to 81 ms, above the 50 ms the window aims at
  (10 to 11 ms on a Linux development machine). Making
  the area quicker to show is still to do.
- **On Windows, CI tests the 3D View with Chromium's compositor drawn in
  software** (`--disable-gpu-compositing`), because the runner has no
  GPU. The app's own Chromium flags are unchanged; the 3D View, its own
  window and its WebGL recovery have not been tried on a Windows machine
  with a GPU.
- **Not checked by hand:** the screenshot harness was not run for the
  new 2D map; a software centre's page for a downloaded `.deb` before it
  is installed (it needs Ubuntu 24.04 with a desktop); the taskbar icon
  on a real Windows machine.
- **The windows of the views:** on Wayland a view's window keeps only
  its size, not its place, and a crash loses the windows' places, as it
  loses the rest of the layout.
- **The 2D map** uses geocentric latitude (at most about 0.19° from
  geodetic) and says so. A run shown while it runs has no temperatures:
  the thermal analysis runs after the run.
- **The icon is made once at start-up:** about 100 ms the first time,
  above the 50 ms target.
- **The bundled CelesTrak space weather is still 2.8.0's** (observations
  to 2026-11-14): it was not refreshed for this release. Fetch the
  current file in **Settings > Reference data**.
- **The 3D View without a graphics card is slow,** as in 2.11.0: about
  15 frames a second in software rendering.
- **pillow stays at 12.2.0,** the highest the qualified Basilisk allows;
  its accepted advisories are listed, with the reason, in
  `packaging/audit-exceptions.txt`.

## 2.11.0 (2026-11-17)

SpaceMissionStudio now keeps a spacecraft's equipment list and works out
its power budget. Give a spacecraft a `budgets` section, or let the
IDM-CIC import fill it, and list each unit with its mass, its power in
each of its modes and where every number came from. Define the system
modes, and the new **Budgets** area shows the load, the margins and the
power the source has to deliver in each mode, per subsystem and per bus.
The same units appear as lines of the mass budget. A number you do not
know yet can stay "TBD": the budget then says it is unknown instead of
quietly counting it as zero.

This is the first part of bringing System Budget Studio into
SpaceMissionStudio, and the calculation is System Budget Studio's own,
checked against its reference cases with the same numbers. The run does
not use the budgets yet; that comes in the next part. To hold the new
section the scenario file moves to schema version 5, so files saved by
2.11.0 do not open in 2.10.0 or earlier. Basilisk itself is unchanged.

### Added

- **Equipment list and static power budget** (SRS-F-31, System Budget
  Studio merge phase 1, part A). A spacecraft can have a `budgets`
  section: an equipment list with a sourced mass and sourced powers per
  power mode, system modes, power margins per maturity category, a
  system margin, converter efficiencies and a distribution loss. A number
  can be a placeholder ("TBD"); every result that needs it is then
  unknown, never zero.
- The static power budget per system mode, per subsystem and per bus:
  System Budget Studio's calculation, checked against its reference
  cases. The command `spacemissionstudio budgets` prints it, and
  `api.power_budget` returns it.
- The equipment list adds its items to the mass budget (Run › Design
  Checks); a placeholder mass makes the budget incomplete, not lighter.
- `idm-import --budgets` fills the section from an IDM-CIC model's power
  modes and system modes, with placeholders for what the model does not
  give.
- Findings `budget.placeholder`, `budget.unit_not_in_mode`,
  `budget.no_margin`, `budget.mode_duty_sum` and `budget.mass_unknown`.
- **The Budgets area** (System Budget Studio merge phase 1, part B), after
  Results in the navigation rail (`Ctrl+5`). **Equipment** edits the
  equipment list, the power modes, the system modes and the power
  settings in tables; a placeholder reads "TBD" behind a caution icon,
  and every change can be undone and is checked in the Problems panel.
  **Power** shows the power budget per system mode, per subsystem and per
  bus, with the duty-cycle average; **Mass** the mass budget with the
  equipment list. Each page has **Copy as CSV** (`Ctrl+Shift+C`).
  `Ctrl+Shift+N` adds an item, `Ctrl+Del` removes the item picked.

### Changed

- **Run › Budget is now Budgets › Propellant.** The delta-V and
  propellant budget works as before. Timeline is now `Ctrl+6` and
  Reports `Ctrl+7`.
- The navigation rail shows only its icons when the window is too short
  for the area names; the names come back when there is room.
- The scenario file is at **schema version 5**. Every older file opens
  as before. A file saved by this version does not open in 2.10.0 or
  earlier. The templates' scenario hashes change with the version
  (`docs/changes.md`); no computed result changes.

### Who should update

- **Anyone who keeps an equipment list or a power budget for a
  spacecraft:** this is the release that adds them. Open **Budgets ›
  Equipment** (`Ctrl+5`) and press **Add Budgets Section**, or import an
  IDM-CIC model with `idm-import --budgets`;
  [`docs/user-manual/budgets.md`](docs/user-manual/budgets.md) walks
  through it.
- **Everyone else:** nothing that a run computes has changed. The 36
  templates give 2.10.0's results. The delta-V and propellant budget has
  moved from **Run › Budget** to **Budgets › Propellant**, and Timeline
  and Reports are now `Ctrl+6` and `Ctrl+7`.
- **Compatibility:** the scenario format moves to version 5, and 2.11.0
  saves every file at version 5, with or without a `budgets` section.
  2.10.0 and earlier refuse such a file ("scenario file is schema_version
  5, but this build of SpaceMissionStudio only understands up to
  version 4"). If you share scenarios with someone on an older version,
  update together. 2.11.0 opens every file the earlier versions saved.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.11.0_amd64.deb` replaces 2.10.0; on Windows, run
  the 2.11.0 setup over 2.10.0. Check each against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **The run does not use the budgets yet.** It still takes the
  spacecraft's `dry_mass_kg` and its power budget's bus load; the
  equipment's power modes become a load in the simulation in the next
  part of the merge.
- **No budget report to export yet:** each Budgets page copies its table
  as CSV with the scenario's provenance, and `spacemissionstudio budgets
  --csv` prints the totals.
- **An IDM-CIC model gives no converter efficiency, distribution loss
  or power margins,** so `idm-import --budgets` leaves them as
  placeholders, and the power at the source stays unknown until you set
  them.
- **The bundled CelesTrak space weather is still 2.8.0's** (observations
  to 2026-11-14): CelesTrak refused the connection when this release was
  prepared. Fetch the current file in **Settings > Reference data**.
- **The 3D View without a graphics card is slow,** as in 2.10.0: about
  15 frames a second in software rendering.
- **pillow stays at 12.2.0,** the highest the qualified Basilisk allows;
  its accepted advisories are listed, with the reason, in
  `packaging/audit-exceptions.txt`.

## 2.10.0 (2026-11-17)

SpaceMissionStudio can now plan a mission's operations. Give a scenario
an `operations` section (targets, kinds of activity, station masks and
limits) and **Run › Plan** schedules a horizon of days or weeks: which
targets each spacecraft images and when, which passes it uses to send
the data down, when it calibrates, all within its battery, its memory,
its slews and the stations it shares. Every request the plan could not
hold says why. Fly the plan in the simulation and check it, export what
an operations team works with, and plan again when a pass is lost. Two
new templates, 35 and 36, show it. Basilisk itself is unchanged: the
plan is flown by two of SpaceMissionStudio's own modules inside the run.

### Added

- **Operations planning** (SRS-F-30). Targets as points or polygons
  (also from CSV or GeoJSON), activity types, requests, station masks,
  capacity and outages, each spacecraft's limits; geometry from a run, an
  orbit-only propagation or an analytic model; a deterministic, seeded
  scheduler with slews from the attitude controller, the battery and
  memory checked sample by sample, contention between spacecraft, locked
  activities and a reason for every request not placed.
- **Run › Plan**: the plan as a Gantt chart (activities and slews,
  eclipses, state of charge and memory per spacecraft; passes and
  contacts per station), lock, move within a window, delete, the plan's
  status at the time cursor, the requests not placed; the activities on
  the Timeline ("Planned activities") and the problems in the Problems
  panel.
- **Fly and verify**: a plan executor switches pointing and devices at
  the planned times inside the run, with contingency rules (safe mode on
  low charge, dropping low-priority images on a full memory); the flight
  is compared with the plan.
- **Operations products** with provenance: passes (CSV, iCalendar),
  activities (CSV, JSON), a time-tagged command schedule (JSON, CSV),
  pointing predictions, CCSDS OEM and AEM 2.0, and a report.
- **What-if events, replanning, robustness and comparison**: lose a pass
  and replan from it, replan from any time with the scenario's what-if
  events, a seeded robustness batch shown in the Monte Carlo view, two
  plans side by side.
- The command line's `plan` command (`opportunities`, `schedule`,
  `verify`, `export`, `replan`, `robustness`, `compare`) and the API's
  `plan_*` functions.
- Templates 35 (a week of an Earth observation microsatellite) and 36
  (three imagers sharing two stations).

### Changed

- The Timeline keeps the events each analysis adds apart, so a plan's
  activities and a thermal analysis's limits are shown together.

### Who should update

- **Anyone planning what a spacecraft or a constellation does day by
  day:** this is the release that adds it. Start from template 35 or 36,
  or add an `operations` section in **Scenario › JSON** and press
  **Plan** on **Run › Plan**; [`docs/user-manual/operations.md`](docs/user-manual/operations.md)
  walks through it.
- **Everyone else:** nothing that a run computes has changed. The 34
  earlier templates give 2.9.0's results.
- **Compatibility:** the scenario format's version is still 4. 2.9.0
  opens the files 2.10.0 saves, except those with an `operations`
  section, which it refuses by name ("unexpected field 'operations'").
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.10.0_amd64.deb` replaces 2.9.0; on Windows, run
  the 2.10.0 setup over 2.9.0. Check each against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **The planner's models are simpler than the simulation:** a one-axis
  slew model, the panel's angle to the Sun from the planned attitude,
  and resources at the geometry's step. **Fly and verify** tells you how
  far that matters for your spacecraft. Weather and clouds,
  conjunctions, a ground network's costs and bookings, and binary
  telecommands are not modelled
  ([Limitations](docs/reference/limitations.md#operations-planning)).
- **Without the Earth orientation files** the planner's geometry is
  about 10 km off on the ground; a window at the edge of a limit can
  then hold an image or not (template 35 plans 17 or 18 of 23 images).
- **The planner is slower than intended:** a week of template 35 takes
  about 40 s to plan with its 20 improvement steps, and about ten minutes
  to fly.
- **The AEM attitude files' rotation direction** follows the CCSDS
  schema and version 1's convention and is stated in each file; the
  Blue Book could not be read to confirm it.
- **The bundled CelesTrak space weather is still 2.8.0's** (observations
  to 2026-11-14): CelesTrak refused the connection when this release was
  prepared. Fetch the current file in **Settings > Reference data**.
- **The 3D View without a graphics card is slow,** as in 2.9.0: about 15
  frames a second in software rendering.
- **pillow stays at 12.2.0,** the highest the qualified Basilisk allows;
  its accepted advisories are listed, with the reason, in
  `packaging/audit-exceptions.txt`.

## 2.9.0 (2026-11-16)

SpaceMissionStudio can now tell you how hot or cold your spacecraft gets.
Give a spacecraft with a 3D model a thermal model, which it can generate
from the parts, and after a run **Run › Thermal** solves it in NASA's
hot, cold and nominal cases on the orbit, attitude and eclipses the run
recorded. You see every node's temperature against its limits, the heat
flows, how hard the heaters work and how much the radiators reject; on
the same run you can sweep a parameter, rank parameters by their effect
or run a thermal Monte Carlo. Two new templates, 33 and 34, show it.

The bundled solar-cycle prediction moves to NASA MSFC's November 2026
issue, so drag beyond CelesTrak's forecast is a little lower and
lifetimes over a year a little longer. Basilisk itself is unchanged: the
thermal analysis uses its public interface and runs after the
simulation.

### Added

- **Spacecraft thermal analysis.** A spacecraft with a 3D model can now
  carry a lumped-parameter thermal model, generated from its parts (a
  node per part, with its mass, material and contacts) and then refined:
  optics per face from a sourced coating library, MLI, radiators,
  conductors, heat pipes, radiative links, dissipation that can follow
  the power budget, thermostatic heaters and limits. After a run,
  **Run › Thermal** solves it in NASA's nominal, hot and cold cases
  (NASA/TM-2001-211221) or your own, on the orbit, attitude and eclipses
  the run recorded, with Basilisk's albedo module for the planet's
  reflected light. The solver is implicit and second order, starts from
  an orbit-periodic state, checks its own step and closes its energy
  balance. You get each node's temperatures against its limits, the
  heat flows, heater duty and sized power, radiator heat, limit events
  on the Timeline, and exports with provenance. On the same run you can
  sweep a parameter, rank parameters by a one-at-a-time sensitivity, or
  run a seeded thermal Monte Carlo that opens in the Monte Carlo view;
  the 3D model can be coloured by temperature; flexible solar arrays
  become nodes whose faces turn with their hinge; and specific heat and
  conductivity can follow tables of temperature. Templates 33 and 34
  show it, and [`docs/user-manual/thermal.md`](docs/user-manual/thermal.md)
  explains it. Basilisk itself is unchanged: the analysis uses its
  public API and runs after the simulation.
- **26 more coatings in the material library**, from the same NASA
  report the library already cites (Henninger, RP-1121), including three
  measured again after ultraviolet exposure.

### Changed

- **NASA MSFC's November 2026 solar-cycle prediction replaces October's.**
  Drag beyond CelesTrak's 45-day forecast now comes from
  `nov2026f10-prd.txt`, which starts in May 2026 and runs to October 2041
  like its predecessor. Its values are a little lower (January 2030 at the
  50th percentile: F10.7 74.1 sfu and Ap 11.3, were 74.2 and 11.5), so
  orbits decay a little more slowly. Runs that start after CelesTrak's
  forecast ends (2026-12-29) move by millimetres of semi-major axis; the
  lifetimes move more: after a year, perigee ends up 1 m to 0.3 km
  higher in most of them and 1.2 km higher in LEO station keeping, and
  that template's satellite, with its own drag coefficient, re-enters
  2.0 days later (327.6 days instead of 325.6; see
  [`docs/changes.md`](docs/changes.md)). A formation follower with three
  times its chief's drag area now reaches its 20 m along-track tolerance
  (20.2 m at most) where it stayed within 13 m, with 36 burns instead of
  30. A study that set its own MSFC file under **MSFC prediction** is not
  affected.

### Who should update

- **Anyone sizing a spacecraft's thermal design:** this is the release
  that adds it. Start from template 33 or 34, or tick **Thermal model**
  on your spacecraft's 3D model page and press **Generate from the 3D
  model**.
- **Anyone running long drag studies:** lifetimes and decay beyond
  CelesTrak's 45-day forecast use NASA's November 2026 prediction; after
  a year, perigee ends up between 1 m and 0.3 km higher in most
  templates, and 1.2 km higher in LEO station keeping.
- **Compatibility:** the scenario format's version is still 4. 2.8.0
  opens the files 2.9.0 saves, except those with a thermal model, which
  it refuses by name ("unexpected field 'thermal'"). The templates give
  2.8.0's results except where drag reaches past CelesTrak's forecast
  (2026-12-29): lifetimes, and runs that start after it, which move by
  millimetres.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.9.0_amd64.deb` replaces 2.8.0; on Windows, run
  the 2.9.0 setup over 2.8.0. Check each against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **The thermal model is for preliminary design:** one node per part, no
  shading between parts, diffuse grey optics, no fluid loops, Earth and
  Mars only. Optics are beginning of life, and the material library has
  no conductivities; give them in the thermal model
  ([Limitations](docs/reference/limitations.md#thermal-analysis)).
- **The bundled CelesTrak space weather is 2.8.0's** (observations to
  2026-11-14): CelesTrak refused the connection when this release was
  prepared. Fetch the current file in **Settings > Reference data**.
- **The 3D View without a graphics card is slow,** as in 2.8.0: about 15
  frames a second in software rendering.
- **pillow stays at 12.2.0,** the highest the qualified Basilisk allows;
  its accepted advisories are listed, with the reason, in
  `packaging/audit-exceptions.txt`.

## 2.8.0 (2026-11-16)

SpaceMissionStudio becomes calmer and easier to read. The window has a
menu bar (File, Edit, View, Go, Run, Tools, Help) with every command and
its shortcut. Home shows a template's title and kind, its details fold,
and the side panels and most of the status bar step aside until they
have something to say. Everywhere, values that were a sentence of
numbers are tables, one value a row with its unit, and notes and
warnings are lists, one a row behind an icon. Drop-down lists open below
their field, scroll and can be filtered; dialogs never cut off their
text; plots fill their area when some are cleared; and the plot list is
grouped in levels.

Nothing the tool computes changes: every template gives the same results
as in 2.7.0, and the scenario format is unchanged. The bundled space
weather is refreshed, and tornado moves to 6.6.1 for a security
advisory.

### Added

- **A menu bar: File, Edit, View, Go, Run, Tools, Help.** Every command
  is in a menu, with its shortcut, greyed out when it cannot run. File >
  Open Recent lists the recent scenarios, and Edit > Settings...
  (`Ctrl+,`) opens Settings. View > Menu Bar hides it for those who
  prefer the rail and the command palette; the window remembers.
- **Values as tables, not lines of text.** The 3D model editor's mass
  properties are a sheet (mass, centre of mass), the inertia a 3 x 3
  matrix and the principal axes a table with each axis's moment,
  direction and nearest body axis; its surface summary is a sheet too.
  Switching the orbit type shows the orbit now, after converting and on
  the new page side by side, one value a row with its unit. The other
  pages have the same (see Changed: notes, warnings and findings as
  lists).
- **Drop-down lists you can filter.** A list of 12 entries or more has a
  "Type to filter" field: type while it is open and only the entries
  containing the text stay; `Enter` picks the first, the arrows move.
- **A release check before the tag.** Actions > "SpaceMissionStudio
  release check" checks the commit at `develop`'s head before it is
  tagged: CI passed on it, no vulnerability that is not accepted, the
  version files and the CHANGELOG agree and are dated today, nothing is
  left under Unreleased, the tag is new and the notes render. It names
  the commit to tag. For maintainers; the app is not affected.
- **Tagging from the Actions tab.** Actions > "SpaceMissionStudio tag
  release" runs the same check, tags exactly the commit it passed and
  starts the release build, so no terminal is needed (and the assistant
  can start it when asked). With **publish**, the release is published
  once every file is built, checked and attached; without it, it stays a
  draft for a person to publish.

### Changed

- **The compliance requirement lists no longer quote ECSS.** ECSS
  documents may not be reproduced without ESA's consent, so the four ECSS
  lists in `compliance/requirements/` and the compliance matrix now point
  to each requirement (standard, clause, ID) instead of quoting it. No
  verdict changed; the app and its outputs are not affected.
- **Roomier drop-down lists and menus.** Every drop-down list opens below
  its field, at most 12 rows high with a scroll bar (a long list used to
  fill the screen over the field and scroll with two small arrows), at
  least as wide as its longest entry, with taller rows, a mark under the
  pointer and the current entry highlighted. Menu rows are taller too.
- **The plots always fill their area.** Clearing a plot's tick shrinks
  the grid (two plots side by side, then one full size) instead of
  leaving an empty cell, and a spare cell is taken by the last plot,
  which spans the row. The toolbar above the plots is one row on a wide
  window (it was three, mostly empty) and wraps only when the pane is
  narrow.
- **Calm by default.** Home's template cards show the title and kind;
  Open and Customize appear on the card picked or pointed at, and the
  details fold "What to look at" and "Try changing" under the summary.
  The Inspector, Calculation and Problems panels step aside on Home and
  come back when it is left. The status bar shows only what needs
  attention (View > Status Bar: All Details shows every entry).
- **The plot list in levels.** Results › Plots lists topic, then
  spacecraft (when the run has several), then a group of related plots
  (osculating elements, mean elements, station keeping, disturbances,
  array shading, Sun, Moon and planets), then the plot by its short name;
  groups fold. Disturbance torques and array shading, listed under Other
  by their code names, are under Attitude and Power with readable names.
- **Shorter notes in the 3D View.** A note shared by several spacecraft
  ("no attitude in this run") is said once, with their number; the names
  are in its tooltip.
- **The formation dialog names its elements.** Each relative orbital
  element is labelled by what it does (drift, along-track offset, ellipse,
  cross-track), its symbol after it, in three groups, with a line saying
  why they are in metres.
- **Notes, warnings and findings as lists, values as tables, on every
  page.** A note or warning gets its own row behind an icon, not a block
  of dash-led lines; after four, the rest wait behind "Show n more".
  Values that were a sentence are now a table, a value per row with its
  unit:
  - the budget's totals and what it was computed with;
  - the design checks' mass sum (basic, growth, margin, propellant,
    launch mass) and launcher verdict, each under its table;
  - the momentum per body axis in the model analyses;
  - the re-entry casualty areas and risk;
  - the spacecraft's 3D model summary and products of inertia;
  - the hosts in Settings, one per row under their purpose.

  This applies to the Results warnings, the scenario plausibility
  warnings, the lifetime notes and the 3D model editor's problems.
- **Dialogs no longer cut off their text.** A dialog with wrapped text
  could show only the first line of each paragraph and clip its buttons
  (the orbit-type switch did); every dialog now grows to fit its text.
- **Optional reference files say "not downloaded".** The ITU-R P.676-13
  file and the Eros files, fetched only on request, showed as a red
  "missing" and counted as "need attention" in the status bar on every
  new install. They now show "not downloaded" in grey, with what they are
  for and how to get them, and need no attention until used. The
  reference-data guide no longer says the installers fetch the ITU file:
  they may not carry it.
- **The bundled space weather is current again.** CelesTrak's file,
  downloaded on 2026-11-15: observations to 2026-11-14 and CelesTrak's
  daily forecast to 2026-12-29 (they ended on 2026-11-09 and 2026-12-24
  in 2.7.0). Drag on dates from 2026-11-10 to 2026-12-29 changes; runs
  after that use NASA MSFC's prediction, as before, so no template's
  results change.

### Fixed

- **tornado 6.6.1 and two pillow advisories:** three advisories
  published on 2026-11-15 made CI's dependency audit fail.
  - tornado's CVE-2026-126347, an open redirect left by 6.6's fix, is
    fixed in 6.6.1; the pin is now 6.6.1.
  - pillow's CVE-2026-128066 and CVE-2026-128067 are about reading and
    writing TIFF files. pillow stays at 12.2.0, the highest the qualified
    Basilisk allows, and both are accepted with that reason in
    `packaging/audit-exceptions.txt`: nothing here reads or writes a TIFF
    with pillow.

### Who should update

- **Everyone:** the window is calmer and its information easier to read;
  nothing you computed before changes.
- **Anyone who prefers menus:** every command is in the menu bar, with
  its shortcut. View > Menu Bar hides it again.
- **Compatibility:** results and the scenario format's version (4) are
  as in 2.7.0, and 2.7.0 opens the files 2.8.0 saves.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.8.0_amd64.deb` replaces 2.7.0; on Windows, run
  the 2.8.0 setup over 2.7.0. Check each against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **The bundled NASA MSFC prediction is October 2026's**; NASA's
  November issue is out, and can be set in **MSFC prediction** on the
  Scenario area's **Environment** page
  ([Limitations](docs/reference/limitations.md)).
- **The 3D View without a graphics card is slow,** as in 2.7.0: about 15
  frames a second in software rendering.
- **pillow stays at 12.2.0,** the highest the qualified Basilisk allows;
  its accepted advisories are listed, with the reason, in
  `packaging/audit-exceptions.txt`.

## 2.7.0 (2026-11-11)

The 3D View becomes a real 3D renderer, and the app starts clean.
SpaceMissionStudio now opens on **Home** with nothing open, instead of
the last session's work. Every trace of the external viewer support is
gone: its settings, run options, exports, command-line options and
scenario fields; files saved by earlier versions still open, and the
fields they no longer need are dropped and recorded. **Results › 3D View** is drawn
by a real 3D renderer: the Earth textured and lit by the Sun under a
star map, the Moon, each spacecraft's 3D model with its instruments'
cones and thrusters' plumes, the ground stations with their line of
sight, and several camera views, from the whole orbit to the view along
an instrument. It can also show a run live while it computes, at full
speed or paced to real time (1× to 1000×). Nothing the tool computes for
an existing scenario changes: every template gives the same results as
in 2.6.0.

From this release SpaceMissionStudio is licensed under the EUPL-1.2
(1.0.0 to 2.6.0 stay ISC). The Windows installer's licence check now
covers the Windows layout and stops the build on any file without an
owner or a licence text, as the Linux build does. SpaceMissionStudio is
an independent personal project, not affiliated with or endorsed by the
organisations its documentation names; it is free of charge and comes
without warranty.

### Changed

- **The app starts on a landing page, not on the last session's work.**
  The window opens on **Home** with no scenario open: the title says "no
  scenario open", the other areas (Scenario, Run, Results, Timeline,
  Reports) say so with **New Scenario**, **Open...** and **Go to Home**,
  and the commands that need a scenario (Save, Run, the exports...) are
  disabled until New Scenario, Open..., a recent file, a template or a
  restored autosave opens one. Results, **Run > History** and **Compare**
  no longer list every earlier session's runs at start: opening a scenario
  lists its own earlier runs (the saved runs of a scenario with the same
  name) and the runs made since. The runs stay saved on disk. The window's
  size, position and panels are kept as before, and so is the crash
  recovery offer.
- **New licence: EUPL-1.2.** From this release SpaceMissionStudio is
  licensed under the European Union Public Licence v. 1.2
  ([`LICENSE`](LICENSE), German text [`LICENSE.de`](LICENSE.de)).
  Releases 1.0.0 to 2.6.0 were published under the ISC licence and stay
  under it. The EUPL covers SpaceMissionStudio's own work only: Basilisk,
  which it uses, keeps its ISC licence and its own copyright holders. Every
  source file now names its licence (`SPDX-License-Identifier: EUPL-1.2`);
  the package metadata says `License-Expression: EUPL-1.2`; **Settings >
  About** states the licence, and **Third-Party Licences...** shows the
  licence texts and the notices of everything the package contains. The
  flight-software export is unchanged: the C project it writes still
  carries the notice it carried before.
  No copyright is claimed in the app's own code, which an AI model wrote:
  the files name the licensor (0h3xn4) instead of a copyright holder.

- **Results › 3D View is drawn by three.js, not plotly.js.** The Earth
  shows NASA's Blue Marble instead of Basilisk's albedo map (so the view
  no longer reads Basilisk's support data); Follow keeps the Earth and the
  paths in view behind the spacecraft; **Paths** moved into the **Show**
  menu. The playback, the slider, the speeds, the shared time cursor and
  the empty state work as before.
- **The bundled space weather is current again.** CelesTrak's file,
  downloaded on 2026-11-10: observations to 2026-11-09 and CelesTrak's
  daily forecast to 2026-12-24 (they ended on 2026-10-24 and 2026-12-07
  in 2.0.0 to 2.6.0). Drag on dates from 2026-09-17 to 2026-12-24 changes,
  as CelesTrak revised its recent values; runs after that use NASA MSFC's
  prediction, as before, so no template's results change.

### Removed

- **The external 3D viewer support is gone.** SpaceMissionStudio no
  longer writes playback files for an external 3D viewer, streams to one
  or starts one: its settings page, its options on **Run > Run**, its
  launch and open commands in Results, the spacecraft's viewer model
  page, the 3D model's option to show it there, the playback export and
  the `run` command's viewer options are removed. **Results › 3D View**
  shows a run in 3D. Scenario files lose the spacecraft's four viewer
  model fields and the 3D model's viewer flag. Older files still open:
  the fields are dropped as the file loads, and the run's provenance
  lists each one (step "retired fields"). The schema version stays 4, so
  files saved now still open in 2.6.0. No result changes. A viewer an
  earlier version downloaded, in the app's cache folder
  (`~/.cache/SpaceMissionStudio/`), can be deleted; a viewer path chosen
  in Settings is no longer read.
- **The installers no longer carry ITU-R P.676-13's data file Part 1**
  (the gases' attenuation of the radio link, `link.atmospheric_loss:
  itu_r_p676`). ITU allows its reproduction only with written permission.
  No template uses that model; a project that chooses it downloads the
  file from ITU with `spacemissionstudio gaseous-attenuation --fetch` or
  the Reference data dialog, as before. The install scripts no longer
  fetch it either.
- **The installers leave out modules the app does not use:** the Qt
  modules that Qt offers only under the GPL v3 (Qt Quick 3D, Graphs,
  Virtual Keyboard, Wayland Compositor, HTTP Server, Network
  Authorization, Lottie, Quick Timeline, Canvas Painter, the QML
  compiler) with the plugins that load them, and Python's Tcl/Tk
  (`tkinter`, IDLE, `turtle`) and `dbm.ndbm`. About 42 MB less; the app
  never imported any of them.

### Added

- **Results › 3D View renders the run.** The Earth with NASA's Blue
  Marble, turning and lit by the Sun, with its atmosphere's rim, under
  NASA's star map (J2000); the Moon; each spacecraft's 3D model, shaded,
  with its path, trail, body axes, arrows to the Sun, to nadir and along
  the velocity, its instruments' fields of view and its thrusters'
  plumes; the ground stations with a line of sight to each spacecraft
  above their minimum elevation; the ground track; labels; and an
  overlay with the time (ISO 8601 UTC), the playback speed and the
  followed spacecraft's altitude [km] and speed [km/s]. **View** offers
  Whole orbit, Follow (true size), Earth-fixed and the view from a
  spacecraft along a body axis or an instrument, with its field of view
  (`[` and `]` step through them; Home or a double-click resets).
  **Show** switches each part on or off (remembered) and **Reduced
  quality**, which the view also chooses by itself when frames take over
  50 ms (software rendering). Everything is bundled: three.js 0.187.0
  (MIT) and NASA's images (public domain), 4.4 MB; nothing is fetched.
- **Results › 3D View shows a run while it runs.** Check **Show in 3D
  View while running** on Run › Run (remembered): the run opens the 3D
  View and is drawn as it is computed, with a LIVE badge, the camera
  following the newest state, the paths growing, the Earth turning and
  the Sun moving with the simulated time. Pause, the slider or the time
  cursor go back in time while the run goes on; **Go live** (End)
  returns. At the end the run's result replaces the live frames in the
  same view. **Pace:** as fast as possible (the default), or 1×, 10×,
  100× or 1000× real time, changeable during the run; Cancel stops a
  waiting run at once. Ordinary runs, Mission Sequences and runs split
  into segments; not SIL. The run's results are the same with it or
  without it (every template's outputs compared, number for number).
- **The 3D View starts in reduced quality without a graphics card**
  (a software renderer such as SwiftShader, llvmpipe or Windows' WARP), instead of
  switching after slow frames. A quality chosen in **Show** is kept.

- **Independence and no warranty, stated.** The READMEs and the user
  manual now say that SpaceMissionStudio is an independent personal
  project, not affiliated with or endorsed by the organisations its
  documentation names, and that it is free of charge and comes without
  warranty (Articles 7 and 8 of the EUPL-1.2). **Settings > About** says
  the latter too.
- **The Qt and PySide6 source code with every release.** The installers
  carry Qt 6.11.2 and PySide6 6.11.2 under the LGPL-3.0; each release now
  carries their complete source archives too (`qt-everywhere-src-6.11.2.tar.xz`,
  `pyside-setup-everywhere-src-6.11.2.tar.xz`, with `SHA256SUMS-sources`),
  checked against the sizes and SHA-256 Qt publishes.
- **A licence check for every package.** `packaging/legal/licences.py` lists
  every file of the wheel and of the installers' bundled Python, ties each to a
  component with a known licence, and fails the build on an unknown licence, a
  licence off the allowlist, a missing licence text or a file nobody owns. The
  wheel now carries `THIRD_PARTY_NOTICES` and the installers carry
  `THIRD_PARTY_NOTICES.txt` with the text of every licence, including those of
  the libraries inside the bundled Python (OpenSSL, SQLite, libffi, Tcl/Tk and
  others), which the Python build ships without. The reference-data terms are in
  `docs/legal/DATA_TERMS.md`. No calculation, output file or command changed.
- **Signed build provenance for release files.** From this release, every
  file the release workflow builds carries a Sigstore-signed provenance;
  check a download with `gh attestation verify <file> --repo
  0h3xn4/basilisk_space-mission-studio`. A security policy
  (`SECURITY.md`, private reporting through GitHub) is at the repository
  root.

### Fixed

- **The Windows installer's licence check knew only the Linux layout.** It
  now finds an owner and a licence text for every file of the Windows
  build of Python, and the Windows installer carries the texts of the
  libraries inside it. `libtommath.dll`, used only by the removed Tcl/Tk,
  is left out too. Like the Linux build, the Windows build now stops if a
  file has no owner or a licence is unknown.

### Who should update

- **Everyone who looks at runs in 3D:** **Results › 3D View** is now a
  renderer, and **Show in 3D View while running** on **Run › Run** shows
  a run as it is computed.
- **Anyone who wants a clean start:** the app opens on **Home** with no
  scenario open; a scenario's earlier runs come back when you open it.
- **Anyone who used the external viewer:** its support is removed (see
  Removed). Your scenario files still open and give the same results.
- **Anyone who redistributes SpaceMissionStudio:** 2.7.0 is under the
  EUPL-1.2; every package carries the licence texts and the notices of
  what it contains.
- **Compatibility:** results and the scenario format's version (4) are
  as in 2.6.0, and 2.6.0 opens the files 2.7.0 saves.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.7.0_amd64.deb` replaces 2.6.0; on Windows, run
  the 2.7.0 setup over 2.6.0. Check each against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`, or its signed provenance with `gh attestation
  verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

### Known limits

- **The 3D View without a graphics card is slow:** in software rendering
  (SwiftShader, 1296 x 720 pixels) a frame takes 67 ms in full quality
  (15 frames a second) and 40 ms in reduced quality, which the view
  chooses by itself. With a graphics card it was not measured.
- **Close up, the Earth is blurred:** its texture is about 10 km a pixel
  at the equator. It is cloudless, with no night lights; the Moon has no
  texture; there are no shadows on the spacecraft. The Earth turns
  without precession (about 0.4 degrees off in 2030).
- **No live view for SIL runs** or Monte Carlo batches.
- **Live with a slow pace and a large dynamics step:** the spacecraft
  moves in steps, one per sample.
- **The bundled NASA MSFC prediction is October 2026's**; a newer issue
  can be set in **MSFC prediction** on the Scenario area's
  **Environment** page ([Limitations](docs/reference/limitations.md)).

## 2.6.0 (2026-11-09)

The run in 3D inside the app, and the tool's network use enforced and
checked. **Results › 3D View** plays a run back in 3D in SpaceMissionStudio
itself, with nothing to install and nothing sent anywhere. It replaces
the Vizard download: the Vizard AVS Lab publishes has Unity Analytics
switched on. Every download now goes through one place that knows which
hosts it may contact; you, or an administrator for every user, can
switch them all off; any other network use is refused and logged; and a
network audit anyone can run checks it. The installers are built with
every package checked against its recorded SHA-256, and each carries a
bill of materials. Nothing the tool computes for an existing scenario
changes: every template gives the same results as in 2.5.0.

### Added

- **Offline mode, and network use enforced.** **Settings > Network > Work
  offline** (or `spacemissionstudio network --offline on`) switches every
  download off. An administrator can set it for every user of a computer,
  locked, with the file `/etc/spacemissionstudio/policy.json` (Linux) or
  `%ProgramData%\SpaceMissionStudio\policy.json` (Windows) containing
  `{"offline": true}`, or with `SPACEMISSIONSTUDIO_OFFLINE=1`. Online, a
  download contacts only the hosts listed for it (`spacemissionstudio
  network` lists them); any other network use of the tool's Python code,
  Basilisk's or a plugin's is refused, in every process the tool starts;
  the plots and the 3D view load nothing but the app's own pages; and
  every network use allowed or refused is logged in
  `~/.spacemissionstudio/logs/network.log`. There was and is no telemetry
  ([Network use, offline mode and telemetry](docs/reference/network.md)).
- **A network audit you can run yourself.** `scripts/network_audit.py`
  records every network call of every process of a full GUI and
  command-line session (Linux, `strace`, with no network interface) and
  fails on any call to another computer; CI runs it on every change, and
  on Windows reads the guard's log. The network page has a protocol to
  check the same with your own firewall, without trusting the project's
  tests.
- **Hash-checked installers, with a bill of materials.** The `.deb` and
  the Windows setup program are built with every package checked against
  the SHA-256 recorded for it (`packaging/constraints-hashes.txt`), and
  nothing built from source; a file that differs, or a package that is
  not pinned, stops the build. `install.sh` and `install.ps1` install the
  same way. Each installer carries a software bill of materials
  (CycloneDX 1.6: every package, the file installed and its SHA-256,
  every data file), attached to the release beside it.

- **Results › 3D View: the run in 3D, inside the app.** The central body
  (Earth shaded by its albedo map, turning), each spacecraft's path, the
  spacecraft with its 3D model turned by the run's attitude, the ground
  stations and the Sun's direction, played back with a speed you choose.
  The slider and the shared time cursor move together. **Follow** shows
  one spacecraft at its true size with its body axes and the Sun and
  nadir arrows. Nothing to install and nothing sent anywhere: it is
  drawn by the app's own copy of plotly.js and is part of the network
  audit.

### Removed

- **The Vizard download.** The Vizard AVS Lab publishes has Unity
  Analytics switched on, so SpaceMissionStudio no longer downloads it,
  no longer looks for a Vizard on your computer, and ignores a copy an
  earlier version downloaded. A Vizard you choose in **Settings >
  Vizard** is still started; **Results › 3D View** needs none.

### Fixed

- **The Windows installer took the newest `tzdata`.** pandas needs it on
  Windows only, and it was not pinned; it is now (2026.6).

### Who should update

- **Everyone, and above all teams asked what the tool sends:** 2.6.0
  makes no network use you did not ask for, refuses any other and logs
  each one; **Settings > Network** shows what is allowed.
- **Anyone who downloaded Vizard with an earlier version:** that copy
  (in `~/.cache/SpaceMissionStudio/vizard`) is no longer started; delete
  the folder. Use **Results › 3D View**, or choose a Vizard yourself in
  **Settings > Vizard** if you accept what it sends.
- **Administrators:** switch every download off for every user of a
  computer with `policy.json` containing `{"offline": true}`
  ([Network use, offline mode and telemetry](docs/reference/network.md)).
- **Compatibility:** results, templates and the scenario format are as
  in 2.5.0, and 2.5.0 opens the files 2.6.0 saves.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.6.0_amd64.deb` replaces 2.5.0; on Windows, run
  the 2.6.0 setup over 2.5.0. Check each against `SHA256SUMS-linux` or
  `SHA256SUMS-windows`; its bill of materials is attached beside it.

### Known limits

As in 2.5.0. The 3D View plays the run's own series back; it is not a
renderer. A run is shown on at most 1,500 frames with the nearest
recorded attitude. The Earth turns by its rotation angle without
precession (about 0.4 degrees off in 2030), and its colours are an
all-sky albedo map, mostly cloud. The Sun is drawn for Earth-centred
runs only, other central bodies are plain spheres, and there are no
instrument or camera views and no panels
([Limitations](docs/reference/limitations.md)). The network rules cover
SpaceMissionStudio's own processes; a Vizard you start yourself is a
separate program, outside them. The bundled space weather is still
1.3.0's (observations to 2026-10-24, CelesTrak's forecast to
2026-12-07; CelesTrak could not be reached for this release either):
fetch the current file before a drag study.

## 2.5.0 (2026-11-08)

Thrusters from the IDM-CIC model, and the JSON page as a code editor.
A thruster whose plume the team drew now comes into the 3D model, where
the design checks (plume impingement, thrust authority) use it. And the
scenario's text, under **Form · JSON**, now has what a programming
language's editor has: colours, problems marked where they are,
completion and help from the scenario's own fields, renaming everywhere,
go to definition, quick fixes and formatting. Nothing the tool computes
for an existing scenario changes: every template gives the same results
as in 2.4.0.

### Added

- **Thrusters from the IDM-CIC model.** A thruster found by name was
  listed, not added: the file has no thrust or direction field. When the
  team drew its plume as a cone, the import now adds it to the 3D
  model's equipment, where the design checks use it (plume impingement,
  the thrust authority matrix): placed where the plume starts, pushing
  against the plume, with the plume's half-angle, and the thrust of the
  catalog product chosen or of a thrust property your team gives
  (**Thruster: thrust**, in N or mN, on the import's Properties tab or
  `--property-map 'NAME=thruster.MaxThrust[mN]'`). It is named after its
  equipment with "nozzle" added and has no mass (the equipment's mass is
  already counted). A thruster without a plume cone is added only when
  you tick it, along the axis you choose. `idm-import --devices` adds the
  thrusters with a plume cone.
- **The JSON page is a code editor.** The scenario's text (**Form ·
  JSON** at the top of the Scenario area) is now coloured by what each
  part is, with line numbers, the cursor's line shaded and the matching
  bracket shown. Every problem in the **Problems** list is marked where
  it is in the text: a wavy underline (red for an error, amber for a
  warning) on the value or key, a dot beside the line number, the
  message on hover and under the text when the cursor is on it. **F8**
  and **Shift+F8** go to the next and the previous problem; Enter keeps
  the indentation.
- **Completion and help in the JSON page.** Inside a key or a text
  value, or with **Ctrl+Space**, a list offers what fits there: the
  fields that object can still have (inserted with their default), the
  choices of a field such as an orbit's type or a sensor's kind, the
  names a field refers to (ground stations, spacecraft, 3D model parts),
  or true/false. The key under the cursor is described under the text
  (type, default, unit and meaning); hover or **Ctrl+Shift+Space** shows
  it all.
- **Refactoring in the JSON page.** **F2** renames a spacecraft, ground
  station or 3D model part everywhere the scenario names it (as its form
  does); **F12** goes to where a name is defined; **Ctrl+.** offers
  quick fixes for a misspelt key, a value that is not one of its choices
  or a name that does not exist; **Shift+Alt+F** formats the text. A key
  an object does not have is now marked where it is, with the field it
  is close to.
- **Completion inside `params`.** A device's `params` offer the
  parameters of its kind (as its form does), and a mission step its
  kinds and the parameters its kind reads, with their choices, the names
  they refer to and their help. A step parameter its kind does not read
  is marked (the run would ignore it), with a fix.

### Who should update

- **Teams using IDM-CIC models with thrusters:** import the model again
  (they are listed on its **Devices found** tab) to get the thrusters whose plume is drawn as a
  cone into the 3D model; give their thrust as a property
  (**Thruster: thrust**) when no catalog product fits. Devices already
  added are left as they are.
- **Anyone who edits the scenario's text:** the JSON page now completes,
  explains, renames and fixes. Its keys (F2, F8, F12, Ctrl+.,
  Ctrl+Space, Shift+Alt+F) are the editor's while it has the focus.
- **Everyone else can update when convenient:** results, templates and
  the scenario format are as in 2.4.0, and 2.4.0 opens the files 2.5.0
  saves, thrusters included.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.5.0_amd64.deb` replaces 2.4.0; on Windows, run
  the 2.5.0 setup over 2.4.0.

### Known limits

As in 2.4.0, except that a thruster with a plume cone is now added to
the 3D model. A thruster without one is added only when you tick it, on
the axis you choose, and a thruster added this way is for the design
checks, not the attitude control's actuators. The JSON page has no code
folding and no multiple cursors (Qt's editor, decision JE-01), its
completion knows a device's `params` as the device's form does, and it
checks a mission step's `params` against what the step reads, as a
warning ([Limitations](docs/reference/limitations.md)). The bundled space
weather is still 1.3.0's (observations to 2026-10-24, CelesTrak's
forecast to 2026-12-07; CelesTrak could not be reached for this release
either): fetch the current file before a drag study.

## 2.4.0 (2026-11-05)

Each device's axis from the IDM-CIC model, and the body frame's origin
at the centre of gravity. The import already placed a sensor or actuator
as its equipment is placed, so a wheel of a pyramid kept its tilt; it
now also reads which way the device points or spins from the shapes the
team drew: a field-of-view cone, a wheel's or a magnetorquer's cylinder.
And the origin of the spacecraft's body frame can now be put at the
model's centre of gravity, everything on the spacecraft moving with it.
Nothing the tool computes for an existing scenario changes: every
template gives the same results as in 2.3.0.

### Added

- **The IDM-CIC import reads each device's axis from its shapes.** A
  device already took its equipment's orientation in the model (a wheel
  of a pyramid keeps its tilt); now the import also finds which direction
  of the equipment is its boresight, spin axis or dipole axis: a sensor's
  field-of-view cone gives its boresight and its field of view (drawn in
  the 3D view), and a wheel's or magnetorquer's cylinder gives its axis.
  Before, it was always the equipment's +z axis, which was wrong when a
  team had turned the shape inside the equipment. The **Axis** column of
  the import dialog offers **from the model**, chosen by default, with
  the shape and the vector in its tooltip; a device whose shapes show no
  axis keeps +z, and any axis of the equipment's frame can still be
  chosen. `idm-import --devices` uses the model's axes.
- **The origin of the body frame at the centre of gravity.** The IDM-CIC
  import keeps the body element's origin, as in IDM-CIC, unless you
  choose **Origin of the body frame: The centre of gravity** (or
  `idm-import --origin cog`): the origin then goes to the model's centre
  of gravity, propellant included, and every position of the spacecraft
  moves with it, those you typed in too (sensors, thrusters, wheels,
  facets, the tank, the solar array hinges, the launcher plane). The
  choice is kept, so the next import of a newer model recentres it. The
  summary now always says how far the centre of gravity is from the
  origin. The results are the same either way: the simulation already
  took the centre of gravity's offset from the origin into account
  ([The origin of the body frame](docs/user-manual/idm-cic.md#the-origin-of-the-body-frame)).

### Who should update

- **Teams using IDM-CIC models:** devices imported with 2.3.0 along +z
  may point the wrong way when the model turns a shape inside its
  equipment (a magnetorquer's rod, for example). A re-import leaves the
  devices already added as they are, so check their axes (the spacecraft's
  **Sensors / actuators** page); the import dialog's tooltip on **Axis** gives
  the model's vector for each.
- **Teams who want the body frame at the centre of gravity:** import
  the model again with **The centre of gravity**; everything on the
  spacecraft moves with the origin. Update the team together: 2.3.0
  opens such a file, but re-importing its model in 2.3.0 puts the parts
  back in IDM-CIC's frame and not the rest.
- **Everyone else can update when convenient:** results, templates and
  the files the tool writes are as in 2.3.0, and 2.3.0 and 2.4.0 open
  each other's files.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.4.0_amd64.deb` replaces 2.3.0; on Windows, run
  the 2.4.0 setup over 2.3.0.

### Known limits

As in 2.3.0, except that a device's axis now comes from its shapes when
they show one; else it is +z of its equipment frame. The centre of
gravity the origin goes to is the model's as imported, to the
micrometre; a position typed in a form with fewer decimals (the fuel
tank's, to the millimetre) moves to that precision. A field-of-view
cone's angle is shown in the 3D view, but it does not set a sun sensor's
simulated field of view, since a drawn cone may be a margin
([Limitations](docs/reference/limitations.md)). The bundled space
weather is still 1.3.0's (observations to 2026-10-24, CelesTrak's
forecast to 2026-12-07; CelesTrak could not be reached for this release
either): fetch the current file before a drag study.

## 2.3.0 (2026-11-05)

The satellite's components from IDM-CIC, and a Walker constellation that
holds its spacing. The IDM-CIC import, which built the 3D model and the
mass properties, now also brings in what the model says of the
spacecraft's equipment: the sensors and actuators it names, the power
its equipment draws in each system mode, the solar arrays' panels, and
the performance values a team keeps as properties. Nothing is estimated:
a value the file does not give stays the catalog product's, Basilisk's
or the editor's, and the pre-run checks say so. Nothing the tool
computes for an existing scenario changes: every template gives the same
results as in 2.2.0.

### Added

- **A Walker constellation can hold its spacing.** **Hold each plane's
  spacing** in **Generate Walker constellation...** (and
  `generate-constellation --phasing-keeping`) makes each plane's first
  satellite its chief and gives every other satellite of the plane
  phasing keeping that holds its slot's distance ahead of it, with the
  control law you choose. The template spacecraft needs station keeping,
  whose thruster does the phasing. Before, each follower's chief and
  distance had to be set by hand
  ([Build a constellation](docs/user-manual/orbit-keeping-and-formations.md#build-a-constellation)).
- **The IDM-CIC import finds the sensors and actuators.** The import
  dialog's **Devices found** tab lists each equipment whose name (English
  or French) names a star tracker, gyro, sun sensor, magnetometer,
  reaction wheel, magnetorquer, thruster, solar array or battery, with
  its place and axis on the spacecraft. The ones you tick are added to
  the spacecraft's Sensors and Actuators. A device whose name includes a
  catalog product's name takes that product's published values; one
  without a product runs with Basilisk's defaults, and the pre-run checks
  say so until you set its values (`import.device_defaults`). Nothing is
  estimated: wheels and magnetorquers need a product, and thrusters,
  solar arrays and batteries are listed only, because the file does not
  give their performance. `idm-import --devices` does the same from the
  command line
  ([Devices found in the model](docs/user-manual/idm-cic.md#devices-found-in-the-model)).
- **The IDM-CIC import sets the power budget's bus load and solar
  panel.** The import summary gives, for each of the model's system
  modes, the power of the imported equipment in it (through the element
  modes or the direct mappings, custom powers included), and the
  duty-cycle average when the duty cycles add up to one. In the import
  dialog's **Power** tab you can set the bus load from one system
  mode or the average, and the panel area and normal from the solar
  arrays' flat panels, choosing which side carries the cells. Nothing is
  set unless you tick it. A power budget the import makes takes the
  editor's panel efficiency and battery, and the pre-run checks say so
  until you set them (`import.power_defaults`). `idm-import --bus-load
  MODE|average --solar-panels +|-` does the same from the command line
  ([Power from the model](docs/user-manual/idm-cic.md#power-from-the-model)).
- **The IDM-CIC import reads your team's own properties.** The import
  dialog's new **Properties** tab lists the properties the devices'
  equipment carry in the model ("Max torque", "Capacity", "Field of
  view"...). Map one to a value and say its unit, and the device takes
  it: a reaction wheel or magnetorquer whose properties give every value
  it needs is added without a catalog product, and the batteries'
  capacity can set the power budget's battery. Nothing is read from a
  property that is not mapped, and a unit is offered only when the
  property's type says it. The mapping is kept for the next import of
  the model. `idm-import --property-map 'NAME=KIND.PARAM[UNIT]'` and
  `--battery` do the same from the command line
  ([Values from your team's properties](docs/user-manual/idm-cic.md#values-from-your-teams-properties)).

### Who should update

- **Teams using IDM-CIC models:** the import now fills in sensors,
  actuators, the power budget and the values kept as properties, which
  had to be typed in by hand.
- **Anyone building constellations:** the Walker generator can now set
  up the phasing keeping of every plane in one go.
- **Everyone else can update when convenient:** results, templates and
  the files the tool writes are as in 2.2.0.
- **Teams:** update together if you use the IDM-CIC import's devices or
  power budget. 2.2.0 opens every scenario 2.3.0 saves, except one where
  an IDM-CIC import added devices or set the power budget: its import
  record names a target 2.2.0 does not know ("imports[1].target must be
  one of ('orbit', 'model')"). 2.3.0 opens every 2.2.0 file.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.3.0_amd64.deb` replaces 2.2.0; on Windows, run
  the 2.3.0 setup over 2.2.0.

### Known limits

As in 2.2.0, and: devices are found by their names only (English or
French); a device's axis is an axis of its equipment frame (+z unless
chosen); thrusters are listed, not added; the power budget has one
constant load, set from one system mode or the duty-cycle average, not a
mode timeline; a team's properties are read only through a mapping, in
the unit the user gives ([Limitations](docs/reference/limitations.md)).
The bundled space weather is still 1.3.0's (observations to 2026-10-24,
CelesTrak's forecast to 2026-12-07; CelesTrak could not be reached for
this release either): fetch the current file before a drag study.

## 2.2.0 (2026-11-05)

CCSDS orbit files in the app. What the command line could already do with
CCSDS 502.0-B-3 orbit messages, the app now does too: import a
spacecraft's orbit from an OPM or OMM, export the starting orbits and a
run's trajectory, and check any orbit file against the standard. The
windows you read beside the main window are now windows of their own, as
the 3D model editor became in 2.1.1. Nothing the tool computes changes:
every template gives the same results as in 2.1.1, and 2.1.1 and 2.2.0
open each other's scenario files.

### Added

- **CCSDS orbit files in the app**, as on the command line (CCSDS
  502.0-B-3; [Exchange orbits with other tools](docs/user-manual/orbit-files.md)):
  - **Import CCSDS OPM/OMM...** on a spacecraft's Orbit / mass page sets
    its orbit from an OPM (a Cartesian state) or a TLE-based OMM. When an
    OPM's state is at another time it asks to move the scenario epoch to
    it. The scenario records the file's path and SHA-256 and the values
    read, as `ccsds-import` does;
  - **Export Orbits as CCSDS...** (`Ctrl+K`) writes each spacecraft's
    starting orbit as an OPM (an OMM for a TLE spacecraft), as
    `ccsds-export` does;
  - **Results › Plots › Export all... › CCSDS ephemeris (OEM)...** writes
    a run's trajectory as one OEM per spacecraft, with the stride and the
    suggested interpolation (Lagrange for GMAT), as `run --oem` does;
  - **Check a CCSDS File...** (`Ctrl+K`) checks an OPM, OMM or OEM and
    lists each issue with its line and clause, as `ccsds-validate` does.

  Reports › Exports lists the two exports. The command line and the app
  share one module for these files (`spacemissionstudio.ccsds_files`), so
  both write the same bytes; the command line's behaviour is unchanged.

### Fixed

- **More windows of their own.** File › Change History, Check a CCSDS
  File..., Compare's input differences, the user manual, Reference data
  and a run's full record (Show everything recorded) opened attached to
  the main window. The first three were modal dialogs, which GNOME
  attaches to their parent, so dragging one dragged the whole
  application, and the main window could not be used while one was open.
  The other three were not modal, but stayed above the main window. Each
  now moves, minimises and stacks on its own, and the main window stays
  usable beside it. Asking again for the manual, Reference data or the
  same scenario's change history brings back its window. All of them
  close with the main window. Dialogs that ask for something before
  going on (Add spacecraft, the template wizard, the generators, file
  pickers, questions) stay modal, as they must.

### Who should update

- **Anyone who exchanges orbits with other flight-dynamics tools (GMAT,
  STK, an operator's OPMs or OEMs):** it can now be done without the
  command line.
- **Everyone else can update when convenient:** results, scenario files,
  the command line and every exported file are as in 2.1.1.
- **Teams:** no need to update together; the scenario format is
  2.1.1's.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.2.0_amd64.deb` replaces 2.1.x; on Windows, run
  the 2.2.0 setup over 2.1.x.

### Known limits

As in 2.1.1. The bundled space weather is still 1.3.0's (observations to
2026-10-24, CelesTrak's forecast to 2026-12-07; CelesTrak could not be
reached for this release either): fetch the current file before a drag
study (Home's reference-data card, **Settings > Reference data**, or
`spacemissionstudio spaceweather-download`). The CCSDS files are KVN
only (no XML), and the OCM is not supported, as on the command line.

## 2.1.1 (2026-11-04)

Fixes for problems found in 2.1.0's 3D model editor, IDM-CIC import and
Vizard battery panel. Nothing the tool computes changes: every template
gives the same results as in 2.1.0, and 2.1.0 and 2.1.1 open each other's
scenario files.

### Fixed

- The 3D model editor is a window of its own. It was a modal dialog of the
  main window, and on GNOME a modal dialog is attached to its parent, so
  dragging the editor dragged the whole application. It now moves,
  minimises and stacks on its own, and the rest of the application stays
  usable while it is open. There is one editor per spacecraft; its **OK**
  applies to the spacecraft as it is then (a rename or another edit made
  meanwhile is kept). Closing it, or replacing or closing the scenario,
  asks first when it holds changes not applied.
- The IDM-CIC import and the `.obj` copy no longer write into the
  built-in templates' folder. With a scenario opened from a template, the
  import failed with "Permission denied" in an installed copy (and wrote
  into the templates in a source checkout); it now says to save the
  scenario as your own file first. The editor follows the scenario's
  folder, so a **Save As** while it is open is enough.
- An IDM-CIC import that fails no longer leaves the model half-imported.
  Its parts were added before the meshes file was written, so after a
  failed write the editor's **OK** refused the model ("mesh_index must
  name one of the model's 0 mesh file(s)"). The import now changes the
  spacecraft only when it succeeds as a whole.
- Vizard's battery panel shows watt-hours, like the rest of the app: a
  700 Wh battery read "2520000 / 2520000 W-s" (Basilisk's battery
  message carries watt-seconds and Vizard shows the numbers as sent), and
  now reads "700 / 700 Wh". Results, exports and the scenario file are
  unchanged.

### Who should update

- **Anyone who uses the 3D model editor or the IDM-CIC import:** update.
- **Everyone else can update when convenient:** results, scenario files,
  the command line and every exported file are as in 2.1.0.
- **Teams:** no need to update together; the scenario format is
  2.1.0's.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.1.1_amd64.deb` replaces 2.1.0; on Windows, run
  the 2.1.1 setup over 2.1.0.

### Known limits

As in 2.1.0. The bundled space weather is still 1.3.0's (observations to
2026-10-24, CelesTrak's forecast to 2026-12-07; CelesTrak could not be
reached for this release either): fetch the current file before a drag
study (Home's reference-data card, **Settings > Reference data**, or
`spacemissionstudio spaceweather-download`).

## 2.1.0 (2026-11-04)

The spacecraft as designed. A spacecraft's 3D model now carries its
equipment, a stowed configuration, materials and maturity, and the tool
checks and analyses the design with it, by ray casting against the parts:
fields of view, thrusters and plumes, the mass budget and launcher fit,
disturbance torques, blinding, shading, exposure, brightness and a
preliminary re-entry casualty estimate. The 3D model editor now edits all
of it. And the model can be built from an IDM-CIC concurrent-engineering
model, then updated from its later versions without losing your edits.

Nothing changes for a scenario that does not ask: every template gives
the same results as in 2.0.0, and 2.1.0 opens every 2.0.0 file.

### Added

- **Import from IDM-CIC** (`.idm` files; IDM-CIC is © CNES, read by
  SpaceMissionStudio's own code, no CNES software used or bundled):
  `spacemissionstudio idm-import` and `idm-info`, and **Import IDM-CIC
  model...** in the 3D model editor with a preview of what it will do.
  The units of a chosen configuration, in one element's frame with the
  elements mounted on it, become parts with their shapes' masses, point
  masses for typed-in values, and the tanks' propellant; a second
  configuration gives the stowed poses. Every approximation is listed;
  margins are reported, not applied. Each imported value is recorded with
  the file's SHA-256 and the source object's `fullId`, and a re-import
  updates only what the file set, keeps your edits, and flags (never
  deletes) what the file no longer has (`import.source_item_gone`). New
  optional fields `source_id` (parts, equipment) and `details` (import
  records), written only when set. Requirement SRS-F-28;
  [the guide](docs/user-manual/idm-cic.md).

- **Mounted equipment.** The existing sensors, actuators and RF antenna
  take an optional `mount` (part, position, boresight, field of view,
  exclusion angles, plume half-angle); items without a definition (a
  camera, a nozzle, solar cells, a unit with mass) go in the model's
  `equipment`. Renaming a part follows every reference to it.
- **Stowed configuration** (`model.stowed`) with its own mass properties;
  a **material library** with a NASA source per value
  (`docs/models/materials.md`); **maturity and subsystem** per part.
- **Design checks** (Run › Design Checks, `spacemissionstudio
  check-design`, `api.design_checks`): field-of-view obstruction, thruster
  authority with the centre-of-mass drift, plume impingement (geometry),
  the mass budget with AIAA S-120-2006 growth allowances, launcher
  envelope, mass and centre-of-mass limits. Findings in the Problems panel.
- **Analyses of a run** (`model_analyses`; Results › Model Analyses,
  `spacemissionstudio model-analyses`, `api.model_analyses`): disturbance
  torques recorded in the run (drag and SRP as Basilisk computes them,
  gravity gradient, residual dipole) with the momentum and the wheel and
  magnetorquer sizing; sensor blinding; antenna obstruction during passes;
  array shading and its power; atomic-oxygen fluence and sun hours per
  face; visual magnitude from the ground. Blinding, obstruction and
  visibility are Timeline events.
- **A preliminary re-entry casualty estimate** on End of Life
  (`spacemissionstudio reentry`, `api.reentry`), labelled preliminary.
- **The 3D model editor's Equipment and Stowed tabs:** the model's own
  equipment and the mounts of the sensors, actuators and RF antenna are
  edited there, drawn with their field-of-view and plume cones; a part's
  stowed pose is set there, and the view shows either configuration.
  Renaming a part now renames it in the mounts, stowed poses and face
  properties; the spacecraft editor no longer drops the RF antenna's
  mount.
- **The rest of the model in the 3D model editor:** a part's material,
  maturity and subsystem and each face's own properties in the part
  form; the model's own materials (Materials tab); the mass budget and
  the launcher envelope (Budget and launcher tab). Nothing of the model
  needs the JSON view any more. The bottom tabs scroll, so the 3D view
  keeps its height.
- **Template 32**, the 300 kg small satellite with its equipment mounted,
  showing a star tracker and a nozzle plume that see an array.
- Parameters `analyses.observer_sun_depression_deg` and `reentry.*`, with
  their sources; requirements SRS-F-25 to F-27.

### Not changed

- Basilisk: no change, and no change to drag or SRP (no self-shadowing).
- The outputs of every existing template (the regression baseline).

See [the guide](docs/user-manual/model-analyses.md), the methods in
[docs/models/model-analyses.md](docs/models/model-analyses.md) and
[docs/models/reentry.md](docs/models/reentry.md), and the limitations in
[docs/reference/limitations.md](docs/reference/limitations.md).

### Documentation

- **Documentation brought up to date with 2.0.0:** the front-page README
  names version 2.0.0 and Python 3.14 (it still said 1.3.0 and 3.11);
  the command-line guide lists every command and option (`history`,
  `small-bodies`, `gaseous-attenuation` and the options of `run`,
  `monte-carlo`, `lifetime`, `link-budget`, `export-fsw`, `sil` and the
  `generate-*` commands were missing) and no longer repeats a paragraph;
  the design document (SDD) describes 2.0.0's `api`, `config`, `plugins`,
  `history` and `reproduction`. Nothing the tool computes changes.
- **More documentation fixes:** Linux needs glibc 2.34, not 2.28 (the
  PySide6 6.11 wheels are `manylinux_2_34`); the user manual, tips and
  FAQ describe the reproduction bundle, the Python API and the exit
  statuses (`sil --max-error` exits with 5, as the code does; its
  `--help` and the ICD said 2); the limitations and capabilities pages
  no longer say a Monte Carlo batch cannot be cancelled or that there is
  no tabular atmosphere, and list 2.0.0's known limits; the glossary has
  the 2.0.0 terms; the API page's signatures match `api.py`; reference
  data lists the Eros and ITU files; the developer guide, architecture
  page and packaging notes name the current modules, CI jobs and Python
  3.14. Nothing the tool computes changes.

### Who should update

- **Anyone who designs the spacecraft itself:** its equipment, fields of
  view, thrusters, mass budget, launcher fit and disturbances are now
  checked on its 3D model, and a model made in IDM-CIC can be brought in
  directly.
- **Everyone else can update when convenient:** results, scenario files,
  the command line and every exported file are as in 2.0.0 for a scenario
  that uses none of the new fields.
- **Teams update together if they use the new fields:** 2.0.0 opens a
  file saved by 2.1.0 unless it uses them (mounts, model equipment, stowed
  poses, materials, model analyses, an IDM-CIC import); then it refuses
  the file, naming the field (SRelD K-27).
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.1.0_amd64.deb` replaces 2.0.0; on Windows, run
  the 2.1.0 setup over 2.0.0.

### Known limits

- The bundled space weather is still that of 1.3.0: observations to
  2026-10-24 and CelesTrak's daily forecast to 2026-12-07 (CelesTrak could
  not be reached for this release either). Before a drag study, fetch the
  current file: the **Fetch or update reference data?** card on Home,
  **Settings > Reference data**, or `spacemissionstudio
  spaceweather-download`.
- The IDM-CIC import is checked against hand calculations on a synthetic
  model, not against IDM-CIC's own mass report; some shape conventions
  are assumed and reported as such; the IDM-CIC licence was not available
  to review (SRelD K-28).
- The analyses on the 3D model are geometric estimates: no self-shadowing
  in Basilisk's drag and SRP, the re-entry estimate is preliminary, and
  the launcher library is empty until an envelope can be sourced
  (`docs/reference/limitations.md`).
- 2.0.0's known limits still hold: some actions hold the window for longer
  than 50 ms (SRelD K-19, K-23), two Monte Carlo batches of the same
  scenario draw the same samples (K-24), and the installers ship pillow
  12.2.0 (K-25).

## 2.0.0 (2026-11-03)

A glass box. Every figure the tool shows can now be traced to how it was
computed, every rule and margin behind it can be changed without editing
code, and every result can be reproduced from the files it was exported
with. **Show calculation** beside a budget, a lifetime, a link, an event
or a headline figure opens its equation, its inputs with their units and
where each came from, and the rule applied; **Scenario › Assumptions**
lists every named parameter with its value, unit, source and rationale,
and a project file changes them; a run keeps the scenario as it ran, the
SHA-256 of every data file and the values it took that the file did not
give, and `spacemissionstudio reproduce` runs a colleague's result folder
again and says what differs. The scenario file marks computed, overridden
and imported values, a change history beside each scenario records who
changed what, plugins add models and rules of your own, and a Python API
(`spacemissionstudio.api`) gives the same numbers to scripts.
`docs/models/` documents every model, rule and assumption, and
`docs/definition-of-done.md` is the checklist for a design review of the
tool itself.

It also fixes the defects found by two audits, some of which change
results: the propellant budget overestimated propellant (2.5 times too
high for a 1 km/s transfer), lifetimes at the critical inclination were
reported as an immediate re-entry, and the others listed below, each
with its before and after values (for the transparency work's fixes also
in `docs/changes.md`).

**Breaking (2.0.0): Python 3.14 only.** SpaceMissionStudio now needs
Python 3.14; 3.11 to 3.13 are no longer supported (`requires-python =
">=3.14"`). The `.deb` and the Windows setup program bring their own
Python, now 3.14.8, so their users need do nothing. Installing from
source or with `install.sh`/`install.ps1` needs Python 3.14 on the
computer: Ubuntu 24.04 ships 3.12 and Debian 12 ships 3.11, so use the
`.deb` or a Python from python.org or `uv`. CI tests 3.14 only. Basilisk
2.12.0 and PySide6 6.11 do not install on 3.15 yet. The code was
modernised for 3.14 by ruff's upgrade rules (built-in generics, `X | None`,
`datetime.UTC`); nothing it computes changes.

**Breaking (2.0.0): scenario files.** 2.0.0 opens every scenario file
1.x saved, but 1.3.1 and earlier cannot open one 2.0.0 saved: it writes
fields they do not know (`sim_settings.seed` in every file), and they
refuse it as a "malformed scenario structure". Update a team together.

- **A software-in-the-loop run on Windows no longer stops while the
  flight software is still answering:** when the flight software fell
  thousands of steps behind (steps past their deadline), the run could
  stop with "the flight software took no STEP for 10 s" although it was
  answering all the while: the send's time limit counted only bytes the
  program took, and Windows lets a full socket take nothing for longer.
  Bytes it sends now count too; a program that neither reads nor answers
  still stops the run after the step timeout.
- **The propellant budget no longer overestimates propellant:** each
  contributor took the phase's starting mass times `exp(dV / Ve) - 1`,
  the rocket equation's form for the mass *after* a burn. Each now takes
  the mass before it, `m * (1 - exp(-dV / Ve))`, in order. For 150 kg
  dry at Isp 220 s, a 100 m/s transfer was budgeted 5 % too high and a
  1 km/s transfer 2.5 times too high (232 kg, now 93 kg); from about
  1.4 km/s there was no total at all ("did not settle"). Every budget
  with a burn comes out lower; the larger the delta-V, the larger the
  change (5 % at 100 m/s). Found by the audit of 2026-10-27.
- **Lifetime, End of Life and the budget's disposal are right at the
  critical inclination:** the J2 mean elements they start from came from
  a first-order map that is singular at 63.435 deg and 116.565 deg. A
  600 km orbit there was reported to re-enter at once ("0.00 years,
  5-year rule: met"), and a Molniya orbit stopped with an error. The map
  is now blended from its values at the edges of a 1 deg band around
  those values: the same orbit stays up for over 30 years, as at 60 deg,
  and a 300 km decay at 63.435 deg is estimated at 34.8 days, as a full
  Basilisk run finds. The mean-element plots there are finite too. Results elsewhere are
  unchanged. Found by the audit of 2026-10-27.
- **Save no longer writes over a built-in template:** after opening a
  template from Home, **Save** (Ctrl+S) wrote to the template's own file
  (where the folder is writable: a Windows install, or from source). It
  now opens **Save As**, starting in the home folder under the
  template's name, and a save into the templates folder is refused. The
  User Manual already said a template is never overwritten. Found by the
  audit of 2026-10-27.
- **A run outside the Earth orientation files no longer ends the
  program:** a run whose dates the installed IERS files do not cover
  (an epoch before 1962, or after 2027 with only the high-precision file)
  stopped inside SPICE, taking the window and any unsaved edits with it.
  The files are now used only for a run they cover; otherwise the run
  uses the IAU model, and both **validate** and the run say so ("the
  installed IERS files cover 1962-01-19 to 2126-11-03, not this run"). A
  Mission Sequence that would propagate past the files' end stops with a
  message instead. Found by the audit of 2026-10-27.
- **Limits a shared scenario cannot get round:** an `if` or `while`
  condition can no longer format a text with `%` (a field width built a
  text of any length, up to gigabytes); `%` on numbers is still the
  remainder. A Monte Carlo batch is limited to 100 000 runs and 256
  processes, and uses at most one process per CPU (the Overview says so
  when it asks for more). Found by the audit of 2026-10-27.
- **The script-block consent shows all of the code:** **Run script
  blocks?** listed only the first 600 characters of each block, with no
  sign of the cut, and Yes ran all of it. **Show Details...** now lists
  every block in full, with its length and SHA-256.
- **Generated constellations and formations keep their spacing:** when
  the scenario's gravity includes J2 (degree 2 or more), **Generate
  Walker constellation...**, **Generate phasing formation...** and their
  command-line versions now place each satellite by its mean elements
  (stored as osculating elements with a true anomaly). With equal
  osculating elements, as before, two Walker satellites 90 deg apart at
  550 km closed to 76 deg in a day, and a 50 km phasing follower was at
  38 km. With point-mass gravity nothing changes. Templates 04 and 05
  are unchanged. Found by the audit of 2026-10-27.
- **Mean elements for equatorial orbits:** the J2 mean-element map no
  longer divides by zero at 0 deg inclination, and is continuous across
  the critical inclination.
- **Long dynamics steps are more accurate, and flagged:** the rkf45 and
  rkf78 integrators kept Basilisk's default error tolerance (relative
  1e-4), which let a long step through unchecked: a one-day two-body
  orbit was 384 m off Kepler's solution at a 300 s step and 173 km at
  1800 s. They now work to a relative error of 1e-10 (11 m and 8.6 km),
  and the run's provenance records both tolerances. Above a 60 s step the
  rest of the error comes from what is refreshed only once per step, so
  Explain and `validate` now warn there. Found by the audit of
  2026-10-27. 28 of the 31 templates give the same results to the last
  digit; the three that fire attitude thrusters (11, 12, 17) change.
  Their 20-40 ms pulses fall inside a 0.5-1 s step, and the default
  tolerance stepped over most of them: template 17's fuel tank drained
  0.3 g where it drains about 14 g (13.6 g at 1e-12), and its description
  now says so. 12's wheel speeds and 17's attitude are now closer to a run
  at 1e-12; 11 is as close as before.
- **Each sensor draws its own noise:** every sensor noise model kept
  Basilisk's default seed, so they all drew the same random sequence: two
  identical noisy sun sensors on one spacecraft gave identical readings
  (their noise correlated at 1.0), and the noise repeated across sensors,
  spacecraft and the segments of a long run. Each model now gets its own
  seed, derived from a new scenario setting, **Random seed**
  (`sim_settings.seed`, default 0), and its name; the twin sensors' noise
  now correlates at 0.03. The same scenario still gives the same run; a
  navigation error's own seed is kept. The run's provenance lists every
  seed. In the templates only noisy sensor readings change (07, 20, 23,
  26, 27, 28); everything else, the attitude included, is the same to the
  last digit. Two Monte Carlo batches still draw the same samples: that
  seeding is in Basilisk (known issue K-24). Found by the audit of
  2026-10-27.
- **Known vulnerabilities checked in CI:** the installers shipped
  certifi 2026.7.22 and pillow 12.2.0, which pip-audit matched to 1 and 52
  published advisories. certifi is now 2026.10.23, with none. pillow stays
  at 12.2.0: the qualified Basilisk (2.12.0) allows no later version. Its
  52 advisories are all about decoding a crafted image, and nothing in
  SpaceMissionStudio or the Basilisk modules it uses decodes an image
  with pillow (known issue K-25). CI now checks every pinned package, and
  every tool it runs, against those advisory databases and fails on any
  match not listed, with its reason, in `packaging/audit-exceptions.txt`;
  the tools themselves (pytest and its plugins, ruff, pip-audit,
  pre-commit) are pinned in `packaging/constraints-dev.txt`, and the main
  workflow is read-only. The release workflow runs the whole test suite
  on the tag before it attaches anything. The `.deb`'s copyright file now
  names each part it bundles with its own licence (CPython, Qt, the
  fonts, the icons, the reference data) and this repository as the
  source. Found by the audit of 2026-10-27.
- **Save from the unsaved-changes question:** closing, opening or
  starting a scenario with unsaved changes offered only Discard and
  Cancel; it now offers Save too (the default), which saves the scenario
  (asking where for one with no file) and then goes ahead. A cancelled
  Save As keeps the window and the changes.
- **A failed read of the reference data is reported:** if the start-up
  read of the reference data files failed, the Reference data panel kept
  "Reading the reference data files..." for good. It now says why, with a
  Retry button, and the status bar shows "Reference data: not read".
- **No held space weather after the Duration:** a Mission Sequence can
  run longer than the scenario's Duration, but the space weather its drag
  reads was loaded only for the Duration and 10 days either side. Past
  that, Basilisk held the last day's values, for as long as the run went
  on, with nothing in the results to say so (a 15-day sequence in a
  0.1-day Duration: 5 days on held values). Such a run now stops before
  it goes there, with a message to set the Duration to cover the
  sequence. Runs inside the loaded days, and every template, are
  unchanged.
- **The run's length with a Mission Sequence:** a sequence's steps, not
  the Duration, decide how long a run is, but Overview showed the
  Duration: template 23 said 2.4 h and 2 passes, and its run lasts 1.26
  h with one. Overview's Duration now shows the sequence's own length
  ("58 min + 2 event or condition stops (sequence)"; 14.4 h for template
  08, 83 min for 16, as their runs last), passes are counted over it, or
  said to be counted "in the Duration" when event stops leave it open,
  and a note under the Duration field says the same. Found by the audit
  of 2026-10-27 (G4).
- **Toasts fade out every time:** a toast shown for 2 s or more could
  vanish without its fade-out. Its two timers (the fade-out, then the
  dismissal 150 ms later) are coarse at that length, accurate to 5 %, and
  could fire the wrong way round. The fade-out now starts the dismissal.
  Found when a GUI test failed on CI.
- **Monte Carlo off, said before Run:** with Monte Carlo as the run mode
  but the scenario's Monte Carlo off, Run said so only after the click.
  The Run page's Monte Carlo options now say it is off, with **Enable
  Monte Carlo**, which turns it on and opens Scenario > Monte Carlo for
  its runs and dispersions. Found by the audit of 2026-10-27 (G5).
- **Exports no longer hold the window:** Results' **Export CSV** and
  **Export all** wrote their files in the click handler, about a second
  per long series, with no progress and no way to stop. They are written
  in the background now; beside the buttons the export says how far it is
  ("Exporting 3 of 40 files...") with **Cancel**, which stops before the
  next file and keeps the ones written. The files are the same, byte for
  byte. Found by the audit of 2026-10-27 (G2).
- **A Monte Carlo batch can be cancelled:** a batch ran to the end, and
  the window would not close while it ran. **Cancel** (or Esc) now stops
  it: the processes running it end, the runs finished stay in the archive
  folder, and the Monte Carlo view opens on them. Closing the window
  during a batch asks **Cancel and close** or **Keep running**. Found by
  the audit of 2026-10-27 (G3).
- **Field and check box borders meet WCAG 1.4.11:** the borders of
  input fields, check boxes and radio buttons were 1.4 to 1.6:1 against
  their backgrounds, under the 3:1 WCAG asks for the boundary that
  identifies a control. A new token, `border.control` (#88898C light,
  #6B6D71 dark), gives at least 3.08:1 against every background a control
  sits on, and the contrast test now covers it. Found by the audit of
  2026-10-27 (G7).
- **No plot error when a Monte Carlo batch starts:** the batch's thread
  imports pandas (through Basilisk's Monte Carlo controller), and a plot
  drawn on the window's thread at that moment could fail with "partially
  initialized module 'pandas'": plotly takes the module without waiting
  for the import. The window now imports pandas itself when it makes the
  batch's worker, once, about 0.25 s. Found when CI failed on it
  (Windows).
- **tornado 6.6:** three advisories published against tornado 6.5.10
  (CVE-2026-116577, CVE-2026-115927, CVE-2026-116578; fixed in 6.6) made
  CI's dependency audit fail. tornado comes with bokeh, which needs 6.2 or
  later; the pin is now 6.6.
- **An export that ends after its view is gone does nothing:** the end
  of an export (written off the window's thread since G2) called the
  results view through lambdas, which Qt does not disconnect when the view
  is deleted: the end of an export that outlived its view raised
  "Internal C++ object already deleted". It now reaches the view's own
  methods, which Qt disconnects with it. Found when CI failed on it.
- **More room for results on a small screen:** at 1280 x 720 the
  Inspector (380 px wide) and the Problems panel (140 px tall) left the
  plot 545 x 339 px. A new window now starts without the Problems panel,
  which opens when an edit makes the scenario invalid (and, as before,
  when a run cannot start), and, on a screen narrower than 1600 px,
  without the Inspector: the plot is 931 x 485 px. `Ctrl+J` and `Ctrl+I`
  show them; a layout kept from before is unchanged. The Inspector shows
  fields only: a focused button, tab or rail entry showed "Value -,
  Allowed -, Help -", and now shows its empty state. Found by the audit
  of 2026-10-27 (G8).
- **No traceback for JSON Python cannot read:** a scenario nested deeper
  than Python's JSON parser goes, or holding an integer of more than 4300
  digits, gave a RecursionError or ValueError traceback; it is now a
  refusal naming the file (exit 1). A recovery copy of that kind, or with
  a null scenario or a spacecraft that is not an object, raised at every
  start and recovery was never offered; it is now ignored. A fuzz test
  mangles every template 20 ways and checks that the loader only ever
  refuses (audit R5).
- **`lifetime --max-years` up to 100 years:** 1e6 overflowed the date (a
  traceback) and -5 exited 3; out-of-range values are now a usage error
  (exit 2) naming the range, the GUI's limit of 100 years (audit R6).
- **Exit status 4 for an internal error:** an unexpected exception
  printed a traceback and exited 1, the status of an invalid input, so a
  script could not tell a fault from a bad file. It is now one line,
  `INTERNAL ERROR: ...`, naming the log file that holds the traceback,
  and status 4 (ICD-02; audit R13).
- **`run` checks its output folder first:** a folder it cannot write
  (`--out-dir /etc/passwd/x`) was found only after the whole simulation;
  it is now refused before the run starts (exit 3). A folder holding
  files from an earlier run kept them next to the new results with no
  word; `run` now names them in a `WARNING` (audit R7, R8).
- **Names of at most 64 characters:** a 300-character spacecraft name
  validated, ran, and then failed to become a file name (exit 3); names of
  spacecraft, parts, sensors, actuators and ground stations longer than
  64 characters are now refused by `validate` (audit R8).
- **Size limits on inputs:** a scenario file over 20 MB, more than 1000
  spacecraft (also in `generate-constellation`, where 10 million ran for
  over a minute), a description over 100 000 characters and a dynamics
  step below 0.001 s are refused (exit 1); `ccsds-validate` and
  `ccsds-import` read at most 500 MB, where `/dev/zero` was killed for
  memory (exit 137) (audit R9).
- **Temporary folders are cleaned up:** a live Vizard stream's folder of
  3D models was never removed; it now goes when the app exits. The plot,
  Compare and 3D-model pages' folders went at a normal exit but stayed
  when the app was killed or crashed (the audit found hundreds). Each
  folder's name now carries its process id, and the GUI removes, in the
  background as it starts, those whose process has ended, and those
  named the old way that have not changed for a day (audit R14).
- **A file of the wrong shape says where:** `spacecraft: {"a": 1}` was
  refused as "dictionary update sequence element #0 has length 1; 2 is
  required". A part in the wrong shape, a missing field or an unknown one
  is now refused naming its place and what was expected, e.g.
  `spacecraft[0].sensors must be a list ([...]), not text` or
  `spacecraft[0].orbit: unexpected field 'warp'` (audit R5, notes).
- **Coverage counts Monte Carlo's worker processes:** they were not
  measured; they are now (`[tool.coverage.run]` in `pyproject.toml`): 29
  more lines covered, Monte Carlo's worker process 64.7 % to 82.4 %. `cli.py` stays at
  75.7 %: its tests already run in the test process, so what it lacks is
  tests, of `earth-orientation`, `monte-carlo` and `ccsds-import` above
  all (audit R11).
- **A regression baseline of every template:** `tests/test_golden_outputs.py`
  checks that all 31 templates still give the outputs recorded in
  `tests/golden/`: every series, event, warning and summary figure of a
  run capped at 6 hours, the Explain text, the lifetime of each drag
  spacecraft, every budget or its refusal, and a Monte Carlo batch. A
  number may now change only with an entry in the new `docs/changes.md`
  (transparency plan, Phase 1a). Numbers are compared within what two
  computers disagree on: on Linux, where it is written, 1e-6 of each
  quantity's scale, with floors for ill-conditioned values and angles
  modulo 2*pi; on Windows 1 %, with sensor noise (another random draw
  there) compared by its count only.
- **The provenance names recorder seeds the same on Windows:** they were
  keyed by the compiler's spelling of the message type
  (`Rec:class <struct SCStatesMsg` on Windows, `Rec:SCStatesMsg` on Linux).
  Recorders use no random numbers, so no result changes.
- **The orbit number and the mean semi-major axis change use the run's
  own central body:** both took Earth's GM for every body. Template 31
  (Eros) showed 220 582.58 orbits over its 2 days, now 2.58; a 400 km
  Mars orbit recorded every 600 s counted 312.41 orbits for 24.41. Earth
  runs are unchanged. The run's provenance now records `central_body` and
  `central_body_mu_m3_s2` (audit 3.1, 3.14; `docs/changes.md`).
- **The ROE formation controller's delta-V is in the run's delta-V
  figure:** it was left out; template 29's follower over 4 days showed
  0.000 m/s, now 0.588 m/s (audit 3.5).
- **Exit statuses as ICD-02 gives them:** `fsw-status` with an export no
  longer up to date and `sil --max-error` over the limit exit 5 (new: the
  command ran, its check did not pass), not 2, the status of a missing
  component; `monte-carlo` with a failed run exits 3, not 4 (an internal
  error); `kernels-status` with a kernel missing exits 2, not 1. A script
  that tested for 2 after `fsw-status` or `sil` must now test for 5 (audit
  3.2).
- **A run on predicted Earth orientation says so in its warnings:** the
  note was in the Explain tab only (audit 3.6).
- **A check that cannot run says so:** a pre-run or plausibility check
  that failed was dropped without a word and looked passed; it now shows
  `check not run: <name> (<error>)` (audit 3.11).
- **A stop epoch across a leap second counts it:** `propagate` to a stop
  epoch ran the UTC difference, a second short across a leap second; it
  now runs the TDB time the simulation counts (audit 3.13).
- **A run over 100 days records the whole run's provenance:** it kept the
  first segment's, with the hash of a modified copy of the scenario and
  the first segment's seeds only (audit 3.3).
- **The control gains shown are the gains applied:** an unticked K or P
  showed 3.5 and 30, while the controller uses them scaled by the
  spacecraft's mean moment of inertia / 900 kg*m^2 (0.039 and 0.33 for the
  default 10 kg*m^2 spacecraft, 90 times less). The form now shows the
  applied values, follows an inertia edit, and says how they are worked
  out. Nothing the controller does changes (transparency audit 3.4).
- **A new dispersion starts at the spacecraft's own value:** an untouched
  **Add** gave dry mass uniform in [0, 1] kg, written as the mass itself,
  so every run flew a spacecraft of under 1 kg. It now starts at the
  spacecraft's own dry mass (or drag or radiation-pressure coefficient)
  with no spread, and the note says to widen it (audit 3.7).
- **A new ground station's receive gain is the schema's, 0 dBi:** the
  editor started at 45 dBi, so a station made in the GUI and one written in
  a file without the field closed a link 45 dB apart. Stations already in
  a scenario keep their value (audit 3.9).
- **Corrected help:** the semi-major axis tooltip said ~6778 km was a
  ~500 km orbit of ~95 min; it is 400 km and 92.6 min (audit 3.8). The
  `RFLinkConfig` documentation said the link budget had no pointing loss
  and no effect on the simulation; both exist (audit 3.10).
- **A run warning's tooltip fits the warning:** every warning had the
  tooltip blaming numerical drift, a re-entry or space-weather one too;
  only a conservation-drift warning has it now (audit 3.12).

- **A run keeps what it was run from:** `run` writes `scenario_as_run.json`
  beside its results, the scenario as run after an older file was brought
  up to date; running it again runs the same scenario. `provenance.json`
  now also names the file given and the SHA-256 of its bytes, lists the
  run's warnings (`run_warnings`), and records the MSFC prediction a run
  past the observed space weather used. A run started in the GUI from a
  saved file with no unsaved edits records the file too (transparency
  plan, Phase 2a, 2b, 2d, 2f).
- **Every data file is hashed:** a file over 32 MB (`de430.bsp`, 114 MB)
  was recorded by size only; it is now hashed once and its SHA-256 kept
  while its path, size and modification time stay the same. Installed
  Earth orientation and small-body kernels are hashed at every run and
  compared with their install: a changed one gives a run warning.
- **A lifetime and a budget can be exported, with what they came from:**
  `lifetime --out FILE.json` and `budget --out FILE.json` write the
  inputs, the values used that are not in the scenario file (the drag
  area and coefficient, the re-entry perigee, the budget's rules and
  margins), the results (a lifetime with its decay), the notes and the
  provenance: versions, the file given and its SHA-256, and each
  space-weather file read with its SHA-256 (transparency plan, Phase 2g).
- **A Monte Carlo batch and a SIL report record their provenance:** a
  batch's `archive.provenance.json` now names the file given and gives
  what every run shares (integrator, tolerances, time step, frames, data
  files); each run's seeds stay in its `run<N>.json`. A SIL report now has
  the versions, the scenario's SHA-256, the time and the run's own record.
- **A run records the values it used that the file does not give:**
  `provenance.json` gains `effective_defaults`: each key a sensor's,
  actuator's, command's, `fsw_params` or `control_params` dictionary
  leaves out, with the value the engine applied (the inertia-scaled
  attitude gains, a sun sensor's 90 deg field of view, ...). It also gains
  `device_parameters`, each reaction wheel's and thruster's values from
  Basilisk's factory (inertia, torque, thrust, Isp, ...). A file written by an
  older version is no longer brought up to date silently: `validate` lists
  each value its migration changed (`MIGRATED:`), and the run records them
  (`scenario_file_migrations`) (transparency plan, Phase 2c).
- **Reproduce a result from its folder:** `run --bundle` (and, in the GUI,
  Results › Plots › **Export all...** › **Reproduction bundle...**) writes a
  folder that holds the results, the provenance, the scenario as run and
  copies of the files it refers to, with the space-weather files the run
  read. `spacemissionstudio reproduce FOLDER --out-dir DIR` runs it again
  and compares every series, within 1e-6 of each column's scale by
  default (`--rtol`). It names what differs (series, versions, platform,
  reference-data files) and exits 5 when a series does not agree
  (transparency plan, Phase 2h).
- The user manual said `sil --max-error` exits 2 over its limit; it exits 5
  since the exit codes were made consistent with ICD-02.
- **Change a rule without editing code:** the propellant budget's rules
  and margins are named parameters (`propellant_budget.cam_count_factor`,
  `residual_fraction`, ... 18 in all), each with its unit, source and
  limits. A scenario names a project configuration file
  (`config_file`, YAML) that changes them. `spacemissionstudio assumptions`
  lists them with the values in effect and marks the changed ones.
  `validate` says which file changes them, and every run, budget and
  lifetime record names the file, its SHA-256 and each value changed. The
  budget's margin labels follow the values ("5% of tank"). Each model is
  documented in `docs/models/`, starting with the propellant budget
  (transparency plan, Phase 3a, 3b). PyYAML is now a declared dependency.
- **The orbital lifetime's rules are parameters too:** the 120 km re-entry
  perigee, the decay's step control and drag ring, the 5- and 25-year
  rules, the drag make-up step, and the defaults `lifetime` and the End
  of Life page start from (Cd 2.2, the 50th percentile, 30 years, a 250
  km deorbit perigee): 11 in all, documented in
  `docs/models/lifetime.md`. The rules' labels and plot marks follow
  their values. A solar-activity percentile parameter now takes only
  MSFC's 95, 50 and 5, which a forecast can be resolved at; the budget's
  two accepted any value from 5 to 95 and failed later.
- **A project can require a link margin:** the link closes at a margin of
  at least `link.required_margin_db` (0 dB unless set), in the simulated
  downlink, Vizard's link status, the mission dashboard and the results
  overview alike. The "fixed" antenna's pointing loss (12 dB per
  (angle / beamwidth)^2, at most 30 dB), the transmitter's packet size
  and the explanation's pass length are parameters too, documented with
  the power model in `docs/models/link-data-and-power.md`.
- **A project can set a depth-of-discharge limit:** Results › Overview
  marks the battery when its lowest charge falls to
  `results.battery_critical_fraction` of its capacity (0, an empty
  battery, unless set). How a run's figures and events are read is
  documented in `docs/models/reading-results.md`. The window of the mean
  semi-major axis change, the umbra threshold and the dashboard's
  converged pointing are parameters too. A run is judged by the values it
  was run with.
- **A project can set the integrator's tolerances:** the adaptive
  integrators' relative (1e-10) and absolute (1e-8) tolerances, the
  re-entry checks of a run with drag (every 6 h, every 300 s below a 200 km
  perigee) and the two-body runs' 1 % conservation warning are
  parameters, documented in `docs/models/dynamics-run-control.md`.
- **MSFC's 132-month repeat and the TLE age warning are parameters:**
  `docs/models/environment-and-data.md` documents them with the
  environment data's fixed rules and why each is fixed. Every area of
  the transparency plan's Phase 3a is now in the registry: 46 parameters.
- **One set of physical constants:** every calculation of SpaceMissionStudio's
  own takes Basilisk's Earth and Sun constants from one module, as the
  simulation does. Five sets were in the code; the four that differed now
  agree. No printed number changes; the measured differences are in
  `docs/changes.md`. The scenario checks' re-entry follows
  `lifetime.reentry_altitude_km`, and the run's 100 km is the parameter
  `dynamics.reentry_altitude_km`. See `docs/models/constants.md`.
- **Scenario › Assumptions:** every parameter with the value in effect,
  its unit and source; the project configuration file the scenario names,
  chosen or created there; and a value set there, checked and written into
  the file on its own line, so the file's comments stay.
- **Fixed: the pass predictions and GEO elements for an epoch before
  2017** turned the Earth by a fixed 37 leap seconds, too far by 0.0042
  deg per leap second missing (0.0125 deg for 2010). They now count the
  leap seconds of the date. The Earth's rotation rate everywhere is
  SPICE's (pck00010), and the last copies of the constants (g0 in seven
  modules, the speed of light, the ODM writer's GM) take the one set. A
  lifetime changes by 2e-8 of itself at most; `docs/changes.md` has the
  digits. `docs/models/README.md` now lists the models whose rules are not
  yet parameters.
- **The orbit controllers' rules are parameters:** 9 of them, for the
  thruster's firing gate and minimum impulse bit, phasing keeping's
  divergence guard and trim, and GEO station keeping's burn arc,
  inclination target, drift fit, drift stop and maneuver end. A project
  configuration file changes them. GEO station keeping's J22 and lambda22
  now come from the GGM03S field the run loads (they had no recorded
  source). See `docs/models/orbit-control.md`.
- **How each budget number was computed:** `budget --explain` prints, for
  every row's delta-V and propellant and for the exhaust speed, dry mass
  and total, the equation and its AD10 section. It also prints each input
  with its unit and where it came from: the scenario file, a named
  parameter, a constant, the last run's series, or another number of the
  budget. `budget --out` writes the same traces in the JSON. The numbers
  are unchanged.
- **How each lifetime figure was computed:** `lifetime --explain` prints
  the traces of the mean orbit, the mass, the ballistic coefficient, the
  deorbit burn, the lifetime and each rule's verdict. `lifetime --out`
  writes them.
- **`link-budget`:** a new command. It gives the downlink's Eb/N0 budget,
  by default at the longest range of a pass (the station's minimum
  elevation), or at `--range-km`. Each figure, from EIRP to the margin, and
  whether the link closes; `--explain` gives how each was computed, and
  `--out` writes it as JSON. It needs no Basilisk.
- **Show calculation, and the Calculation panel:** the Budget and End of
  Life pages, and the Dashboard's link budget, have a **Show
  calculation** button. It opens the Calculation panel, a tab beside the
  Inspector: the number's equation and standard, each input with its
  unit and source, and an **Open** button to each input that is itself
  computed; **Back** returns and **Copy** copies it as text. On the
  Budget page it explains the selected row, or the total. A new window
  starts without the panel; View > Calculation in the command palette
  shows it. The panels' layout saved by an earlier version is not
  restored, once: they start as in a new window (the rail and the
  dividers are restored as before).
- **How the power and data figures were read:** the Dashboard's Power
  card has **Show calculation**. It shows the battery charge and net power
  with the series and sample read at the time cursor, and the state of
  charge, 100 x charge / capacity with the capacity from the scenario. A
  run's data totals (generated, downlinked, lost, on board at the end,
  memory full) carry their ledger series and sample, and `run --explain`
  prints them. The figures are unchanged.
- **How each event was found:** **Show calculation** on the Timeline
  opens the selected event's trace. It gives the series and the rule that
  says the event is on, the samples it starts and ends on, and the samples
  either side, so you see how precisely its times are known. **Open**
  then shows how its delta-V, data, elevation or lowest sunlight was
  read. The events and `events.csv` are unchanged.
- **The atmospheric gases' attenuation of the link, by ITU-R P.676-13:**
  `link.atmospheric_loss: itu_r_p676` takes the oxygen and water-vapour
  attenuation of the slant path (Annex 2's instantaneous methods, 1 to
  350 GHz) from the link margin at each step's elevation: the live link
  gate, the post-run margin, Vizard's link status, the Dashboard (an
  **Atmospheric gases** row) and `link-budget` (`--elevation-deg` with
  `--range-km`). The station's surface pressure, temperature and
  water-vapour density are parameters (`link.surface_*`), by default
  ITU-R P.835's mean annual global reference atmosphere. The
  Recommendation's data file Part 1 is the ITU's, fetched by the
  installers and CI and checked against its pinned SHA-256
  (`spacemissionstudio gaseous-attenuation --fetch`/`--import`, Reference
  data > Download); a run without it is refused before it starts, and a
  run records it. Below 5 deg or 1 GHz the method's lowest is used, and the
  run warns. Checked against the ITU's own validation examples. The
  default, `none`, is what the link budget did before: no number changes.
- **The change history's author is a name you set:** **Settings > Change
  history > Author**, kept in `~/.spacemissionstudio/author.txt` so the
  command line records the same name; empty, the user name as before.
- **The change history in the app, and Undo that names the edit:**
  **Change History...** lists what the saves recorded, newest first,
  filtered by spacecraft or field (`spacemissionstudio history` prints
  it). Undo and Redo are labelled with the edit they change back ("Undo
  dry_mass_kg (sat-1)", the old and new value in the tooltip), and the
  status bar says what was undone.
- **Solar panels that degrade with time in orbit:** `power.degradation`
  chooses `yearly_rate`, F = (1 - D)^t with D = 2.7 %/yr by default
  (NASA's expectation for the ISS's silicon arrays), or `radiation_dose`,
  NRL and NASA's displacement-damage-dose fit for triple-junction cells,
  1 - C log10(1 + D_d t / D_x), for the orbit's yearly dose from SPENVIS
  (no default: a run without one is refused). Either applies the Solar
  Maximum array's ultraviolet (0.98) and thermal-cycling (0.99) factors.
  Every panel of a spacecraft is degraded at each step, from
  `power.years_in_orbit_at_start` plus the time flown (a long run's
  segments included); the run records
  `<spacecraft>.power.degradation_factor` and the model. Every value is a
  parameter, cited, with flight data in the docs to choose a rate from.
  The default, `none`, is what a run did before: no number changes.
- **`reproduce` no longer fails a bundle on a vector component that is
  all but zero:** each value column is compared against its series' scale
  (the vector's), not its own largest value, so the rounding noise of an
  equatorial orbit's z no longer reads as a difference (`docs/changes.md`,
  before and after). A real difference is still caught.
- **The definition of done, checked:** `docs/definition-of-done.md` lists,
  for every output, where its calculation opens; the tests set every
  parameter; a bundle made on Linux is reproduced by CI on Linux and
  Windows. Timing the walkthrough with an engineer is the team's step.
- **A Python API:** `spacemissionstudio.api` (API version 1) loads,
  checks and runs a scenario and computes its lifetime, budget,
  launch-delay sweep, altitude trade, Monte Carlo batch and run
  comparison with the app's engine, and writes each analysis's JSON
  record. `docs/api.md` is the reference; its examples are run by the
  tests.
- **What was GUI-only, on the command line:** `run --save` keeps a run in
  the app's run store, `runs` lists them and `compare A B` puts two side
  by side (scenario differences, headline figures with the difference,
  events; `--out` JSON with both runs' provenance);
  `spaceweather-download` fetches CelesTrak's file.
- **More exports with their provenance:** `budget --launch-delays` and
  `--altitudes` take `--out` (every case, as JSON with the provenance);
  the End of Life page exports the estimate as JSON (**Export JSON...**);
  the Monte Carlo runs table's CSV gets `<file>.provenance.json` beside it
  with the batch's provenance. A lifetime estimate keeps the options it
  ran with.
- **Every value with its unit:** the number fields that had none show
  it: the inertia's diagonal (kg·m²), the starting anomaly (°), the
  attitude gains K, P, Ki and the integral limit (N·m, N·m·s,
  1/(N·m·s²), s, the units of `mrpFeedback`'s control law), a Monte
  Carlo dispersion's mean, standard deviation and bounds (the quantity's
  unit) and a mission-sequence assignment's new value (N or s). A test
  checks that every editor field shows a unit or is a named dimensionless
  value or count. The magnetic momentum management's gain was labelled
  `[-]`: it is Basilisk's `cGain`, in 1/s. The SIL comparison shows each
  signal's unit (Basilisk's message headers'), in a **Unit** column, the
  largest residual with its signal's unit and name, and the command
  line's summary too. A field shown in another unit than it is saved
  (GHz, Mbit/s, RPM, %, seconds of a coast) says what is saved.
  Temperatures show °C and the Dashboard's battery Wh. The plots'
  elapsed-time axis says "Elapsed time since t0, TDB [h]", and the top
  bar's last-run time names its zone. **Settings > Appearance > Plot
  units** shows the plots and the run comparison as recorded (SI) in
  place of the display units. No number computed changes.
- **Your own models, checks and parameters, without editing the tool
  (plugins):** a Python package that declares an entry point in the group
  `spacemissionstudio.models` adds, under its own name, parameters (set
  in a project file, listed on the Assumptions page), pre-run rules (each
  with its rule, why and fix) and models of `link.atmospheric_loss`,
  `power.degradation` and `propellant_budget.margin_policy`, declared
  like the built-in ones. A run records the plugins loaded, and a model's
  plugin. A plugin that fails is left out and named
  (`spacemissionstudio plugins`, the Assumptions page);
  `SPACEMISSIONSTUDIO_PLUGINS=0` loads none. A plugin cannot add what
  Basilisk simulates. See `docs/user-manual/plugins.md`. With none
  installed, nothing changes.
- **What an analysis takes from the last run, shown before it computes:**
  the End of Life page, from the end of the last run, lists the state it
  starts from (its time, the mean perigee, apogee and inclination) and
  the propellant left, each with its source; the Budget page lists the
  orbit control and formation keeping the run flew, scaled to the
  mission. Both warn when the scenario has changed since that run,
  naming the values. **Propellant at the start > Set to** edits the
  lifetime's starting propellant before estimating; the calculation
  records it as edited. The numbers computed do not change.
- **Imported values keep their source:** `ccsds-import` records in the
  scenario where a spacecraft's orbit came from: the file's path, its
  SHA-256, the format and the values read (`imports`). An imported mass
  properties file keeps its path with its name and SHA-256. A file that
  has changed since, or is not there, is a pre-run warning
  (`import.source_changed`, `import.source_missing`); each run's
  provenance records every import with the file's state and the values
  edited since. A scenario without imports saves as before.
- **Every save records what it changed:** in `mission.history.jsonl`
  beside `mission.json`, one line per value with its old and new value,
  the time, the author (the user name for now), what saved it (the app
  or the command) and the reason; an override's line carries the reason
  given for it. The scenario file is unchanged. See
  `docs/user-manual/change-history.md`.
- **A tabular atmosphere:** `space_weather.atmosphere_model: tabular`
  interpolates one of the published profiles Basilisk ships, named by
  `atmosphere_table`: the US Standard Atmosphere 1976 (to 86 km),
  Earth-GRAM 2016's (to 200 km) or NRLMSISE-00's nominal profile (to
  499.5 km). A run and a lifetime use the same table; a perigee above its
  top warns (no drag there), and the provenance records the table's file.
  The files are fetched with the other support data at installation. A
  scenario with another model saves and hashes as before.
- **The run warning for a body that cannot shadow names its rule**
  (`run.cannot_shadow`), as every other run warning does.
- **The Moon can shadow an Earth orbiter:** `dynamics.shadowing_bodies:
  tracked_bodies` gives every tracked body but the Sun its own eclipse,
  and a spacecraft's sunlight is their product: lunar eclipses reach the
  sunlight series, the eclipse events, the solar panels, SRP and the
  sensors. Basilisk's eclipse, given several bodies, takes only the
  nearest one's shadow, so before this the Moon never shadowed. The
  default, the central body only, is as before; a run with the other
  records `models` in its provenance. The re-entry criterion and debris
  rules stay parameters (the models index says why).
- **Margin policies for the propellant budget:**
  `propellant_budget.margin_policy` chooses AD10's equations (the
  default, as before) or AD10's summary table, whose residual and
  uncertainty are 10 % and 20 % of the tank. A margin the project file
  sets itself replaces the policy's. The budget's note, each row's
  calculation, its record (`set_by_models`), the Assumptions page and
  `assumptions` ("SET BY") say which values a policy set.
- **Selectable models, starting with the Monte Carlo spread:** a model
  is declared once with its method, inputs, outputs, assumptions,
  references and the tests that check it (`config/models.py`); a choice
  between models is a project parameter set by the model's name. The
  first, `monte_carlo.spread_statistic`, gives the population (default,
  as before) or the sample standard deviation. A batch keeps the one it
  was run with; its provenance (`models`), the Monte Carlo page and the
  `monte-carlo` command name it. See `docs/models/monte-carlo-statistics.md`.
- **A spacecraft made from a preset says so:** **New from template...**
  records the preset and the values it gave, once per spacecraft. Its
  page reads "From preset X: 38 of 40 values as it gave them, 2 changed"
  (the changes on hover); Explain and every provenance record list it. A
  scenario without one saves and hashes as before.
- **Explain and Results show the values used in place of computed
  ones:** Scenario > Overview gets a section counting computed, edited
  and overridden values, with a note for each changed one (the values,
  the reason, what it changes). A run that used one ends its provenance
  line in Results with "· 1 value overridden", listed in the tooltip.
- **A changed computed value says what it changes:** under the note of
  an edited or overridden value, a line gives the consequence: an
  inclination's node drift (and whether the orbit is still
  Sun-synchronous, by Explain's rule), a RAAN's shift of the node's local
  time, a semi-major axis's change of period, or else the difference.
  The provenance records the same lines. See
  `docs/models/value-marks.md`.
- **Generated orbits are marked computed too:** **Generate Walker
  constellation...** marks each satellite's semi-major axis, RAAN and
  anomaly (all six elements with J2), naming its plane and slot, and the
  inclination when the dialog's Sun-synchronous button set it. A starter
  template's wizard marks the Sun-synchronous inclination it recomputes.
- **The editor marks computed values, and records why one was changed:**
  **Compute Sun-sync inclination for this altitude** and **Compute RAAN
  for LTAN...** mark the value they write as computed, with a note under
  the field. Change it and **Give a reason...** records why: the value is
  then marked overridden in the scenario and in every run's provenance.
  A renamed spacecraft keeps its marks; a removed one takes them along.
- **A scenario records computed and overridden values:** its new
  `value_marks` list says which values SpaceMissionStudio computed or
  suggested (with the value and what computed it) and which replace one
  on purpose (with the reason, required). Each run's `provenance.json`,
  and the records of a lifetime, a budget, a Monte Carlo archive and a
  SIL report, list them with their status (computed, edited or
  overridden). A scenario without marks saves and hashes exactly as
  before. The editor sets them in a later step. See
  `docs/models/value-marks.md`.
- **The scenario file's limits name their rules:** a file past one (a
  run over 3660 days, a step under 0.001 s, more than 1000 spacecraft, a
  name over 64 characters, more than 100 000 Monte Carlo runs, ...) is
  refused as before, with the same message. Hover over the error in the
  Problems panel, or run `validate --explain`, to see the limit's rule,
  the value found and why the limit is there. See
  `docs/models/scenario-limits.md`.
- **A run's warnings name their rules too:** a re-entry, propellant
  running out, an energy or momentum drift, the forecast space weather
  read, the Earth orientation, the magnetic field model, a changed data
  file, and a lifetime estimate's shorter look-ahead. Hover over Results'
  warning note to see each one's rule, what it found against its limit,
  why it matters and the fix; `run --explain` and `lifetime --explain`
  print them. A saved run keeps them. The warnings read as before. See
  `docs/models/reading-results.md`.
- **The app shows a warning's rule:** hold the pointer over a warning in
  the Problems panel or in Scenario › Overview's "Check before running"
  to see its rule, what it found against its limit, why it matters, how
  to fix it and how to override it. Nothing else changes in either view.
- **Every pre-run warning names its rule:** `spacemissionstudio validate
  --explain` follows each warning with the rule behind it: what it is,
  what it found against its limit, why it matters, how to fix it and how
  to override it, with the parameter that sets the limit. The warnings
  read as before. See `docs/models/pre-run-checks.md`.
- **Explain's rules are parameters:** the Sun-synchronous label's
  tolerance, the differential-drag note's threshold, the passive-safety
  margin and the camera axis tolerance. A project configuration file
  changes them. `docs/models/explain.md` also says why the mission
  sequence's numerical settings, Lambert's convergence tolerance among
  them, are not parameters.
- **The pre-run checks' rules are parameters:** the pass prediction's
  sample spacing, horizon and look-ahead, and the thresholds of the
  every-step, coarse-recording, long-step, late-first-pass and sun-sensor
  warnings. A project configuration file changes them. See
  `docs/models/pre-run-checks.md`, which lists every check and its rule.
- **Flight software and navigation rules are parameters:** the attitude
  thrusters' Schmitt trigger (minimum fire time, on and off levels),
  optical navigation's filter settings (alpha, beta, kappa, noise scale)
  and landmark navigation's longest filter step. A project configuration
  file changes them. See `docs/models/flight-software-and-navigation.md`,
  which also says why the momentum-dump threshold and the landmark
  camera's focal length are not parameters.
- **The rest of the ROE guidance's rules are parameters:** 7 more, for
  how a drift ends (its slow end, the bands that keep it from being
  planned again, when its stop counts as reached, the earliest
  look-again), when a drift plan is made again, and when a differential
  drag decay is worth compensating. No rule of the guidance is left in the
  code. See `docs/models/roe-formation.md`.
- **The ROE formation guidance's rules are parameters:** 9 of them, for
  how often it looks, when an along-track error drifts, how a drift ends,
  eclipse retries and the differential-drag estimate and cycle. A project
  configuration file changes them. See `docs/models/roe-formation.md`,
  which also lists the guidance's values not yet parameters.
- **Tests:** the plots' Export all test no longer reads `provenance.json`
  before the export has finished writing it (it now waits for the export
  to end).
- **Tests:** the SIL deadline test no longer fails when a loaded Windows
  runner answers its first step in more than 50 ms (it now allows 0.2 s,
  and checks that missed deadlines are dropped steps).
- **How the mean elements were made:** the mean semi-major axis change on
  Results > Overview now opens the trace of the run's mean elements. It
  gives Basilisk's map, the radius and J2 the run used, the bands around
  the critical inclination and the equator, and how many samples fell in
  each or had no closed orbit. `run --explain` prints it. Nothing
  computed changes.
- **Everything a run recorded, in one window:** the Provenance popover
  (Results > Overview, Run > History) has **Show everything recorded**.
  It opens the whole record as a tree in groups: software, run, seeds,
  scenario, data files, time scales, frames, configuration. It shows
  every value in full: each data file's SHA-256, every model's seed,
  each series' frame. The popover only counted them ("5 entries"). A
  filter finds a name or value, and **Copy as JSON** copies the record.
- **How each headline figure of a run was computed:** click a card on
  Results > Overview (or focus it and press Enter) to see its figure's
  calculation: the series it was read from, at which sample or time, the
  parameters and constants, and the values on the way (each controller's
  delta-V, each tank, each station's passes, the averaging windows of the
  semi-major axis). `run --explain` prints the same after a run. The
  figures are unchanged.
- **Fixed: a lifetime that reached the ground within one step raised an
  error.** With the exponential atmosphere and a deorbit burn, for
  instance, the estimate failed with "M2E() received e = 5.9e+26". It now
  re-enters in that step and says the re-entry time is known to within
  it.

### Who should update

- **Everyone who budgets propellant or estimates lifetimes:** budgets
  made with 1.x overestimated propellant (5 % at 100 m/s of delta-V, 2.5
  times at 1 km/s), and lifetimes at the critical inclinations (63.435
  deg, 116.565 deg) came out as an immediate re-entry or an error. Re-run
  them with 2.0.0.
- **Teams update together:** 2.0.0 opens every 1.x scenario file, but
  1.3.1 and earlier cannot open a file saved by 2.0.0 ("malformed
  scenario structure"): 2.0.0 saves fields they do not know, starting
  with `sim_settings.seed`.
- **The installers:** on Linux, `apt install
  ./spacemissionstudio_2.0.0_amd64.deb` replaces 1.3.1; on Windows, run
  the 2.0.0 setup over 1.3.1. They bring their own Python, now 3.14.8:
  nothing else to install.
- **From source, or with `install.sh`/`install.ps1`:** Python 3.14 is
  needed (above).
- **Scripts:** a script that tested exit status 2 after `fsw-status` or
  `sil --max-error` must now test 5, and an internal error exits 4. To
  script the tool from Python, use `spacemissionstudio.api`
  (`docs/api.md`), which keeps its names and arguments within an API
  version.

### Known limits

- The bundled space weather is that of 1.3.0: observations to
  2026-10-24 and CelesTrak's daily forecast to 2026-12-07 (it could not be
  downloaded again for this release). Before a drag study, fetch the
  current file: the **Fetch or update reference data?** card on Home,
  **Settings > Reference data**, or `spacemissionstudio
  spaceweather-download`.
- Some actions still hold the window for longer than the 50 ms the
  interface aims at: changing the theme (about 0.4 s), the first visit to
  a spacecraft page and opening a template (SRelD K-19, K-23).
- Two Monte Carlo batches of the same scenario draw the same samples:
  Basilisk's Monte Carlo controller seeds each run from its number
  (SRelD K-24).
- The installers ship pillow 12.2.0, which has published advisories, all
  about decoding crafted image files, which SpaceMissionStudio does not do
  (SRelD K-25).
- The last check of the definition of done, timing an engineer who did
  not build the tool as they trace each number to its calculation, is the
  team's to do (`docs/definition-of-done.md`).

## 1.3.1 (2026-10-27)

A faster window. Changing the theme, opening a template and the end of
the first run each held the window noticeably; this release shortens all
three. Nothing the tool computes changes: scenario files, the command
line, every exported file and every result are the same as with 1.3.0.

- **A faster theme switch, again:** a message about a spacecraft whose
  page had not been opened was worded from a hidden spacecraft form, kept
  for the session once any template from 08 on was opened: about 1,000
  widgets that every theme switch restyled. The titles are now read from
  such a form once, kept as text, and the form deleted. A switch takes
  about 0.36 s where it took 0.53 s (all templates opened, then template
  23); the messages read as before.
- **Opening a template is faster:** 72-134 ms where it took 82-459 ms
  (the median of the 31 templates 94 ms, was 111). A scenario loaded is
  checked once instead of four times; the titles for messages about a
  spacecraft are read once start-up has settled, a part of the form per
  moment, instead of all at once (0.4 s) when the first such message
  appeared (template 08); the check of the space-weather data's dates no
  longer looks through all 25,000 days on every edit.
- **The first run's end no longer pauses:** the first run of a session
  held the window 0.2-0.3 s while its first plot was drawn, the time
  plotly takes to load its figure classes on first use. They are now
  loaded in the background once start-up has settled; the longest pause
  at the end of a run is 27-38 ms, first run or not.

### Who should update

- Everyone who uses the window: it pauses less. On Linux,
  `apt install ./spacemissionstudio_1.3.1_amd64.deb` replaces the 1.3.0
  package; on Windows, run the 1.3.1 setup over 1.3.0.
- Scripts and pipelines that use only the command line gain nothing from
  this release.

### Known limits

- Some actions still hold the window for longer than the 50 ms the
  interface aims at: changing the theme (about 0.4 s), the first visit to
  a spacecraft page (0.15-0.2 s) and opening a template (0.07-0.13 s)
  (SRelD K-19, K-23). A run that ends in the first seconds after start-up
  can still pause for up to 0.3 s.
- On Windows, a software-in-the-loop session that drops thousands of
  steps may stop with "the flight software took no STEP for 10 s". Seen
  only in CI, cause not known (SRelD K-14).

## 1.3.0 (2026-10-26)

A new interface. The window has a navigation rail in place of menus and
toolbars, a command palette (`Ctrl+K`), a Problems panel and an inspector;
forms show units in their fields and edit in place; Results opens on an
overview of the run; tables copy, sort and filter alike; the Timeline
takes a year of events; Reports lists every export; Settings adds the UI
scale, reduce motion and the Vizard location. What the tool computes, its
files, its command line and every file it writes are unchanged (the
exports are tested byte for byte against 1.1.0 and 1.2.0). It starts
faster than the interface before it and switches theme, plots and pages
with shorter pauses; `docs/ui/BEFORE_AFTER.md` has the measurements,
including the ones that did not meet their target. Scenario files are
the same as with 1.2.0, and so are their results, except drag on dates
the refreshed space weather changed (below).

- **A new shell: a navigation rail instead of menus and toolbars** (UI
  overhaul M2a). The window has no menu bar and no toolbar any more:
  - **The rail** on the left holds the areas: **Home** (Start from
    scratch and the templates), **Scenario** (the scenario tree),
    **Run** (the run controls, End of Life, Budget and the Log),
    **Results** (Plots, Dashboard, Output, Monte Carlo and Compare),
    **Timeline** (the events), **Reports** (Flight Software), and at the
    bottom **Settings** and **Help**. `Ctrl+1` to `Ctrl+6` open the six
    areas; the rail's last button shows them as icons only.
  - **The top bar** has the scenario's name and state, where you are
    ("Scenario › Spacecraft › sat-1"), Undo and Redo, a save button that
    shows the save state, **Run** with its mode, and the search field of
    the command palette.
  - **Every command** is in one registry: the command palette (`Ctrl+K`),
    the area headers, the top bar, the shortcut list and every tooltip
    ("Save (Ctrl+S)") come from it. The palette also finds a command by
    its old name ("events" finds the Timeline), the spacecraft and
    ground stations, and the Settings sections.
  - **Settings** holds the theme, the reference data, the layout, the
    keyboard shortcuts (`Ctrl+/`) and About; they were in the View and
    Help menus.
  - New shortcuts: `Ctrl+I` the Inspector, `Ctrl+J` Problems.

  The screens themselves are unchanged; what a run computes and every
  file the app writes are the same.

- **Problems at the bottom, the run in the status bar** (UI overhaul M2b):
  - **The Problems panel** is a table at the bottom of the window
    (`Ctrl+J`): severity, the field it is about, the object (scenario,
    spacecraft, ground station, ...) and the message. Errors come first,
    a column heading sorts by it, `Ctrl+C` copies the selected rows, and
    `Enter` or a double-click goes to the field. The status bar always
    counts the errors and warnings, and the top bar shows the count while
    there are any; a click on either opens the panel.
  - **The run** shows in the status bar: what it is doing, its progress,
    the time so far and left, **Cancel** (`Esc`) and its state ("Run 2:
    done in 6 s").
  - **Inspector and Explain** are two panels on the right, one above the
    other, instead of tabs. `Ctrl+I` shows and hides the Inspector.
  - **The layout is kept for each scenario file:** the panels, the rail
    and the dividers come back when you open the file again.

  A layout saved by an earlier version is ignored once.

- **Home: template cards, recent scenarios, no start-up dialog** (UI
  overhaul M3):
  - **A card per template** says what the template is, all read from
    the template file: Orbit only or Full attitude (with its pointing
    mode) and how many spacecraft; the central body and the orbit
    ("Earth · 550 km circular · i 97.6 deg · Sun-synchronous"); and the
    first sentence of its description. A filter narrows the cards. Click
    a card for its whole description, with **Open template** and
    **Customize...**; each card has its own **Open** and
    **Customize...** too. The keyboard reaches the cards with `Tab`, the
    arrow keys move between them and `Enter` opens one.
  - **Recent scenarios:** the last 10 scenario files you opened or saved,
    newest first. A file that was moved or deleted is marked
    "(missing)". `Delete` takes one off the list and **Clear** empties
    it.
  - **New blank scenario** and **Open a scenario file...** are beside
    them.
  - **No dialog at start-up:** the question whether to fetch or update
    the reference data is a card at the top of Home, with the same
    choices. **Fetch now** downloads while you carry on; **Not now**
    downloads nothing.
  - Templates 22, 26 and 29 named the Events tab in their descriptions;
    they name the Timeline now.

  What a run computes and every file the app writes are the same.

- **Forms: units in the fields, optional groups that fold away** (UI
  overhaul M4a):
  - **Every number shows its unit after it**, right-aligned: "550.0 km",
    "97.59°", "1.000 m²", "300.00 Wh". Labels are the name alone. Messages
    still name a field with its unit, "Dry mass [kg]".
  - **An optional group** (Station keeping, Power budget, ROE formation,
    ...) **shows only its title while it is off**, instead of every field
    greyed out; Monte Carlo off says what turning it on does.
  - **No page of the Scenario editor scrolls sideways** in a 1280 px
    window with the inspector open: long rows put their field under the
    label, and rows of buttons wrap. The Power page and the Spacecraft
    page did scroll.
  - The Customize wizard shows its units the same way.

  Every value and every file the app writes are the same: each template
  is written back byte for byte after every page has been shown.

- **Editing without dialogs; Explain as the scenario's Overview** (UI
  overhaul M4b):
  - **Explain is Scenario › Overview**, the first node of the scenario
    tree, instead of a panel beside the inspector. It follows an edit a
    quarter of a second after you stop typing and is worked out in the
    background, so typing never waits for it. Its name says what there is
    to check: "Overview (1 to check)". View › Explain opens it.
  - **Form · JSON**, at the top of the Scenario area, replaces the tree's
    JSON page. Back to Form applies the text, and is refused while it does
    not parse or validate; **Discard** puts the scenario's text back.
  - **Devices and dispersions are edited under their list**, as you type,
    instead of in a dialog. A value that does not apply (a name already
    taken) is not applied, and the form says why.
  - **Add** adds a spacecraft, ground station, device or dispersion at
    once and opens it. Remove or Undo take it back.
  - A closed window no longer autosaves.

  What a run computes and every file the app writes are unchanged.

- **Run › History and a record of every run** (UI overhaul M5a):
  - **History**, in the Run area, lists every run, newest first: its
    status (Done, Cancelled, Failed), mode, start (UTC), how long it took
    and whether it is saved, with its provenance one click away. Failed
    runs and Monte Carlo batches are listed for the session they ran in.
  - **The Log records each run:** its start, its end and length, its
    warnings, and where it is saved. **Copy** copies what it shows.
  - **The end of a run waits less:** the run is saved, and old runs
    pruned, in the background; the plots are drawn once, and Compare when
    it is opened. On template 23 the window is held about half as long
    (152-163 ms, was 301-323 ms).

  What a run computes and every file the app writes are unchanged.

- **The run options on one page** (UI overhaul M5b):
  - **The run mode** is a segmented control in the Run area's header,
    **Single · Monte Carlo · SIL**; the top bar keeps its menu beside Run.
  - **Run › Run**, the Run area's first page, holds what the next run
    uses, for the mode chosen, and applies each change at once:
    **Live plot** and the **Vizard** options (they were a dialog) for a
    single run and a SIL run; the **archive folder** of a Monte Carlo
    batch, with Browse..., remembered for each scenario (left empty, Run
    asks for one, as before); the **spacecraft and program** of a SIL run
    (they were two dialogs). The overwrite question for an earlier batch
    stays.

  What a run computes and every file the app writes are unchanged.

- **Results › Overview, and plots that switch at once** (UI overhaul M6a):
  - **Overview**, the first view of Results, shows the run's headline
    figures as cards (delta-V, propellant, link margin, battery, passes,
    eclipses, data downlinked, ...). A card turns red, with an icon and its
    reason, only for a link margin below 0 dB or an empty battery.
    **Provenance** shows what produced the run.
  - **Plots** stay in one page: plotly.js is loaded once, and showing
    another plot, changing the layout or the time axis redraws in place.
    A plot appears about four times sooner (about 110 ms, was about
    415 ms on template 23), and switching holds the window at most
    35 ms (was up to 304 ms).
  - Shorter pauses now and then: Python's full garbage collections no
    longer walk everything start-up made (one took about 0.2 s; after a
    run, about 0.07 s is left).

  What a run computes and every file the app writes are unchanged.

- **One kind of table, and a shorter end of a run** (UI overhaul M6b):
  - The tables of Output, Monte Carlo, Compare and Budget work alike:
    `Ctrl+C` copies the rows as tab-separated text with the headings,
    right-clicking a heading shows or hides its column, numbers are
    right-aligned with their unit in the heading.
  - The end of a run is shown in steps, and the run is saved a moment
    after: each step holds the window 17-36 ms, where the whole end of a
    run held it 100-130 ms on template 23 (the longest pause after a run
    is now about 50 ms, more when Python collects garbage then).

  What a run computes and every file the app writes are unchanged.

- **A Timeline for long runs** (UI overhaul M7):
  - Ten thousand events (a year of passes) show, filter and sort without
    a pause: about 40 ms at most (it was 0.7 s to show them and over 2 s a
    search keystroke).
  - The axis is in UTC with `Z` ("08:00Z", the date at midnight) when the
    run has an epoch.
  - Move along it with Shift+wheel, the arrow keys or a right-button
    drag; zoom with the wheel or `+` and `-`; `0` fits the whole run.

  What a run computes and every file the app writes are unchanged.

- **Every export in one place; three new settings** (UI overhaul M8):
  - **Reports › Exports** lists every file the app writes, with its
    format, the view and button that make it, its default destination,
    the provenance written with it and when this computer last wrote one
    (UTC). A double-click opens the view that makes it.
  - The exported files are the same as 1.1.0's, byte for byte: a new test
    writes each of them (the results, events, mission output, Monte
    Carlo and budget CSVs, the `.obj` model, the SIL report) and compares
    them with the files 1.1.0 wrote. PNG and SVG plots, the
    flight-software project and the Vizard file are not in it (the web
    engine draws the plots; the project has its own test against
    Basilisk; Basilisk writes the Vizard file).
  - **Settings › Appearance:** the **UI scale** (90, 100, 110 or 125 %,
    from the next start) and **Reduce motion** (notifications appear and
    go without their 150 ms fade). **Settings › Vizard:** the Vizard
    program, with **Browse...** and **Clear**.

  What a run computes and every file the app writes are unchanged.

- **A faster start, and every area by keyboard** (UI overhaul M9):
  - The window appears in about 1.9 s where it took 2.5-2.8 s on the
    same machine before the overhaul: the reference data files are read
    in the background, and the status bar fills in a moment later.
  - Tab reaches every control of every area. It could not leave the
    scenario's description before (Tab typed into it); now it moves on,
    as it does from read-only tables.
  - The spacecraft page and the spacecraft editor open faster (456 and
    381 ms, from 541 and 415 ms), though still not at once.
- **The documentation follows the new interface:** the User Manual, the
  how-to guides, the READMEs, the FAQ, troubleshooting, tips, the
  glossary, the template catalog and the user manual of the compliance
  set name the areas and pages of 1.3.0 (no more menus, Explain is
  **Scenario > Overview**, a spacecraft's parts are pages of the
  scenario tree); 31 templates, not 28 or 29. Template 22's description
  and two notes in the window said the same.
- **Fixed:** `Alt+Backspace` did nothing once there was an edit to undo:
  it was both Clear Time Cursor's key and, on Linux and Windows, one of
  Undo's. It is Clear Time Cursor's alone now; Undo keeps `Ctrl+Z`. The
  support-data error and the Earth orientation warning name **Settings >
  Reference data**, no longer a Tools menu.
- **A faster theme switch:** every switch restyled every widget twice
  (the Fusion style was set again before the new style sheet); it now
  does so once, which halves it: about 1 s where it was 2 s with a
  template run and the spacecraft editor opened, about 0.5 s otherwise.
- **A spacecraft's page opens faster:** it builds its Orbit / mass section
  first and the others just after, one at a time, so the first visit
  pauses for about 0.16 s where it took 0.4 s.
- **Bundled space weather refreshed:** CelesTrak's `SW-All.txt` updated
  2026-10-25 23:32 UTC, observations to 2026-10-24 and its daily forecast
  to 2026-12-07 (it was 2026-10-18 and 2026-12-02). CelesTrak revised its
  values from 2026-09-09 on and the first two months of the monthly
  forecast (2027-01, 2027-02), so drag on those dates changes; runs that
  start later, such as every template (2030), do not. NASA MSFC's
  October 2026 prediction is unchanged.

### Who should update

- Everyone who uses the window: the interface is new throughout (the
  User Manual shows it). Nothing 1.2.0 computes changes: scenario files,
  the command line and every exported file are the same, and so are
  results, except drag on dates the refreshed space weather changed
  (2026-09-09 to 2026-12-07, and 2027-01 to 2027-02).
- On Linux, `apt install ./spacemissionstudio_1.3.0_amd64.deb` replaces
  the 1.2.0 package; on Windows, run the 1.3.0 setup over 1.2.0.
- Scripts and pipelines that use only the command line gain nothing from
  this release.

### Known limits

- Some actions still hold the window for longer than the 50 ms the
  interface aims at: changing the theme (0.5-1 s), opening a template
  (0.2-0.5 s), the first visit to a spacecraft page (0.15-0.2 s) and the end
  of a run (0.5 s) (SRelD K-19, K-23).
- On Windows, a software-in-the-loop session that drops thousands of
  steps may stop with "the flight software took no STEP for 10 s". Seen
  only in CI, cause not known (SRelD K-14).

## 1.2.0 (2026-10-21)

Starting a mission from an empty scenario is now a choice of its own: the
Templates page opens with a blank scenario, and its Scenario page shows
the steps to a first run and everything else the tool does, each with a
button to where it is set. The calculations are unchanged, so scenario
files and their results are the same as with 1.1.1. The installers are
built as 1.1.1's were, with the same Python, Basilisk and space weather;
the Earth orientation files in them are as current as their build.

SpaceMissionStudio supports Linux and Windows. macOS, which never had an
installer, is no longer supported.

- **Starting a mission from scratch, guided.** The Templates page now
  opens with **Start from scratch** (**New blank scenario**), above the
  templates; before, an empty scenario was only File > New Scenario. A
  blank scenario starts in *Orbit only*, the simplest mode, and its
  Scenario page has a **Build your mission** guide:
  - the steps to a first run (Scenario, Environment, Spacecraft, Ground
    stations, Run), each with its state (*Needed*, *Optional*, *Done*,
    *Ready*) and a button to its page;
  - **There is more**: Full attitude (with **Switch to Full attitude**),
    the mission sequence, constellations and formations, Monte Carlo, the
    analyses, other central bodies and the worked examples, each with a
    button to where it is.

  The guide is open for a scenario without spacecraft and folded (**Show
  guide**) for an opened one. The Spacecraft page says what to do while
  it has no spacecraft, with **Add...** as its primary button, and Edit
  and Remove wait for a selection. A hint that pointed to a "Spacecraft >
  Add..." menu, which does not exist, now names the Spacecraft page.
- **macOS is no longer supported.** SpaceMissionStudio runs on Linux and
  Windows. The macOS CI job and the release workflow's macOS check are
  gone, and so is the app's macOS-only code: downloading Vizard for
  macOS and starting it from its `.app` bundle. The documents now name
  Linux and Windows only (`docs/DECISIONS.md`, "macOS removed").
- **Clearer release notes.** A release draft now opens with what the
  release is for, then who should update, the downloads with their sizes,
  how to install or upgrade on each system, how to check a download (with
  the installers' SHA-256), what is new, what the installers contain, how
  the files were checked, and the known limits. Before, it was the
  CHANGELOG entry under a few file lines. Written by
  `packaging/release_notes.py` (`docs/developer/releasing.md`).

### Who should update

- Anyone who builds missions from an empty scenario: the guide shows the
  steps and the rest of the tool.
- Everyone else when convenient: nothing 1.1.1 computes changes. On
  Linux, `apt install ./spacemissionstudio_1.2.0_amd64.deb` replaces the
  1.1.1 package (1.1.1 was tested offline the same way over 1.1.0). On
  Windows, run the 1.2.0 setup over 1.1.1.

### Known limits

- On Windows, a software-in-the-loop session that drops thousands of
  steps may stop with "the flight software took no STEP for 10 s". Seen
  only in CI, cause not known (SRelD K-14).
- A theme change takes about half a second, up to 2.4 s after every page
  has been visited (SRelD K-19).

## 1.1.1 (2026-10-21)

The installers bring everything with them; the app itself is unchanged,
so scenario files and results are the same as with 1.1.0. On Linux,
`apt install ./spacemissionstudio_1.1.1_amd64.deb` replaces the 1.1.0
package (tested offline over it, in a container); on Windows, running the
1.1.1 setup over 1.1.0 removes 1.1.0's environment first (not yet tried
on a Windows machine).

- **Self-contained installers.** The Linux `.deb` and the Windows setup
  program now bring their own Python 3.11 with Basilisk 2.12.0, PySide6
  and every other package, plus the support data (SPICE kernels, gravity
  fields, magnetic field model, albedo maps) and the Earth orientation
  files. Installing needs no Python on the computer and no internet: the
  1.1.0 setup program stopped with "needs Python 3.11 or later" when
  none was on `PATH`, and both 1.1.0 installers downloaded Basilisk and
  the data while installing. The `.deb` is now
  `spacemissionstudio_<version>_amd64.deb` (about 450 MB; 1.65 GB
  installed) and needs glibc 2.34 or newer (Ubuntu 22.04, Debian 12 or
  later). Built by `packaging/bundle_python.py`; the release workflow
  installs the `.deb` with the network cut off and runs it offline, and
  the Windows setup with an empty support-data cache.
- **A test fixed:** `test_autosave.py` failed now and then on Windows CI
  when an earlier GUI test had left a main window open: its autosave
  timer wrote into the recovery file the test had just pointed at a
  temporary folder. The test now stops such timers first
  (`docs/ui/TEST_CHANGES.md`).

## 1.1.0 (2026-10-20)

A new look whose theme switches live, formations in relative orbital
elements, navigation from a camera (around Mars, and around asteroid Eros
from its landmarks), Eros itself, reflected sunlight on the sun sensors
and Mars's gravity field, plus fixes found along the way. Scenario files
of 1.0.0 open unchanged, and `apt` and `pip` upgrade 1.0.0 in place. 31
templates (three new: 29, 30, 31). Linux, like 1.0.0. Details below,
newest first; the full story of each is in [`HISTORY.md`](HISTORY.md).

- **A new look, and the theme switches live (UI overhaul M1).** The IBM
  Carbon theme and IBM Plex are replaced by the token set of the overhaul
  brief (`docs/ui/UI_OVERHAUL.md`): neutral surfaces with one blue
  accent, Inter for the interface and JetBrains Mono for values and code
  (both bundled), Lucide icons tinted from the theme, 6 and 8 px corners,
  frameless group boxes. Status keeps one meaning (critical, serious,
  caution, normal, standby, off) and is always written out. Every text
  and icon colour passes WCAG 2.2 AA in both themes, tested. View > Theme
  now applies at once to every open view, plots included, instead of at
  the next start; with System it follows the desktop while the app runs.
  Plots take a template from the theme and a new eight-colour palette,
  checked for colour-vision deficiency between neighbouring series and
  kept apart from every status colour. Applying a theme takes 0.5 s on a
  new window and 2.4 s after every page has been visited (the earlier
  restyle: 1.3 s and 6.1-6.5 s on the same machine), not yet the brief's
  0.1 s; the overhaul's next steps reduce the number of live widgets
  (`docs/ui/UI_OVERHAUL_PLAN.md`). The layout, what the tool computes,
  its files and its command line are unchanged. Decisions:
  `docs/DECISIONS.md`; licences: `docs/THIRD_PARTY_ASSETS.md`.
- **Monte Carlo from the GUI works with one thread.** With `thread_count`
  1, the default and template 09's setting, every run of a GUI batch
  failed ("signal only works in main thread"). Basilisk's Monte Carlo
  controller needs a main thread, and the GUI ran the batch on a worker
  thread. The GUI now runs the batch in a child process. The command line
  was not affected (it runs on its main thread), and batch results are
  unchanged.
- **Bundled space weather refreshed:** CelesTrak's observations to
  2026-10-18 and its daily forecast to 2026-12-02 (was: to 2026-10-11).
  Drag runs dated after 2026-10-11 change slightly.
- **The command line refuses `nan` and `inf`** for every number option,
  with a usage message; some of them ended in a Basilisk traceback.
  `generate-roe-formation --safe` refuses negative sizes.
- **The spacecraft editor's Power tab fits a 1280 px window** with an ROE
  formation (it scrolled sideways).
- **Mars gravity field.** Spherical-harmonics gravity now works around
  Mars too, with the GGM2B field from Basilisk's data up to degree 80
  (gravity settings: **Enable spherical-harmonics gravity (Earth, Mars)**).
  Every field now uses the reference radius of its own file: Basilisk
  put the planet's radius in its place, which made Mars's J2 0.05 % too
  weak (Earth's 1e-7). A 400 km Earth orbit with a degree-20 field
  moves by about 0.16 m in a day.
- **Albedo on the sun sensors.** With **Reflected sunlight on the sun
  sensors** (gravity settings), coarse sun sensors around Earth or Mars
  also see the sunlight the planet reflects, from Basilisk's albedo module
  with the measured CERES (Earth) or TES (Mars) albedo map. An
  Earth-facing sensor can see a quarter of the direct sunlight; in
  template 14 it pulls the estimated Sun direction about 16 deg off.
  Each sensor's albedo is plotted.
- **Sun sensors are dark in eclipse.** Coarse sun sensors read the Sun
  through the Earth in its shadow, and the sun heading estimated from them
  stayed right. They now read zero there, as real sensors do: the
  estimate is lost in the shadow and back when the spacecraft leaves it.
  Template 14 now runs for a whole orbit and shows this.
- **Thermal sensors away from Earth.** A thermal sensor took the
  sunlight at Earth's distance from the Sun whatever the spacecraft
  orbited, so around Mars it absorbed about twice the real sunlight, and
  around Venus too little. It now takes the sunlight at the spacecraft's
  own distance from the Sun. Runs around Earth and the Moon are
  unchanged.
- **Asteroid 433 Eros as a central body.** Its real position (a JPL
  Horizons solution from NAIF, 1900 to 2100), its 5.27 h rotation and,
  with **Gravity from the shape model**, the gravity of its NEAR shape
  (Basilisk's polyhedral gravity) instead of a point mass. Download the
  two files in Reference data (**Small bodies**). Positions are also given
  in Eros's frame, and an orbit into the asteroid is reported as an impact.
- **Landmark navigation.** A spacecraft around Eros can carry a camera
  that sees landmarks on the surface (Basilisk's `pinholeCamera`), and a
  Kalman filter estimates its orbit from their pixels. New template 31:
  from 100 m off to 0.35 m (median) in a 35 km orbit. A how-to page
  explains the settings and the results.
- **SIL runs no longer stop when the simulator itself stalls.** A send to the
  flight software gave up as soon as its time ran out, even when the flight
  software was taking data and only the simulator had been slow (a loaded
  computer, a debugger). It now counts from the last data taken and tries once
  more before reporting that the flight software took nothing.
- **Optical navigation.** A spacecraft can carry a camera that sees the
  central body (Earth, Mars or Jupiter) and estimate its own orbit from
  where the planet's disk falls in each image and how large it is, with
  Basilisk's `pixelLineConverter` and `relativeODuKF`. Images from the night
  side are left out. New template 30 navigates around Mars: from 68 km off
  to within 2 km in a day. A how-to page explains the settings and the
  results.
- **Template 29's note** no longer says the ROE guidance has no
  differential drag: it compensates it now (below).
- **Runs around Mars and Jupiter work.** A scenario around `mars` or
  `jupiter` (or with them as third bodies) passed its checks and then
  failed: around Mars the whole app closed. The bundled planet ephemeris
  has the Mars and Jupiter system barycentres only, so the app now offers
  **mars barycenter** and **jupiter barycenter** and tells you to use them
  when a file names the old ones.
- **ROE formations compensate differential drag.** When a follower feels
  more or less drag than its chief, the impulsive law measures how fast
  their relative semi-major axis decays and sets it so the along-track
  offset swings evenly about its target between corrections. With three
  times the chief's drag area, a 3-day hold stays within 13 m along-track
  (27 m before) for half the burns and less delta-V. On by default
  (**Compensate differential drag**); twin spacecraft fly as before. The
  Explain tab says when a follower's drag differs from its chief's.
- **ROE formations in Vizard.** A follower in an ROE formation gets live
  panels for its delta-V, its radial, along-track and cross-track
  separation from the chief, and its closest radial/cross-track
  approach.
- **Altitude trade errors keep their message.** When Basilisk stopped
  one of the parallel workers with an error, the trade failed with a
  pickling error that hid it. It now names the altitude and Basilisk's
  message. Two workers writing the same space-weather window no longer
  replace each other's file.
- **Relative orbital elements (third part): the generator, the diagram
  and template 29.** **Generate ROE formation...** under the Spacecraft
  list adds a follower placed on a passively safe helix or on six typed
  ROE, with the closest approach shown as you type. The Explain tab draws
  each target's eccentricity and inclination vectors and the path around
  the chief. New template 29 moves a follower from 2 km behind its chief
  to a passively safe 300 m helix. A how-to page, a User Manual section
  and glossary entries explain ROE and passive safety.
- **Relative orbital elements (second part): ROE formations fly.** A
  follower holds, or moves between, its ROE targets with either law:
  - *impulsive*: the tool's own guidance plans along-track and
    cross-track burns with the J2 model, avoids eclipse, splits long
    burns, and drifts to the along-track offset, gliding in so it does
    not overshoot;
  - *continuous*: Basilisk's `meanOEFeedback` with the ROE target as its
    element target (default gain 25000; phasing keeping's 2500 lets
    metre-scale errors grow).

  Results gain `{spacecraft}.roe_formation.*` series, the Events tab
  shows ROE burns and drifts, the budget counts their delta-V as
  formation keeping, and Explain describes each target and its
  passive-safety margin. New command `generate-roe-formation` places a
  follower at the requested ROE from the chief's mean elements.
- **Relative orbital elements (first part):** a follower's scenario
  file can describe a formation in quasi-nonsingular relative orbital
  elements (ROE, in metres), with a schedule of targets, and the
  spacecraft editor has a form for it with a passively safe formation
  helper. The math (the J2 state transition matrix, the impulsive burns,
  the passive-safety margin) is in place and tested.
- **Documentation brought up to date with the app:** menu, tab and page
  names (End of Life, Budget and Flight Software are pages under
  Analyses and Tools; the Data tab is now the Reference data dialog;
  Monte Carlo runs from the run mode beside Run), the template count
  (then 28), sample command output, and the records of the published 1.0.0
  release.
- **Messages and tooltips** that named the old Data tab or Run Monte
  Carlo... now name the Reference data dialog and the Monte Carlo run
  mode.

## 1.0.0 (2026-10-14)

The first release of the renewed SpaceMissionStudio. The version numbers
used before the renewal are withdrawn; how the tool got here is in
[`HISTORY.md`](HISTORY.md).

**What it does** (details: [Capabilities](docs/reference/capabilities.md))
- **Scenarios** in a versioned JSON format, edited in a tree of forms
  that check values as you type and name each problem by its form label;
  28 templates to start from, from a blank scenario to formations, a
  constellation and an octagonal bus built from a 3D model.
- **Simulation on Basilisk 2.12.0**: orbit or full attitude; gravity
  fields, third bodies, drag (NRLMSISE-00 driven by real space weather
  only: CelesTrak's observations and forecast, then NASA MSFC's
  prediction), solar pressure, faceted drag and pressure, flexible solar
  arrays, fuel tanks, sensors and actuators from a catalogue of real
  devices, attitude determination and control, power, sensor
  temperatures, and data handling with ground-station links.
- **Mission design**: a Mission Sequence (propagate, burns, stop
  conditions, reports), station keeping (LEO altitude, GEO longitude and
  inclination), formation flying with Basilisk's formation modules,
  Walker constellations, Lambert transfers, TLE import with SGP4, and
  CCSDS orbit data messages (OPM, OMM, OEM) in and out.
- **Analysis**: plots in a grid with a shared time cursor, events
  (passes, eclipses, burns, modes) on a timeline, run history and run
  comparison, Monte Carlo batches with their statistics, long runs past
  Basilisk's 104-day limit, end of life and deorbit checks, and ESA
  AD10-style delta-V and propellant budgets with launch-delay and
  altitude trades.
- **3D spacecraft models** built from shapes or `.obj` files, giving the
  mass, center of mass, inertia, drag and pressure facets and the
  Vizard look.
- **Flight software export** of the simulated flight software as C, and
  **software in the loop** against your own flight software over a
  documented link.
- **Vizard** visualization, live or saved.
- **The app**: light and dark themes, use by keyboard alone, layouts for
  wide screens, a bundled user manual, and a command line
  (`spacemissionstudio`) for everything that runs without the window.
  Offline by design: nothing is downloaded without your consent.

**Platforms**
- **Linux**: this release. The `.deb`, the wheel and `install.sh` are
  verified (see [`packaging/README.md`](packaging/README.md)).
- **Windows and macOS**: the test suite runs in CI on both. Not yet
  fixed: two intermittent test failures on Windows (an altitude-trade
  worker's error that does not reach the main process, and a software in
  the loop timing test with too small a margin), and on macOS two
  wide-screen layout tests that get a window no wider than the runner's
  screen. Installers for them
  follow in a later release; until then, install from source
  ([Getting started](docs/getting-started.md), path C).

**Coming from a build before the renewal** (3.0.0 or earlier): `pip` and
`apt` see 1.0.0 as older, so remove the old one first
(`sudo apt remove spacemissionstudio`, or `pip uninstall
spacemissionstudio`). Scenario files from it open unchanged.
